using System.Collections.Concurrent;
using System.Diagnostics;
using System.Text.Json;
using Jarvis.Contracts;
using Jarvis.Records;

namespace Jarvis.Core;

public sealed record CoreOptions(string DataDir, string WorkerPath)
{
    public Func<DateTimeOffset> Clock { get; init; } = () => DateTimeOffset.Now;
    /// <summary>Told when named points are reached. For measuring and for the crash tests.</summary>
    public Action<string>? Probe { get; init; }
    /// <summary>The screen program. Null when there is none, as in most tests.</summary>
    public string? ScreenPath { get; init; }
    /// <summary>Only for the tests: keeps the window off Ben's desktop and lets the test press its buttons.</summary>
    public string[] ScreenArguments { get; init; } = [];
    /// <summary>Only for the tests, which must not use another drive.</summary>
    public bool SecondOnSameDrive { get; init; }
    /// <summary>A start in a separate place to try out a backup: no snapshots, no backups, no heartbeat.</summary>
    internal bool Trial { get; init; }
}

/// <summary>Writes what Stop and other urgent paths leave behind, in order, trying again while the database is busy.</summary>
sealed class Recorder
{
    readonly BlockingCollection<Action> _work = [];
    readonly RecordStore _records;
    readonly Thread _thread;
    int _waiting;
    public Exception? LastFault { get; private set; }

    public Recorder(RecordStore records)
    {
        _records = records;
        _thread = new(() => { foreach (var w in _work.GetConsumingEnumerable()) { w(); Interlocked.Decrement(ref _waiting); } }) { IsBackground = true, Name = "recorder" };
        _thread.Start();
    }
    public void Add(Action<Tx> write) => Do(() =>
    {
        while (true)
            try { _records.Write(true, write); return; }
            catch (Exception e) when (e is SqliteException or IOException) { LastFault = e; Thread.Sleep(100); }
    });
    public void Do(Action work) { Interlocked.Increment(ref _waiting); try { _work.Add(work); } catch (InvalidOperationException) { } }
    public bool Drain(TimeSpan max) { var t = Stopwatch.StartNew(); while (Volatile.Read(ref _waiting) > 0) { if (t.Elapsed > max) return false; Thread.Sleep(5); } return true; }
    public void Close() { _work.CompleteAdding(); _thread.Join(10000); }
}

/// <summary>Stands in for the outside world: one small file per effect, so a second effect always shows.</summary>
public sealed class FakeDestination(string folder)
{
    public string Folder { get; } = folder;
    public int Count(string attempt) => Directory.Exists(Folder) ? Directory.GetFiles(Folder, $"{attempt}-*.txt").Length : 0;
    internal int Matching(string attempt, string target, string inputs) =>
        Directory.Exists(Folder) ? Directory.GetFiles(Folder, $"{attempt}-*.txt").Count(f => File.ReadAllText(f) == target + "\n" + inputs) : 0;
}

/// <summary>Something only the program around Core can do: "quit", or "restore" with the folder of an unpacked backup.</summary>
public sealed record HostRequest(string What, string? Folder = null);

public sealed record HealthLine(long Number, string Check, bool Ok, string Detail);

public sealed class JarvisCore : IDisposable
{
    public CoreOptions Options { get; }
    public Paths Paths { get; }
    public Door Door { get; }
    public Index Index { get; }
    public Permissions Permissions { get; }
    public Gate Gate { get; }
    public Jobs Jobs { get; }
    public Stop Stop { get; }
    public Devices Devices { get; }
    public Backups Backups { get; }
    public Items Items { get; }
    public Screen Screen { get; }
    internal Upkeep? Upkeep { get; }
    /// <summary>Set by the host. True when it will do it.</summary>
    public Func<HostRequest, bool>? Host { get; set; }
    internal bool AskHost(HostRequest r) => Host?.Invoke(r) ?? false;
    public FakeDestination Destination { get; }
    public double StartMilliseconds { get; }
    /// <summary>The last run did not close properly.</summary>
    public bool WasUnclean { get; }
    internal RecordStore Records { get; }
    internal Recorder Recorder { get; }
    internal Dictionary<string, long> WorkerCommands { get; } = [];
    internal DateTimeOffset Now => Options.Clock();
    readonly FileStream _lock;
    readonly ConcurrentQueue<string> _notices = new();
    /// <summary>Something Ben should be told. The tray shows it; what happened is in the records either way.</summary>
    readonly ConcurrentQueue<(DateTimeOffset At, string Text)> _recent = new();
    internal IEnumerable<(DateTimeOffset At, string Text)> RecentNotices => _recent;
    internal void Notice(string text) { _recent.Enqueue((Now, text)); while (_recent.Count > 10) _recent.TryDequeue(out _); if (_notices.Count < 20) _notices.Enqueue(text); }
    public string? NextNotice() => _notices.TryDequeue(out var n) ? n : null;
    readonly Timer? _heartbeat, _daily, _backups;
    internal IReadOnlyList<HealthLine> LastHealth { get; private set; } = [];
    DateTimeOffset _beat;
    bool _closed;

    /// <summary>Throws <see cref="StoreDamagedException"/> when the records need the Starter.</summary>
    public JarvisCore(CoreOptions options)
    {
        var clock = Stopwatch.StartNew();
        Options = options;
        Paths = new(options.DataDir);
        _lock = Paths.TakeLock();
        try
        {
            var notDone = options.Trial ? null : Backups.BeforeUpdate(Paths, options, Program);
            Records = RecordStore.Open(Paths, options.Clock);                                       // (1) program and database
            Recorder = new(Records);
            Door = new(options.Clock);
            Stop = new(this); Gate = new(this); Jobs = new(this); Devices = new(this);
            Index = new(Records);
            Permissions = new(Records, Door, options.Clock, () => Stop.Counter);
            Backups = new(this); Items = new(this); Screen = new(this);
            if (notDone is not null) Notice(notDone);
            Destination = new(Path.Combine(Paths.Dir, "fake-destination"));
            WasUnclean = Records.Write(true, tx => CleanUp(tx));                                     // (2) Stop counter; (4) unfinished work
            RegisterCommands();                                                                     // (3) direct command handlers
        }
        catch { Recorder?.Close(); Records?.Dispose(); _lock.Dispose(); throw; }
        StartMilliseconds = clock.Elapsed.TotalMilliseconds;
        if (options.Trial) return;
        // On a thread of its own: Resume and closing wait for the recorder, so nothing slow may be on it.
        Upkeep = new();
        Upkeep.Do(TrySnapshot);
        Upkeep.Do(Backups.Tick);
        _heartbeat = new(_ => Beat(), null, 0, 30_000);
        _daily = new(_ => Upkeep.Do(TrySnapshot), null, TimeSpan.FromDays(1), TimeSpan.FromDays(1));
        _backups = new(_ => { if (Upkeep.Idle) Upkeep.Do(Backups.Tick); }, null, TimeSpan.FromMinutes(5), TimeSpan.FromMinutes(5));
    }

    static string Program => typeof(JarvisCore).Assembly.GetName().Version!.ToString();

    /// <summary>Nothing left over from the last run is sent. Anything that might have gone out is Unknown.</summary>
    bool CleanUp(Tx tx)
    {
        bool unclean = RecordStore.Marker(tx.Db, "clean") == "0";
        if (unclean)
        {
            tx.Log("unclean-end");
            tx.Db.Run("UPDATE \"grant\" SET held=1 WHERE subject IN (SELECT caller FROM action WHERE state IN ('Allowed','Sent','Unknown')) AND subject<>'ben'");
            tx.Db.Run("UPDATE device SET held=1");
            tx.Db.Run("UPDATE schedule SET paused=1");
        }
        Stop.Load(tx, unclean);
        foreach (var r in tx.Db.All("SELECT id FROM action WHERE state IN ('Allowed','Sent')")) Core.Gate.Move(tx, r.L("id"), ActionState.Unknown, "JARVIS ended before the result was known");
        Core.Stop.CloseActions(tx, "SELECT id FROM action WHERE state IN ('Requested','WaitingForBen')", "JARVIS restarted");
        foreach (var r in tx.Db.All("SELECT id FROM job WHERE state='Running'")) Core.Jobs.SetState(tx, r.L("id"), "Paused", "JARVIS restarted");
        RecordStore.SetMarker(tx.Db, "clean", "0");
        RecordStore.SetMarker(tx.Db, "program", Program);
        return unclean;
    }

    void RegisterCommands()
    {
        var pressed = Path.Combine(Paths.Dir, "test-button.txt");
        Gate.Add(new(Index.Register("command", "core.test-button", rights: Rights.Change, benButton: true),
            call => { File.AppendAllText(pressed, $"{call.Attempt} {DateTime.Now:s}\n"); return true; },
            (attempt, _, _) => File.ReadLines(pressed).Count(l => l.StartsWith(attempt)), TimeSpan.FromSeconds(5)));
        // Numbered like everything else, but they have their own path and never wait at the Gate.
        foreach (var name in (string[])["core.stop-all", "core.stop-job", "core.resume", "core.quit", .. Screen.Commands.Select(c => c.Key).Where(k => k != "core.test-button")]) Index.Register("command", name, rule: Rule.BenOnly, rights: Rights.Change);
        foreach (var name in (string[])["test-button", "stop-all", "resume", "quit", "open-screen"]) Index.Register("control", $"tray.{name}");
        foreach (var name in (string[])["database", "action-log", "stop", "workers", "snapshot", "backup", "second-copy"]) Index.Register("check", $"check.{name}");

        var addon = Index.Register("addon", "addon.fake-worker");
        Records.Write(true, tx => tx.Db.Run("INSERT INTO addon(number,version,state) VALUES(?1,'1','Ready') ON CONFLICT(number) DO UPDATE SET version='1', state='Ready'", addon.Number));
        Worker("fake.write", Rule.Free, Rights.Change);                       // makes one receipt
        Worker("fake.ask", Rule.Ask, Rights.Change);                          // the same, but needs Ben's yes each time
        Worker("fake.paid", Rule.Free, Rights.Change | Rights.Spend);         // the same, with a pretend price
        Worker("fake.fail", Rule.Free, Rights.Change);                        // reports failure and makes no receipt
        Worker("fake.silent", Rule.Free, Rights.Change);                      // makes a receipt and never reports
        Worker("fake.twice", Rule.Free, Rights.Change);                       // makes two receipts, like a duplicate

        void Worker(string key, Rule rule, Rights rights)
        {
            var e = Index.Register("command", key, rule: rule, rights: rights);
            Gate.Add(new(e, null, Destination.Matching, TimeSpan.FromSeconds(30)));
            WorkerCommands[key] = e.Number;
        }
    }

    public Ledger.Money MoneyThisMonth() => Records.Read(false, db => Ledger.Month(db, Now.ToLocalTime().ToString("yyyy-MM")));

    /// <summary>Ben has looked after part of the history was lost. Held permissions and devices are still released one by one.</summary>
    /// <returns>What Ben has to know about the money.</returns>
    public string AcceptHistoryGap(Connection ben)
    {
        Door.RequireBen(ben);
        Records.Write(true, tx => { RecordStore.SetMarker(tx.Db, "history_gap", "0"); RecordStore.SetMarker(tx.Db, "unknown_entries", ""); tx.Log("gap-accepted"); });
        var note = MoneyNote();
        if (note != "") Notice(note);
        return note;
    }

    /// <summary>Not empty while this month's money may be higher than counted, because part of the history was lost.</summary>
    public string MoneyNote() => Records.Read(false, MoneyNote);
    string MoneyNote(Db db) => RecordStore.Marker(db, "history_gap") == "1" || RecordStore.Marker(db, "uncounted") == Now.ToLocalTime().ToString("yyyy-MM")
        ? "Part of the history was lost. Money spent in that part may not be counted, so the real total can be higher."
          + (RecordStore.Marker(db, "unknown_entries") is { Length: > 0 } u ? $" The log has entries this program does not know: {u}." : "") : "";

    string _snapshotFault = "";
    void TrySnapshot()
    {
        Options.Probe?.Invoke("snapshot");
        try { Records.Snapshot(); _snapshotFault = ""; }
        catch (Exception e) when (e is SqliteException or IOException or InvalidDataException or UnauthorizedAccessException) { _snapshotFault = e.Message; }
    }

    /// <summary>Checks the records on the disk, not only that Core is alive.</summary>
    public List<HealthLine> Health()
    {
        var log = ActionLog.Check(Paths.Log); // read beside the writer, so a long log never holds up a button
        var whole = Records.QuickCheck(); // takes longer as the records grow, so it does not hold them
        if (whole == "ok" && Records.NumbersFault + Records.DeletionsFault is { Length: > 0 } files) whole = files;
        var (gap, money) = Records.Read(false, db => (RecordStore.Marker(db, "history_gap") == "1", MoneyNote(db)));
        var live = Jobs.Live.Count(j => !j.Cancelled);
        var leftover = Jobs.Live.Count(j => j.Cancelled && j.Object.Active > 0);
        var b = Backups.State;
        HealthLine Line(string check, bool ok, string detail) => new(Index[$"check.{check}"].Number, check, ok, detail);
        return
        [
            Line("database", whole == "ok", whole),
            Line("action-log", log.Problem is null && !gap, log.Problem ?? $"{(gap ? "part of the history is missing" : $"{log.LastN} entries, chain whole")}{(money == "" ? "" : ". " + money)}"),
            Line("stop", Stop.SaveFault == "", $"{(Stop.SaveFault == "" ? "" : Stop.SaveFault + "; ")}counter {Stop.Counter}, {(Stop.Stopped ? "stopped" : Stop.JobsPaused ? "jobs paused" : "running")}"),
            Line("workers", leftover == 0, $"{live} running, {leftover} stopped but still there"),
            Line("snapshot", _snapshotFault == "" && File.Exists(Paths.LastSnapshot), _snapshotFault),
            Line("backup", b.HasKey && b.Fault == "" && b.Latest is not null, !b.HasKey ? "no passphrase is set yet, so no backup is made" : b.Fault != "" ? b.Fault : b.Latest is { } l ? $"last one {l.At.ToLocalTime():d MMMM HH:mm}. {b.Note}".TrimEnd() : $"none yet. {b.Note}".TrimEnd()),
            Line("second-copy", b.Second is not null && b.SecondFault == "" && b.SecondLatest?.Id == b.Latest?.Id,
                b.Second is null ? "no other drive is chosen yet" : b.SecondFault != "" ? b.SecondFault : b.SecondLatest is { } s ? $"{b.Second}, last one {s.At.ToLocalTime():d MMMM HH:mm}{(s.Id == b.Latest?.Id ? "" : ", behind")}" : $"{b.Second}, none yet"),
        ];
    }

    internal IReadOnlyList<HealthLine> CheckHealth() => LastHealth = Health();

    void Beat()
    {
        try
        {
            _beat = Now;
            CheckHealth();
            var temp = Path.Combine(Paths.Dir, "health.json.new");
            File.WriteAllText(temp, JsonSerializer.Serialize(new { at = _beat, checks = LastHealth }));
            File.Move(temp, Path.Combine(Paths.Dir, "health.json"), true);
        }
        catch (Exception e) when (e is IOException or SqliteException or UnauthorizedAccessException or ObjectDisposedException) { }
    }

    /// <summary>A proper close: jobs pause, their workers end, and a snapshot is kept.</summary>
    public void Dispose()
    {
        if (_closed) return;
        _closed = true;
        Screen.Close();
        foreach (var j in Jobs.Live) j.End();
        _daily?.Dispose(); _backups?.Dispose();
        Upkeep?.Close(Records.InterruptCopy);
        using (var beaten = new ManualResetEvent(false)) if (_heartbeat?.Dispose(beaten) == true) beaten.WaitOne(10_000); // a health check may still be reading the records
        foreach (var g in Gate.InFlight) Gate.GiveUp(g, "JARVIS closed before the result was known");
        Recorder.Add(tx =>
        {
            foreach (var r in tx.Db.All("SELECT id FROM job WHERE state='Running'")) Core.Jobs.SetState(tx, r.L("id"), "Paused", "JARVIS closed");
            Core.Stop.CloseActions(tx, "SELECT id FROM action WHERE state IN ('Requested','WaitingForBen','Allowed','Sent')", "JARVIS closed");
            RecordStore.SetMarker(tx.Db, "clean", "1");
        });
        Recorder.Close();
        if (!Options.Trial) TrySnapshot(); // everything is recorded by now, so taking long here is no harm
        Stop.Close();
        Jobs.Dispose();
        Records.Dispose();
        _lock.Dispose();
    }
}
