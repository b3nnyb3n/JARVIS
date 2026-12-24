using System.Diagnostics;
using System.Security.Cryptography;
using Jarvis.Contracts;
using Jarvis.Core;
using Jarvis.Records;

namespace Jarvis.Tests;

sealed class CheckFailed(string m) : Exception(m);

/// <summary>A real Core on its own fresh folder, with real worker processes.</summary>
sealed class Rig : IDisposable
{
    public static string Worker => Path.Combine(AppContext.BaseDirectory, "Jarvis.FakeWorker.exe");
    public string Dir { get; }
    public JarvisCore Core { get; private set; }
    public Connection Ben { get; private set; }
    public TimeSpan Skew;
    public Action<string>? Probe;

    /// <summary>Changes what Core is started with, from the next start on.</summary>
    public Func<CoreOptions, CoreOptions>? With;
    readonly Func<JarvisCore, Connection> _tray;
    /// <param name="tray">Given by <see cref="TrayRig"/>, where the real tray holds Ben's connection.</param>
    public Rig(string dir, Func<JarvisCore, Connection>? tray = null, Func<CoreOptions, CoreOptions>? with = null) { Dir = dir; With = with; _tray = tray ?? (c => c.Door.OpenTray()); (Core, Ben) = Open(); }
    (JarvisCore, Connection) Open()
    {
        var o = new CoreOptions(Dir, Worker) { Clock = () => DateTimeOffset.Now + Skew, Probe = p => Probe?.Invoke(p), SecondOnSameDrive = true };
        var c = new JarvisCore(With?.Invoke(o) ?? o);
        return (c, _tray(c));
    }
    public void Close() => Core.Dispose();
    public void Reopen() { Core.Dispose(); (Core, Ben) = Open(); }
    public void Dispose() => Core.Dispose();

    public long Job(string goal = "idle", bool unattended = true, long? parent = null, string? workspace = null, params string[] may)
    {
        long id = Core.Jobs.Start(Ben, new("test", goal) { Unattended = unattended, Parent = parent, Workspace = workspace });
        foreach (var m in may) Grant(id, m);
        if (goal != "badversion") Check.That(Core.Jobs.Running(id)!.Ready.Wait(5000), "worker did not get ready");
        return id;
    }
    public long Grant(long job, string command) => Core.Permissions.Grant(Ben, Caller.Job(job), Core.Index[command], "pretend");
    public ActionRequest Request(string command, string inputs = "", long? cost = null, string? no = null) => new()
    {
        RequestNo = no ?? Guid.NewGuid().ToString("N"), Command = Core.Index[command].Number, EffectVersion = Core.Index[command].EffectVersion,
        Target = "pretend", Inputs = inputs, MaxCostMicros = cost, StopSeen = Core.Stop.Counter,
    };
    /// <summary>Sends over the job's own connection with its own pass.</summary>
    public ActionReply Ask(long job, ActionRequest r)
    {
        var run = Core.Jobs.Live.First(j => j.Id == job);
        return Core.Gate.Submit(run.Connection, r with { Pass = run.Pass });
    }
    public ActionReply Ask(long job, string command, string inputs = "", long? cost = null) => Ask(job, Request(command, inputs, cost));
    public ActionReply End(ActionReply r)
    {
        Check.Soon(() => Core.Gate.Status(r.ActionId).State != ActionState.Sent, "action never ended");
        return Core.Gate.Status(r.ActionId);
    }
    public int Effects => Directory.Exists(Core.Destination.Folder) ? Directory.GetFiles(Core.Destination.Folder).Length : 0;
}

static class Check
{
    public static void That(bool ok, string why) { if (!ok) throw new CheckFailed(why); }
    public static void Is<T>(T want, T got, string what) { if (!EqualityComparer<T>.Default.Equals(want, got)) throw new CheckFailed($"{what}: wanted {want}, got {got}"); }
    public static void Refused(ActionReply r, string? because = null)
    {
        Is(ActionState.Refused, r.State, $"state ({r.Reason})");
        if (because is not null) That(r.Reason.Contains(because), $"refused for another reason: '{r.Reason}', wanted '{because}'");
    }
    public static void Throws<T>(Action a, string what) where T : Exception
    { try { a(); } catch (T) { return; } throw new CheckFailed($"{what}: was allowed"); }
    public static void Soon(Func<bool> ok, string why, int ms = 10000)
    { var t = Stopwatch.StartNew(); while (!ok()) { That(t.ElapsedMilliseconds < ms, why); Thread.Sleep(10); } }
    public static bool Alive(int pid) { try { using var p = Process.GetProcessById(pid); return !p.HasExited; } catch (ArgumentException) { return false; } }
}

/// <summary>A pretend tablet with its own key.</summary>
sealed class FakeDevice(string name)
{
    readonly ECDsa _key = ECDsa.Create(ECCurve.NamedCurves.nistP256);
    public long Id; public string Nonce = ""; public long Sequence;
    string Public => Convert.ToBase64String(_key.ExportSubjectPublicKeyInfo());
    string Sign(byte[] b) => Convert.ToBase64String(_key.SignData(b, HashAlgorithmName.SHA256));
    public PairRequest Pair(string code) => new(1, code, name, Public, Sign(DeviceProof.Pair(Nonce, code, name, Public)));
    public IdentifyRequest Identify(long? pretendToBe = null) => new(1, pretendToBe ?? Id, Sign(DeviceProof.Identify(Nonce, pretendToBe ?? Id)));
    public DeviceRequest Request(ActionRequest a) { Sequence++; return new(Sequence, a, Sign(DeviceProof.Request(Nonce, Sequence, a))); }
    public DeviceStop Stop() { Sequence++; return new(Sequence, Sign(DeviceProof.Stop(Nonce, Sequence))); }
}

/// <summary>A pretend remote-link add-on inside the test process. No network.</summary>
sealed class FakeLink : IRemoteLink
{
    public string Name => "fake link";
    public bool Answers = true;
    public readonly List<CutOffNotice> Cut = [];
    public void CutOff(CutOffNotice n) => Cut.Add(n);
    public async Task<bool> StopNotice(string c, long counter) { if (!Answers) await Task.Delay(Timeout.Infinite); return true; }
}
