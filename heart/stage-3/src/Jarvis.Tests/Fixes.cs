using System.Diagnostics;
using System.Reflection;
using Jarvis.Contracts;
using Jarvis.Core;
using Jarvis.Records;


namespace Jarvis.Tests;

/// <summary>One test for each finding of the independent check (CHECK-RESULT.md). They use only what the older code also has, so they can be run on it.</summary>
static class Fixes
{
    public static readonly (string Name, Func<string, string> Run)[] All =
    [
        ("M1 A worker cannot lower, hide or overflow what it costs", Cost),
        ("M2 Database and log both emptied is not a first start", Emptied),
        ("M2 A restore cut off at any point is finished, and forgets nothing", CutOffRestore),
        ("M2 Log broken early, all else lost: no number is used again", NumbersGoOn),
        ("Tray, M3: Stop all does not wait behind a stuck button, and an older Resume does not undo it", TrayStop),
        ("S1 Core killed and database damaged together: the permission is held", HeldAfterBoth),
        ("S2 Ben's yes returns although the worker has stopped reading", YesReturns),
        ("S3 Stop all reports properly while stop.json is in use", StopFileBusy),
        ("S4 A device cannot get back in during its own cut-off", CutOffRace),
        ("S5 A retired command stays retired after a restore", Retired),
        ("S6 A health check of large records does not hold them", HealthBeside),
        ("S7 Ben's lower cost limit counts", LowerLimit),
        ("S8 An older layout is upgraded; a newer one is left alone", Layouts),
        ("N1 Refused requests from one job cannot fill the disk", Flood),
        ("N4 The worker is told its cost limit", ToldLimit),
        ("N6 Records that cannot be opened: real Host says so, and restores only real damage", HostCannotOpen),
        ("N7 After a history gap Ben is told that money may be missing", GapMoney),
    ];

    static void Drain(Rig r) => Check.That(r.Core.Recorder.Drain(TimeSpan.FromSeconds(10)), "records stayed busy");
    static ActionReply Press(Rig r) => r.Core.Gate.Submit(r.Ben, r.Request("core.test-button"));
    static void Junk(Paths p) => File.WriteAllText(p.Database, "junk junk junk");
    static long Count(Rig r, string from) => r.Core.Records.Read(false, db => db.Num($"SELECT COUNT(*) AS v FROM {from}"));

    /// <summary>Takes a snapshot, does the work, and leaves that older snapshot with a damaged database, so the log has to do the rest.</summary>
    static void ThenDamage(string dir, Action<Rig> before, Action<Rig> after)
    {
        var p = new Paths(dir); var kept = dir + "-kept.db";
        using (var r = new Rig(dir)) { before(r); Drain(r); r.Core.Records.Snapshot(); File.Copy(p.LastSnapshot, kept); after(r); }
        File.Copy(kept, p.LastSnapshot, true);
        Junk(p);
    }

    static string Cost(string dir)
    {
        long job = 0; Ledger.Money counted = null!;
        ThenDamage(dir, r => job = r.Job(unattended: false, may: "fake.paid"), r =>
        {
            void Money(long confirmed, long held, string what) => Check.Is(new Ledger.Money(confirmed, held), r.Core.MoneyThisMonth(), what);
            void Faulty(string what) { Check.Soon(() => r.Core.Jobs.State(job) == "Paused", $"{what}: the job was not paused"); r.Core.Jobs.Resume(r.Ben, job); }

            r.End(r.Ask(job, "fake.paid", "0", 100_000)); Money(100_000, 0, "after a report of 0");
            Check.Is("Running", r.Core.Jobs.State(job), "job after a lower report");
            r.End(r.Ask(job, "fake.paid", long.MaxValue.ToString(), 100_000)); Money(200_000, 0, "after an absurd report"); Faulty("absurd");
            r.End(r.Ask(job, "fake.paid", "-5", 100_000)); Money(300_000, 0, "after a negative report"); Faulty("negative");
            r.End(r.Ask(job, "fake.paid", "2000000", 100_000)); Money(2_300_000, 0, "after a report of A$2 on A$0.10");
            Check.That(r.Core.Jobs.Reason(job).Contains("reserved"), r.Core.Jobs.Reason(job)); Faulty("too high");
            // The end is not known, and the charge is reported too late.
            var e = r.Core.Index.Register("command", "fake.slow", rights: Rights.Change | Rights.Spend);
            r.Core.Gate.Add(new(e, null, (_, _, _) => 0, TimeSpan.FromMilliseconds(300)));
            r.Grant(job, "fake.slow");
            Tests.Suspend(r.Core.Jobs.Running(job)!.Process!);
            var late = r.End(r.Ask(job, "fake.slow", "", 100_000)); Check.Is(ActionState.Unknown, late.State, "no answer in time");
            Drain(r); Money(2_300_000, 100_000, "held while Unknown");
            r.Core.Gate.Report(job, r.Core.Records.Read(false, db => db.One("SELECT attempt FROM action WHERE id=?1", late.ActionId)!.S("attempt")), true, 700_000);
            Money(2_300_000, 700_000, "held after a late report"); Check.Is("Paused", r.Core.Jobs.State(job), "job after a late report");
            counted = r.Core.MoneyThisMonth();
        });
        Recovery.Run(dir);
        using (var r = new Rig(dir))
        {
            Check.Is(counted, r.Core.MoneyThisMonth(), "money after a restore");
            // Gigantic amounts that older code may have stored: the sum must not wrap round.
            r.Core.Records.Write(true, tx => { for (int i = 0; i < 3; i++) tx.Db.Run("INSERT INTO reservation(action,root,unattended,month,amount,slot,state) VALUES(?1,0,0,?2,?3,0,'held')", 900_000 + i, DateTime.Now.ToString("yyyy-MM"), long.MaxValue - 5); });
            r.Core.Stop.Resume(r.Ben);
            long other = r.Job(unattended: false, may: "fake.paid");
            Check.Refused(r.Ask(other, "fake.paid", "0", 100_000), "A$15");
            Check.That(r.Core.MoneyThisMonth().Reserved > Ledger.MonthLimit, "the sum went wrong");
        }
        return $"reports of 0, below 0 and gigantic: the reservation was counted; A$2 on A$0.10: counted in full; a late A$0.70 on A$0.10: held in full; every false report paused the job; same money after a restore; gigantic stored amounts did not overflow";
    }

    static string Emptied(string dir)
    {
        long job; Ledger.Money money; var p = new Paths(dir);
        using (var r = new Rig(dir)) { job = r.Job(may: "fake.paid"); r.End(r.Ask(job, "fake.paid", "400000", 400_000)); r.Core.Stop.All(r.Ben); Drain(r); money = r.Core.MoneyThisMonth(); }
        File.WriteAllBytes(p.Database, []); File.WriteAllBytes(p.Log, []); File.Move(p.StopFile, dir + "-stop.json");
        Check.Throws<StoreDamagedException>(() => new Rig(dir).Dispose(), "starting empty");
        var done = Recovery.Run(dir);
        Check.That(done.HistoryGap, $"no gap was reported: {done}");
        using (var r = new Rig(dir))
        {
            Check.That(r.Core.Stop.Stopped && r.Core.Stop.JobsPaused, "Stop was forgotten");
            Check.Is(money, r.Core.MoneyThisMonth(), "money");
            r.Core.Stop.Resume(r.Ben);
            Check.That(r.Job() > job, "a job number was reused");
        }
        // Only a folder from an earlier repair is left: still not a first start.
        foreach (var left in (string[])["damaged-x", "restore-x"])
        {
            var d = $"{dir}-{left}"; Directory.CreateDirectory(Path.Combine(d, left));
            Check.Throws<StoreDamagedException>(() => new Rig(d).Dispose(), $"starting empty beside {left}");
            Check.That(Recovery.Run(d).HistoryGap, $"{left}: no gap was reported");
            new Rig(d).Dispose();
        }
        return $"Core refused to start; Starter used {done.Base}, reported a gap, and kept Stop, money and numbers; a lone damaged- or restore- folder is no first start either";
    }

    static void CopyFolder(string from, string to)
    {
        foreach (var d in Directory.GetDirectories(from, "*", SearchOption.AllDirectories).Prepend(from)) Directory.CreateDirectory(d.Replace(from, to));
        foreach (var f in Directory.GetFiles(from, "*", SearchOption.AllDirectories)) File.Copy(f, f.Replace(from, to));
    }

    sealed class PowerCut : Exception;

    static string CutOffRestore(string dir)
    {
        var seen = new List<string>();
        var run = typeof(Recovery).GetMethod("Run")!;
        foreach (bool gap in (bool[])[true, false])
        {
            var whole = Path.Combine(dir, gap ? "gap" : "nogap"); long first, job; Ledger.Money money;
            using (var r = new Rig(whole)) { first = r.Core.Index.Register("command", "test.first").Number; job = r.Job(may: "fake.paid"); r.End(r.Ask(job, "fake.paid", "400000", 400_000)); money = r.Core.MoneyThisMonth(); }
            var p = new Paths(whole);
            if (gap) File.AppendAllText(p.Log, "broken line\n"); else Tests.Damage(p.Database);

            void Look(string d, bool gapWanted, string at)
            {
                using var r = new Rig(d);
                Check.Is(money, r.Core.MoneyThisMonth(), $"{at}: money");
                Check.That(r.Core.Stop.JobsPaused, $"{at}: jobs are not paused");
                if (gapWanted) Check.That(!r.Core.Health().Single(h => h.Check == "action-log").Ok, $"{at}: the gap was forgotten");
                Check.That(r.Core.Index.Register("command", "test.second").Number > first, $"{at}: an index number was reused");
                r.Core.Stop.Resume(r.Ben);
                Check.That(r.Job() > job, $"{at}: a job number was reused");
            }

            if (gap)
            {
                // What the older Starter left when it was cut off between moving the old files away and putting the new one in.
                var old = whole + "-old"; CopyFolder(whole, old); var o = new Paths(old);
                var aside = Directory.CreateDirectory(Path.Combine(old, "damaged-20251225-000000-000")).FullName;
                foreach (var f in new[] { o.Database, o.Log, o.LastSnapshot, o.PreviousSnapshot }.Where(File.Exists)) File.Move(f, Path.Combine(aside, Path.GetFileName(f)));
                var rec = Recovery.Run(old);
                Check.That(rec.HistoryGap, $"left by the older Starter: no gap was reported: {rec}");
                Look(old, true, "left by the older Starter");
            }

            Check.Is(2, run.GetParameters().Length, "Starter has no points to interrupt it at");
            var points = new List<string>();
            var trial = whole + "-all"; CopyFolder(whole, trial);
            run.Invoke(null, [trial, (Action<string>)points.Add]);
            Look(trial, gap, "not cut off");
            for (int i = 0; i < points.Count; i++)
            {
                var d = $"{whole}-{i}"; CopyFolder(whole, d); int at = 0;
                try { run.Invoke(null, [d, (Action<string>)(_ => { if (at++ == i) throw new PowerCut(); })]); throw new CheckFailed("it was not cut off"); }
                catch (TargetInvocationException e) when (e.InnerException is PowerCut) { }
                var name = $"{(gap ? "gap" : "no gap")}, cut off after '{points[i]}'";
                if (points[i] is not ("placed" or "done")) Check.Throws<StoreDamagedException>(() => new Rig(d).Dispose(), $"{name}: starting on half a restore");
                Recovery.Run(d);
                Look(d, gap, name);
            }
            seen.Add($"{(gap ? "with" : "without")} a gap, cut off after each of: {string.Join(", ", points)}");
        }
        return string.Join("; ", seen) + "; every time the next start finished it, with money, pause and numbers kept; the older Starter's half restore too";
    }

    static string NumbersGoOn(string dir)
    {
        var seen = new List<string>();
        foreach (var (line, file) in new[] { (0, true), (40, true), (0, false) })
        {
            var d = $"{dir}-{line}-{file}"; var p = new Paths(d); long last = 0, first, job;
            using (var r = new Rig(d)) { first = r.Core.Index.Register("command", "test.first").Number; job = r.Job();
                // Many actions in one go: the same rows and log entries as 1,200 refused requests, without 1,200 waits for the disk.
                r.Core.Records.Write(true, tx =>
                {
                    for (int i = 0; i < 1200; i++)
                    {
                        tx.Db.Run("INSERT INTO action(request_no,caller,command,effect_version,account,target,inputs,digest,stop_seen,state,created,changed) VALUES(?1,'job:1',1,1,'','','','',1,'Refused',?2,?2)", $"many-{i}", tx.Now);
                        tx.Log("action", ("act", tx.Db.LastId), ("st", "Refused"), ("cost", 0L));
                    }
                });
                last = Press(r).ActionId; }
            var l = File.ReadAllText(p.Log).Split('\n'); l[line] += "x"; File.WriteAllText(p.Log, string.Join("\n", l));
            Junk(p); Directory.Move(p.Snapshots, d + "-snapshots");
            if (!file) File.Move(Path.Combine(d, "numbers.json"), d + "-numbers.json");
            var rec = Recovery.Run(d); Check.That(rec.HistoryGap, "no gap was reported");
            using (var r = new Rig(d))
            {
                long next = Press(r).ActionId; Check.That(next > last, $"broken at line {line + 1}: action {last} was followed by {next}");
                long number = r.Core.Index.Register("command", "test.second").Number; Check.That(number > first, $"broken at line {line + 1}: index number {number} was reused");
                r.Core.Stop.Resume(r.Ben);
                long j = r.Job(); Check.That(j > job, $"broken at line {line + 1}: job number {j} was reused");
                seen.Add($"line {line + 1}{(file ? "" : ", numbers.json lost too")}: action {last} then {next}, index {first} then {number}, job {job} then {j}");
            }
        }
        return string.Join("; ", seen);
    }

    static string TrayStop(string dir)
    {
        using var t = new TrayRig(dir); var r = t.R;
        r.Job(); r.Job(); int[] pids = [.. r.Core.Jobs.Live.Select(j => j.Process!.Id)];
        double real;
        using (var other = new Db(r.Core.Paths.Database))
        {
            other.Run("BEGIN IMMEDIATE");
            t.Click("Test button"); // now stuck on the database
            t.Click("Resume");      // waiting behind it, and older than the Stop
            Thread.Sleep(100);
            var clock = Stopwatch.StartNew();
            t.Click("Stop all");
            while (pids.Any(Check.Alive)) { Check.That(clock.ElapsedMilliseconds < 20000, "Stop all waited behind the stuck Test button"); Thread.Sleep(1); }
            real = clock.Elapsed.TotalMilliseconds;
            other.Run("COMMIT");
        }
        Check.Soon(() => t.Said.Contains("Stop was pressed after this Resume"), $"the tray last said: {t.Said}", 20000);
        Drain(r);
        Check.That(r.Core.Stop.Stopped, "a Resume from before the Stop undid it");
        t.Click("Resume");
        Check.Soon(() => !r.Core.Stop.Stopped, "a new Resume did nothing");
        return $"with the database locked and Test button and Resume stuck, Stop all ended 2 workers {real:0} ms after its click; the older Resume did not undo it, a new one worked";
    }

    static string HeldAfterBoth(string dir)
    {
        long job; var d2 = dir + "-killed";
        using (var r = new Rig(dir))
        {
            job = r.Job(may: "fake.silent"); Drain(r); r.Core.Records.Snapshot();
            r.Ask(job, "fake.silent", "x"); Check.Soon(() => r.Effects == 1, "no effect");
            // The files exactly as a power cut would leave them, with the database broken as well.
            Directory.CreateDirectory(Path.Combine(d2, "snapshots"));
            foreach (var f in (string[])["action.log", "snapshots\\last.db"])
            { using var from = new FileStream(Path.Combine(dir, f), FileMode.Open, FileAccess.Read, FileShare.ReadWrite); using var to = File.Create(Path.Combine(d2, f)); from.CopyTo(to); }
            Junk(new Paths(d2));
        }
        Recovery.Run(d2);
        using (var r = new Rig(d2))
        {
            r.Core.Stop.Resume(r.Ben); r.Core.Jobs.Resume(r.Ben, job);
            Check.Is(1L, Count(r, "action WHERE state='Unknown'"), "Unknown actions");
            Check.Refused(r.Ask(job, "fake.silent", "y"), "held");
            r.Core.Permissions.Release(r.Ben, r.Core.Records.Read(false, db => db.Num("SELECT id AS v FROM \"grant\" WHERE held=1")));
            Check.Is(ActionState.Sent, r.Ask(job, "fake.silent", "y").State, "after Ben released it");
        }
        return "the action that was out became Unknown; the job's permission was held until Ben released it";
    }

    static string YesReturns(string dir)
    {
        using var r = new Rig(dir);
        long job = r.Job();
        Tests.Suspend(r.Core.Jobs.Running(job)!.Process!);
        var w = r.Ask(job, "fake.ask", new string('x', 60000));
        var clock = Stopwatch.StartNew();
        var yes = Task.Run(() => r.Core.Gate.Approve(r.Ben, w.ActionId));
        bool back = yes.Wait(20000); var ms = clock.ElapsedMilliseconds;
        var stop = r.Core.Stop.All(r.Ben);
        Check.That(yes.Wait(5000) && back, "Ben's yes did not return");
        Check.Is(ActionState.Sent, yes.Result.State, "answer");
        Check.That(stop.Items.Any(i => i.Outcome == StopOutcome.AlreadySent), "the action was not reported as already sent");
        Drain(r); Check.Is(ActionState.Unknown, r.Core.Gate.Status(w.ActionId).State, "after Stop");
        return $"returned in {ms} ms with 60,000 characters for a worker that reads nothing; after Stop all it is Unknown";
    }

    static string StopFileBusy(string dir)
    {
        using var r = new Rig(dir);
        r.Core.Stop.All(r.Ben); r.Core.Stop.Resume(r.Ben); // so that stop.json exists
        long job = r.Job(); int pid = r.Core.Jobs.Running(job)!.Process!.Id; StopReport s;
        using (new FileStream(r.Core.Paths.StopFile, FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            try { s = r.Core.Stop.All(r.Ben); } catch (Exception e) { throw new CheckFailed($"Stop all gave an error instead of its report: {e.Message}"); }
            Check.That(!Check.Alive(pid) && s.EverythingStopped, "the worker was not reported as stopped");
            Check.That(!r.Core.Health().Single(h => h.Check == "stop").Ok, "health does not say that stop.json is behind");
        }
        Check.Soon(() => File.ReadAllText(r.Core.Paths.StopFile).Contains($"\"Counter\":{s.Counter},\"Stopped\":true"), "stop.json was never written afterwards");
        Check.Soon(() => r.Core.Health().Single(h => h.Check == "stop").Ok, "health did not recover");
        return $"report: {s.Items.Count} stopped in {s.Milliseconds:0} ms; health said the file was behind; it was written once the file was free";
    }

    sealed class HookLink : IRemoteLink
    {
        public Action? OnCut; public string Name => "hook";
        public void CutOff(CutOffNotice n) => OnCut?.Invoke();
        public Task<bool> StopNotice(string c, long n) => Task.FromResult(true);
    }

    static string CutOffRace(string dir)
    {
        using var r = new Rig(dir); int during = 0, after = 0, tried = 0;
        for (int i = 0; i < 40; i++)
        {
            var d = new FakeDevice("t"); var link = new HookLink(); var core = r.Core.Devices.Attach(link);
            d.Nonce = core.Open("a").Nonce; d.Id = core.Pair("a", d.Pair(r.Core.Devices.StartPairing(r.Ben))).DeviceId;
            Check.That(core.Identify("a", d.Identify()).Ok, "could not identify");
            // Several more connections, some tried from inside the cut-off and some by another thread at the same time.
            var names = Enumerable.Range(0, 6).Select(n => $"b{n}").ToArray(); var nonces = names.Select(n => core.Open(n).Nonce).ToArray();
            IdentifyReply On(int n) { Interlocked.Increment(ref tried); lock (d) { d.Nonce = nonces[n]; return core.Identify(names[n], d.Identify()); } }
            link.OnCut = () => { if (On(0).Ok) during++; };
            using var go = new ManualResetEventSlim();
            var racer = Task.Run(() => { go.Wait(); for (int n = 1; n < 6; n++) On(n); });
            go.Set(); r.Core.Devices.CutOff(r.Ben, d.Id); link.OnCut = null; racer.Wait();
            for (int n = 0; n < 6; n++) { d.Nonce = nonces[n]; d.Sequence = 0; if (core.Stop(names[n], d.Stop()) is not null) { after++; r.Core.Stop.Resume(r.Ben); } }
        }
        Check.That(during == 0 && after == 0, $"of 40 cut-offs: identified from inside it {during} times; {after} connections could still press Stop all afterwards");
        return $"40 cut-offs with {tried} tries to identify again during them: none was let in from inside the cut-off, and none could press Stop afterwards";
    }

    static string Retired(string dir)
    {
        long number = 0;
        ThenDamage(dir, r => number = r.Core.Index.Register("command", "test.old").Number, r => r.Core.Index.Retire("test.old"));
        Recovery.Run(dir);
        using var q = new Rig(dir);
        var e = q.Core.Index.Register("command", "test.old");
        Check.Is(number, e.Number, "number"); Check.That(e.Retired, "the retired command came back");
        return $"number {number} still retired after a restore from a snapshot made before it was retired";
    }

    static string HealthBeside(string dir)
    {
        using var r = new Rig(dir); Drain(r);
        r.Core.Records.Write(true, tx => tx.Db.Run("""
            WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c WHERE x<250000)
            INSERT INTO action(request_no,caller,command,effect_version,account,target,inputs,digest,stop_seen,state,created,changed)
            SELECT 'z'||hex(randomblob(16)),'job:9',5,1,'','pretend',hex(randomblob(40)),hex(randomblob(32)),1,'Done','x','x' FROM c
            """));
        // Were the records held, no read could finish while the check is going on.
        int Reads(Task during) { int n = 0; while (true) { r.Core.Records.Read(true, db => db.One("SELECT 1 AS v")); if (during.IsCompleted) break; n++; Thread.Sleep(1); } during.Wait(); return n; }
        int health = Reads(Task.Run(r.Core.Health));
        int snapshot = Reads(Task.Run(r.Core.Records.Snapshot));
        long mb = new FileInfo(r.Core.Paths.Database).Length / 1_000_000;
        Check.That(health >= 5 && snapshot >= 5, $"only {health} reads got through during a health check and {snapshot} during a snapshot ({mb} MB)");
        return $"{mb} MB: {health} other reads were done during one health check and {snapshot} during one snapshot";
    }

    static string LowerLimit(string dir)
    {
        using var r = new Rig(dir);
        var e = r.Core.Index.Register("command", "fake.askpaid", rule: Rule.Ask, rights: Rights.Change | Rights.Spend);
        r.Core.Gate.Add(new(e, null, r.Core.Destination.Matching, TimeSpan.FromSeconds(30)));
        long job = r.Job();
        Check.Is(ActionState.Done, r.End(r.Core.Gate.Approve(r.Ben, r.Ask(job, "fake.askpaid", "x", 400_000).ActionId, 100_000)).State, "approved lower");
        Check.Is(new Ledger.Money(100_000, 0), r.Core.MoneyThisMonth(), "asked A$0.40, Ben allowed A$0.10");
        r.End(r.Core.Gate.Approve(r.Ben, r.Ask(job, "fake.askpaid", "y", 50_000).ActionId, 300_000));
        Check.Is(new Ledger.Money(150_000, 0), r.Core.MoneyThisMonth(), "asked A$0.05, Ben allowed A$0.30");
        return "asked A$0.40 and allowed A$0.10: A$0.10 counted; asked A$0.05 and allowed A$0.30: A$0.05 counted";
    }

    static string ToldLimit(string dir)
    {
        using var r = new Rig(dir);
        long job = r.Job(may: "fake.paid");
        r.End(r.Ask(job, "fake.paid", "0", 70_000));
        r.End(r.Core.Gate.Approve(r.Ben, r.Ask(job, "fake.paid", "0").ActionId, 100_000)); // no limit of its own, so Ben's
        var told = Path.Combine(r.Core.Jobs.Running(job)!.Workspace, "limits.txt");
        Check.Soon(() => File.Exists(told) && File.ReadAllLines(told).Length == 2, "the worker was not told its limits");
        var limits = File.ReadAllLines(told).Select(l => l.Split(' ')[1]).ToArray();
        Check.Is("70000,100000", string.Join(',', limits), "limits the worker was told");
        return "told A$0.07 when the job set the limit and A$0.10 when Ben did";
    }

    static string Layouts(string dir)
    {
        var p = new Paths(dir); long job, grant; int now;
        using (var r = new Rig(dir)) { job = r.Job(); grant = r.Grant(job, "fake.write"); now = int.Parse(r.Core.Records.Read(false, db => RecordStore.Marker(db, "schema")!)); }
        // The same records as the program one layout back would have left them.
        void Back(string file, int to) { using var db = new Db(file); db.Run("DROP TABLE item; DROP TABLE deletion; DROP TABLE item_search; DELETE FROM sqlite_sequence WHERE name='item'"); if (to == 1) db.Run("DROP INDEX reservation_month"); RecordStore.SetMarker(db, "schema", to.ToString()); }
        Back(p.Database, 1); Back(p.LastSnapshot, 1);
        void Works(string what)
        {
            using var r = new Rig(dir);
            Check.Is(now.ToString(), r.Core.Records.Read(false, db => RecordStore.Marker(db, "schema")!), $"{what}: layout");
            Check.Is(1L, Count(r, "sqlite_master WHERE name='reservation_month'"), $"{what}: the new part");
            if (r.Core.Stop.JobsPaused) r.Core.Stop.Resume(r.Ben);
            r.Core.Jobs.Resume(r.Ben, job);
            Check.Is(ActionState.Done, r.End(r.Ask(job, "fake.write")).State, $"{what}: the permission given before");
        }
        try { Works("upgrade at start"); } catch (StoreDamagedException e) { throw new CheckFailed($"an older layout was treated as damage: {e.Message}"); }
        Check.That(Directory.GetFiles(p.Snapshots, "before-upgrade*").Length == 1, "no copy was kept from before the upgrade");
        // Only an older snapshot is left.
        Back(p.LastSnapshot, 2); Junk(p);
        Check.Is("the last snapshot", Recovery.Run(dir).Base, "restored from");
        Works("upgrade in a restore");
        // Made by a newer program: refused, and nothing is put back over it.
        using (var db = new Db(p.Database)) RecordStore.SetMarker(db, "schema", (now + 1).ToString());
        var before = File.ReadAllBytes(p.Database);
        try { new Rig(dir).Dispose(); throw new CheckFailed("started on a newer layout"); } catch (StoreDamagedException e) { Check.Is("NewerLayout", e.State.Problem.ToString(), "problem"); }
        Check.Throws<InvalidOperationException>(() => Recovery.Run(dir), "restoring over newer records");
        Check.That(before.SequenceEqual(File.ReadAllBytes(p.Database)), "the newer records were changed");
        return $"layout 1 upgraded to {now} at start, with a copy kept, and layout 2 from an older snapshot; permissions kept; layout {now + 1} refused and left as it was";
    }

    static string Flood(string dir)
    {
        using var r = new Rig(dir);
        long loop = r.Job("loop:1:fake.write"), job = r.Job(may: "fake.write"), ask = r.Job(), good = r.Job(may: "fake.write"); // the first has no permission and never gives up
        for (int i = 0; i < 1000; i++)
        {
            r.Ask(job, "fake.fail", new string('x', 1000));
            r.Core.Gate.Submit(r.Core.Jobs.Live.First(j => j.Id == job).Connection, r.Request("fake.write")); // without a pass
            r.Ask(ask, "fake.ask", $"{i}");
        }
        Check.Soon(() => r.Core.Jobs.State(loop) == "Paused", "the flooding worker was not paused");
        long rows = Count(r, "action"), log = new FileInfo(r.Core.Paths.Log).Length;
        Check.That(rows <= 500, $"3,000 refused or waiting requests and a flooding worker left {rows} rows");
        Thread.Sleep(500); r.Ask(job, "fake.fail");
        Check.Is(rows, Count(r, "action"), "rows half a second later, the worker still asking");
        Check.Is(log, new FileInfo(r.Core.Paths.Log).Length, "log size half a second later");
        foreach (long j in (long[])[loop, job, ask]) { Check.Is("Paused", r.Core.Jobs.State(j), $"job {j}"); Check.That(r.Core.Jobs.Reason(j).Contains("refused"), $"reason: '{r.Core.Jobs.Reason(j)}'"); }
        Check.Is(ActionState.Done, r.End(r.Ask(good, "fake.write")).State, "another job");
        r.Core.Jobs.Resume(r.Ben, job);
        Check.Is(ActionState.Done, r.End(r.Ask(job, "fake.write")).State, "after Ben resumed it");
        return $"3,000 requests from two jobs and an endless worker left {rows} rows, then no more; each was paused because \"{r.Core.Jobs.Reason(loop)}\"; another job went on; Resume gave a new start";
    }

    static string HostCannotOpen(string dir)
    {
        var p = new Paths(dir); long job;
        using (var r = new Rig(dir)) job = r.Job();
        // Another program holds the database, so it can be neither read nor judged.
        var file = dir + "-held.txt"; string said;
        using (new FileStream(p.Database, FileMode.Open, FileAccess.ReadWrite, FileShare.None))
        {
            using var h = Process.Start(new ProcessStartInfo(Path.Combine(AppContext.BaseDirectory, "Jarvis.Host.exe"), ["--data", dir, "--check", file]) { UseShellExecute = false })!;
            Check.That(h.WaitForExit(30000), "Host did not close");
            Check.Soon(() => File.Exists(file) && new FileInfo(file).Length > 0, $"Host ended (code {h.ExitCode}) without telling Ben why", 25000);
            Check.Soon(() => { try { said = File.ReadAllText(file); return true; } catch (IOException) { return false; } }, "no message");
            said = File.ReadAllText(file);
        }
        Check.That(said.Contains("could not start"), said);
        Check.Is(0, Directory.GetDirectories(dir, "damaged-*").Length, "healthy records moved aside");
        // Real damage of a kind the whole-file check does not see: a table is gone.
        using (var db = new Db(p.Database)) db.Run("DROP TABLE withdrawal");
        var l = Tests.RunHost(dir);
        Check.That(l[1].Contains("Jobs are paused") && l[2].Contains("Test button worked"), string.Join(" | ", l));
        Check.Is(1, Directory.GetDirectories(dir, "damaged-*").Length, "damaged records moved aside");
        return $"database held by another program: \"{said.ReplaceLineEndings(" ")}\", nothing changed; a missing table: restored by Starter, then \"{l[1]}\"";
    }

    static string GapMoney(string dir)
    {
        var p = new Paths(dir);
        using (var r = new Rig(dir)) Press(r);
        File.AppendAllText(p.Log, "broken line\n");
        Check.That(Recovery.Run(dir).HistoryGap, "no gap was reported");
        string Detail(Rig r) => r.Core.Health().Single(h => h.Check == "action-log").Detail;
        using (var t = new TrayRig(dir))
        {
            Check.Soon(() => t.Said.Contains("may not be counted"), $"the tray only said: {t.Said}");
            Check.That(Detail(t.R).Contains("may not be counted"), "health does not say it");
            t.R.Core.AcceptHistoryGap(t.R.Ben);
            Check.That(Detail(t.R).Contains("may not be counted"), "not said any more once the gap was accepted");
        }
        using (var r = new Rig(dir))
        {
            Check.That(Detail(r).Contains("may not be counted"), "forgotten after a restart");
            r.Skew = TimeSpan.FromDays(40);
            Check.That(!Detail(r).Contains("may not be counted"), "still said in a later month, whose own money is complete");
        }
        return "said by the tray at start and in the health check, also after the gap was accepted and after a restart; no longer in a later month";
    }
}
