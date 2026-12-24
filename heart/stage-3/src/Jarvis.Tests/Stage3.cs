using System.Diagnostics;
using System.IO.Pipes;
using System.Text;
using System.Text.Json;
using Jarvis.Contracts;
using Jarvis.Core;
using Jarvis.Records;

namespace Jarvis.Tests;

/// <summary>Stage 3: the recheck's findings, the screen, backup, restore and deletion. No other drive is touched; the "other drive" is a folder beside the test's own.</summary>
static class Stage3
{
    public static readonly (string Name, Func<string, string> Run)[] All =
    [
        ("R1 A layout step that adds tables does not make healthy records count as damaged", NewTable),
        ("R2 A restore from the log works when tables have more columns", MoreColumns),
        ("R3 The look-up of a request number uses its index", UsesIndex),
        ("R6 Resume and closing work while a snapshot is being taken", WhileSnapshot),
        ("R7 Resume and Stop crossing never leave the records saying 'not stopped'", Crossing),
        ("R4 An item waits while its job is paused, and a yes that fails leaves no permission", YesWhilePaused),
        ("A log entry of an unknown kind is not skipped in silence by a restore", UnknownKind),
        ("Deleted test items stay gone, whichever old copy is put back", Deleted),
        ("Backup: encrypted, tested, opened by Windows or the passphrase, and a changed one is refused", Encrypted),
        ("Backup: only when due and changed, and quick restarts keep both good ones", Rotation),
        ("Backup: second copy, missing drive shown, another JARVIS' backups left alone", SecondCopy),
        ("Backup: one is made before a new program version touches the records", BeforeUpdate),
        ("Restore: withdrawals, Stop, used approvals, money and deletions stay", RestoreKeeps),
        ("Restore on another PC with the passphrase", OtherPc),
        ("Restore cut off at any point is finished, and database and snapshots lost uses the backup", RestoreCutOff),
        ("A fake screen is refused", FakeScreen),
        ("Screen: shows the work, takes presses, and closing it stops nothing", ScreenWorks),
        ("Screen: waiting, Unknown, held and missing history are settled with its buttons", ScreenSettles),
        ("Screen: passphrase, backup, restore and deletion with its buttons; the passphrase is in no file", ScreenRestores),
        ("Restore through the real Starter and Host", HostRestores),
    ];

    const string Phrase = "correct horse 9 battery";
    static void Drain(Rig r) => Check.That(r.Core.Recorder.Drain(TimeSpan.FromSeconds(20)), "records stayed busy");
    static void Quiet(Rig r) => Check.Soon(() => r.Core.Upkeep!.Idle, "upkeep did not finish", 30000);
    static string Marker(Rig r, string key) => r.Core.Records.Read(false, db => RecordStore.Marker(db, key)) ?? "";
    static long Count(Rig r, string from) => r.Core.Records.Read(false, db => db.Num($"SELECT COUNT(*) AS v FROM {from}"));
    static void Junk(string file) => File.WriteAllText(file, "junk junk junk");
    static void CopyFolder(string from, string to)
    {
        foreach (var d in Directory.GetDirectories(from, "*", SearchOption.AllDirectories).Prepend(from)) Directory.CreateDirectory(d.Replace(from, to));
        foreach (var f in Directory.GetFiles(from, "*", SearchOption.AllDirectories)) File.Copy(f, f.Replace(from, to));
    }
    /// <summary>Makes records look as the program of layout 2 left them.</summary>
    static void ToLayout2(string file) { using var db = new Db(file); db.Run("DROP TABLE item; DROP TABLE deletion; DROP TABLE item_search; DELETE FROM sqlite_sequence WHERE name='item'"); RecordStore.SetMarker(db, "schema", "2"); }

    static string NewTable(string dir)
    {
        var p = new Paths(dir); long job;
        using (var r = new Rig(dir)) { job = r.Job(may: "fake.write"); }
        ToLayout2(p.Database); ToLayout2(p.LastSnapshot);
        Check.Is(null, RecordStore.DatabaseFault(p.Database), "fault of healthy layout 2 records");
        Check.Is(StoreProblem.None, RecordStore.Inspect(p).Problem, "problem of healthy layout 2 records");
        using (var r = new Rig(dir))
        {
            Check.Is(1L, Count(r, "sqlite_master WHERE name='deletion'"), "the new table");
            r.Core.Jobs.Resume(r.Ben, job);
            Check.Is(ActionState.Done, r.End(r.Ask(job, "fake.write")).State, "the permission given before the upgrade");
            Check.Is("test", r.Core.Records.Read(false, db => db.One("SELECT name FROM job WHERE id=?1", job)!.S("name")), "the job's name");
            r.Core.Items.Add(r.Ben, "after the upgrade");
        }
        Check.Is(0, Directory.GetDirectories(dir, "damaged-*").Length, "records moved aside");
        // In the present layout the same table missing is damage.
        using (var db = new Db(p.Database)) db.Run("DROP TABLE deletion");
        Check.Is("table deletion is missing", RecordStore.DatabaseFault(p.Database), "a table that must be there");
        return "layout 2 records without the new tables were healthy, upgraded in place, and kept permissions and job names; in layout 3 the same table missing is damage";
    }

    static string MoreColumns(string dir)
    {
        var p = new Paths(dir); long job; Ledger.Money money; var kept = dir + "-kept.db"; long grant;
        string[] tables = ["job", "action", "grant", "withdrawal", "reservation", "spend", "index_entry", "device", "stop_state", "marker", "log_pending", "deletion", "item"];
        using (var r = new Rig(dir)) { r.Job(); Drain(r); Quiet(r); r.Core.Records.Snapshot(); }
        using (var db = new Db(p.LastSnapshot)) foreach (var t in tables) db.Run($"ALTER TABLE \"{t}\" ADD COLUMN later TEXT DEFAULT 'x'");
        File.Copy(p.LastSnapshot, kept);
        using (var r = new Rig(dir))
        {
            job = r.Job(may: "fake.paid"); grant = r.Grant(job, "fake.write");
            r.End(r.Ask(job, "fake.paid", "0", 300_000)); r.Core.Permissions.Withdraw(r.Ben, grant); r.Core.Items.Delete(r.Ben, r.Core.Items.Add(r.Ben, "x"));
            money = r.Core.MoneyThisMonth();
        }
        File.Copy(kept, p.LastSnapshot, true); File.Copy(kept, p.PreviousSnapshot, true); Junk(p.Database);
        var done = Recovery.Run(dir);
        Check.That(!done.HistoryGap && done.Base == "the last snapshot", $"{done}");
        using (var r = new Rig(dir))
        {
            Check.Is(money, r.Core.MoneyThisMonth(), "money"); Check.Is(1L, Count(r, $"withdrawal WHERE grant_id={grant}"), "withdrawal");
            r.Core.Stop.Resume(r.Ben); r.Job();
        }
        return $"{tables.Length} tables with one more column: job, action, money, withdrawal and deletion came back from the log";
    }

    static string UsesIndex(string dir)
    {
        using var r = new Rig(dir);
        var plan = r.Core.Records.Read(false, db => string.Join("; ", db.All("EXPLAIN QUERY PLAN " + Gate.FindRequest, "job:1", "x").Select(x => x.S("detail"))));
        Check.That(plan.Contains("action_request") && !plan.Contains("SCAN"), plan);
        return plan;
    }

    static void ManyActions(Rig r, int n) => r.Core.Records.Write(true, tx => tx.Db.Run($"""
        WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c WHERE x<{n})
        INSERT INTO action(request_no,caller,command,effect_version,account,target,inputs,digest,stop_seen,state,created,changed)
        SELECT 'z'||hex(randomblob(16)),'job:9',5,1,'','pretend',hex(randomblob(40)),hex(randomblob(32)),1,'Done','x','x' FROM c
        """));

    static string WhileSnapshot(string dir)
    {
        using var hold = new ManualResetEventSlim(); using var there = new ManualResetEventSlim();
        using (var r = new Rig(dir))
        {
            Quiet(r);
            r.Probe = x => { if (x == "snapshot") { there.Set(); hold.Wait(); } };
            r.Core.Upkeep!.Do(() => typeof(JarvisCore).GetMethod("TrySnapshot", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.Invoke(r.Core, null));
            there.Wait();
            r.Core.Stop.All(r.Ben);
            r.Core.Stop.Resume(r.Ben); // failed after 10 s when it waited behind the snapshot
            Check.That(!hold.IsSet && !r.Core.Stop.Stopped, "Resume did not work during the snapshot");
            r.Job();
            hold.Set(); r.Probe = null; Quiet(r);
            ManyActions(r, 200_000);
        }
        using (var r = new Rig(dir)) { Check.That(!r.Core.WasUnclean, "the last close was not clean"); } // closed while its first snapshot was being taken
        using (var r = new Rig(dir)) { Check.That(!r.Core.WasUnclean, "closing during a snapshot was not clean"); Check.Is(200_000L, Count(r, "action WHERE caller='job:9'"), "actions"); }
        Check.Is(null, RecordStore.DatabaseFault(new Paths(dir).LastSnapshot), "the last snapshot");
        return "Resume worked while a snapshot was held up; closing right after a start with 200,000 actions was clean and left a good snapshot";
    }

    static string Crossing(string dir)
    {
        using var r = new Rig(dir); int late = 0, wrong = 0;
        for (int i = 0; i < 300; i++)
        {
            r.Core.Stop.All(r.Ben); Drain(r); long seen = r.Core.Stop.Counter;
            using var go = new Barrier(2);
            var stop = Task.Run(() => { go.SignalAndWait(); if (i % 3 == 0) Thread.SpinWait(i * 200); r.Core.Stop.All(r.Ben); });
            var resume = Task.Run(() => { go.SignalAndWait(); try { r.Core.Stop.Resume(r.Ben, seen); } catch (InvalidOperationException) { Interlocked.Increment(ref late); } });
            Task.WaitAll(stop, resume); Drain(r);
            Check.That(r.Core.Stop.Stopped, "JARVIS was not stopped");
            if (Count(r, "stop_state WHERE stopped=1") != 1) wrong++;
        }
        Check.Is(0, wrong, "times the database said 'not stopped'");
        // The log alone says the same.
        using (var db = RecordStore.OpenDatabase(dir + "-replayed.db")) { Replay.Apply(db, ActionLog.Check(r.Core.Paths.Log).Entries); Check.That(db.One("SELECT stopped FROM stop_state")!.B("stopped"), "the log says 'not stopped'"); }
        return $"300 forced crossings ({late} times Resume came too late): memory, database and log all said stopped";
    }

    static string YesWhilePaused(string dir)
    {
        using var r = new Rig(dir); long job = r.Job();
        var ask = r.Request("fake.ask", "one"); var w = r.Ask(job, ask);
        r.Core.Jobs.Pause(r.Ben, job);
        long grants = Count(r, "\"grant\"");
        var yes = r.Core.Gate.Approve(r.Ben, w.ActionId);
        Check.Is(ActionState.WaitingForBen, yes.State, "a yes while paused"); Check.That(yes.Reason.Contains("paused"), yes.Reason);
        Check.Is(1, r.Core.Gate.Waiting(r.Ben).Count, "items waiting"); Check.Is(grants, Count(r, "\"grant\""), "permissions left behind");
        r.Core.Jobs.Resume(r.Ben, job);
        Check.Is(ActionState.WaitingForBen, r.Ask(job, ask).State, "the same request after Resume");
        Check.Is(ActionState.WaitingForBen, r.Ask(job, "fake.ask", "one").State, "a new request for the same thing after Resume");
        Check.Is(0, r.Effects, "effects");
        Check.Is(ActionState.Done, r.End(r.Core.Gate.Approve(r.Ben, w.ActionId)).State, "yes after Resume");
        // A yes that can never work: closed with its reason, and nothing left behind.
        var old = r.Ask(job, "fake.ask", "two"); r.Core.Index.Register("command", "fake.ask", 2, Rule.Ask, Rights.Change);
        grants = Count(r, "\"grant\"");
        var no = r.Core.Gate.Approve(r.Ben, old.ActionId);
        Check.Refused(no, "has changed"); Check.Is(ActionState.Refused, r.Core.Gate.Status(old.ActionId).State, "recorded"); Check.Is(grants, Count(r, "\"grant\""), "permissions after a yes that failed");
        // At the action limit.
        long full = r.Job(may: "fake.write"); var last = r.Ask(full, "fake.ask", "three");
        for (int i = 0; i < 20; i++) r.End(r.Ask(full, "fake.write"));
        grants = Count(r, "\"grant\"");
        Check.Refused(r.Core.Gate.Approve(r.Ben, last.ActionId), "limit of 20"); Check.Is("Paused", r.Core.Jobs.State(full), "job at its limit"); Check.Is(grants, Count(r, "\"grant\""), "permissions at the limit");
        Check.Is(21, r.Effects, "effects");
        return "paused: kept waiting, no permission left, nothing let through after Resume without a new yes; a yes after Resume worked; a yes that could not work was refused with its reason and left no permission";
    }

    static string UnknownKind(string dir)
    {
        var p = new Paths(dir); var kept = dir + "-kept.db"; long job;
        using (var r = new Rig(dir))
        {
            job = r.Job(may: "fake.write"); Drain(r); Quiet(r); r.Core.Records.Snapshot(); File.Copy(p.LastSnapshot, kept);
            r.Core.Records.Write(true, tx => { tx.Log("from-the-future", ("act", 1L)); tx.Log("from-the-future"); });
        }
        File.Copy(kept, p.LastSnapshot, true); Junk(p.Database);
        var done = Recovery.Run(dir);
        Check.That(done.HistoryGap && done.Detail.Contains("from-the-future"), $"{done}");
        using (var r = new Rig(dir))
        {
            Check.That(r.Core.MoneyNote().Contains("2 of kind 'from-the-future'"), r.Core.MoneyNote());
            r.Core.Stop.Resume(r.Ben); r.Core.Jobs.Resume(r.Ben, job);
            Check.Refused(r.Ask(job, "fake.write"), "history is missing");
            r.Core.AcceptHistoryGap(r.Ben); Check.Refused(r.Ask(job, "fake.write"), "held");
            Drain(r); // every kind this program writes itself is known
        }
        // All kinds written in the source must be known to the restore.
        var root = AppContext.BaseDirectory; while (!File.Exists(Path.Combine(root, "Jarvis.slnx"))) root = Path.GetDirectoryName(root)!;
        var kinds = Directory.GetFiles(Path.Combine(root, "src"), "*.cs", SearchOption.AllDirectories).Where(f => !f.Contains("Jarvis.Tests")).SelectMany(f => System.Text.RegularExpressions.Regex.Matches(File.ReadAllText(f), "\\.Log\\((?:stopped \\? )?\"([a-z-]+)\"").Select(m => m.Groups[1].Value)).Distinct().ToList();
        using (var db = RecordStore.OpenDatabase(dir + "-kinds.db"))
        {
            var unknown = Replay.Apply(db, kinds.Select(k => new LogEntry(1, "", new() { ["id"] = "x", ["k"] = k, ["st"] = "Done", ["key"] = k, ["kind"] = "command", ["month"] = "x" })));
            Check.Is("", string.Join(",", unknown.Keys), "kinds this program writes but the restore does not know");
        }
        return $"two unknown entries: reported by kind and number, permissions held until Ben looked; all {kinds.Count} kinds the program writes are known to the restore";
    }

    static string Deleted(string dir)
    {
        var p = new Paths(dir); long gone, stays; const string secret = "zebracorn";
        using (var r = new Rig(dir)) { gone = r.Core.Items.Add(r.Ben, $"the {secret} item"); stays = r.Core.Items.Add(r.Ben, "the other item"); Drain(r); Quiet(r); r.Core.Records.Snapshot(); }
        // Old copies of every sort, all with the item in them.
        var old = dir + "-old.db"; File.Copy(p.LastSnapshot, old);
        File.Copy(old, p.PreviousSnapshot, true); File.Copy(old, Path.Combine(p.Snapshots, "before-upgrade-from-2.db"));
        Directory.CreateDirectory(Path.Combine(dir, "damaged-20251225-000000-000")); File.Copy(old, Path.Combine(dir, "damaged-20251225-000000-000", "core.db"));
        using (var r = new Rig(dir))
        {
            Check.Is(1, r.Core.Items.Find(r.Ben, secret).Count, "found before");
            r.Core.Items.Delete(r.Ben, gone);
            Check.Is(0, r.Core.Items.Find(r.Ben, secret).Count, "found after"); Check.Is(1, r.Core.Items.Find(r.Ben, "other").Count, "the other one");
            Check.Throws<InvalidOperationException>(() => r.Core.Items.Delete(r.Ben, gone), "deleting twice");
        }
        Check.That(!Holds(p.Database, secret) && !Holds(p.LastSnapshot, secret), "its text is still in the database file or the new snapshot");
        Check.That(!Holds(p.Log, secret) && !Holds(p.Deletions, secret) && File.ReadAllText(p.Log).Contains("\"k\":\"delete\""), "the marker is missing or holds content");
        var seen = new List<string>();
        void Try(string name, Action<string, Paths> put, bool starter = true)
        {
            var d = $"{dir}-{seen.Count}"; CopyFolder(dir, d); var q = new Paths(d); put(d, q);
            var from = starter ? Recovery.Run(d).Base : "";
            using (var r = new Rig(d))
            {
                Check.Is(0, r.Core.Items.Find(r.Ben, secret).Count + (int)Count(r, $"item WHERE id={gone}"), $"{name}: the deleted item");
                Check.Is(1, r.Core.Items.Find(r.Ben, "other").Count, $"{name}: the other item");
                Check.That(r.Core.Items.Add(r.Ben, "new") > stays, $"{name}: an item number was reused");
            }
            seen.Add(from == "" || name.Contains(from) ? name : $"{name} (from {from})");
        }
        Try("last snapshot", (_, q) => { File.Copy(old, q.LastSnapshot, true); Junk(q.Database); });
        Try("previous snapshot", (_, q) => { Junk(q.LastSnapshot); Junk(q.Database); });
        Try("damaged- folder", (_, q) => { Junk(q.LastSnapshot); Junk(q.PreviousSnapshot); Junk(q.Database); });
        Try("before-upgrade file put back by hand", (d, q) => File.Copy(Path.Combine(q.Snapshots, "before-upgrade-from-2.db"), q.Database, true));
        Try("last snapshot with the log broken before the marker", (_, q) => { File.Copy(old, q.LastSnapshot, true); Junk(q.Database); var l = File.ReadAllLines(q.Log); l[3] += "x"; File.WriteAllText(q.Log, string.Join("\n", l) + "\n"); });
        Try("last snapshot with deletions.json lost", (_, q) => { File.Copy(old, q.LastSnapshot, true); Junk(q.Database); File.Move(q.Deletions, q.Deletions + ".gone"); });
        // JARVIS ends between the marker file and the database: the next start finishes it.
        Try("cut off in the middle of deleting", (_, q) => Deletions.Write(q.Deletions, new Dictionary<long, string>(Deletions.Read(q.Deletions)!) { [stays + 50] = "x" }), false);
        using (var r = new Rig($"{dir}-{seen.Count - 1}")) Check.Is(1L, Count(r, $"deletion WHERE item={stays + 50}"), "marker taken over from the file");
        return $"not found, wiped from the database file, marker without content in the log; still gone after restoring from: {string.Join("; ", seen)}";
    }

    static bool Holds(string file, string text) { using var f = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete); var b = new byte[f.Length]; f.ReadExactly(b); return b.AsSpan().IndexOf(Encoding.UTF8.GetBytes(text)) >= 0 || b.AsSpan().IndexOf(Encoding.Unicode.GetBytes(text)) >= 0; }
    static string Latest(string dir) => Path.Combine(dir, "backups", "latest.jbk");
    static string Earlier(string dir) => Path.Combine(dir, "backups", "earlier.jbk");
    static string Id(string file) => BackupFile.TryHeader(file)?.Id ?? "none";

    static string Encrypted(string dir)
    {
        using var r = new Rig(dir); const string text = "walrusphone";
        r.Core.Items.Add(r.Ben, text);
        Check.Throws<NotBenException>(() => r.Core.Backups.SetPassphrase(r.Core.Jobs.Running(r.Job())!.Connection, Phrase), "a job setting the passphrase");
        Check.Throws<InvalidOperationException>(() => r.Core.Backups.SetPassphrase(r.Ben, "short"), "a short passphrase");
        long job = r.Job("loop:20:fake.write", unattended: false, may: "fake.write"); // taken while running
        r.Core.Backups.SetPassphrase(r.Ben, Phrase);
        int before = r.Effects; Check.Soon(() => r.Effects > before, "the job did not go on");
        var file = Latest(dir);
        Check.That(!Holds(file, text) && !Holds(file, "SQLite format") && !Holds(file, "fake.write"), "the backup can be read without its key");
        Check.Is(0, Directory.GetDirectories(r.Core.Paths.Backups).Length, "open copies left behind");
        var set = dir + "-set"; BackupFile.Extract(file, h => h.Key.OpenByWindows(), set);
        Check.That(Holds(Path.Combine(set, "core.db"), text) && File.Exists(Path.Combine(set, "action.log")) && File.Exists(Path.Combine(set, "deletions.json")), "the set is not whole");
        BackupFile.Extract(file, h => h.Key.OpenByPassphrase(Phrase), dir + "-set2");
        Check.Throws<BackupFile.NotUsableException>(() => BackupFile.Extract(file, h => h.Key.OpenByPassphrase(Phrase + "x"), dir + "-set3"), "a wrong passphrase");
        // Changed anywhere, cut off, or longer: refused.
        var good = File.ReadAllBytes(file); var bad = dir + "-bad.jbk"; int n = 0;
        foreach (var at in new[] { 0, 30, 200, good.Length / 2, good.Length - 1 }) { var b = (byte[])good.Clone(); b[at] ^= 1; Refused(b); }
        Refused(good[..^40]); Refused([.. good, 0]);
        void Refused(byte[] b) { File.WriteAllBytes(bad, b); Check.Throws<BackupFile.NotUsableException>(() => BackupFile.Extract(bad, h => h.Key.OpenByWindows(), $"{dir}-bad{n++}"), "a changed backup"); }
        Drain(r);
        foreach (var f in Directory.GetFiles(dir, "*", SearchOption.AllDirectories).Where(f => !f.EndsWith("core.lock"))) Check.That(!Holds(f, Phrase), $"the passphrase is in {f}");
        return $"made while a job worked; unreadable without key; opened with Windows' copy and with the passphrase; wrong passphrase and {n} changed files refused; passphrase in no file";
    }

    static string Rotation(string dir)
    {
        string a, b; var r = new Rig(dir); long day = 0;
        void Later(double days) { day++; r.Skew += TimeSpan.FromDays(days); }
        void Tick() { r.Core.Backups.Tick(); Check.Is("", r.Core.Backups.State.Fault, "fault"); }
        try
        {
            r.Core.Items.Add(r.Ben, "one"); r.Core.Backups.SetPassphrase(r.Ben, Phrase); a = Id(Latest(dir));
            r.Core.Items.Add(r.Ben, "two"); Tick(); Check.Is(a, Id(Latest(dir)), "changed, but not a day later");
            Later(1.1); Tick(); b = Id(Latest(dir)); Check.That(b != a && Id(Earlier(dir)) == a, "a day later and changed: new one, the old one kept");
            Later(1.1); Tick(); Check.Is(b, Id(Latest(dir)), "a day later but nothing changed");
            // Two quick restarts with changes, and Ben pressing in between.
            r.Core.Items.Add(r.Ben, "three"); Tick(); var c = Id(Latest(dir)); Check.Is(b, Id(Earlier(dir)), "before the restarts");
            for (int i = 0; i < 2; i++) { r.Core.Items.Add(r.Ben, $"restart {i}"); r.Reopen(); Quiet(r); r.Core.Backups.Now(r.Ben); }
            // c was a day newer than b, so the first press may move it back. The second one may not push it out.
            Check.That(Id(Latest(dir)) != c, "Ben's press made none"); Check.Is(c, Id(Earlier(dir)), "the good one from before two quick restarts");
            Check.That(r.Core.Backups.Now(r.Ben).Contains("Nothing changed"), "a press without a change");
            // One that cannot be tested does not count.
            var good = Id(Latest(dir)); r.Core.Items.Add(r.Ben, "four"); Later(1.1);
            r.Core.Records.Write(true, tx => tx.Db.Run("UPDATE stop_state SET counter=?1", long.MaxValue)); // the restore cannot count on from here
            r.Core.Backups.Tick();
            Check.Is(good, Id(Latest(dir)), "after a test restore that failed"); Check.That(r.Core.Backups.State.Fault != "", "the failure is not shown");
            r.Core.Records.Write(true, tx => tx.Db.Run("UPDATE stop_state SET counter=1000"));
            // Doubtful records push nothing out.
            r.Core.Records.Write(true, tx => RecordStore.SetMarker(tx.Db, "history_gap", "1")); r.Core.Backups.Tick();
            Check.Is(good, Id(Latest(dir)), "while history is missing");
            r.Core.AcceptHistoryGap(r.Ben); Tick(); Check.That(Id(Latest(dir)) != good, "after Ben accepted it"); Check.Is(c, Id(Earlier(dir)), "the copy a day older than the presses stays the one before");
        }
        finally { r.Dispose(); }
        // The quick copies on this PC follow the same rule.
        var p = new Paths(dir); File.SetLastWriteTimeUtc(p.PreviousSnapshot, DateTime.UtcNow.AddHours(-3)); var was = File.ReadAllBytes(p.PreviousSnapshot);
        for (int i = 0; i < 2; i++) new Rig(dir).Dispose();
        Check.That(was.SequenceEqual(File.ReadAllBytes(p.PreviousSnapshot)), "two quick restarts replaced both snapshots");
        return "none without a change or within a day; a day later the old one moved back; two quick restarts with changes replaced only the latest; a backup whose test restore failed did not count; none while history is missing; snapshots alike";
    }

    static string SecondCopy(string dir)
    {
        var drive = dir + "-drive"; var to = Path.Combine(drive, "JARVIS-backup");
        using var r = new Rig(dir); r.Core.Items.Add(r.Ben, "one"); r.Core.Backups.SetPassphrase(r.Ben, Phrase);
        HealthLine Line() => r.Core.Health().Single(h => h.Check == "second-copy");
        Check.That(!Line().Ok, "health is content without a second copy");
        foreach (var bad in (string[])["relative", dir + "\\inside", "\\\\server\\share"]) Check.Throws<InvalidOperationException>(() => r.Core.Backups.SetSecond(r.Ben, bad), bad);
        r.Core.Backups.SetSecond(r.Ben, to);
        Check.Is(Id(Latest(dir)), Id(Path.Combine(to, "latest.jbk")), "second copy"); Check.That(Line().Ok, Line().Detail);
        for (int i = 0; i < 2; i++) { r.Core.Items.Add(r.Ben, $"{i}"); r.Skew += TimeSpan.FromDays(1.1); r.Core.Backups.Tick(); }
        Check.That(Id(Latest(dir)) == Id(Path.Combine(to, "latest.jbk")) && Id(Earlier(dir)) == Id(Path.Combine(to, "earlier.jbk")), "the second copy does not follow");
        // A drive letter that is not there. The setting is written as Ben would have made it while the drive was in.
        var free = Enumerable.Range('A', 26).Select(c => $"{(char)c}:\\").Except(Directory.GetLogicalDrives()).Last(d => d != "O:\\");
        r.Close(); var p = new Paths(dir); (BackupSettings.Read(p) with { Second = free + "JARVIS-backup" }).Write(p.BackupSettings); r.Reopen(); Quiet(r);
        Check.That(!Line().Ok && Line().Detail.Contains("is not there"), $"missing drive: {Line().Detail}");
        Check.That(r.Core.Health().Single(h => h.Check == "backup").Ok, "the first copy suffered from it");
        // The drive comes back.
        r.Close(); (BackupSettings.Read(p) with { Second = to }).Write(p.BackupSettings); r.Reopen(); Quiet(r); Check.That(Line().Ok, Line().Detail);
        // Another JARVIS does not write over it.
        using var other = new Rig(dir + "-other"); other.Core.Backups.SetPassphrase(other.Ben, Phrase); var kept = Id(Path.Combine(to, "latest.jbk"));
        Check.Throws<InvalidOperationException>(() => other.Core.Backups.SetSecond(other.Ben, to), "taking over another JARVIS' folder");
        Check.Is(kept, Id(Path.Combine(to, "latest.jbk")), "the other's backup");
        return $"both copies followed; drive {free} not there: shown, the first copy went on; caught up when it was back; another JARVIS was kept out of the folder";
    }

    static string BeforeUpdate(string dir)
    {
        var p = new Paths(dir); string first;
        using (var r = new Rig(dir)) { r.Core.Items.Add(r.Ben, "one"); r.Core.Backups.SetPassphrase(r.Ben, Phrase); first = Id(Latest(dir)); }
        new Rig(dir).Dispose(); Check.Is(first, Id(Latest(dir)), "the same program made one");
        using (var db = new Db(p.Database)) RecordStore.SetMarker(db, "program", "0.0.1");
        using (var r = new Rig(dir)) { Check.That(Id(Latest(dir)) != first, "a new version made none"); Check.Is("0.0.1", BackupFile.TryHeader(Latest(dir))!.Program, "version in the backup"); Check.Is("", string.Join(";", r.Core.RecentNotices.Select(n => n.Text)), "messages"); }
        return "the same version: none; another version: one made and tested before the records were opened, marked with the old version";
    }

    static string RestoreKeeps(string dir)
    {
        long job, withdrawn, gone, later, laterGrant, fresh; Ledger.Money money; long counter; string prepared; ActionRequest once;
        using (var r = new Rig(dir))
        {
            job = r.Job(unattended: false, may: "fake.paid"); withdrawn = r.Grant(job, "fake.write"); gone = r.Core.Items.Add(r.Ben, "to be deleted"); r.Core.Items.Add(r.Ben, "to stay");
            once = r.Request("fake.fail", "once"); r.Core.Permissions.GrantOnce(r.Ben, Caller.Job(job), r.Core.Index["fake.fail"], once);
            Drain(r); r.Core.Backups.SetPassphrase(r.Ben, Phrase);
            // Everything from here on is not in the backup.
            r.Core.Permissions.Withdraw(r.Ben, withdrawn); r.End(r.Ask(job, "fake.paid", "0", 400_000)); r.End(r.Ask(job, once));
            r.Core.Items.Delete(r.Ben, gone); later = r.Core.Items.Add(r.Ben, "made later"); fresh = r.Job(); laterGrant = r.Grant(fresh, "fake.write");
            money = r.Core.MoneyThisMonth();
            var ready = r.Core.Backups.Prepare(r.Ben, "latest", null);
            Check.That(ready.Text.Contains("1 test items, 1 permissions"), ready.Text);
            Check.That(r.Core.Items.Find(r.Ben, "later").Count == 1 && r.Core.Jobs.State(job) == "Running", "preparing changed something");
            Check.Throws<InvalidOperationException>(() => r.Core.Backups.Swap(r.Ben), "a swap without a host to carry it out");
            r.Core.Stop.All(r.Ben); Drain(r); counter = r.Core.Stop.Counter; prepared = ready.Folder;
        }
        int effects = Directory.GetFiles(Path.Combine(dir, "fake-destination")).Length;
        var done = Recovery.Restore(dir, prepared);
        Check.That(!done.HistoryGap, $"{done}"); Check.That(!Directory.Exists(prepared), "the open copy was left behind");
        using (var r = new Rig(dir))
        {
            Check.That(r.Core.Stop.Stopped && r.Core.Stop.JobsPaused && r.Core.Stop.Counter > counter, "Stop was not kept");
            Check.Is(money, r.Core.MoneyThisMonth(), "money"); Check.Is(effects, r.Effects, "effects");
            Check.That(r.Core.Items.Find(r.Ben, "deleted").Count == 0 && r.Core.Items.Find(r.Ben, "stay").Count == 1 && r.Core.Items.Find(r.Ben, "later").Count == 0, "items");
            Check.Is(0L, Count(r, $"\"grant\" WHERE id={laterGrant}"), "a permission from after the backup"); Check.Is(1L, Count(r, $"withdrawal WHERE grant_id={withdrawn}"), "withdrawal");
            Check.Is(1L, Count(r, "\"grant\" WHERE single_use=1 AND used_by IS NOT NULL"), "used approval");
            r.Core.Stop.Resume(r.Ben); Check.That(r.Job() > fresh && r.Core.Items.Add(r.Ben, "new") > later, "a number was reused");
            Check.Throws<JobRefusedException>(() => r.Core.Jobs.Resume(r.Ben, job), "resuming a stopped job");
        }
        return $"checked in a separate place first, with what would be lost; afterwards Stop, the withdrawal, the used approval, {money.Confirmed / 1e6:0.00} dollars spent and the deletion were as before the restore; nothing was sent; later items and permissions were gone; no number was reused";
    }

    /// <summary>The same backup as another PC would see it: Windows there cannot open its copy of the key.</summary>
    static void AsFromOtherPc(string file, string to, string dir)
    {
        var set = dir + "-reseal"; byte[] key = null!;
        var h = BackupFile.Extract(file, x => key = x.Key.OpenByWindows()!, set);
        BackupFile.Write(to, h with { Key = h.Key with { Windows = Convert.ToBase64String(new byte[200]) } }, key, set, default);
    }

    static string OtherPc(string dir)
    {
        var one = dir + "-one"; long item; Ledger.Money money; var file = dir + "-latest.jbk"; string set;
        using (var r = new Rig(one)) { long job = r.Job(may: "fake.paid"); r.End(r.Ask(job, "fake.paid", "0", 300_000)); item = r.Core.Items.Add(r.Ben, "from the old PC"); money = r.Core.MoneyThisMonth(); r.Core.Backups.SetPassphrase(r.Ben, Phrase); }
        AsFromOtherPc(Latest(one), file, dir); set = BackupFile.TryHeader(file)!.Set;
        string prepared;
        using (var r = new Rig(dir))
        {
            // The new PC's JARVIS deleted an item with the same number. That is another item.
            Check.Is(item, r.Core.Items.Add(r.Ben, "on the new PC"), "the number in this test"); r.Core.Items.Delete(r.Ben, item);
            Check.Throws<PassphraseNeededException>(() => r.Core.Backups.Prepare(r.Ben, file, null), "opening without a passphrase");
            Check.Throws<BackupFile.NotUsableException>(() => r.Core.Backups.Prepare(r.Ben, file, "not the passphrase"), "a wrong passphrase");
            prepared = r.Core.Backups.Prepare(r.Ben, file, Phrase).Folder;
        }
        var done = Recovery.Restore(dir, prepared); Check.That(done.HistoryGap, "not marked as possibly behind");
        using (var r = new Rig(dir))
        {
            Check.Is(1, r.Core.Items.Find(r.Ben, "old PC").Count, "the item"); Check.Is(money, r.Core.MoneyThisMonth(), "money");
            Check.That(r.Core.Stop.JobsPaused && Count(r, "\"grant\" WHERE held=0 AND subject<>'ben'") == 0, "permissions are not held");
            Quiet(r); Check.That(!File.Exists(Latest(dir)), "a backup was made before Ben looked");
            r.Core.AcceptHistoryGap(r.Ben); r.Core.Backups.Tick(); // goes on under the restored backup's key, now also locked by this Windows
            Check.Is(set, BackupFile.TryHeader(Latest(dir))?.Set ?? "none", "set of the next backup");
            BackupFile.Extract(Latest(dir), h => h.Key.OpenByPassphrase(Phrase), dir + "-check");
        }
        return "asked for the passphrase, refused a wrong one, restored items and money, held every permission until Ben looked, and went on making backups under the same passphrase";
    }

    sealed class PowerCut : Exception;
    static string RestoreCutOff(string dir)
    {
        var whole = dir + "-whole"; string name; Ledger.Money money;
        using (var r = new Rig(whole))
        {
            long job = r.Job(may: "fake.paid"); r.Core.Items.Add(r.Ben, "kept in the backup"); r.Core.Backups.SetPassphrase(r.Ben, Phrase);
            r.End(r.Ask(job, "fake.paid", "0", 300_000)); money = r.Core.MoneyThisMonth(); name = Path.GetFileName(r.Core.Backups.Prepare(r.Ben, "latest", null).Folder);
        }
        void Look(string d, string at) { using var r = new Rig(d); Check.Is(money, r.Core.MoneyThisMonth(), $"{at}: money"); Check.Is(1, r.Core.Items.Find(r.Ben, "kept").Count, $"{at}: item"); Check.That(Directory.GetDirectories(d, "prepared-*").Length == 0, $"{at}: open copy left"); }
        var points = new List<string>(); var trial = dir + "-all"; CopyFolder(whole, trial); Recovery.Restore(trial, Path.Combine(trial, name), points.Add); Look(trial, "not cut off");
        for (int i = 0; i < points.Count; i++)
        {
            var d = $"{dir}-{i}"; CopyFolder(whole, d); int at = 0;
            Check.Throws<PowerCut>(() => Recovery.Restore(d, Path.Combine(d, name), _ => { if (at++ == i) throw new PowerCut(); }), "the cut");
            Recovery.Run(d); Look(d, $"cut off after '{points[i]}'");
        }
        // Database and every snapshot lost.
        var lost = dir + "-lost"; CopyFolder(whole, lost); var p = new Paths(lost); Junk(p.Database); Junk(p.LastSnapshot); if (File.Exists(p.PreviousSnapshot)) Junk(p.PreviousSnapshot);
        var done = Recovery.Run(lost); Check.That(done.Base.StartsWith("the backup of") && !done.HistoryGap, $"{done}"); Look(lost, "from the backup");
        // The whole folder lost but for the backups.
        var bare = dir + "-bare"; CopyFolder(Path.Combine(whole, "backups"), Path.Combine(bare, "backups"));
        done = Recovery.Run(bare); Check.That(done.HistoryGap && done.Base.StartsWith("the backup of"), $"{done}");
        using (var r = new Rig(bare)) { Check.Is(1, r.Core.Items.Find(r.Ben, "kept").Count, "item from the backups alone"); Check.That(r.Core.Backups.State.HasKey, "the key was not taken over from the backup"); }
        return $"cut off after each of: {string.Join(", ", points)}: finished or not begun, never half, money kept; database and snapshots lost: {done.Base} plus the log; all but the backups lost: restored, gap reported";
    }

    static string FakeScreen(string dir)
    {
        // The launched program here is one that never speaks, so the test can knock on the pipe itself.
        using var r = new Rig(dir, with: o => o with { ScreenPath = Path.Combine(AppContext.BaseDirectory, "Jarvis.Tests.exe"), ScreenArguments = ["--sleep"] });
        r.Core.Screen.Open(r.Ben); var name = r.Core.Screen.PipeName!; var secret = r.Core.Screen.SecretForTest!;
        string Knock(string say)
        {
            using var pipe = new NamedPipeClientStream(".", name, PipeDirection.InOut, PipeOptions.Asynchronous);
            pipe.Connect(10000);
            try { pipe.Write(Encoding.ASCII.GetBytes(say)); pipe.Write("{\"id\":1,\"op\":\"core.test-button\"}\n"u8); } catch (IOException) { }
            using var read = new StreamReader(pipe); try { return read.ReadLineAsync().Wait(10000) ? read.ReadToEnd() : "nothing came"; } catch (Exception e) when (e is AggregateException or IOException) { return ""; }
        }
        Check.Is("", Knock(new string('0', 64)), "answer to a stranger"); Check.Is("", Knock(secret), "answer to a stranger with the right secret");
        Check.Is(2, r.Core.Screen.Refused, "refused"); Check.That(!r.Core.Screen.IsOpen, "a stranger was let in");
        Check.That(!File.Exists(Path.Combine(dir, "test-button.txt")), "the button was pressed"); Check.Is(0L, Count(r, "action"), "actions");
        Drain(r); Check.That(Holds(r.Core.Paths.Log, "screen-refused"), "not in the history");
        // The program Core did launch, but with a wrong secret or using it a second time.
        foreach (var (mode, want) in new[] { ("wrong", 1), ("twice", 1) })
        {
            using var q = new Rig($"{dir}-{mode}", with: o => o with { ScreenPath = Path.Combine(AppContext.BaseDirectory, "Jarvis.Tests.exe"), ScreenArguments = ["--fake-screen", mode, $"{dir}-{mode}.txt"] });
            q.Core.Screen.Open(q.Ben); string said = "";
            Check.Soon(() => { try { said = File.ReadAllText($"{dir}-{mode}.txt"); return said.EndsWith("end"); } catch (IOException) { return false; } }, $"{mode}: the fake did not finish", 60000);
            Check.Is(mode == "twice" ? "welcome,no,end" : "no,end", said, $"{mode}: what the fake got"); Check.That(!q.Core.Screen.IsOpen, $"{mode}: open");
        }
        // The real screen, started by somebody else.
        using var alone = Process.Start(new ProcessStartInfo(ScreenPage.Program, "--off-screen") { UseShellExecute = false, RedirectStandardInput = true })!;
        alone.StandardInput.Close(); Check.That(alone.WaitForExit(20000) && alone.ExitCode == 2, "the real screen ran without Core");
        return "another program was refused, also with the right secret; the launched program was refused with a wrong secret and when it used the secret a second time; nothing was pressed; it is in the history; the screen started by someone else ends at once";
    }

    /// <summary>Runs in a process that Core launched as its screen.</summary>
    public static void PretendScreen(string mode, string file)
    {
        var l = JsonSerializer.Deserialize<ScreenLaunch>(Console.In.ReadLine()!)!; var got = new List<string>();
        for (int i = 0; i < (mode == "twice" ? 2 : 1); i++)
            try
            {
                using var pipe = new NamedPipeClientStream(".", l.Pipe, PipeDirection.InOut, PipeOptions.Asynchronous); pipe.Connect(5000);
                pipe.Write(Encoding.ASCII.GetBytes(mode == "wrong" ? new string('0', 64) : l.Secret));
                using var read = new StreamReader(pipe); got.Add(read.ReadLine() is { } line && line.Contains("welcome") ? "welcome" : "no");
            }
            catch (Exception e) when (e is IOException or TimeoutException) { got.Add("no"); }
        File.WriteAllText(file, string.Join(",", got) + ",end");
    }

    static string ScreenWorks(string dir)
    {
        int port = ScreenPage.FreePort(); using var t = new TrayRig(dir, ScreenPage.On(port)); var r = t.R; var pictures = Path.GetDirectoryName(dir)!;
        t.Click("Open screen");
        using (var s = new ScreenPage(port))
        {
            s.Go("Try it out"); s.Press("Start a job that works"); s.Sees("Pretend job that works", "running");
            Check.Soon(() => r.Effects >= 1, "the job did nothing");
            s.Press("Test button"); s.Sees("Test button worked", "said");
            // By number, and by a line that is no command.
            s.Go("Command"); s.Type("box", $"{r.Core.Index["core.test-button"].Number}"); s.Press("Do it"); Check.Soon(() => File.ReadAllLines(Path.Combine(dir, "test-button.txt")).Length >= 2, "the typed number did nothing");
            Check.Is(2, File.ReadAllLines(Path.Combine(dir, "test-button.txt")).Length, "presses");
            foreach (var (line, answer) in new[] { ("please stop everything", "Type the number"), ("99999", "no command"), ($"{r.Core.Index["core.stop-job"].Number}", "also needs"), ($"{r.Core.Index["core.set-passphrase"].Number} x", "own button"), ($"{r.Core.Index["fake.write"].Number}", "cannot be typed") })
            { s.Type("box", line); s.Press("Do it"); s.Sees(answer, "said"); }
            s.Sees("yes or no"); Check.That(!s.Text().Contains("["), $"inner names on the page: {s.Text()}"); s.Picture(Path.Combine(pictures, "screen-command.png"));
            s.Go("Controls"); s.Type("find-control", "second copy"); s.Sees("Choose the folder for the second copy"); Check.That(!s.Text().Contains("Quit JARVIS"), "the search did not narrow"); s.Picture(Path.Combine(pictures, "screen-controls.png"));
            s.Go("Health"); s.Press("Check now"); s.Sees("chain whole"); s.Picture(Path.Combine(pictures, "screen-health.png"));
            s.Go("Money"); s.Sees("A$15.00"); s.Go("History"); s.Sees("Pretend write"); s.Sees("Job 1 made"); s.Picture(Path.Combine(pictures, "screen-history.png"));
            // Only the pages built in: nothing else loads, nothing leads away.
            Check.Is("blocked", (string?)s.Eval("fetch('https://example.com/').then(() => 'loaded', () => 'blocked')"), "loading from elsewhere");
            s.Eval("location.href = 'https://example.com/'"); Thread.Sleep(500); s.Sees("Pretend job that works", "running");
            // Text from a request is shown as text.
            long ask = r.Job(); r.Ask(ask, "fake.ask", "<img src=x onerror=alert(1)>\u202Eevil"); s.Sees("<img src=x onerror=alert(1)>⟨U+202E⟩evil", "waiting"); s.Picture(Path.Combine(pictures, "screen-jobs.png"));
        }
        // Closed by its own window: the work goes on.
        var screen = Process.GetProcessesByName("Jarvis.Screen").Single(x => x.Id == ScreenProcess(r)); long job = r.Core.Jobs.Live.First(j => !j.Cancelled).Id;
        screen.CloseMainWindow(); if (!screen.WaitForExit(3000)) screen.Kill(); // a window off the desktop does not always take the request
        Check.Soon(() => !r.Core.Screen.IsOpen, "Core did not notice"); int was = r.Effects;
        Check.Soon(() => r.Effects > was, "the job stopped with the screen"); Check.Is("Running", r.Core.Jobs.State(job), "job"); Check.Is(ActionState.Done, r.Core.Gate.Submit(r.Ben, r.Request("core.test-button")).State, "tray button");
        t.Click("Open screen");
        using (var s = new ScreenPage(port))
        {
            s.Sees("Pretend job that works", "running");
            s.PressHead("stop"); s.Sees("Still running: 0", "said"); s.Sees("Nothing is running", "running"); s.Sees("Stopped.", "state"); Check.That(r.Core.Stop.Stopped, "Stop all did nothing");
            s.PressHead("resume"); s.Sees("Running, 0 jobs", "state"); s.Go("History"); s.Sees("Ben, screen");
        }
        return "opened from the tray; a job, the Test button, typed numbers, controls, health, money and history worked; lines that are no command did nothing; no page from elsewhere loads; request text stays text; with the screen closed the job went on; opened again, Stop all and Resume worked";
    }
    static int ScreenProcess(Rig r) { var link = typeof(Core.Screen).GetField("_link", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.GetValue(r.Core.Screen)!; return ((Process)link.GetType().GetProperty("Process")!.GetValue(link)!).Id; }

    static string ScreenSettles(string dir)
    {
        long job;
        using (var r = new Rig(dir)) { job = r.Job(may: "fake.write"); r.End(r.Ask(job, "fake.write")); }
        var p = new Paths(dir); File.AppendAllText(p.Log, "broken line\n"); Check.That(Recovery.Run(dir).HistoryGap, "no gap");
        int port = ScreenPage.FreePort(); using var t = new TrayRig(dir, ScreenPage.On(port)); var q = t.R; t.Click("Open screen"); using var s = new ScreenPage(port);
        s.Sees("Part of the history is missing", "alert"); s.PressHead("resume"); s.Press("I have looked", "alert"); Check.Soon(() => Marker(q, "history_gap") == "0", "the gap was not accepted");
        s.Go("Permissions"); s.Sees("Held until you look"); s.Press("Release"); Check.Soon(() => Count(q, "\"grant\" WHERE held=1") == 0, "not released");
        s.Go("Jobs"); s.Press("Resume"); Check.Soon(() => q.Core.Jobs.State(job) == "Running", "not resumed"); Check.That(q.Core.Jobs.Running(job)!.Ready.Wait(10000), "worker");
        Check.Is(ActionState.Done, q.End(q.Ask(job, "fake.write")).State, "with the released permission"); int effects = q.Effects;
        // Yes, no, a paused job, and a cost limit.
        var yes = q.Ask(job, "fake.ask", "say yes"); s.Sees("say yes", "waiting"); s.Press("Yes", "waiting"); Check.Is(ActionState.Done, Ended(yes).State, "after yes"); Check.Is(effects + 1, q.Effects, "effects after yes");
        var no = q.Ask(job, "fake.ask", "say no"); s.Sees("say no", "waiting"); s.Press("No", "waiting"); Check.Soon(() => q.Core.Gate.Status(no.ActionId).State == ActionState.Refused, "after no");
        q.Core.Permissions.Grant(q.Ben, Caller.Job(job), q.Core.Index["fake.paid"], "pretend");
        var paid = q.Ask(job, "fake.paid", "0"); s.Sees("The most it may cost", "waiting"); s.Type($"most-{paid.ActionId}", "0.25"); s.Press("Yes", "waiting"); Check.Is(ActionState.Done, Ended(paid).State, "paid"); Check.Is(new Ledger.Money(250_000, 0), q.Core.MoneyThisMonth(), "money");
        var held = q.Ask(job, "fake.ask", "while paused"); q.Core.Jobs.Pause(q.Ben, job); s.Sees("Its job is paused", "waiting"); Check.That((bool)s.Eval("[...document.querySelectorAll('#waiting button')].find(b => b.innerText === 'Yes').disabled")!, "Yes can be pressed while the job is paused");
        Check.Is(ActionState.WaitingForBen, q.Core.Gate.Status(held.ActionId).State, "while paused");
        s.Picture(Path.Combine(Path.GetDirectoryName(dir)!, "screen-waiting.png"));
        // An unknown end.
        q.Core.Jobs.Resume(q.Ben, job); q.Grant(job, "fake.twice"); var twice = q.End(q.Ask(job, "fake.twice")); Check.Is(ActionState.Unknown, twice.State, "unknown");
        s.Go("Jobs"); s.Sees("possible duplicate"); s.Press("It happened"); Check.Soon(() => q.Core.Gate.Status(twice.ActionId).State == ActionState.Done, "not settled"); s.Press("Stop", "running"); Check.Soon(() => q.Core.Jobs.State(job) == "Stopped", "not stopped");
        return "missing history accepted, held permission released, job resumed, yes, no and a cost limit given, Yes shut while the job is paused, an Unknown action settled and one job stopped, all with the screen's own buttons";
        ActionReply Ended(ActionReply a) { Check.Soon(() => q.Core.Gate.Status(a.ActionId).State is not (ActionState.WaitingForBen or ActionState.Sent or ActionState.Allowed), "action never ended"); return q.Core.Gate.Status(a.ActionId); }
    }

    static string ScreenRestores(string dir)
    {
        int port = ScreenPage.FreePort(); string prepared; long gone; var pictures = Path.GetDirectoryName(dir)!; var drive = dir + "-drive";
        using (var t = new TrayRig(dir, ScreenPage.On(port)))
        {
            var r = t.R; t.Click("Open screen"); using var s = new ScreenPage(port);
            s.Go("Try it out"); foreach (var text in (string[])["mustard elephant", "plain giraffe"]) { s.Type("new-item", text); s.Press("Store it"); s.Sees(text); }
            s.Go("Backup"); s.Type("pass-1", Phrase); s.Type("pass-2", "something else 123"); s.Press("Set passphrase"); s.Sees("not the same", "said"); Check.That(!r.Core.Backups.State.HasKey, "set although they differ");
            s.Type("pass-1", Phrase); s.Type("pass-2", Phrase); s.Press("Set passphrase"); s.Sees("a backup was made and tested", "said", 60000);
            s.Type("folder", drive); s.Press("Use this folder"); s.Sees("The second copy goes to", "said"); Check.That(File.Exists(Path.Combine(drive, "latest.jbk")), "no second copy");
            s.Go("Try it out"); s.Type("find-item", "mustard"); s.Press("Search"); s.Wait("!document.getElementById('main').innerText.includes('giraffe')", "the search did not narrow"); gone = r.Core.Items.Find(r.Ben, "mustard").Single().Id;
            s.Press("Delete for good"); s.Sees("is deleted", "said"); s.Sees("No test items found"); s.Picture(Path.Combine(pictures, "screen-try.png"));
            s.Go("Backup"); s.Press("Check, to go back to it"); s.Sees("Go back to this backup?", ms: 60000); s.Picture(Path.Combine(pictures, "screen-backup.png"));
            s.Press("Yes, put it in place"); Check.Soon(() => t.Closed, "JARVIS did not close for the restore", 30000); prepared = t.Restore!;
            Drain(r);
        }
        Check.Soon(() => Files().All(f => { try { using var x = File.Open(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete); return true; } catch (IOException) { return false; } }), "files are still in use", 30000);
        foreach (var f in Files()) Check.That(!Holds(f, Phrase), $"the passphrase is in {f}");
        Check.That(!Recovery.Restore(dir, prepared).HistoryGap, "gap");
        using (var r = new Rig(dir)) { Check.That(r.Core.Items.Find(r.Ben, "mustard").Count == 0 && r.Core.Items.Find(r.Ben, "giraffe").Count == 1, "items after the restore"); Check.Is(1L, Count(r, $"deletion WHERE item={gone}"), "marker"); }
        return "passphrase set, second copy chosen, item deleted, backup checked and put in place with the screen's buttons; the deleted item stayed gone, the other came back; the passphrase is in no file, the web view's own files included";
        IEnumerable<string> Files() => Directory.GetFiles(dir, "*", SearchOption.AllDirectories).Concat(Directory.GetFiles(drive)).Where(f => !f.EndsWith("core.lock"));
    }

    static string HostRestores(string dir)
    {
        string prepared;
        using (var r = new Rig(dir)) { r.Core.Items.Add(r.Ben, "in the backup"); r.Core.Backups.SetPassphrase(r.Ben, Phrase); r.Core.Items.Add(r.Ben, "too late"); prepared = r.Core.Backups.Prepare(r.Ben, "latest", null).Folder; }
        var file = dir + "-check.txt";
        using (var s = Process.Start(new ProcessStartInfo(Path.Combine(AppContext.BaseDirectory, "Jarvis.Starter.exe"), [dir, "--restore", prepared, "--check", file]) { UseShellExecute = false })!) Check.That(s.WaitForExit(30000) && s.ExitCode == 0, "Starter failed");
        Check.Soon(() => { try { return File.ReadAllLines(file).Length == 5; } catch (IOException) { return false; } }, "Host did not come back", 40000);
        Check.Soon(() => { try { new Paths(dir).TakeLock().Dispose(); return true; } catch (IOException) { return false; } }, "Host did not close", 40000);
        using (var r = new Rig(dir)) Check.That(r.Core.Items.Find(r.Ben, "backup").Count == 1 && r.Core.Items.Find(r.Ben, "late").Count == 0, "items");
        // One that cannot be used: nothing changes and JARVIS comes back.
        Directory.CreateDirectory(Path.Combine(dir, "prepared-x")); File.Move(file, file + ".1");
        using (var s = Process.Start(new ProcessStartInfo(Path.Combine(AppContext.BaseDirectory, "Jarvis.Starter.exe"), [dir, "--restore", Path.Combine(dir, "prepared-x"), "--check", file]) { UseShellExecute = false })!) s.WaitForExit(30000);
        Check.Soon(() => { try { return File.ReadAllLines(file).Length == 5; } catch (IOException) { return false; } }, "Host did not come back after a failed restore", 40000);
        using (var h = Process.Start(new ProcessStartInfo(Path.Combine(AppContext.BaseDirectory, "Jarvis.Host.exe"), [dir + "-nowhere", "--check", file + ".2"]) { UseShellExecute = false })!) Check.That(h.WaitForExit(20000) && h.ExitCode == 2 && !File.Exists(file + ".2"), "Host passed over a folder given without --data");
        return $"Starter put the backup in place and started JARVIS: \"{File.ReadAllLines(file + ".1")[2]}\"; an unusable one changed nothing and JARVIS came back";
    }
}
