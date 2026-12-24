using System.Collections.Concurrent;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Channels;
using Jarvis.Contracts;
using Jarvis.Records;
using Microsoft.Win32.SafeHandles;

namespace Jarvis.Core;

public sealed record JobSpec(string Name, string Goal)
{
    public string DoneWhen { get; init; } = "";
    public bool Unattended { get; init; } = true;
    /// <summary>A single folder name under data\workspaces. Null gives the job its own new one.</summary>
    public string? Workspace { get; init; }
    public long? Parent { get; init; }
    public int StepLimit { get; init; } = 1000;
}

public sealed class JobRefusedException(string why) : Exception(why);

/// <summary>A job's live side: its worker process, its private connection and its Windows Job Object.</summary>
sealed class JobRuntime(long id, long[] family, string workspace, Connection connection)
{
    public long Id { get; } = id;
    /// <summary>This job and every job above it. Stopping any of them stops this one.</summary>
    public long[] Family { get; } = family;
    public string Workspace { get; } = workspace;
    public Connection Connection { get; } = connection;
    public JobObject Object { get; } = new();
    public Process? Process;
    public Timer? PassTimer;
    public volatile string Pass = "";
    public volatile bool Cancelled;
    public readonly ManualResetEventSlim Ready = new();
    // Only the job's own writer thread touches the pipe. A worker that stops reading blocks that thread and nobody else.
    readonly Channel<string> _out = Channel.CreateBounded<string>(new BoundedChannelOptions(256) { SingleReader = true });

    /// <summary>Never waits. False when the worker has ended or has left too much unread.</summary>
    public bool TrySend(WorkerMessage m) => _out.Writer.TryWrite(m.ToLine());
    /// <summary>For the job's own listening thread: a worker that asks without reading the answers is slowed down.</summary>
    public void SendWaiting(WorkerMessage m) => _out.Writer.WriteAsync(m.ToLine()).AsTask().GetAwaiter().GetResult();

    public void StartWriting() => new Thread(() =>
    {
        try
        {
            var to = Process!.StandardInput;
            while (_out.Reader.WaitToReadAsync().AsTask().GetAwaiter().GetResult())
            {
                while (!Cancelled && _out.Reader.TryRead(out var line)) to.WriteLine(line);
                if (Cancelled) return;
                to.Flush();
            }
        }
        catch (Exception e) when (e is IOException or ObjectDisposedException or InvalidOperationException) { }
        finally { _out.Writer.TryComplete(); } // Listen sees the worker's end and records it
    }) { IsBackground = true, Name = $"to job {Id}" }.Start();

    /// <summary>Waits on nothing: no database, no log, no answer from the worker.</summary>
    public void End() { Cancelled = true; Connection.Closed = true; Object.End(); _out.Writer.TryComplete(); }
}

public sealed class Jobs
{
    readonly JarvisCore _core;
    readonly ConcurrentDictionary<long, JobRuntime> _live = new();
    internal Jobs(JarvisCore core) => _core = core;

    internal IReadOnlyCollection<JobRuntime> Live => [.. _live.Values];
    internal JobRuntime? Running(long id) => _live.TryGetValue(id, out var r) && !r.Cancelled ? r : null;

    internal static void SetState(Tx tx, long job, string state, string reason)
    {
        // A stopped or finished job never comes back.
        if (tx.Db.Run("UPDATE job SET state=?2, reason=?3 WHERE id=?1 AND state NOT IN ('Stopped','Finished') AND state<>?2", job, state, reason) > 0)
            tx.Log("job-state", ("job", job), ("st", state));
    }

    public string State(long job) => _core.Records.Read(false, db => db.One("SELECT state FROM job WHERE id=?1", job)?.S("state") ?? "none");
    public string Reason(long job) => _core.Records.Read(false, db => db.One("SELECT reason FROM job WHERE id=?1", job)?.S("reason") ?? "");

    void MayStart()
    {
        if (_core.Stop.Stopped) throw new JobRefusedException("JARVIS is stopped");
        if (_core.Stop.JobsPaused) throw new JobRefusedException("jobs are paused until Ben presses Resume");
    }

    /// <summary>Makes a job with its own workspace and starts its worker. Permissions are given separately.</summary>
    public long Start(Connection ben, JobSpec spec)
    {
        long id = Create(ben, spec);
        Launch(id);
        return id;
    }

    internal long Create(Connection ben, JobSpec spec)
    {
        _core.Door.RequireBen(ben);
        MayStart();
        return _core.Records.Write(true, tx =>
        {
            Row? parent = spec.Parent is { } p ? tx.Db.One("SELECT root,state FROM job WHERE id=?1", p) ?? throw new JobRefusedException("no such parent job") : null;
            if (parent is not null && parent.S("state") != "Running") throw new JobRefusedException("the parent job is not running");
            tx.Db.Run("INSERT INTO job(root,parent,name,goal,done_when,owner,unattended,state,step_limit,created) VALUES(0,?1,?2,?3,?4,'ben',?5,'Running',?6,?7)",
                spec.Parent, spec.Name, spec.Goal, spec.DoneWhen, spec.Unattended, spec.StepLimit, tx.Now);
            long id = tx.Db.LastId, root = parent?.L("root") ?? id;
            var place = Workspaces.Open(_core.Paths.Workspaces, spec.Workspace ?? $"job-{id}");
            var others = tx.Db.All("SELECT id,workspace FROM job WHERE state IN ('Running','Paused') AND workspace IS NOT NULL")
                .Select(r => (Id: r.L("id"), Path: r.S("workspace")))
                .Concat(_live.Values.Where(r => r.Object.Active > 0).Select(r => (r.Id, Path: r.Workspace))); // recorded as ended but not gone yet
            foreach (var o in others) if (Workspaces.Overlap(place, o.Path)) throw new JobRefusedException($"workspace is in use by job {o.Id}");
            tx.Db.Run("UPDATE job SET root=?2, workspace=?3 WHERE id=?1", id, root, place);
            tx.Log("job", ("job", id), ("root", root), ("parent", spec.Parent), ("unatt", spec.Unattended));
            return id;
        });
    }

    internal void Launch(long id)
    {
        var (job, family) = _core.Records.Read(true, db => (db.One("SELECT * FROM job WHERE id=?1", id)!,
            db.All("WITH RECURSIVE up(id) AS (SELECT ?1 UNION SELECT j.parent FROM job j JOIN up ON j.id=up.id WHERE j.parent IS NOT NULL) SELECT id FROM up", id).Select(r => r.L("id")).ToArray()));
        if (_live.TryRemove(id, out var old)) Clean(old);
        var run = new JobRuntime(id, family, job.S("workspace"), _core.Door.OpenWorker(id));
        long stop = _core.Stop.Counter;
        try
        {
            run.Process = Process.Start(new ProcessStartInfo(_core.Options.WorkerPath)
            {
                RedirectStandardInput = true, RedirectStandardOutput = true, UseShellExecute = false, CreateNoWindow = true,
                WorkingDirectory = run.Workspace, StandardInputEncoding = new UTF8Encoding(false), StandardOutputEncoding = new UTF8Encoding(false),
            })!;
            // The worker does nothing until its hello arrives, so it is inside the Job Object before any work starts.
            run.Object.Add(run.Process.Handle);
        }
        catch (Exception e)
        {
            try { run.Process?.Kill(); } catch (InvalidOperationException) { }
            Clean(run);
            _core.Records.Write(true, tx => SetState(tx, id, "Paused", "its worker could not start"));
            throw new JobRefusedException($"worker could not start: {e.Message}");
        }
        _live[id] = run;
        // A Stop that came while the process was being made must not miss it. Registered first, then checked.
        if (_core.Stop.Stopped || _core.Stop.Counter != stop || _core.Stop.IsStopped(family)) { run.End(); throw new JobRefusedException("stopped while starting"); }

        run.Pass = _core.Door.IssuePass(run.Connection);
        new Thread(() => Listen(run)) { IsBackground = true, Name = $"job {id}" }.Start();
        run.StartWriting();
        run.TrySend(new WorkerMessage
        {
            Type = "hello", Job = id, Pass = run.Pass, Goal = job.S("goal"), Workspace = run.Workspace, Destination = _core.Destination.Folder,
            Stop = stop, Commands = _core.WorkerCommands,
        });
        var again = TimeSpan.FromMinutes(4); // passes last 10 minutes
        run.PassTimer = new Timer(_ =>
        {
            if (run.Cancelled) return;
            run.Pass = _core.Door.IssuePass(run.Connection);
            run.TrySend(new WorkerMessage { Type = "pass", Job = id, Pass = run.Pass });
        }, null, again, again);
    }

    void Clean(JobRuntime r) { r.PassTimer?.Dispose(); _core.Door.Close(r.Connection); r.Object.Dispose(); r.Process?.Dispose(); }

    void Listen(JobRuntime run)
    {
        try
        {
            while (run.Process!.StandardOutput.ReadLine() is { } line)
            {
                if (run.Cancelled) continue;
                if (WorkerMessage.FromLine(line) is not { } m) continue;
                try { Handle(run, m); }
                catch (SqliteException) { if (m.RequestNo is { } no) run.SendWaiting(new() { Type = "reply", RequestNo = no, Reply = new(0, ActionState.Refused, "records are busy") }); }
            }
        }
        catch (Exception e) when (e is IOException or ObjectDisposedException or InvalidOperationException) { }
        if (run.Cancelled) return; // Stop or Close records it
        run.End();
        foreach (var g in _core.Gate.InFlight.Where(g => g.Caller == Caller.Job(run.Id))) _core.Gate.GiveUp(g, "its worker ended");
        _core.Recorder.Add(tx => SetState(tx, run.Id, "Paused", "its worker ended"));
    }

    void Handle(JobRuntime run, WorkerMessage m)
    {
        switch (m.Type)
        {
            case "ready":
                if (m.Version == Contract.Version) { run.Ready.Set(); break; }
                run.End();
                _core.Recorder.Add(tx => SetState(tx, run.Id, "Paused", $"its worker speaks contract version {m.Version}"));
                break;
            case "request" when m.Request is { } r:
                run.SendWaiting(new() { Type = "reply", RequestNo = r.RequestNo, Reply = _core.Gate.Submit(run.Connection, r) });
                break;
            case "report" when m.Attempt is { } attempt:
                _core.Gate.Report(run.Id, attempt, m.Ok, m.CostMicros);
                break;
            case "step" or "finished" when _core.Door.Stamp(run.Connection, m.Pass, null).Refusal is null:
                bool end = m.Type == "finished";
                _core.Records.Write(false, tx =>
                {
                    // Past its limit a job's steps are no longer kept, or a paused one could fill the disk with them.
                    if (!end && tx.Db.Num("SELECT COUNT(*) AS v FROM step WHERE job=?1", run.Id) >= tx.Db.Num("SELECT step_limit AS v FROM job WHERE id=?1", run.Id)) return;
                    tx.Db.Run("INSERT INTO step(job,at,text) VALUES(?1,?2,?3)", run.Id, tx.Now, m.Text ?? "");
                    if (end) SetState(tx, run.Id, "Finished", m.Text ?? "");
                    else if (tx.Db.Num("SELECT COUNT(*) AS v FROM step WHERE job=?1", run.Id) >= tx.Db.Num("SELECT step_limit AS v FROM job WHERE id=?1", run.Id))
                        SetState(tx, run.Id, "Paused", "step limit reached");
                });
                if (end)
                {
                    run.End();
                    foreach (var g in _core.Gate.InFlight.Where(g => g.Caller == Caller.Job(run.Id))) _core.Gate.GiveUp(g, "its job ended first");
                }
                break;
        }
    }

    /// <summary>Its worker stays, but every request is refused until resumed.</summary>
    public void Pause(Connection ben, long id)
    {
        _core.Door.RequireBen(ben);
        _core.Records.Write(true, tx => SetState(tx, id, "Paused", "paused by Ben"));
    }

    /// <summary>Same job, same number, same limits already used. A stopped or finished job is refused.</summary>
    public void Resume(Connection ben, long id)
    {
        _core.Door.RequireBen(ben);
        MayStart();
        _core.Records.Write(true, tx =>
        {
            if (tx.Db.One("SELECT state FROM job WHERE id=?1", id)?.S("state") != "Paused") throw new JobRefusedException("only a paused job can be resumed");
            SetState(tx, id, "Running", "");
            if (Running(id) is { } live) live.Connection.Refusals = 0; // Ben lets it try again
        });
        if (Running(id) is null) Launch(id);
    }

    internal void Dispose() { foreach (var r in _live.Values) Clean(r); }
}

/// <summary>Finds the one true place behind a folder name, so links and second names cannot give two jobs the same one.</summary>
static class Workspaces
{
    [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern SafeFileHandle CreateFileW(string name, uint access, uint share, nint security, uint how, uint flags, nint template);
    [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern uint GetFinalPathNameByHandleW(SafeFileHandle h, char[] path, uint size, uint flags);

    public static string Open(string root, string name)
    {
        if (name.Length is 0 or > 100 || name.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 || name.Trim('.', ' ').Length == 0 || name != name.TrimEnd('.', ' '))
            throw new JobRefusedException("workspace name is not valid");
        var place = Path.Combine(root, name);
        Directory.CreateDirectory(place);
        var real = Real(place);
        if (!real.StartsWith(Real(root) + "\\", StringComparison.OrdinalIgnoreCase)) throw new JobRefusedException("workspace leads outside the workspaces folder");
        return real;
    }

    static string Real(string folder)
    {
        using var h = CreateFileW(folder, 0, 7, 0, 3, 0x02000000, 0);
        var buffer = new char[32768];
        uint n = h.IsInvalid ? 0 : GetFinalPathNameByHandleW(h, buffer, (uint)buffer.Length, 0);
        if (n == 0 || n >= buffer.Length) throw new JobRefusedException("workspace cannot be opened");
        return new string(buffer, 0, (int)n).TrimEnd('\\');
    }

    public static bool Overlap(string a, string b) =>
        (a + "\\").StartsWith(b + "\\", StringComparison.OrdinalIgnoreCase) || (b + "\\").StartsWith(a + "\\", StringComparison.OrdinalIgnoreCase);
}
