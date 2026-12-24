using System.Diagnostics;
using System.Text.Json;
using Jarvis.Contracts;
using Jarvis.Records;

namespace Jarvis.Core;

/// <summary>
/// Stop has its own path. It sets flags in memory, ends processes and tells devices first; the database and the log
/// are written afterwards by another thread. A small file of its own keeps the counter if that never gets to run.
/// </summary>
public sealed class Stop
{
    sealed record Saved(long Counter, bool Stopped, long[] Jobs);

    readonly JarvisCore _core;
    readonly object _m = new(), _file = new();
    readonly HashSet<long> _stoppedJobs = [];
    CancellationTokenSource _cancel = new();
    long _counter; volatile bool _stopped, _jobsPaused;

    public long Counter => Interlocked.Read(ref _counter);
    public bool Stopped => _stopped;
    /// <summary>After an unclean end or a restore: Ben's buttons work, jobs wait for Resume.</summary>
    public bool JobsPaused => _jobsPaused;
    internal CancellationToken Token => _cancel.Token;
    internal bool IsStopped(long[] family) { lock (_m) return family.Any(_stoppedJobs.Contains); }

    internal Stop(JarvisCore core) => _core = core;

    /// <summary>Takes the more cautious of what the database and the Stop file say.</summary>
    internal void Load(Tx tx, bool unclean)
    {
        var row = tx.Db.One("SELECT * FROM stop_state")!;
        var (counter, stopped, jobs) = (row.L("counter"), row.B("stopped"), Array.Empty<long>());
        if (File.Exists(_core.Paths.StopFile))
            try
            {
                var s = JsonSerializer.Deserialize<Saved>(File.ReadAllText(_core.Paths.StopFile))!;
                (counter, stopped, jobs) = (Math.Max(counter, s.Counter), stopped || s.Stopped, s.Jobs ?? []);
            }
            catch (Exception e) when (e is JsonException or IOException or UnauthorizedAccessException or NullReferenceException) { stopped = true; }
        if (unclean) { counter++; RecordStore.SetMarker(tx.Db, "jobs_paused", "1"); }
        foreach (var j in jobs) Jobs.SetState(tx, j, "Stopped", "stopped before JARVIS closed");
        if (counter != row.L("counter") || stopped != row.B("stopped"))
        {
            tx.Db.Run("UPDATE stop_state SET counter=?1, stopped=?2", counter, stopped);
            tx.Log(stopped ? "stop" : "resume", ("counter", counter));
        }
        _counter = counter; _stopped = stopped;
        _jobsPaused = RecordStore.Marker(tx.Db, "jobs_paused") == "1";
    }

    void MayStop(Connection c)
    {
        if (c is null || c.Closed || c.Kind == ConnectionKind.Worker) throw new NotBenException();
    }

    /// <summary>Stop all, from the tray or an identified device. Milliseconds is the time until Windows counted no process left.</summary>
    public StopReport All(Connection from)
    {
        MayStop(from);
        var clock = Stopwatch.StartNew();
        long counter;
        lock (_m) { _stopped = true; counter = Interlocked.Increment(ref _counter); }
        var jobs = _core.Jobs.Live.Where(r => r.Object.Active > 0).ToList();
        foreach (var j in jobs) j.End();
        _cancel.Cancel();
        var sent = _core.Gate.InFlight;
        var devices = _core.Devices.TellStop(counter);
        var saved = Task.Run(Save);

        var items = Wait(jobs, clock, out var took);
        items.AddRange(sent.Select(g => new StopItem($"action {g.Action}", StopOutcome.AlreadySent)));
        foreach (var (name, answer) in devices)
        {
            bool ok = false;
            try { ok = answer.Wait(TimeSpan.FromMilliseconds(500)) && answer.Result; } catch (AggregateException) { }
            items.Add(new(name, ok ? StopOutcome.Stopped : StopOutcome.Unreachable));
        }
        foreach (var g in sent) _core.Gate.Forget(g);
        _core.Recorder.Add(tx =>
        {
            // A Resume that crosses this sees the higher counter and does nothing.
            tx.Db.Run("UPDATE stop_state SET counter=MAX(counter,?1), stopped=1", counter);
            tx.Db.Run("UPDATE schedule SET paused=1");
            tx.Log("stop", ("counter", counter), ("by", from.Who));
            foreach (var r in tx.Db.All("SELECT id FROM job WHERE state IN ('Running','Paused')")) Jobs.SetState(tx, r.L("id"), "Stopped", "Stop all");
            foreach (var j in jobs) Jobs.SetState(tx, j.Id, "Stopped", "Stop all");
            CloseActions(tx, "SELECT id FROM action WHERE state IN ('Requested','WaitingForBen','Allowed','Sent')", "Stop all");
        });
        saved.Wait(200);
        return new(counter, took, items);
    }

    /// <summary>Stops one job and its helper jobs. Everything else carries on.</summary>
    public StopReport Job(Connection from, long job)
    {
        MayStop(from);
        var clock = Stopwatch.StartNew();
        lock (_m) _stoppedJobs.Add(job);
        var jobs = _core.Jobs.Live.Where(r => r.Family.Contains(job) && r.Object.Active > 0).ToList();
        foreach (var j in jobs) j.End();
        var sent = _core.Gate.InFlight.Where(g => jobs.Any(j => g.Caller == Caller.Job(j.Id))).ToList();
        var saved = Task.Run(Save);
        var items = Wait(jobs, clock, out var took);
        items.AddRange(sent.Select(g => new StopItem($"action {g.Action}", StopOutcome.AlreadySent)));
        foreach (var g in sent) _core.Gate.Forget(g);
        _core.Recorder.Add(tx =>
        {
            const string family = "WITH RECURSIVE down(id) AS (SELECT ?1 UNION SELECT j.id FROM job j JOIN down ON j.parent=down.id) ";
            foreach (var r in tx.Db.All(family + "SELECT id FROM down", job)) Jobs.SetState(tx, r.L("id"), "Stopped", "stopped");
            CloseActions(tx, family + "SELECT id FROM action WHERE job IN (SELECT id FROM down) AND state IN ('Requested','WaitingForBen','Allowed','Sent')", "job stopped", job);
        });
        saved.Wait(200);
        return new(Counter, took, items);
    }

    static List<StopItem> Wait(List<JobRuntime> jobs, Stopwatch clock, out double took)
    {
        while (jobs.Any(j => j.Object.Active > 0) && clock.ElapsedMilliseconds < 1000) Thread.Sleep(2);
        took = clock.Elapsed.TotalMilliseconds;
        return [.. jobs.Select(j => new StopItem($"job {j.Id}", j.Object.Active == 0 ? StopOutcome.Stopped : StopOutcome.StillRunning))];
    }

    /// <summary>What was only waiting is cancelled. What may have gone out is Unknown.</summary>
    internal static void CloseActions(Tx tx, string select, string why, params object?[] values)
    {
        foreach (var r in tx.Db.All(select, values))
            if (tx.Db.One("SELECT state FROM action WHERE id=?1", r.L("id"))!.S("state") == nameof(ActionState.Sent)) Gate.Move(tx, r.L("id"), ActionState.Unknown, why);
            else Gate.Move(tx, r.L("id"), ActionState.Cancelled, why);
    }

    /// <summary>Why stop.json is not up to date, or empty. The database records a Stop as well.</summary>
    public string SaveFault { get; private set; } = "";
    volatile bool _closed; int _retrying;

    /// <summary>Never throws: by now everything has been stopped, and a file in use does not change that. It is tried again until it works.</summary>
    void Save()
    {
        if (TrySave()) return;
        _core.Notice("stop.json is in use by another program. JARVIS keeps trying to write it.");
        Retry();
    }

    bool TrySave()
    {
        lock (_file)
        {
            if (_closed) return true;
            Saved now;
            lock (_m) now = new(_counter, _stopped, [.. _stoppedJobs]);
            try { SafeFile.Replace(_core.Paths.StopFile, JsonSerializer.Serialize(now)); SaveFault = ""; return true; }
            catch (Exception e) when (e is IOException or UnauthorizedAccessException) { SaveFault = $"stop.json could not be written: {e.Message}"; return false; }
        }
    }

    void Retry()
    {
        if (Interlocked.Exchange(ref _retrying, 1) == 1) return;
        new Thread(() =>
        {
            do { Thread.Sleep(200); } while (!TrySave());
            Volatile.Write(ref _retrying, 0);
            if (SaveFault != "") Retry(); // a Stop in this very moment failed and found this still busy
        }) { IsBackground = true, Name = "stop file" }.Start();
    }

    /// <summary>Last try at closing. After it nothing here writes any more, because the next JARVIS may already be starting.</summary>
    internal void Close()
    {
        if (SaveFault != "") TrySave();
        lock (_file) _closed = true;
    }

    /// <summary>Ben's explicit go-ahead. Stopped jobs stay stopped and old passes stay void.</summary>
    /// <param name="seen">The Stop counter when Ben pressed Resume. If Stop was pressed after that, this older press does nothing.</param>
    public void Resume(Connection ben, long? seen = null)
    {
        _core.Door.RequireBen(ben);
        if (seen is { } s && s != Counter) throw new InvalidOperationException("Stop was pressed after this Resume, so it was not carried out");
        if (!_core.Recorder.Drain(TimeSpan.FromSeconds(10))) throw new InvalidOperationException("the last Stop is still being recorded");
        long counter = seen ?? Counter;
        const string crossed = "Stop was pressed after this Resume, so it was not carried out";
        _core.Records.Write(true, tx =>
        {
            // Both the memory and the records are asked: a Stop is in one of them before this, or writes its own record after this.
            if (Counter != counter || tx.Db.Run("UPDATE stop_state SET stopped=0 WHERE counter<=?1", counter) == 0) throw new InvalidOperationException(crossed);
            RecordStore.SetMarker(tx.Db, "jobs_paused", "0");
            tx.Log("resume", ("counter", counter), ("by", ben.Who));
        });
        lock (_m)
        {
            if (_counter != counter) throw new InvalidOperationException(crossed); // it wins, and records itself after this
            _cancel = new();
            _stopped = false; _jobsPaused = false;
        }
        Save();
    }
}
