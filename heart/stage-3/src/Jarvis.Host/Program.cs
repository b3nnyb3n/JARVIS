using System.Collections.Concurrent;
using System.Diagnostics;
using Jarvis.Contracts;
using Jarvis.Core;
using Jarvis.Records;

namespace Jarvis.Host;

static class Program
{
    [STAThread]
    static int Main(string[] args)
    {
        string? Value(string name) => Array.IndexOf(args, name) is >= 0 and var i && i + 1 < args.Length ? args[i + 1] : null;
        // A folder given without --data must not be passed over: JARVIS would then work on Ben's own records instead.
        if (args.Length > 0 && !args[0].StartsWith("--")) return 2;
        var data = Value("--data") ?? FindData();
        if (data is null) { MessageBox.Show("JARVIS cannot find its folder. Start it with RUN-HEART.cmd.", "JARVIS"); return 2; }
        data = Path.GetFullPath(data);
        ApplicationConfiguration.Initialize();
        var press = new Press();
        bool afterStarter = args.Contains("--from-starter");
        int Tell(string text, int code)
        {
            if (Value("--check") is { } file) File.WriteAllText(file, text); // a test: nobody is there to close a window
            else MessageBox.Show(text, "JARVIS");
            return code;
        }
        JarvisCore core;
        try { core = new JarvisCore(new(data, Path.Combine(AppContext.BaseDirectory, "Jarvis.FakeWorker.exe")) { Probe = press.Reached, ScreenPath = Path.Combine(AppContext.BaseDirectory, "Jarvis.Screen.exe") }); }
        catch (RecordsInUseException) { return Tell("JARVIS is already running. Look for its icon near the clock.", 3); }
        catch (StoreDamagedException e) when (e.State.Problem == StoreProblem.NewerLayout)
        { return Tell("These records were made by a newer JARVIS. Start that version. Nothing was changed.", 1); }
        catch (Exception e) when (afterStarter)
        { return Tell($"JARVIS could not start, also after Starter checked the records. Your records were not deleted. Close other programs that may use the JARVIS folder and try again.\n\n{e.Message}", 1); }
        catch (Exception) // damaged, busy, or not accessible: Starter finds out which, and restores only what is damaged
        {
            var starter = new ProcessStartInfo(Path.Combine(AppContext.BaseDirectory, "Jarvis.Starter.exe")) { UseShellExecute = false };
            starter.ArgumentList.Add(data);
            foreach (var a in args.Where((a, i) => a != "--data" && (i == 0 || args[i - 1] != "--data"))) starter.ArgumentList.Add(a);
            try { Process.Start(starter); return 0; }
            catch (System.ComponentModel.Win32Exception e) { return Tell($"JARVIS could not start, and Starter could not be started either.\n\n{e.Message}", 1); }
        }

        string? restore;
        using (core)
        using (var tray = new Tray(core, press, args.Contains("--fake-jobs"), Value("--check")))
        {
            if (Value("--say") is { } said) tray.Tell(said);
            if (args.Contains("--open-screen")) tray.OpenScreen();
            Application.Run(tray);
            restore = tray.Restore;
        }
        if (restore is null) return 0;
        // Core is closed now, so Starter can swap the records. It starts JARVIS again, also when the restore did not work.
        var swap = new ProcessStartInfo(Path.Combine(AppContext.BaseDirectory, "Jarvis.Starter.exe"), [data, "--restore", restore, "--open-screen"]) { UseShellExecute = false };
        try { Process.Start(swap); return 0; }
        catch (System.ComponentModel.Win32Exception e) { return Tell($"Starter could not be started, so nothing was restored. Your records are unchanged. Start JARVIS again.\n\n{e.Message}", 1); }
    }

    static string? FindData()
    {
        for (var d = new DirectoryInfo(AppContext.BaseDirectory); d is not null; d = d.Parent)
            if (File.Exists(Path.Combine(d.FullName, "Jarvis.slnx"))) return Path.Combine(d.FullName, "data");
        return null;
    }
}

/// <summary>Measures from the press to the moment the command's own code starts.</summary>
sealed class Press
{
    long _at; public double StartedAfter { get; private set; }
    public void Down() => _at = Stopwatch.GetTimestamp();
    public void Reached(string point) { if (point == "handler-start") StartedAfter = Stopwatch.GetElapsedTime(_at).TotalMilliseconds; }
}

/// <summary>
/// The window thread only shows things and passes presses on; it never waits. Stop all gets a thread of its own for each press,
/// so it does not wait for another button, the database or a worker. The other buttons run one after the other on one thread.
/// </summary>
sealed class Tray : ApplicationContext
{
    readonly JarvisCore _core; readonly Press _press; readonly Connection _ben; readonly NotifyIcon _icon;
    readonly ToolStripMenuItem _status = new("") { Enabled = false };
    readonly List<ToolStripMenuItem> _items = [];
    readonly System.Windows.Forms.Timer _tick = new() { Interval = 1000 };
    readonly Control _ui = new();
    readonly BlockingCollection<Action> _work = [];
    /// <summary>The last press, done once its message was shown.</summary>
    Task _running = Task.CompletedTask;
    string _last = "";
    /// <summary>The unpacked backup Ben chose to go back to, once the tray has closed for it.</summary>
    public string? Restore { get; private set; }
    /// <summary>No balloons, for tests that press a button a hundred times.</summary>
    internal bool Quiet { get; set; }

    public Tray(JarvisCore core, Press press, bool fakeJobs, string? check)
    {
        (_core, _press) = (core, press);
        _ben = core.Door.OpenTray();
        _ = _ui.Handle;
        new Thread(() => { foreach (var w in _work.GetConsumingEnumerable()) w(); }) { IsBackground = true, Name = "buttons" }.Start();
        var menu = new ContextMenuStrip();
        menu.Items.Add(_status);
        // What was true at the moment of the press is noted on the window thread; the work itself is done elsewhere.
        Item("open-screen", "Open screen", OpenScreen);
        menu.Items.Add(new ToolStripSeparator());
        Item("test-button", "Test button", () => { var r = TestRequest(); Run(() => TestButton(r)); });
        Item("stop-all", "Stop all", () => Run(StopAll, ownThread: true));
        Item("resume", "Resume", () => { long seen = _core.Stop.Counter; Run(() => Resume(seen)); });
        Item("quit", "Quit", ExitThread);
        _icon = new NotifyIcon { Icon = SystemIcons.Shield, ContextMenuStrip = menu, Visible = true };
        _icon.DoubleClick += (_, _) => OpenScreen();
        core.Host = r =>
        {
            try { _ui.BeginInvoke(() => { if (r.What == "restore") Restore = r.Folder; ExitThread(); }); return true; }
            catch (InvalidOperationException) { return false; }
        };
        menu.Opening += (_, _) => Refresh();
        _tick.Tick += (_, _) => { Refresh(); if (_core.NextNotice() is { } n) Say(n); };
        _tick.Start();
        Refresh();
        Run(() => $"{(fakeJobs ? StartFakeJobs() : core.Stop.Stopped ? "JARVIS is stopped. Press Resume." : core.Stop.JobsPaused ? "JARVIS is ready. Jobs are paused until you press Resume." : "JARVIS is ready.")} {core.MoneyNote()}".TrimEnd());
        if (check is not null) _ui.BeginInvoke(() => Check(check));

        void Item(string key, string text, Action press)
        {
            var i = new ToolStripMenuItem($"{text}  ({core.Index[$"tray.{key}"].Number})");
            i.Click += (_, _) => press();
            menu.Items.Add(i); _items.Add(i);
        }
    }

    public void OpenScreen() => Run(() => _core.Screen.Open(_ben), ownThread: true);
    public void Tell(string text) => Run(() => text);

    void Run(Func<string> act, bool ownThread = false)
    {
        var done = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        _running = done.Task;
        if (ownThread) new Thread(Do) { IsBackground = true, Name = "stop", Priority = ThreadPriority.Highest }.Start();
        else _work.Add(Do);

        void Do()
        {
            string text;
            try { text = act(); } catch (Exception e) { text = $"That did not work: {e.Message}"; }
            try { _ui.BeginInvoke(() => { Say(text); done.SetResult(); }); } catch (InvalidOperationException) { } // the tray has closed
        }
    }

    ActionRequest TestRequest()
    {
        _press.Down();
        var cmd = _core.Index["core.test-button"];
        return new() { RequestNo = Guid.NewGuid().ToString("N"), Command = cmd.Number, EffectVersion = cmd.EffectVersion, StopSeen = _core.Stop.Counter };
    }

    string TestButton(ActionRequest request)
    {
        var r = _core.Gate.Submit(_ben, request);
        return r.State == ActionState.Done ? $"Test button worked. Started in {_press.StartedAfter:0} ms." : $"Test button: {r.State}. {r.Reason}";
    }

    string StopAll()
    {
        var r = _core.Stop.All(_ben);
        string Of(StopOutcome o) => $"{r.Items.Count(i => i.Outcome == o)}";
        return $"Stop took {r.Milliseconds:0} ms. Stopped: {Of(StopOutcome.Stopped)}. Already sent: {Of(StopOutcome.AlreadySent)}. Still running: {Of(StopOutcome.StillRunning)}. Not reachable: {Of(StopOutcome.Unreachable)}.";
    }

    string Resume(long seen) { _core.Stop.Resume(_ben, seen); return "JARVIS is running again. Stopped jobs stay stopped."; }

    string StartFakeJobs()
    {
        if (_core.Stop.Stopped || _core.Stop.JobsPaused) return "Fake jobs were not started: press Resume, then Quit, then start again.";
        foreach (var name in (string[])["Fake job A", "Fake job B"])
        {
            long id = _core.Jobs.Start(_ben, new(name, "loop:2000:fake.write") { Unattended = false });
            _core.Permissions.Grant(_ben, Caller.Job(id), _core.Index["fake.write"], "pretend");
        }
        return "JARVIS is ready. Two fake jobs are running.";
    }

    void Refresh()
    {
        int jobs = _core.Jobs.Live.Count(j => !j.Cancelled);
        var state = _core.Stop.Stopped ? "stopped" : _core.Stop.JobsPaused ? "jobs paused" : "running";
        _status.Text = $"JARVIS: {state}, {jobs} job{(jobs == 1 ? "" : "s")}";
        _icon.Text = _status.Text;
    }

    void Say(string text) { Refresh(); _last = text; if (!Quiet) _icon.ShowBalloonTip(4000, "JARVIS", text, ToolTipIcon.None); }

    /// <summary>Presses each menu item by program and writes what happened. Used by the tests; the mouse itself is not covered.</summary>
    async void Check(string file)
    {
        await _running;
        var lines = new List<string> { $"core start ms={_core.StartMilliseconds:0}", $"after start: {_last}" };
        await Task.Delay(500);
        foreach (var i in _items.Where(i => !i.Text!.StartsWith("Open screen")).SkipLast(1)) { i.PerformClick(); await _running; lines.Add($"{i.Text}: {_last}"); }
        File.WriteAllLines(file, lines);
        _items[^1].PerformClick();
    }

    protected override void ExitThreadCore() { _work.CompleteAdding(); _tick.Dispose(); _icon.Visible = false; _icon.Dispose(); base.ExitThreadCore(); }
}
