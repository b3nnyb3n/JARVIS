using System.Text.Json;
using System.Text.RegularExpressions;

namespace Jarvis.Records;

public sealed record RecoveryResult(bool Changed, string Base, bool HistoryGap, string Detail);

/// <summary>
/// Restore and safe start, run by Jarvis.Starter, and by Core to try out a new backup in a separate place. Works in a separate place, checks it, then swaps it in. Sends nothing.
/// The swap follows a plan saved on the disk first. If it is cut off at any point, the next start sees the plan and finishes it.
/// </summary>
public static partial class Recovery
{
    /// <param name="Foreign">The records in place belong to another JARVIS, so their deletion markers are about other items.</param>
    sealed record Plan(string Aside, bool Gap, string From, string Why, bool Foreign = false);

    /// <param name="step">Told after each step that changes something on the disk. For the interruption tests.</param>
    public static RecoveryResult Run(string dataDir, Action<string>? step = null)
    {
        var p = new Paths(dataDir);
        using var hold = p.TakeLock();
        if (RecordStore.UnfinishedSwap(p) is { } half)
        {
            var file = Path.Combine(half, RecordStore.SwapPlan);
            // The new database was finished and checked before the plan was written. Check again: it may have lain there for long.
            if (ReadPlan(file) is { } plan && RecordStore.DatabaseFault(Path.Combine(half, "core.db")) is null)
            {
                Swap(p, half, plan, step);
                return new(true, plan.From, plan.Gap, $"finished an interrupted restore; {plan.Why}");
            }
            File.Move(file, Path.Combine(half, "swap.unusable.json"), true);
        }
        var state = RecordStore.Inspect(p);
        if (state.Problem is StoreProblem.None or StoreProblem.Fresh) return new(false, "", false, "nothing to restore");
        // Going back to an older copy would throw away what the newer program recorded.
        if (state.Problem is StoreProblem.NewerLayout || RecordStore.IsNewer(p.LastSnapshot)) throw new InvalidOperationException("the records were made by a newer JARVIS; nothing was changed");

        var (stamp, work) = Place(p);
        var log = state.Log;

        // Newest usable set first: the live database if it is whole, then the snapshots.
        (string Name, string File) use = new[] { ("the current database", p.Database), ("the last snapshot", p.LastSnapshot), ("the previous snapshot", p.PreviousSnapshot) }.FirstOrDefault(Usable);
        // A log that starts with "restored" follows a gap, so by itself it is not the whole history.
        bool logIsWhole = log.Problem is null && log.Entries.Count > 0 && log.Entries[0].Kind != "restored";
        string? set = null;
        if (use.File is null)
        {
            // Then an encrypted backup, which Windows can open on this PC.
            foreach (var file in BackupSettings.Files(p, BackupSettings.Read(p).Second))
            {
                var place = Path.Combine(work, $"set-{Path.GetFileName(Path.GetDirectoryName(file))}-{Path.GetFileNameWithoutExtension(file)}");
                try
                {
                    var h = BackupFile.Extract(file, b => b.Key.OpenByWindows(), place);
                    var db = Path.Combine(place, BackupFile.Database);
                    if (Usable(("", db)) && (!logIsWhole || Follows(db, log))) { use = ($"the backup of {h.At.ToLocalTime():d MMMM HH:mm}", db); set = place; break; }
                }
                catch (Exception e) when (e is IOException or UnauthorizedAccessException or BackupFile.NotUsableException) { }
                ClearPlace(place);
            }
            // Then the sets an earlier restore put aside; after that nothing but the log.
            if (use.File is null) use = Directory.GetDirectories(p.Dir, "damaged-*").OrderDescending()
                .SelectMany(d => new[] { "core.db", "last.db", "previous.db" }.Select(f => (Name: $"{f} in {Path.GetFileName(d)}", File: Path.Combine(d, f))))
                .FirstOrDefault(s => Usable(s) && (!logIsWhole || Follows(s.File, log)));
        }
        if (use.File is null) use.Name = log.Entries.Count > 0 ? "the action log alone" : "nothing: no usable record was left";
        var (later, whole, foreign) = use.File is not null ? After(p, log, use.File, set) : (log.Entries, logIsWhole, false);
        return Build(p, work, stamp, use.Name, use.File, set, log, later, !whole, foreign, $"{state.Problem}: {state.Detail}", step);
    }

    /// <summary>
    /// Goes back to a backup because Ben asked for it. What must not come back does not: everything the log has on it since then is applied.
    /// Permissions, pairings and items made after the backup are not in it and are gone.
    /// </summary>
    /// <param name="set">The unpacked backup, inside the data folder.</param>
    public static RecoveryResult Restore(string dataDir, string set, Action<string>? step = null)
    {
        var p = new Paths(dataDir);
        using var hold = p.TakeLock();
        if (RecordStore.UnfinishedSwap(p) is not null) throw new InvalidOperationException("an earlier restore has to be finished first");
        var from = Path.Combine(set, BackupFile.Database);
        if (!File.Exists(from) || RecordStore.DatabaseFault(from) is not null) throw new InvalidDataException("the backup's database is not usable; nothing was changed");
        if (RecordStore.IsNewer(from) || RecordStore.IsNewer(p.Database)) throw new InvalidOperationException("made by a newer JARVIS; nothing was changed");
        var log = ActionLog.Check(p.Log);
        // A database can be ahead of the log file by entries that were still waiting to go into it.
        if (File.Exists(p.Database) && RecordStore.DatabaseFault(p.Database) is null)
            using (var db = new Db(p.Database)) if (db.Num("SELECT COUNT(*) AS v FROM log_pending") > 0) throw new InvalidOperationException("JARVIS did not close properly. Start it once and try again; nothing was changed");
        var (stamp, work) = Place(p);
        var (later, whole, foreign) = After(p, log, from, set);
        return Build(p, work, stamp, "a backup chosen by Ben", from, set, log, later, !whole, foreign, "Ben asked for it", step);
    }

    static (string Stamp, string Work) Place(Paths p)
    {
        var stamp = DateTime.Now.ToString("yyyyMMdd-HHmmss-fff");
        return (stamp, Directory.CreateDirectory(Path.Combine(p.Dir, $"restore-{stamp}")).FullName);
    }

    /// <summary>Removes a place where a backup was unpacked. It is always a second copy, and it is not encrypted.</summary>
    public static void ClearPlace(string folder)
    {
        try { if (Directory.Exists(folder)) Directory.Delete(folder, true); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { } // cleared at the next start
    }

    static bool Usable((string Name, string File) s) => File.Exists(s.File) && RecordStore.DatabaseFault(s.File) is null;
    static bool Follows(string file, LogCheck log) { using var db = new Db(file); return Seen(db) is var (n, hash) && (n == 0 || Holds(log, n, hash)); }
    static (long N, string Hash) Seen(Db db) => (long.Parse(RecordStore.Marker(db, "last_log_n")!), RecordStore.Marker(db, "last_log_hash")!);
    static bool Holds(LogCheck log, long n, string hash) => n > 0 && n <= log.LastN && log.Entries[(int)n - 1].Hash == hash;

    /// <summary>
    /// What was recorded after this copy was made. Whole only when the present log is unbroken and contains the very entry the copy last saw.
    /// Otherwise everything that can still be found is used: logs put aside earlier, the backup's own log, and the present one.
    /// </summary>
    static (List<LogEntry> Later, bool Whole, bool Foreign) After(Paths p, LogCheck live, string database, string? set)
    {
        long n; string hash;
        using (var db = new Db(database)) (n, hash) = Seen(db);
        if (n == 0 || Holds(live, n, hash)) return (live.Entries.Skip((int)n).ToList(), live.Problem is null, false);

        var own = set is null ? null : ActionLog.Check(Path.Combine(set, BackupFile.Log));
        var logs = Directory.GetDirectories(p.Dir, "damaged-*").Order().Select(d => ActionLog.Check(Path.Combine(d, "action.log"))).Append(live).ToList();
        int at = logs.FindIndex(l => Holds(l, n, hash));
        if (at >= 0) return ([.. logs[at].Entries.Skip((int)n), .. logs.Skip(at + 1).SelectMany(l => l.Entries)], false, false);
        // No log here goes on from this copy. Only one that starts with "restored" can still be about the same records: it began after a gap.
        // Any other is of an earlier time or of another JARVIS (a new PC), where the same number means something else.
        if (own is null || !Holds(own, n, hash)) return (live.Entries is [{ Kind: "restored" }, ..] ? live.Entries : [], false, false);
        var since = own.Entries[(int)n - 1].S("t");
        return ([.. own.Entries.Skip((int)n), .. logs.Where(l => l.Entries is [{ Kind: "restored" }, ..]).SelectMany(l => l.Entries).Where(e => string.CompareOrdinal(e.S("t"), since) > 0)],
            false, live.Entries is [{ Kind: not "restored" } first, ..] && first.Hash != own.Entries[0].Hash);
    }

    /// <param name="gap">Part of the history is missing, so the log starts anew.</param>
    static RecoveryResult Build(Paths p, string work, string stamp, string from, string? source, string? set, LogCheck log, List<LogEntry> later, bool gap, bool foreign, string why, Action<string>? step)
    {
        var candidate = Path.Combine(work, "core.db");
        if (source is not null) using (var db = new Db(source)) db.Run("VACUUM INTO ?1", candidate);
        IReadOnlyDictionary<string, int> unknown;
        using (var db = RecordStore.OpenDatabase(candidate))
        {
            db.Run("BEGIN IMMEDIATE");
            unknown = Replay.Apply(db, later);
            db.Run("DELETE FROM log_pending WHERE id IN (SELECT value FROM json_each(?1))", JsonSerializer.Serialize(later.Select(e => e.Id)));
            // Deleted items go, whichever copy this was, and the search is made again from what is left.
            foreach (var file in new[] { foreign ? null : p.Deletions, set is null ? null : Path.Combine(set, BackupFile.Deletions) }.OfType<string>()) Deletions.Apply(db, Deletions.Read(file) ?? []);
            Deletions.Apply(db, new Dictionary<long, string>());
            db.Run("UPDATE job SET state='Paused', reason='restored by Starter' WHERE state='Running'");
            db.Run("UPDATE action SET state='Unknown', reason='restored by Starter' WHERE state IN ('Allowed','Sent')");
            db.Run("UPDATE action SET state='Cancelled', reason='restored by Starter' WHERE state IN ('Requested','WaitingForBen')");
            // The same rule as after an unclean end: whoever has an Unknown action does not act again until Ben has looked.
            db.Run("UPDATE \"grant\" SET held=1 WHERE subject<>'ben' AND subject IN (SELECT caller FROM action WHERE state='Unknown')");
            db.Run("UPDATE approval_wait SET state='void' WHERE state='open'");
            db.Run("UPDATE device SET held=1");
            db.Run("UPDATE schedule SET paused=1");
            db.Run("UPDATE stop_state SET counter=counter+1");
            RecordStore.SetMarker(db, "jobs_paused", "1");
            RecordStore.SetMarker(db, "clean", "1"); // the clean-up after an unclean end has been done here

            // Go on after the highest number any of the records knows of.
            var highest = Numbers.Read(p.Numbers); var backedUp = set is null ? null : Numbers.Read(Path.Combine(set, BackupFile.Numbers));
            var used = Numbers.InUse(db);
            var seen = gap ? NumbersInBrokenLog(p.Log) : [];
            foreach (var (table, _) in Numbers.Kept)
                Numbers.GoOnAfter(db, table, new[] { used[table], highest?[table] ?? 0, backedUp?[table] ?? 0, seen.GetValueOrDefault(table) }.Max() + (gap ? 1000 : 0));

            if (gap || unknown.Count > 0)
            {
                // Something may be missing: nobody but Ben acts until he has looked.
                RecordStore.SetMarker(db, "history_gap", "1");
                RecordStore.SetMarker(db, "uncounted", DateTime.Now.ToString("yyyy-MM"));
                RecordStore.SetMarker(db, "unknown_entries", string.Join(", ", unknown.Select(u => $"{u.Value} of kind '{u.Key}'")));
                db.Run("UPDATE \"grant\" SET held=1 WHERE subject<>'ben'");
            }
            var entry = new Tx(db, RecordStore.Stamp(DateTimeOffset.Now));
            if (gap)
            {
                // A new log starts with this restore. The old one is kept whole as evidence.
                RecordStore.SetMarker(db, "last_log_n", "0");
                RecordStore.SetMarker(db, "last_log_hash", ActionLog.Start);
                var waiting = db.All("SELECT id,json FROM log_pending ORDER BY seq");
                db.Run("DELETE FROM log_pending");
                Restored();
                foreach (var w in waiting) db.Run("INSERT INTO log_pending(id,json) VALUES(?1,?2)", w.S("id"), w.S("json"));
            }
            else
            {
                RecordStore.SetMarker(db, "last_log_n", log.LastN.ToString());
                RecordStore.SetMarker(db, "last_log_hash", log.LastHash);
                Restored();
            }
            void Restored() => entry.Log("restored", ("from", from), ("why", why.Split(':')[0]), ("gap", gap));
            db.Run("COMMIT");
            db.Run("PRAGMA wal_checkpoint(TRUNCATE)");
        }
        if (RecordStore.DatabaseFault(candidate) is { } fault) throw new InvalidDataException($"restored set is not usable: {fault}");
        step?.Invoke("built");

        if (unknown.Count > 0) why += $"; the log has entries this program does not know: {string.Join(", ", unknown.Keys)}";
        var made = new Plan($"damaged-{stamp}", gap, from, why, foreign);
        SafeFile.Replace(Path.Combine(work, RecordStore.SwapPlan), JsonSerializer.Serialize(made));
        step?.Invoke("planned"); // from here on an interruption is finished, not started again
        Swap(p, work, made, step);
        if (set is not null)
        {
            // On another PC the backups go on under the key of the backup that was restored.
            var settings = Path.Combine(set, "backup.json");
            if (File.Exists(settings)) File.Move(settings, p.BackupSettings, true);
            ClearPlace(set);
        }
        return new(true, from, gap || unknown.Count > 0, why);
    }

    static Plan? ReadPlan(string file)
    {
        try { return JsonSerializer.Deserialize<Plan>(File.ReadAllText(file)) is { Aside.Length: > 0 } p && p.Aside == Path.GetFileName(p.Aside) ? p : null; }
        catch (JsonException) { return null; }
    }

    /// <summary>
    /// Can be run again from any point. While the new database is still in its restore folder, everything in the old place is old.
    /// Putting the new one in place is the last step and a single rename.
    /// </summary>
    static void Swap(Paths p, string work, Plan plan, Action<string>? step)
    {
        // Old files are moved aside, never deleted.
        var aside = Path.Combine(p.Dir, plan.Aside);
        Directory.CreateDirectory(aside);
        string[] old = [p.Database, p.Database + "-wal", p.Database + "-shm"];
        // After a gap the log starts anew, and snapshots point into the old log, so they cannot be matched to the new one.
        if (plan.Gap) old = [.. old, p.Log, p.LastSnapshot, p.PreviousSnapshot];
        if (plan.Foreign) old = [.. old, p.Deletions];
        foreach (var f in old.Where(File.Exists))
        {
            var to = Path.Combine(aside, Path.GetFileName(f));
            for (int i = 2; File.Exists(to); i++) to = Path.Combine(aside, $"{i}-{Path.GetFileName(f)}");
            File.Move(f, to);
            step?.Invoke($"moved {Path.GetFileName(f)}");
        }
        File.Move(Path.Combine(work, "core.db"), p.Database);
        step?.Invoke("placed");
        File.Move(Path.Combine(work, RecordStore.SwapPlan), Path.Combine(work, "swap.done.json"), true);
        step?.Invoke("done");
    }

    [GeneratedRegex("\"(num|job|act|grant|dev|item)\":([0-9]{1,15})[,}]")] private static partial Regex NumberInLog();

    /// <summary>The part after a break is not believed, but the numbers in it may have been given out, so they are not used again.</summary>
    static Dictionary<string, long> NumbersInBrokenLog(string file)
    {
        var found = new Dictionary<string, long>();
        if (!File.Exists(file)) return found;
        foreach (var line in File.ReadLines(file))
            foreach (Match m in NumberInLog().Matches(line))
            {
                var table = m.Groups[1].Value switch { "num" => "index_entry", "job" => "job", "act" => "action", "grant" => "grant", "item" => "item", _ => "device" };
                found[table] = Math.Max(found.GetValueOrDefault(table), long.Parse(m.Groups[2].Value));
            }
        return found;
    }
}
