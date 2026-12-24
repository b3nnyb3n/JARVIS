using System.Collections.Concurrent;
using System.Security.Cryptography;
using Jarvis.Contracts;
using Jarvis.Records;

namespace Jarvis.Core;

public sealed record DeviceInfo(long Id, string Name, bool Cut, bool Held);

/// <summary>Core's device records, pairing and cut-off. A remote-link add-on only carries the messages.</summary>
public sealed class Devices
{
    readonly JarvisCore _core;
    readonly ConcurrentDictionary<(IRemoteLink Link, string Name), Session> _sessions = new();
    readonly object _pairing = new();
    (string Code, DateTimeOffset Ends, int Tries)? _code;
    /// <summary>Guards the step "identify" against a cut-off at the same moment. Nothing slow happens inside it.</summary>
    readonly object _trust = new();
    readonly HashSet<long> _cut = [];
    internal Devices(JarvisCore core) => _core = core;

    sealed class Session(string nonce)
    {
        public string Nonce { get; } = nonce;
        public Connection? Connection; public string Key = ""; public long Stop, Sequence;
    }

    /// <summary>Started by Ben at the PC. The code works once, for two minutes, with five tries.</summary>
    public string StartPairing(Connection ben)
    {
        _core.Door.RequireBen(ben);
        var code = RandomNumberGenerator.GetInt32(100_000_000).ToString("D8");
        lock (_pairing) _code = (code, _core.Now.AddMinutes(2), 0);
        return code;
    }

    /// <summary>What an add-on is given to talk to. It can reach nothing else in Core.</summary>
    public IDeviceLinkCore Attach(IRemoteLink link) => new LinkEnd(this, link);

    public List<DeviceInfo> List(Connection ben)
    {
        _core.Door.RequireBen(ben);
        return _core.Records.Read(true, db => db.All("SELECT * FROM device ORDER BY id").Select(r => new DeviceInfo(r.L("id"), r.S("name"), r.B("cut"), r.B("held"))).ToList());
    }

    /// <summary>Closes its connections first, then records it. It has to be paired again as a new device.</summary>
    public void CutOff(Connection ben, long device)
    {
        _core.Door.RequireBen(ben);
        var open = new List<(IRemoteLink Link, string Name)>();
        lock (_trust)
        {
            _cut.Add(device); // from here on it cannot identify, on any connection
            foreach (var (at, s) in _sessions)
                if (s.Connection is { } c && c.Subject == device) { c.Closed = true; open.Add(at); }
        }
        foreach (var at in open)
        {
            _sessions.TryRemove(at, out _);
            try { at.Link.CutOff(new(at.Name, device, "cut off at the PC")); } catch (Exception) { /* our side is closed whatever the add-on does */ }
        }
        _core.Records.Write(true, tx =>
        {
            if (tx.Db.Run("UPDATE device SET cut=1 WHERE id=?1 AND cut=0", device) > 0) tx.Log("cutoff", ("dev", device));
            Stop.CloseActions(tx, "SELECT id FROM action WHERE caller=?1 AND state='WaitingForBen'", "device was cut off", Caller.Device(device).Key);
        });
    }

    /// <summary>Ben trusts a device again after an unclean end. Does not undo a cut-off.</summary>
    public void Release(Connection ben, long device)
    {
        _core.Door.RequireBen(ben);
        _core.Records.Write(true, tx => { tx.Db.Run("UPDATE device SET held=0 WHERE id=?1", device); tx.Log("device-released", ("dev", device)); });
    }

    /// <summary>Starts telling every open device to stop, without waiting for any.</summary>
    internal List<(string Name, Task<bool> Answer)> TellStop(long counter)
    {
        var told = new List<(string, Task<bool>)>();
        foreach (var (at, s) in _sessions)
            if (s.Connection is { Closed: false } c) told.Add(($"device {c.Subject}", Task.Run(() => at.Link.StopNotice(at.Name, counter))));
        return told;
    }

    sealed class LinkEnd(Devices all, IRemoteLink link) : IDeviceLinkCore
    {
        JarvisCore Core => all._core;

        public LinkHello Open(string name)
        {
            var s = new Session(Convert.ToHexString(RandomNumberGenerator.GetBytes(32)));
            Closed(name);
            all._sessions[(link, name)] = s;
            return new(Contract.Version, s.Nonce);
        }

        Session? Find(string name) => all._sessions.GetValueOrDefault((link, name));

        public PairReply Pair(string name, PairRequest r)
        {
            static PairReply No(string why) => new(false, 0, why);
            if (Find(name) is not { } s) return No("connection is not open");
            if (r.Version != Contract.Version) return No("unknown contract version");
            lock (all._pairing)
            {
                if (all._code is not { } c || c.Ends < Core.Now) return No("pairing is not open at the PC");
                if (r.Code != c.Code)
                {
                    all._code = c.Tries >= 4 ? null : c with { Tries = c.Tries + 1 };
                    return No("wrong code");
                }
                if (r.DeviceName is not { Length: > 0 and <= 60 } || !DeviceProof.Verify(r.PublicKey, DeviceProof.Pair(s.Nonce, r.Code, r.DeviceName, r.PublicKey), r.Signature))
                    return No("the device did not prove its key");
                all._code = null;
            }
            long id = Core.Records.Write(true, tx =>
            {
                tx.Db.Run("INSERT INTO device(name,public_key,paired) VALUES(?1,?2,?3)", r.DeviceName, r.PublicKey, tx.Now);
                long n = tx.Db.LastId;
                tx.Log("device", ("dev", n));
                return n;
            });
            return new(true, id, "");
        }

        public IdentifyReply Identify(string name, IdentifyRequest r)
        {
            static IdentifyReply No(string why) => new(false, 0, why);
            if (Find(name) is not { } s) return No("connection is not open");
            if (r.Version != Contract.Version) return No("unknown contract version");
            var d = Core.Records.Read(false, db => db.One("SELECT * FROM device WHERE id=?1", r.DeviceId));
            if (d is null || !DeviceProof.Verify(d.S("public_key"), DeviceProof.Identify(s.Nonce, r.DeviceId), r.Signature)) return No("not a paired device");
            if (d.B("cut")) return No("this device was cut off");
            if (d.B("held")) return No("held until Ben allows it at the PC");
            lock (all._trust)
            {
                // A cut-off since the look-up is seen here; one that comes later finds this session and closes it.
                if (all._cut.Contains(r.DeviceId)) return No("this device was cut off");
                s.Key = d.S("public_key");
                s.Stop = Core.Stop.Counter;
                s.Connection = Core.Door.OpenDevice(r.DeviceId);
            }
            return new(true, s.Stop, "");
        }

        string? Check(Session? s, long sequence, byte[] signed, string signature)
        {
            if (s?.Connection is not { Closed: false }) return "device has not identified itself";
            if (!DeviceProof.Verify(s.Key, signed, signature)) return "the message was not signed by the device";
            lock (s) { if (sequence <= s.Sequence) return "the message was already used"; s.Sequence = sequence; }
            return null;
        }

        public ActionReply Request(string name, DeviceRequest r)
        {
            var s = Find(name);
            var bad = r.Action?.RequestNo is null ? "request is not valid" : Check(s, r.Sequence, DeviceProof.Request(s?.Nonce ?? "", r.Sequence, r.Action), r.Signature);
            if (bad is null && s!.Stop != Core.Stop.Counter) bad = "Stop was pressed since; the device must connect again";
            return bad is null ? Core.Gate.Submit(s!.Connection, r.Action!) : new(0, ActionState.Refused, bad);
        }

        public StopReport? Stop(string name, DeviceStop r)
        {
            var s = Find(name);
            return Check(s, r.Sequence, DeviceProof.Stop(s?.Nonce ?? "", r.Sequence), r.Signature) is null ? Core.Stop.All(s!.Connection!) : null;
        }

        public void Closed(string name)
        {
            if (all._sessions.TryRemove((link, name), out var s) && s.Connection is { } c) c.Closed = true;
        }
    }
}
