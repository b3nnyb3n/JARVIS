using System.Collections.Concurrent;
using System.Security.Cryptography;
using Jarvis.Records;

namespace Jarvis.Core;

/// <summary>Slow work beside everything else: snapshots, backups, the second copy. Nothing that Ben presses waits for it.</summary>
sealed class Upkeep
{
    readonly BlockingCollection<Action> _work = [];
    readonly Thread _thread;
    readonly CancellationTokenSource _end = new();
    int _waiting;
    public CancellationToken Ending => _end.Token;
    public Upkeep()
    {
        _thread = new(() => { foreach (var w in _work.GetConsumingEnumerable()) { if (!_end.IsCancellationRequested) w(); Interlocked.Decrement(ref _waiting); } }) { IsBackground = true, Name = "upkeep" };
        _thread.Start();
    }
    public void Do(Action work) { Interlocked.Increment(ref _waiting); try { _work.Add(work); } catch (InvalidOperationException) { Interlocked.Decrement(ref _waiting); } }
    public bool Idle => Volatile.Read(ref _waiting) == 0;

    /// <summary>Gives up what is running; an unfinished copy is thrown away and the good ones stay.</summary>
    public void Close(Action interrupt)
    {
        _end.Cancel(); _work.CompleteAdding();
        while (!_thread.Join(50)) interrupt();
    }
}

public sealed record BackupCopy(string File, string Id, DateTimeOffset At, long Bytes);
/// <param name="Second">The folder Ben chose, or null.</param>
public sealed record BackupState(bool HasKey, bool Busy, BackupCopy? Latest, BackupCopy? Earlier, string Fault, string Note, string? Second, BackupCopy? SecondLatest, string SecondFault);
public sealed record PreparedRestore(string Folder, DateTimeOffset At, string Text);

/// <summary>Thrown when Windows cannot open a backup, so Ben has to give the passphrase.</summary>
public sealed class PassphraseNeededException() : Exception("Windows on this PC cannot open this backup. Type the passphrase.");

/// <summary>
/// Encrypted backups of the whole set. One counts only after it was unpacked, restored and started in a separate place.
/// The passphrase passes through here and is never kept, logged or put in a message.
/// </summary>
public sealed class Backups
{
    readonly JarvisCore _core; readonly Paths _p;
    readonly object _one = new(); // one at a time: making, copying, preparing
    BackupSettings _settings;
    volatile BackupState _state;
    public BackupState State => _state;
    public static readonly TimeSpan Every = TimeSpan.FromHours(24);
    public const int ShortestPassphrase = 12;

    internal Backups(JarvisCore core)
    {
        (_core, _p) = (core, core.Paths);
        // Unfinished places of an earlier run hold open copies, so they do not stay.
        foreach (var d in Directory.GetDirectories(_p.Dir, "prepared-*")) Recovery.ClearPlace(d);
        if (Directory.Exists(_p.Backups))
        {
            foreach (var d in Directory.GetDirectories(_p.Backups, "work-*")) Recovery.ClearPlace(d);
            var done = Path.Combine(_p.Backups, BackupSettings.Checked);
            if (File.Exists(done)) try { BackupSettings.Rotate(_p.Backups, done); } catch (Exception e) when (e is IOException or UnauthorizedAccessException) { }
        }
        _settings = BackupSettings.Read(_p);
        _state = new(false, false, null, null, "", "", _settings.Second, null, "");
        Look();
    }

    static BackupCopy? Copy(string? folder, string name)
    {
        if (folder is null) return null;
        var f = Path.Combine(folder, name);
        return BackupFile.TryHeader(f) is { } h ? new(f, h.Id, h.At, new FileInfo(f).Length) : null;
    }
    void Look(string? fault = null, string? note = null) => _state = _state with
    {
        HasKey = _settings.Key is not null, Second = _settings.Second, Latest = Copy(_p.Backups, BackupSettings.Latest), Earlier = Copy(_p.Backups, BackupSettings.Earlier),
        Fault = fault ?? _state.Fault, Note = note ?? _state.Note,
    };

    T Busy<T>(Func<T> work)
    {
        lock (_one) { _state = _state with { Busy = true }; try { return work(); } finally { _state = _state with { Busy = false }; } }
    }

    static bool Expected(Exception e) => e is IOException or UnauthorizedAccessException or SqliteException or InvalidDataException or CryptographicException
        or BackupFile.NotUsableException or StoreDamagedException or InvalidOperationException or OperationCanceledException;

    /// <summary>Run every few minutes: a new backup when it is due, and the second copy when its drive is back.</summary>
    internal void Tick() => Busy(() =>
    {
        try
        {
            if (Hold() is { } why) Look("", why);
            else if (_settings.Key is not null && (_state.Latest is not { } l || (_core.Now - l.At >= Every && Changed()))) Make("");
        }
        catch (Exception e) when (Expected(e)) { if (e is not OperationCanceledException) Look($"The last backup did not work: {e.Message}"); }
        Mirror();
        return 0;
    });

    /// <summary>Doubtful records must not push out good backups.</summary>
    string? Hold() => _core.Records.Read(false, db => RecordStore.Marker(db, "history_gap")) == "1" ? "No backup is made until you have looked at the missing history." : null;
    bool Changed() => BackupFile.TryHeader(Path.Combine(_p.Backups, BackupSettings.Latest))?.LogHash != _core.Records.LogEnd.Hash;

    /// <summary>Makes a new key, locked by Windows and by this passphrase, and then the first backup with it.</summary>
    public string SetPassphrase(Connection ben, string passphrase)
    {
        _core.Door.RequireBen(ben);
        if (passphrase.Length < ShortestPassphrase) throw new InvalidOperationException($"the passphrase must have at least {ShortestPassphrase} characters");
        return Busy(() =>
        {
            bool first = _settings.Key is null;
            var next = _settings with { Key = KeyCopies.Make(passphrase).Copies };
            next.Write(_p.BackupSettings); _settings = next;
            _core.Records.Write(true, tx => tx.Log("backup-key"));
            Look();
            if (Hold() is { } why) return $"The passphrase is set. {why}";
            Make(""); Mirror();
            return "The passphrase is set and a backup was made and tested." + (first ? "" : " The backup before it still opens only with the old passphrase.");
        });
    }

    public string Now(Connection ben)
    {
        _core.Door.RequireBen(ben);
        return Busy(() =>
        {
            if (_settings.Key is null) throw new InvalidOperationException("set a passphrase first");
            if (Hold() is { } why) throw new InvalidOperationException(why);
            bool made = _state.Latest is null || Changed();
            if (made) Make("");
            Mirror();
            return (made ? "A backup was made and tested." : "Nothing changed since the last backup, so no new one was made.") + (_state.SecondFault == "" ? "" : $" Second copy: {_state.SecondFault}");
        });
    }

    void Make(string note)
    {
        Make(_p, _settings, _core.Now, _core.Records.CopyTo, _core.Options, _core.Upkeep?.Ending ?? default);
        Look("", note);
    }

    /// <summary>Before a new program or layout touches the records. Runs before they are opened.</summary>
    internal static string? BeforeUpdate(Paths p, CoreOptions options, string program)
    {
        var settings = BackupSettings.Read(p);
        if (settings.Key is null || !File.Exists(p.Database)) return null;
        try
        {
            using (var db = new Db(p.Database, readOnly: true))
                if (RecordStore.Marker(db, "history_gap") == "1" || (RecordStore.Marker(db, "program") == program && RecordStore.Marker(db, "schema") == RecordStore.LayoutNow.ToString())) return null;
            if (RecordStore.Inspect(p).Problem is not StoreProblem.None) return null; // Starter deals with it
            Make(p, settings, options.Clock(), to => { using var db = new Db(p.Database); db.Run("VACUUM INTO ?1", to); }, options, default);
            return null;
        }
        catch (Exception e) when (Expected(e)) { return $"The backup before the update did not work: {e.Message}"; }
    }

    static void Make(Paths p, BackupSettings settings, DateTimeOffset now, Action<string> copyDatabase, CoreOptions options, CancellationToken cancel)
    {
        var key = settings.Key!.OpenByWindows() ?? throw new CryptographicException("Windows cannot open the backup key. Set a passphrase again");
        var work = Path.Combine(p.Backups, $"work-{Guid.NewGuid():N}");
        Directory.CreateDirectory(work);
        try
        {
            var db = Path.Combine(work, BackupFile.Database);
            copyDatabase(db);
            cancel.ThrowIfCancellationRequested();
            // The log is copied after the database, so it holds at least everything the database has seen.
            var log = ActionLog.Check(p.Log);
            using (var from = new FileStream(p.Log, FileMode.Open, FileAccess.Read, FileShare.ReadWrite)) using (var to = File.Create(Path.Combine(work, BackupFile.Log)))
            { var part = new byte[81920]; for (long left = log.GoodLength; left > 0;) { int n = from.Read(part, 0, (int)Math.Min(part.Length, left)); if (n == 0) throw new EndOfStreamException(); to.Write(part, 0, n); left -= n; } }
            var markers = Deletions.Read(p.Deletions) ?? [];
            string program;
            using (var d = new Db(db))
            {
                program = RecordStore.Marker(d, "program") ?? "";
                if (d.One("SELECT 1 AS v FROM sqlite_master WHERE name='deletion'") is not null) foreach (var (item, at) in Deletions.In(d)) markers.TryAdd(item, at);
            }
            Deletions.Write(Path.Combine(work, BackupFile.Deletions), markers);
            if (Numbers.Read(p.Numbers) is { } numbers) Numbers.Write(Path.Combine(work, BackupFile.Numbers), numbers);

            var h = new BackupHeader(1, Guid.NewGuid().ToString("N"), settings.Set, now, program, RecordStore.Layout(db) ?? 0, log.LastN, log.LastHash,
                Convert.ToBase64String(RandomNumberGenerator.GetBytes(16)), settings.Key!);
            var made = Path.Combine(work, "new.jbk");
            BackupFile.Write(made, h, key, work, cancel);
            try { Try(made, db, Path.Combine(work, "trial"), options, cancel); }
            // Whatever goes wrong in the test restore, it did not work, and Ben is told.
            catch (Exception e) when (!Expected(e)) { throw new InvalidDataException($"the test restore failed: {e.Message}", e); }
            // From here it counts. The name says so, in case JARVIS ends before it is in its place.
            var done = Path.Combine(p.Backups, BackupSettings.Checked);
            File.Move(made, done, true);
            BackupSettings.Rotate(p.Backups, done);
        }
        finally { Recovery.ClearPlace(work); }
    }

    /// <summary>The test restore: opened with the stored key, restored as Starter does it, compared with the original, and started with nothing running.</summary>
    static void Try(string file, string original, string place, CoreOptions options, CancellationToken cancel)
    {
        string set = Path.Combine(place, "set"), data = Path.Combine(place, "data");
        BackupFile.Extract(file, h => h.Key.OpenByWindows(), set, cancel);
        Directory.CreateDirectory(data);
        File.Copy(Path.Combine(set, BackupFile.Log), Path.Combine(data, "action.log"));
        var r = Recovery.Restore(data, set);
        if (r.HistoryGap) throw new InvalidDataException($"the test restore was not whole: {r.Detail}");
        cancel.ThrowIfCancellationRequested();
        using (var db = new Db(Path.Combine(data, "core.db")))
        {
            db.Run("ATTACH ?1 AS was", original);
            foreach (var t in db.All("SELECT name FROM was.sqlite_master WHERE type='table'").Select(x => x.S("name")).Intersect(["job", "step", "action", "grant", "withdrawal", "spend", "reservation", "device", "index_entry", "item", "deletion"]))
            {
                var id = t switch { "withdrawal" => "grant_id", "spend" or "reservation" => "action", "index_entry" => "number", "deletion" => "item", _ => "id" };
                var but = t == "item" ? " AND id NOT IN (SELECT item FROM main.deletion)" : "";
                if (db.Num($"SELECT COUNT(*) AS v FROM was.\"{t}\" WHERE {id} NOT IN (SELECT {id} FROM main.\"{t}\"){but}") is > 0 and var gone) throw new InvalidDataException($"{gone} of table {t} did not come back");
            }
            if (db.Num("SELECT COUNT(*) AS v FROM main.item WHERE id IN (SELECT item FROM main.deletion)") > 0) throw new InvalidDataException("a deleted item came back");
            if (db.Num("SELECT COUNT(*) AS v FROM main.\"grant\" g JOIN was.\"grant\" w ON w.id=g.id WHERE w.used_by IS NOT NULL AND g.used_by IS NULL") > 0) throw new InvalidDataException("a used permission came back unused");
            if (db.Num("SELECT m.counter-w.counter AS v FROM main.stop_state m, was.stop_state w") < 1) throw new InvalidDataException("the Stop counter went back");
        }
        using var trial = new JarvisCore(new(data, "") { Clock = options.Clock, Trial = true });
        if (!trial.Stop.JobsPaused || trial.Health().First(l => l.Check == "database") is { Ok: false }) throw new InvalidDataException("the restored records did not start properly");
    }

    // ---- second copy ----

    /// <summary>Ben picks the folder. Nothing is written there before this.</summary>
    public string SetSecond(Connection ben, string folder)
    {
        _core.Door.RequireBen(ben);
        folder = folder.Trim().Trim('"');
        if (!Path.IsPathFullyQualified(folder) || folder.StartsWith(@"\\")) throw new InvalidOperationException("give a whole folder name with its drive, such as O:\\JARVIS-backup\\");
        folder = Path.TrimEndingDirectorySeparator(Path.GetFullPath(folder));
        if ((folder + "\\").StartsWith(_p.Dir + "\\", StringComparison.OrdinalIgnoreCase)) throw new InvalidOperationException("that is inside JARVIS' own data folder");
        var root = Path.GetPathRoot(folder)!;
        if (root.Equals(Path.GetPathRoot(_p.Dir), StringComparison.OrdinalIgnoreCase) && !_core.Options.SecondOnSameDrive) throw new InvalidOperationException("choose another drive: this one holds JARVIS itself");
        if (!Directory.Exists(root)) throw new InvalidOperationException($"drive {root} is not there");
        return Busy(() =>
        {
            if (Stranger(folder)) throw new InvalidOperationException("that folder holds backups of another JARVIS. Restore from them, or choose another folder");
            var next = _settings with { Second = folder };
            next.Write(_p.BackupSettings); _settings = next;
            _core.Records.Write(true, tx => tx.Log("backup-folder"));
            Look(); Mirror();
            return _state.SecondFault == "" ? $"The second copy goes to {folder}." : $"The folder is noted, but: {_state.SecondFault}";
        });
    }

    bool Stranger(string folder) => new[] { BackupSettings.Latest, BackupSettings.Earlier }.Any(n => BackupFile.TryHeader(Path.Combine(folder, n)) is { } h && h.Set != _settings.Set);

    void Mirror()
    {
        if (_settings.Second is not { } to) { _state = _state with { SecondLatest = null, SecondFault = "" }; return; }
        string fault = "";
        try
        {
            var root = Path.GetPathRoot(to)!;
            if (!Directory.Exists(root)) fault = $"drive {root} is not there, so the second copy is behind";
            else if (_state.Latest is { } latest)
            {
                Directory.CreateDirectory(to);
                if (Stranger(to)) fault = "that folder now holds backups of another JARVIS; nothing was written there";
                else
                {
                    string L = Path.Combine(to, BackupSettings.Latest), E = Path.Combine(to, BackupSettings.Earlier);
                    if (Copy(to, BackupSettings.Latest)?.Id != latest.Id)
                    {
                        var fresh = Fetch(latest.File, to);
                        // Its latest becomes the one before, as here. A good copy is there at every moment.
                        if (_state.Earlier is { } was && Copy(to, BackupSettings.Latest)?.Id == was.Id) File.Move(L, E, true);
                        File.Move(fresh, L, true);
                    }
                    if (_state.Earlier is { } e && Copy(to, BackupSettings.Earlier)?.Id != e.Id) File.Move(Fetch(e.File, to), E, true);
                }
            }
        }
        catch (Exception e) when (Expected(e)) { fault = $"the second copy did not work: {e.Message}"; }
        BackupCopy? there = null;
        try { there = Copy(to, BackupSettings.Latest); } catch (IOException) { }
        _state = _state with { SecondLatest = there, SecondFault = fault };
    }

    /// <summary>Copies beside the good ones and reads it back before it may replace anything.</summary>
    static string Fetch(string from, string folder)
    {
        var to = Path.Combine(folder, "new.jbk");
        using (var a = File.OpenRead(from)) using (var b = new FileStream(to, FileMode.Create)) { a.CopyTo(b); b.Flush(true); }
        using (var a = File.OpenRead(from)) using (var b = File.OpenRead(to))
            if (!SHA256.HashData(a).SequenceEqual(SHA256.HashData(b))) throw new IOException("the copy is not the same as the original");
        return to;
    }

    // ---- restore ----
    PreparedRestore? _ready;
    public PreparedRestore? Ready => _ready;

    /// <summary>Unpacks a backup into a separate place and checks it. Nothing in use is changed.</summary>
    /// <param name="source">latest, earlier, second-latest, second-earlier, or a file.</param>
    public PreparedRestore Prepare(Connection ben, string source, string? passphrase)
    {
        _core.Door.RequireBen(ben);
        return Busy(() =>
        {
            Drop();
            var file = source switch
            {
                "latest" => Path.Combine(_p.Backups, BackupSettings.Latest), "earlier" => Path.Combine(_p.Backups, BackupSettings.Earlier),
                "second-latest" => Path.Combine(_settings.Second ?? "", BackupSettings.Latest), "second-earlier" => Path.Combine(_settings.Second ?? "", BackupSettings.Earlier),
                _ => source.Trim().Trim('"'),
            };
            if (!Path.IsPathFullyQualified(file) || !File.Exists(file)) throw new InvalidOperationException("that backup is not there");
            var folder = Path.Combine(_p.Dir, $"prepared-{DateTime.Now:yyyyMMdd-HHmmss-fff}");
            byte[]? key = null; bool typed = false;
            try
            {
                var h = BackupFile.Extract(file, b =>
                {
                    if ((key = b.Key.OpenByWindows()) is not null) return key;
                    if (string.IsNullOrEmpty(passphrase)) throw new PassphraseNeededException();
                    typed = true;
                    return key = b.Key.OpenByPassphrase(passphrase) ?? throw new BackupFile.NotUsableException("that is not the passphrase of this backup");
                }, folder, _core.Upkeep?.Ending ?? default);
                var set = Path.Combine(folder, BackupFile.Database);
                if (RecordStore.IsNewer(set)) throw new InvalidOperationException("this backup was made by a newer JARVIS");
                if (RecordStore.DatabaseFault(set) is { } bad) throw new InvalidDataException($"the database in it is not usable: {bad}");
                if (ActionLog.Check(Path.Combine(folder, BackupFile.Log)).Problem is { } broken) throw new InvalidDataException($"the action log in it is not usable: {broken}");
                if (h.Set != _settings.Set || typed)
                {
                    // Taken over only once the restore has worked. Here Windows gets its own copy of the key; the passphrase copy stays as it is.
                    var next = new BackupSettings(h.Set, h.Key with { Windows = KeyCopies.LockByWindows(key!) }, _settings.Second);
                    next.Write(Path.Combine(folder, "backup.json"));
                }
                _ready = new(folder, h.At, Lost(set, h));
                return _ready;
            }
            catch { Recovery.ClearPlace(folder); throw; }
            finally { if (key is not null) CryptographicOperations.ZeroMemory(key); }
        });
    }

    /// <summary>In plain words, what going back means.</summary>
    string Lost(string set, BackupHeader h)
    {
        using var old = new Db(set, readOnly: true);
        long Max(Db db, string t) => db.One("SELECT 1 AS v FROM sqlite_master WHERE name=?1", t) is null ? 0 : db.Num($"SELECT MAX(id) AS v FROM \"{t}\"");
        long item = Max(old, "item"), grant = Max(old, "grant"), device = Max(old, "device"), job = Max(old, "job");
        bool same = h.Set == _settings.Set;
        var (items, grants, devices, jobs) = _core.Records.Read(false, db => (db.Num("SELECT COUNT(*) AS v FROM item WHERE id>?1", item),
            db.Num("SELECT COUNT(*) AS v FROM \"grant\" WHERE id>?1 AND single_use=0 AND id NOT IN (SELECT grant_id FROM withdrawal)", grant),
            db.Num("SELECT COUNT(*) AS v FROM device WHERE id>?1 AND cut=0", device), db.Num("SELECT COUNT(*) AS v FROM job WHERE id>?1", job)));
        return $"The backup of {h.At.ToLocalTime():d MMMM yyyy HH:mm} opened and is whole. " + (same
            ? $"Made since then and lost if you go back: {items} test items, {grants} permissions, {devices} pairings, and the details of {jobs} jobs. Withdrawn permissions, Stop, used approvals, spent money and deletions stay as they are now."
            : "It is from another JARVIS or another PC, and takes the place of everything here. What was here is kept in a damaged- folder.");
    }

    public void Cancel(Connection ben) { _core.Door.RequireBen(ben); Busy(() => { Drop(); return 0; }); }
    void Drop() { if (_ready is { } r) { _ready = null; Recovery.ClearPlace(r.Folder); } }

    /// <summary>Hands over to Starter, which can only swap the records while Core is closed.</summary>
    public string Swap(Connection ben)
    {
        _core.Door.RequireBen(ben);
        if (_ready is not { } r) throw new InvalidOperationException("first choose a backup and have it checked");
        if (!_core.AskHost(new HostRequest("restore", r.Folder))) throw new InvalidOperationException("the program that runs JARVIS does not answer");
        _ready = null; // Starter clears it
        return "JARVIS closes, puts the backup in place and starts again.";
    }
}
