using System.Diagnostics;
using Jarvis.Contracts;
using Jarvis.Core;
using Jarvis.Records;


namespace Jarvis.Tests;

/// <summary>Each test returns, in words, what it actually saw.</summary>
static class Tests
{
    public static readonly (string Name, Func<string, string> Run)[] All =
    [
        ("Forged caller is refused (real worker process)", Forged),
        ("Missing, wrong, borrowed or expired pass never becomes Ben", Passes),
        ("One-use permission works once, then is refused twice", OneUse),
        ("Ben's yes is needed, tied to one action, and only Ben can give it", Approval),
        ("Same request number only looks up the status", SameRequest),
        ("A raised effect version suspends old permission", EffectVersion),
        ("Two jobs cannot overspend (A$0.50 run, A$15 month), whatever cost the worker reports", Money),
        ("Two jobs cannot pass 20 changing actions, also after a restart", ActionLimit),
        ("Two jobs cannot share a workspace, also through a link", Workspace),
        ("Stopping one job leaves the other running", StopOne),
        ("Stop all, clicked in the tray, ends every process while the database is busy", StopAll),
        ("Stop between the decision and the sending cancels it", StopBeforeSend),
        ("Crash: Core killed after sending shows Unknown and does not resend", d => Crash(d, "sent")),
        ("Crash: Core killed just before sending does not send later", d => Crash(d, "before-send")),
        ("Damaged database: Starter restores, jobs paused, withdrawals, money and used permissions kept", Damaged),
        ("Database and all snapshots lost: numbers are not reused, nothing comes back", LogAlone),
        ("Broken action log chain is detected (changed, removed, cut short)", BrokenLog),
        ("Unpaired or cut-off fake device can do nothing", Device),
        ("Unknown, duplicate and failed results are told apart; Ben settles", Results),
        ("A worker that dies or speaks another version affects only its own job", BadWorker),
        ("", null!), // 21, button time: removed by Ben, 25 December 2026. The place stays, so the other numbers do not change.
        ("Tray menu: Test button, Stop all, Resume, Quit (pressed by program)", TrayMenu),
        ("Damaged database: real Host hands over to real Starter and comes back", HostThroughStarter),
        ("", null!), // 24, button time: removed as well
        ("An older database put back by hand is noticed, and a withdrawal still holds", OldDatabase),
    ];

    static string Forged(string dir)
    {
        using var r = new Rig(dir);
        long job = r.Job("forge", may: "fake.write"); // it has permission, so only the forgery can be the reason
        List<Row> rows = [];
        Check.Soon(() => (rows = r.Core.Records.Read(false, db => db.All("SELECT caller,state,reason FROM action"))).Count == 4, "four requests did not arrive");
        Check.That(rows.All(x => x.S("state") == "Refused"), "one was not refused");
        Check.That(rows.All(x => x.S("caller") != "ben"), "one was recorded as Ben");
        Check.Is(0, r.Effects, "effects");
        return string.Join("; ", rows.Select(x => $"{x.S("caller")}: {x.S("reason")}"));
    }

    static string Passes(string dir)
    {
        using var r = new Rig(dir);
        long a = r.Job(may: "fake.write"), b = r.Job(may: "fake.write");
        var (ra, rb) = (r.Core.Jobs.Running(a)!, r.Core.Jobs.Running(b)!);
        ActionReply[] all =
        [
            r.Core.Gate.Submit(ra.Connection, r.Request("fake.write")),
            r.Core.Gate.Submit(ra.Connection, r.Request("core.test-button")),
            r.Core.Gate.Submit(ra.Connection, r.Request("fake.write") with { Pass = rb.Pass }),
            r.Core.Gate.Submit(null, r.Request("core.test-button")),
            r.Core.Gate.Submit(null, r.Request("core.test-button") with { ClaimedCaller = "ben" }),
        ];
        foreach (var x in all) Check.Refused(x);
        Check.Is(ActionState.Done, r.End(r.Ask(a, "fake.write")).State, "a good pass");
        Check.Refused(r.Ask(a, "core.test-button"), "no permission"); // with a good pass, so permission is the only reason
        Check.Refused(r.Ask(a, "core.resume"));
        r.Skew = TimeSpan.FromMinutes(11);
        Check.Refused(r.Ask(a, "fake.write"), "expired");
        Check.Is(0L, r.Core.Records.Read(false, db => db.Num("SELECT COUNT(*) AS v FROM action WHERE caller='ben'")), "actions recorded as Ben");
        Check.Throws<InvalidOperationException>(() => r.Core.Door.OpenTray(), "a second Ben connection");
        Check.Throws<NotBenException>(() => r.Core.Permissions.Grant(ra.Connection, Caller.Job(a), r.Core.Index["fake.paid"], "*"), "a job granting itself more");
        Check.Throws<NotBenException>(() => r.Core.Stop.Resume(ra.Connection), "a job pressing Resume");
        return string.Join("; ", all.Select(x => x.Reason)) + "; Ben's button and Resume refused to a job with a good pass; expired pass refused; no action recorded as Ben";
    }

    static string OneUse(string dir)
    {
        using var r = new Rig(dir);
        long job = r.Job();
        var exact = r.Request("fake.write", "hello");
        r.Core.Permissions.GrantOnce(r.Ben, Caller.Job(job), r.Core.Index["fake.write"], exact);
        Check.Refused(r.Ask(job, "fake.write", "something else"));
        Check.Is(ActionState.Done, r.End(r.Ask(job, exact)).State, "first use");
        for (int i = 0; i < 2; i++) Check.Refused(r.Ask(job, "fake.write", "hello"), "already used");
        // Many at once: still only one.
        var again = r.Request("fake.write", "race");
        r.Core.Permissions.GrantOnce(r.Ben, Caller.Job(job), r.Core.Index["fake.write"], again);
        var got = new ActionReply[12];
        Parallel.For(0, 12, i => got[i] = r.Ask(job, "fake.write", "race"));
        Check.Is(1, got.Count(g => g.State != ActionState.Refused), "uses in a race of 12");
        r.End(got.First(g => g.State != ActionState.Refused));
        Check.Is(2, r.Effects, "effects");
        return "used once, then refused twice (\"already used\"); other inputs refused; 12 at once gave 1 use";
    }

    static string Approval(string dir)
    {
        using var r = new Rig(dir);
        long job = r.Job(may: "fake.paid");
        var worker = r.Core.Jobs.Running(job)!.Connection;
        var w = r.Ask(job, "fake.ask", "x");
        Check.Is(ActionState.WaitingForBen, w.State, "state"); Check.Is(0, r.Effects, "effects while waiting");
        Check.Throws<NotBenException>(() => r.Core.Gate.Approve(worker, w.ActionId), "a job approving itself");
        Check.Is(ActionState.Done, r.End(r.Core.Gate.Approve(r.Ben, w.ActionId)).State, "after Ben's yes");
        Check.Refused(r.Core.Gate.Approve(r.Ben, w.ActionId), "nothing is waiting");
        Check.Is(ActionState.WaitingForBen, r.Ask(job, "fake.ask", "x").State, "the same thing again");
        var no = r.Ask(job, "fake.ask", "y");
        Check.That(r.Core.Gate.Refuse(r.Ben, no.ActionId), "Ben's no");
        Check.Is(ActionState.Refused, r.Core.Gate.Status(no.ActionId).State, "after Ben's no");
        var open = r.Ask(job, "fake.paid", "100000"); // no cost limit given
        Check.Is(ActionState.WaitingForBen, open.State, "unbounded cost");
        Check.Is(ActionState.WaitingForBen, r.Core.Gate.Approve(r.Ben, open.ActionId).State, "yes without a cost limit");
        Check.Is(ActionState.Done, r.End(r.Core.Gate.Approve(r.Ben, open.ActionId, 200_000)).State, "yes with a cost limit");
        Check.Is(new Ledger.Money(200_000, 0), r.Core.MoneyThisMonth(), "money: the limit Ben gave, not the lower cost the worker reported");
        Check.Is(2, r.Effects, "effects");
        return "waited, ran once after Ben's yes, asked again next time; the job could not approve itself; unknown cost waited for Ben";
    }

    static string SameRequest(string dir)
    {
        using var r = new Rig(dir);
        long job = r.Job(may: "fake.write");
        var one = r.Request("fake.write", "same");
        var got = new ActionReply[8];
        Parallel.For(0, 8, i => got[i] = r.Ask(job, one));
        Check.Is(1, got.Select(g => g.ActionId).Distinct().Count(), "action numbers");
        r.End(got[0]);
        Check.Is(ActionState.Done, r.Ask(job, one).State, "status looked up");
        Check.Refused(r.Ask(job, one with { Inputs = "different" }), "already used");
        Check.Is(1, r.Effects, "effects");
        return "sent 9 times, 1 action, 1 effect";
    }

    static string EffectVersion(string dir)
    {
        using var r = new Rig(dir);
        long job = r.Job(may: "fake.write");
        var old = r.Request("fake.write");
        var before = r.Core.Index["fake.write"];
        var now = r.Core.Index.Register("command", "fake.write", 2, Rule.Free, Rights.Change);
        Check.Is(before.Number, now.Number, "number");
        Check.Refused(r.Ask(job, old), "has changed");
        Check.Refused(r.Ask(job, "fake.write"), "has changed");
        r.Grant(job, "fake.write");
        Check.Is(ActionState.Done, r.End(r.Ask(job, "fake.write")).State, "after a fresh decision");
        return "old request and old permission refused; worked after a new grant; number unchanged";
    }

    static string Money(string dir)
    {
        using var r = new Rig(dir);
        long a = r.Job(may: "fake.paid"), b = r.Job(parent: a, may: "fake.paid"); // a job and its helper share one limit
        var got = new ActionReply[16];
        Parallel.For(0, 16, i => got[i] = r.Ask(i % 2 == 0 ? a : b, "fake.paid", i % 3 == 0 ? "0" : i % 3 == 1 ? "40000" : "100000", 100_000)); // reports nothing, less, or all of it
        int ok = got.Count(g => g.State != ActionState.Refused);
        Check.Is(5, ok, "runs of A$0.10 allowed within A$0.50");
        foreach (var g in got.Where(g => g.State != ActionState.Refused)) r.End(g);
        Check.Is(new Ledger.Money(500_000, 0), r.Core.MoneyThisMonth(), "money");
        Check.Refused(r.Ask(a, "fake.paid", "0", 100_000), "A$0.50"); // the low reports gave nothing back
        Check.Refused(r.Ask(a, "fake.paid", "0", -5), "not valid");
        // Two separate attended jobs share the month.
        long c = r.Job(unattended: false, may: "fake.paid"), e = r.Job(unattended: false, may: "fake.paid");
        got = new ActionReply[24];
        Parallel.For(0, 24, i => got[i] = r.Ask(i % 2 == 0 ? c : e, "fake.paid", i % 2 == 0 ? "0" : "1000000", Ledger.Dollar));
        ok = got.Count(g => g.State != ActionState.Refused);
        Check.Is(14, ok, "runs of A$1 allowed in the A$14.50 left");
        foreach (var g in got.Where(g => g.State != ActionState.Refused)) r.End(g);
        Check.Is(new Ledger.Money(14_500_000, 0), r.Core.MoneyThisMonth(), "month");
        // More than was reserved: counted in full, and that job is paused while the other goes on.
        long over = r.Job(unattended: false, may: "fake.paid");
        r.End(r.Ask(over, "fake.paid", "450000", 100_000));
        Check.Is(new Ledger.Money(14_950_000, 0), r.Core.MoneyThisMonth(), "month after a cost above the reservation");
        Check.Is("Paused", r.Core.Jobs.State(over), "the job that overspent"); Check.Is("Running", r.Core.Jobs.State(c), "another job");
        Check.Refused(r.Ask(c, "fake.paid", "0", 100_000), "A$15");
        return "16 tries at A$0.10 from a job and its helper: 5 allowed; then 24 tries at A$1 from two jobs: 14 allowed, month at A$14.50 of A$15; reports of nothing or less changed nothing; A$0.45 reported on A$0.10 was counted in full and paused the job";
    }

    static string ActionLimit(string dir)
    {
        using var r = new Rig(dir);
        long a = r.Job(may: "fake.write"), b = r.Job(parent: a, may: "fake.write");
        var got = new ActionReply[40];
        Parallel.For(0, 40, i => got[i] = r.Ask(i % 2 == 0 ? a : b, "fake.write"));
        Check.Is(20, got.Count(g => g.State != ActionState.Refused), "allowed of 40");
        foreach (var g in got.Where(g => g.State != ActionState.Refused)) r.End(g);
        Check.Is(20, r.Effects, "effects");
        Check.Is("Paused", r.Core.Jobs.State(a), "job after the limit");
        r.Reopen();
        r.Core.Jobs.Resume(r.Ben, a);
        Check.Refused(r.Ask(a, "fake.write"), "limit of 20");
        Check.Is(20, r.Effects, "effects after restart");
        return "40 tries from a job and its helper: 20 allowed, 20 effects; job paused; after a restart the 21st was still refused";
    }

    static string Workspace(string dir)
    {
        using var r = new Rig(dir);
        long a = r.Job(workspace: "Shared");
        Check.Throws<JobRefusedException>(() => r.Job(workspace: "Shared"), "same name");
        Check.Throws<JobRefusedException>(() => r.Job(workspace: "sHARED"), "same name in other letters");
        var link = Path.Combine(r.Core.Paths.Workspaces, "link");
        using (var p = Process.Start(new ProcessStartInfo("cmd.exe", $"/c mklink /J \"{link}\" \"{Path.Combine(r.Core.Paths.Workspaces, "Shared")}\"") { CreateNoWindow = true })!) p.WaitForExit();
        Check.That(Directory.Exists(link), "the test could not make a link");
        Check.Throws<JobRefusedException>(() => r.Job(workspace: "link"), "through a link");
        foreach (var bad in (string[])["..", "..\\x", "C:\\x", "", "a\\b"]) Check.Throws<JobRefusedException>(() => r.Job(workspace: bad), $"name '{bad}'");
        r.Core.Stop.Job(r.Ben, a);
        r.Core.Recorder.Drain(TimeSpan.FromSeconds(5));
        r.Job(workspace: "Shared");
        return "refused by name, by other letters, through a folder link and for names leading outside; free again once the first job was stopped";
    }

    static string StopOne(string dir)
    {
        using var r = new Rig(dir);
        long a = r.Job("child"), helper = r.Job(parent: a), b = r.Job(may: "fake.write");
        int[] gone = [r.Core.Jobs.Running(a)!.Process!.Id, r.Core.Jobs.Running(helper)!.Process!.Id, ChildOf(r, a)];
        int stays = r.Core.Jobs.Running(b)!.Process!.Id;
        var s = r.Core.Stop.Job(r.Ben, a);
        Check.That(gone.All(p => !Check.Alive(p)), "a process of the stopped job is alive");
        Check.That(Check.Alive(stays), "the other job's process ended");
        Check.Is(ActionState.Done, r.End(r.Ask(b, "fake.write")).State, "the other job's next action");
        Check.Refused(r.Ask(a, "fake.write"));
        r.Core.Recorder.Drain(TimeSpan.FromSeconds(5));
        Check.Is("Stopped", r.Core.Jobs.State(a), "state"); Check.Is("Stopped", r.Core.Jobs.State(helper), "helper job"); Check.Is("Running", r.Core.Jobs.State(b), "other");
        Check.Throws<JobRefusedException>(() => r.Core.Jobs.Resume(r.Ben, a), "resuming a stopped job");
        return $"3 processes (job, its helper job, a program it started) gone in {s.Milliseconds:0} ms; the other job then did another action; the stopped one cannot be resumed";
    }

    static int ChildOf(Rig r, long job)
    {
        var f = Path.Combine(r.Core.Jobs.Running(job)!.Workspace, "child.txt");
        int pid = 0;
        Check.Soon(() => { try { return int.TryParse(File.ReadAllText(f), out pid); } catch (IOException) { return false; } }, "helper program did not start");
        return pid;
    }

    static string StopAll(string dir)
    {
        int pidCount, effects; double real; long before, b; string said;
        using (var t = new TrayRig(dir))
        {
            var r = t.R;
            long a = r.Job("child"); b = r.Job("loop:20:fake.write", unattended: false, may: "fake.write"); long c = r.Job(may: "fake.silent");
            var hung = r.Ask(c, "fake.silent");
            Check.Soon(() => r.Effects > 3, "the busy job did nothing");
            int[] pids = [.. r.Core.Jobs.Live.Select(j => j.Process!.Id), ChildOf(r, a)];
            pidCount = pids.Length;
            before = r.Core.Stop.Counter;
            using (var other = new Db(r.Core.Paths.Database))
            {
                other.Run("BEGIN IMMEDIATE"); // the database is locked for everyone else
                var clock = Stopwatch.StartNew();
                t.Click("Stop all");
                while (pids.Any(Check.Alive)) { Check.That(clock.ElapsedMilliseconds < 20000, "a process is still alive"); Thread.Sleep(1); }
                real = clock.Elapsed.TotalMilliseconds;
                Check.Soon(() => t.Said.StartsWith("Stop took"), "the tray did not report");
                said = t.Said;
                Check.That(!r.Core.Recorder.Drain(TimeSpan.FromMilliseconds(300)), "the database was not really busy");
                other.Run("COMMIT");
            }
            Check.That(!said.Contains("Already sent: 0"), $"the action already sent was not reported: {said}");
            Check.That(r.Core.Recorder.Drain(TimeSpan.FromSeconds(10)), "Stop was never recorded");
            effects = r.Effects;
            Check.Is(ActionState.Unknown, r.Core.Gate.Status(hung.ActionId).State, "the action already sent");
            Check.Refused(r.Core.Gate.Submit(r.Ben, r.Request("core.test-button")), "stopped");
        }
        using (var r = new Rig(dir))
        {
            Check.That(r.Core.Stop.Stopped && r.Core.Stop.Counter == before + 1, "Stop did not survive a restart");
            Check.Throws<JobRefusedException>(() => r.Job(), "a new job while stopped");
            r.Core.Stop.Resume(r.Ben);
            Check.Is(ActionState.Done, r.Core.Gate.Submit(r.Ben, r.Request("core.test-button")).State, "button after Resume");
            Check.Throws<JobRefusedException>(() => r.Core.Jobs.Resume(r.Ben, b), "resuming a stopped job");
            Check.Is(effects, r.Effects, "effects after Stop");
        }
        return $"{pidCount} processes gone {real:0} ms after the click on the tray item (clicked by program), database locked throughout; tray said: {said} Stop survived a restart until Resume";
    }

    static string StopBeforeSend(string dir)
    {
        using var r = new Rig(dir);
        long job = r.Job(may: "fake.paid");
        r.Probe = p => { if (p == "before-send") { r.Probe = null; r.Core.Stop.Job(r.Ben, job); } };
        var got = r.Ask(job, "fake.paid", "1", 100_000);
        Check.Is(ActionState.Cancelled, got.State, "state");
        r.Core.Recorder.Drain(TimeSpan.FromSeconds(5));
        Check.Is(ActionState.Cancelled, r.Core.Gate.Status(got.ActionId).State, "recorded state");
        Check.Is(new Ledger.Money(0, 0), r.Core.MoneyThisMonth(), "money");
        Check.Is(0, r.Effects, "effects");
        // The same for a permission withdrawn in that gap.
        long b = r.Job(); long g = r.Grant(b, "fake.write");
        r.Probe = p => { if (p == "before-send") { r.Probe = null; r.Core.Permissions.Withdraw(r.Ben, g); } };
        Check.Is(ActionState.Cancelled, r.Ask(b, "fake.write").State, "withdrawn in the gap");
        Check.Is(0, r.Effects, "effects");
        return "allowed, then stopped before sending: Cancelled, no effect, money given back; the same when permission was withdrawn in the gap";
    }

    /// <summary>Runs in a process of its own, so that it can really be killed.</summary>
    public static void CrashChild(string dir, string where)
    {
        var r = new Rig(dir);
        long job = r.Job(may: "fake.silent");
        r.Core.Permissions.Grant(r.Ben, Caller.Job(job), r.Core.Index["fake.paid"], "pretend");
        void Tell() { Console.WriteLine($"AT {r.Core.Jobs.Running(job)!.Process!.Id}"); Console.Out.Flush(); }
        if (where == "before-send") r.Probe = p => { if (p == "before-send") { Tell(); Thread.Sleep(Timeout.Infinite); } };
        r.Ask(job, "fake.silent", "crash");
        Check.Soon(() => r.Effects == 1, "no effect");
        Tell();
        Thread.Sleep(Timeout.Infinite);
    }

    static string Crash(string dir, string where)
    {
        int worker;
        using (var p = Process.Start(new ProcessStartInfo(Environment.ProcessPath!, ["--crash-child", dir, where]) { RedirectStandardOutput = true, UseShellExecute = false, CreateNoWindow = true })!)
        {
            string? line = null;
            Check.That(Task.Run(() => line = p.StandardOutput.ReadLine()).Wait(20000) && line?.StartsWith("AT ") == true, $"the child did not get there: {line}");
            worker = int.Parse(line![3..]);
            p.Kill(); // only Core; its worker must go because its Job Object goes
            p.WaitForExit();
        }
        Check.Soon(() => !Check.Alive(worker), "the worker outlived Core");
        int sent = where == "sent" ? 1 : 0;
        using var r = new Rig(dir);
        Check.That(r.Core.WasUnclean, "the bad end was not noticed");
        Check.Is(sent, r.Effects, "effects right after restart");
        var a = r.Core.Records.Read(false, db => db.One("SELECT * FROM action WHERE target='pretend'")!);
        Check.Is("Unknown", a.S("state"), "state after restart");
        long job = a.L("job");
        Check.Is("Paused", r.Core.Jobs.State(job), "job after restart");
        Check.Throws<JobRefusedException>(() => r.Core.Jobs.Resume(r.Ben, job), "resuming a job before Ben's Resume");
        r.Core.Stop.Resume(r.Ben);
        r.Core.Jobs.Resume(r.Ben, job);
        Check.That(r.Core.Jobs.Running(job)!.Ready.Wait(5000), "worker did not get ready");
        Check.Refused(r.Ask(job, "fake.silent", "new"), "held");
        // Now with everything in its favour: permission released, and the job sends the very same request again and again.
        foreach (var g in r.Core.Records.Read(false, db => db.All("SELECT id FROM \"grant\" WHERE held=1"))) r.Core.Permissions.Release(r.Ben, g.L("id"));
        var same = r.Request("fake.silent", "crash", no: a.S("request_no"));
        for (int i = 0; i < 20; i++) { Check.Is(ActionState.Unknown, r.Ask(job, same).State, "the same request again"); Thread.Sleep(25); }
        Check.Is(sent, r.Effects, "effects after sending the old request 20 times more");
        // The worker is not just asleep: a new request does get through.
        Check.Is(ActionState.Sent, r.Ask(job, "fake.silent", "new").State, "a new request");
        Check.Soon(() => r.Effects == sent + 1, "the new request had no effect");
        Thread.Sleep(1000);
        Check.Is(sent + 1, r.Effects, "effects at the end: only the new one was added");
        Check.Is("Unknown", r.Core.Gate.Status(a.L("id")).State.ToString(), "state at the end");
        return $"killed {(sent == 1 ? "after the effect" : "with the intent saved")}; worker ended with it; after restart Unknown, its permission held; after Ben released it the same request sent 20 times more had no effect, while a new one worked";
    }

    public static void Damage(string file)
    {
        using var f = new FileStream(file, FileMode.Open);
        var junk = new byte[f.Length - 4096]; new Random(1).NextBytes(junk);
        f.Position = 4096; f.Write(junk);
    }

    static string Damaged(string dir)
    {
        long job, device, lost, fresh; ActionRequest exact, early;
        using (var r = new Rig(dir))
        {
            job = r.Job(may: "fake.paid");
            lost = r.Grant(job, "fake.write");
            exact = r.Request("fake.write", "once");
            Check.Is(ActionState.Done, r.End(r.Ask(job, "fake.write")).State, "before withdrawal");
            var d = new FakeDevice("tablet"); var end = r.Core.Devices.Attach(new FakeLink());
            d.Nonce = end.Open("c").Nonce; device = end.Pair("c", d.Pair(r.Core.Devices.StartPairing(r.Ben))).DeviceId;
            r.Core.Recorder.Drain(TimeSpan.FromSeconds(5));
            // This one is in the snapshot as not used yet; only the log knows that it was used afterwards.
            early = r.Request("fake.write", "early");
            r.Core.Permissions.GrantOnce(r.Ben, Caller.Job(job), r.Core.Index["fake.write"], early);
            r.Core.Records.Snapshot();
            // Everything from here on is only in the live database and the log.
            r.Core.Permissions.Withdraw(r.Ben, lost);
            Check.Is(ActionState.Done, r.End(r.Ask(job, early)).State, "use of the permission in the snapshot");
            r.Core.Permissions.GrantOnce(r.Ben, Caller.Job(job), r.Core.Index["fake.write"], exact);
            Check.Is(ActionState.Done, r.End(r.Ask(job, exact)).State, "one use");
            Check.Is(ActionState.Done, r.End(r.Ask(job, "fake.paid", "300000", 300_000)).State, "spending");
            r.Core.Devices.CutOff(r.Ben, device);
            fresh = r.Job();
            File.Copy(r.Core.Paths.LastSnapshot, Path.Combine(dir, "snapshot-kept.db"));
        }
        // Closing took a newer snapshot; put the older one back so the log has to do the work.
        var p = new Paths(dir);
        File.Copy(Path.Combine(dir, "snapshot-kept.db"), p.LastSnapshot, true);
        Damage(p.Database);
        try { new Rig(dir).Dispose(); throw new CheckFailed("Core started on a damaged database"); }
        catch (StoreDamagedException e) { Check.Is(StoreProblem.DatabaseDamaged, e.State.Problem, "problem"); }

        var done = Recovery.Run(dir);
        Check.That(done.Changed && !done.HistoryGap && done.Base == "the last snapshot", $"recovery: {done}");
        using (var r = new Rig(dir))
        {
            Check.That(r.Core.Stop.JobsPaused, "jobs are not paused");
            Check.Is("Paused", r.Core.Jobs.State(job), "job");
            Check.Is(new Ledger.Money(300_000, 0), r.Core.MoneyThisMonth(), "money");
            Check.That(r.Core.Devices.List(r.Ben).Single().Cut, "the cut-off was lost");
            r.Core.Stop.Resume(r.Ben);
            r.Core.Jobs.Resume(r.Ben, job);
            Check.Refused(r.Ask(job, "fake.write"), "withdrawn");
            Check.Refused(r.Ask(job, "fake.write", "once"));
            Check.Refused(r.Ask(job, "fake.write", "early"), "already used");
            Check.Refused(r.Ask(job, "fake.paid", "1", 300_000), "A$0.50");
            Check.Is(ActionState.Done, r.End(r.Ask(job, "fake.paid", "1", 100_000)).State, "permission from before the snapshot");
            Check.That(r.Job() > fresh, "a job number was reused");
        }
        return $"Core refused to start; Starter used {done.Base} plus the log; jobs paused; withdrawn and spent stayed so; a one-time permission that the snapshot held as unused stayed used; cut-off kept; job numbers went on";
    }

    static string OldDatabase(string dir)
    {
        long job; var p = new Paths(dir); var old = dir + "-old.db";
        using (var r = new Rig(dir))
        {
            job = r.Job(); var g = r.Grant(job, "fake.write");
            r.Core.Recorder.Drain(TimeSpan.FromSeconds(5));
            r.Core.Records.Snapshot(); File.Copy(p.LastSnapshot, old);
            r.Core.Permissions.Withdraw(r.Ben, g);
        }
        File.Copy(old, p.Database, true); // whole and healthy, only older than the log
        try { new Rig(dir).Dispose(); throw new CheckFailed("Core started on an older database"); }
        catch (StoreDamagedException e) { Check.Is(StoreProblem.DatabaseBehindLog, e.State.Problem, "problem"); }
        var done = Recovery.Run(dir);
        using (var r = new Rig(dir))
        {
            r.Core.Stop.Resume(r.Ben); r.Core.Jobs.Resume(r.Ben, job);
            Check.Refused(r.Ask(job, "fake.write"), "withdrawn");
        }
        return $"Core refused to start; Starter brought {done.Base} up to the log; the withdrawn permission stayed withdrawn";
    }

    static string LogAlone(string dir)
    {
        long last; string numbers;
        using (var r = new Rig(dir))
        {
            var x = r.Core.Index.Register("command", "test.extra");
            r.Core.Index.Retire("test.extra");
            last = r.Job(may: "fake.write");
            r.End(r.Ask(last, "fake.write"));
            numbers = string.Join(",", r.Core.Index.All.Where(e => e.Key != "test.extra").Select(e => $"{e.Key}={e.Number}"));
        }
        var p = new Paths(dir);
        var aside = Directory.CreateDirectory(dir + "-moved").FullName;
        File.Move(p.Database, Path.Combine(aside, "core.db"));
        foreach (var s in Directory.GetFiles(p.Snapshots)) File.Move(s, Path.Combine(aside, Path.GetFileName(s)));
        Check.Throws<StoreDamagedException>(() => new Rig(dir).Dispose(), "starting empty although records existed");
        var done = Recovery.Run(dir);
        using (var r = new Rig(dir))
        {
            Check.Is(numbers, string.Join(",", r.Core.Index.All.Select(e => $"{e.Key}={e.Number}")), "index numbers");
            r.Core.Stop.Resume(r.Ben);
            Check.That(r.Core.Index.Register("command", "test.new").Number > r.Core.Index["check.snapshot"].Number + 1, "a retired number was reused");
            long n = r.Job();
            Check.That(n > last, "a job number was reused");
            Check.Refused(r.Ask(n, "fake.write"), "no permission");
            Check.Throws<JobRefusedException>(() => r.Core.Jobs.Resume(r.Ben, last), "resuming a job whose details are lost");
        }
        return $"rebuilt from {done.Base}; every index number the same; new numbers went on after the old; no permission came back";
    }

    static string BrokenLog(string dir)
    {
        var seen = new List<string>();
        foreach (var (name, edit) in new (string, Func<List<string>, List<string>>)[]
        {
            ("changed", l => { l[5] = l[5].Replace("\"k\":\"", "\"k\":\"x"); return l; }),
            ("removed", l => { l.RemoveAt(5); return l; }),
            ("cut short", l => l[..^2]),
        })
        {
            var d = Path.Combine(dir, name.Replace(' ', '-'));
            long job, grant;
            using (var r = new Rig(d)) { job = r.Job(); grant = r.Grant(job, "fake.write"); r.End(r.Ask(job, "fake.write")); }
            var p = new Paths(d);
            File.WriteAllText(p.Log, string.Concat(edit([.. File.ReadAllLines(p.Log)]).Select(l => l + "\n")));
            try { new Rig(d).Dispose(); throw new CheckFailed($"{name}: Core started"); }
            catch (StoreDamagedException e) { Check.Is(StoreProblem.LogBroken, e.State.Problem, name); seen.Add($"{name}: {e.State.Detail}"); }
            var done = Recovery.Run(d);
            Check.That(done.HistoryGap, $"{name}: the gap was not marked");
            Check.That(Directory.GetFiles(d, "action.log", SearchOption.AllDirectories).Length == 1, $"{name}: the old log was not kept");
            using (var r = new Rig(d))
            {
                Check.That(!r.Core.Health().Single(h => h.Check == "action-log").Ok, $"{name}: health says the log is fine");
                r.Core.Stop.Resume(r.Ben); r.Core.Jobs.Resume(r.Ben, job);
                Check.Refused(r.Ask(job, "fake.write"), "history is missing");
                r.Core.AcceptHistoryGap(r.Ben);
                Check.Refused(r.Ask(job, "fake.write"), "held");
                r.Core.Permissions.Release(r.Ben, grant);
                Check.Is(ActionState.Done, r.End(r.Ask(job, "fake.write")).State, $"{name}: after Ben looked");
            }
        }
        // A last line half written by a crash is not a break: nothing was sent on the strength of it.
        var t = Path.Combine(dir, "torn");
        new Rig(t).Dispose();
        File.AppendAllText(new Paths(t).Log, "abc123 half a li");
        new Rig(t).Dispose();
        Check.Is(1, Directory.GetFiles(t, "action.log.torn-*").Length, "torn piece kept");
        return string.Join("; ", seen) + "; permissions held until Ben looked; a half-written last line was set aside and Core started";
    }

    static string Device(string dir)
    {
        using var r = new Rig(dir);
        var link = new FakeLink(); var core = r.Core.Devices.Attach(link);
        var press = r.Request("core.test-button");
        ActionRequest Press() => r.Request("core.test-button");
        var pressed = Path.Combine(dir, "test-button.txt");
        int Presses() => File.Exists(pressed) ? File.ReadAllLines(pressed).Length : 0;

        var d = new FakeDevice("tablet"); var stranger = new FakeDevice("stranger");
        d.Nonce = core.Open("t").Nonce; stranger.Nonce = core.Open("s").Nonce;
        // Unpaired
        Check.Refused(core.Request("s", stranger.Request(Press())), "not identified");
        Check.Refused(core.Request("never-opened", stranger.Request(Press())));
        Check.That(core.Stop("s", stranger.Stop()) is null, "an unpaired device pressed Stop");
        Check.That(!core.Pair("s", stranger.Pair("00000000")).Ok, "paired with pairing closed");
        var code = r.Core.Devices.StartPairing(r.Ben);
        Check.That(!core.Pair("s", stranger.Pair(code == "00000000" ? "1" : "00000000")).Ok, "paired with a wrong code");
        Check.That(!core.Pair("s", stranger.Pair(code) with { DeviceName = "swapped" }).Ok, "paired with a changed message");
        var paired = core.Pair("t", d.Pair(code)); Check.That(paired.Ok, paired.Reason); d.Id = paired.DeviceId;
        Check.That(!core.Pair("s", stranger.Pair(code)).Ok, "the code worked twice");
        // Paired, not yet identified, and someone else claiming to be it
        Check.Refused(core.Request("t", d.Request(Press())), "not identified");
        Check.That(!core.Identify("s", stranger.Identify(d.Id)).Ok, "a stranger identified as the tablet");
        Check.That(core.Identify("t", d.Identify()).Ok, "the tablet could not identify");
        // Identified, but nothing granted
        Check.Refused(core.Request("t", d.Request(Press())), "no permission");
        r.Core.Permissions.Grant(r.Ben, Caller.Device(d.Id), r.Core.Index["core.test-button"], "*");
        var good = d.Request(Press());
        Check.Is(ActionState.Done, core.Request("t", good).State, "with a grant");
        Check.Refused(core.Request("t", good), "already used");
        Check.Refused(core.Request("t", d.Request(Press()) with { Action = Press() }), "not signed");
        Check.Refused(core.Request("t", d.Request(Press() with { ClaimedCaller = "ben" })), "claimed");
        Check.Is(1, Presses(), "presses so far");
        // Stop from the device; then a silent device is reported, not assumed stopped
        var stop = core.Stop("t", d.Stop());
        Check.That(stop is not null && r.Core.Stop.Stopped, "Stop from the device did not work");
        r.Core.Stop.Resume(r.Ben);
        Check.Refused(core.Request("t", d.Request(Press())), "connect again");
        link.Answers = false;
        Check.That(r.Core.Stop.All(r.Ben).Items.Any(i => i.Outcome == StopOutcome.Unreachable), "a silent device was not reported");
        r.Core.Stop.Resume(r.Ben);
        d.Nonce = core.Open("t").Nonce; d.Sequence = 0;
        Check.That(core.Identify("t", d.Identify()).Ok, "connecting again");
        Check.Is(ActionState.Done, core.Request("t", d.Request(Press())).State, "after connecting again");
        // Cut off, with the connection open
        r.Core.Devices.CutOff(r.Ben, d.Id);
        Check.Is(1, link.Cut.Count, "connections told to close");
        Check.Refused(core.Request("t", d.Request(Press())));
        Check.That(core.Stop("t", d.Stop()) is null, "a cut-off device pressed Stop");
        d.Nonce = core.Open("t2").Nonce; d.Sequence = 0;
        var back = core.Identify("t2", d.Identify());
        Check.That(!back.Ok && back.Reason.Contains("cut off"), "a cut-off device came back");
        Check.Refused(core.Request("t2", d.Request(Press())));
        r.Core.Devices.Release(r.Ben, d.Id);
        Check.That(!core.Identify("t2", d.Identify()).Ok, "release undid a cut-off");
        Check.Is(2, Presses(), "presses in total");
        return "unpaired: request, Stop and pairing refused; copied, changed and unsigned messages refused; granted request worked; cut off with the connection open: every route refused; silent device reported as unreachable";
    }

    static string Results(string dir)
    {
        using var r = new Rig(dir);
        long job = r.Job(may: ["fake.write", "fake.fail", "fake.twice", "fake.silent", "fake.paid"]);
        Check.Is(ActionState.Done, r.End(r.Ask(job, "fake.write")).State, "write");
        Check.Is(ActionState.Failed, r.End(r.Ask(job, "fake.fail")).State, "fail");
        var twice = r.End(r.Ask(job, "fake.twice"));
        Check.Is(ActionState.Unknown, twice.State, "twice"); Check.That(twice.Reason.Contains("duplicate"), twice.Reason);
        // The worker says it is done, but the destination has nothing to show for it.
        var e = r.Core.Index.Register("command", "fake.no-receipt", rights: Rights.Change);
        r.Core.Gate.Add(new(e, null, (_, _, _) => 0, TimeSpan.FromSeconds(30)));
        r.Grant(job, "fake.no-receipt");
        var claimed = r.End(r.Ask(job, "fake.no-receipt"));
        Check.Is(ActionState.Unknown, claimed.State, "reported done without a receipt"); Check.That(claimed.Reason.Contains("no receipt"), claimed.Reason);
        // A paid action whose worker is killed: money stays held until Ben settles it.
        long b = r.Job(may: "fake.paid");
        Suspend(r.Core.Jobs.Running(b)!.Process!);
        var lost = r.Ask(b, "fake.paid", "1", 400_000);
        Check.Is(ActionState.Sent, lost.State, "paid");
        r.Core.Jobs.Running(b)!.Process!.Kill();
        Check.Is(ActionState.Unknown, r.End(lost).State, "after its worker died");
        Check.Is(new Ledger.Money(0, 400_000), r.Core.MoneyThisMonth(), "money while Unknown");
        Check.That(r.Core.Gate.Settle(r.Ben, lost.ActionId, false, 0), "settling");
        Check.Is(new Ledger.Money(0, 0), r.Core.MoneyThisMonth(), "money after Ben settled it");
        return "one receipt: Done; reported failure and none: Failed; two receipts: Unknown, possible duplicate; reported done without a receipt: Unknown; worker died: Unknown and A$0.40 held until Ben settled it";
    }

    [System.Runtime.InteropServices.DllImport("ntdll")] static extern int NtSuspendProcess(nint process);
    public static void Suspend(Process p) => Check.Is(0, NtSuspendProcess(p.Handle), "suspend");

    static string BadWorker(string dir)
    {
        using var r = new Rig(dir);
        long good = r.Job(may: "fake.write"), dies = r.Job(), old = r.Job("badversion");
        r.Core.Jobs.Running(dies)!.Process!.Kill();
        Check.Soon(() => r.Core.Jobs.State(dies) == "Paused" && r.Core.Jobs.State(old) == "Paused", "not paused");
        Check.That(r.Core.Jobs.Reason(old).Contains("version 99"), r.Core.Jobs.Reason(old));
        Check.Is(ActionState.Done, r.End(r.Ask(good, "fake.write")).State, "the other job");
        Check.Is(ActionState.Done, r.Core.Gate.Submit(r.Ben, r.Request("core.test-button")).State, "Ben's button");
        r.Core.Jobs.Resume(r.Ben, dies);
        Check.That(r.Core.Jobs.Running(dies)!.Ready.Wait(5000), "could not be resumed");
        return "both jobs paused with a reason; the other job and the button kept working; the killed one could be resumed";
    }

    public static string[] RunHost(string dir, params string[] more)
    {
        var file = dir + "-check.txt";
        using var p = Process.Start(new ProcessStartInfo(Path.Combine(AppContext.BaseDirectory, "Jarvis.Host.exe"), ["--data", dir, "--check", file, .. more]) { UseShellExecute = false })!;
        Check.That(p.WaitForExit(30000), "Host did not close");
        Check.Soon(() => File.Exists(file), "Host wrote no result", 20000);
        // Host may have been started again by Starter, so wait until the records are free.
        Check.Soon(() => { try { new Paths(dir).TakeLock().Dispose(); return File.ReadAllLines(file).Length == 5; } catch (IOException) { return false; } }, "Host did not finish", 20000);
        return File.ReadAllLines(file);
    }

    static string TrayMenu(string dir)
    {
        var l = RunHost(dir, "--fake-jobs");
        Check.That(l[1].Contains("Two fake jobs are running"), l[1]);
        Check.That(l[2].Contains("Test button worked"), l[2]);
        Check.That(l[3].Contains("Stopped: 2.") && l[3].Contains("Still running: 0."), l[3]);
        Check.That(l[4].Contains("running again"), l[4]);
        return string.Join(" | ", l);
    }

    static string HostThroughStarter(string dir)
    {
        long job;
        using (var r = new Rig(dir)) job = r.Job();
        Damage(new Paths(dir).Database);
        var l = RunHost(dir);
        Check.That(l[1].Contains("Jobs are paused"), l[1]);
        Check.That(l[2].Contains("Test button worked"), l[2]);
        Check.That(File.ReadAllText(Path.Combine(dir, "starter.txt")).Contains("Changed = True"), "Starter did not run");
        return $"{l[1]} {l[2]}";
    }
}
