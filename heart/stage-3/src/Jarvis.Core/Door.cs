using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using Jarvis.Contracts;

namespace Jarvis.Core;

enum ConnectionKind { Tray, Worker, Device, Screen }

/// <summary>Made only by the Door. Holding one is what says who you are; nothing in a message can.</summary>
public sealed class Connection
{
    internal Connection(ConnectionKind kind, long subject) => (Kind, Subject) = (kind, subject);
    internal ConnectionKind Kind { get; }
    /// <summary>Job or device number.</summary>
    internal long Subject { get; }
    internal volatile bool Closed;
    /// <summary>For the history.</summary>
    internal string Who => Kind switch { ConnectionKind.Tray => "Ben, tray", ConnectionKind.Screen => "Ben, screen", ConnectionKind.Device => $"device {Subject}", _ => $"job {Subject}" };
    internal bool IsBen => Kind is ConnectionKind.Tray or ConnectionKind.Screen;
    /// <summary>Refused requests written down for this connection since Ben last started or resumed its job.</summary>
    internal int Refusals;
}

/// <summary>Thrown when something only Ben may do is asked for by anyone else.</summary>
public sealed class NotBenException() : Exception("only Ben can do this");

public sealed class Door(Func<DateTimeOffset> clock)
{
    static readonly TimeSpan PassLife = TimeSpan.FromMinutes(10);
    sealed record PassInfo(Connection Connection, DateTimeOffset Ends);
    readonly ConcurrentDictionary<string, PassInfo> _passes = new();
    int _trayGiven;

    /// <summary>Ben's own connection. Handed out once, to the tray that Core's host program creates.</summary>
    public Connection OpenTray() => Interlocked.Exchange(ref _trayGiven, 1) == 0
        ? new Connection(ConnectionKind.Tray, 0) : throw new InvalidOperationException("the tray connection has already been given out");

    /// <summary>Only for the screen that Core launched itself, after it has proved that (see <see cref="Screen"/>).</summary>
    internal Connection OpenScreen() => new(ConnectionKind.Screen, 0);
    internal Connection OpenWorker(long job) => new(ConnectionKind.Worker, job);
    internal Connection OpenDevice(long device) => new(ConnectionKind.Device, device);

    static string Hash(string pass) => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(pass)));

    internal string IssuePass(Connection worker)
    {
        var pass = Convert.ToHexString(RandomNumberGenerator.GetBytes(32));
        var now = clock();
        foreach (var (k, v) in _passes) if (v.Ends < now || v.Connection.Closed) _passes.TryRemove(k, out _);
        _passes[Hash(pass)] = new(worker, now + PassLife);
        return pass;
    }

    internal void Close(Connection c)
    {
        c.Closed = true;
        foreach (var (k, v) in _passes) if (ReferenceEquals(v.Connection, c)) _passes.TryRemove(k, out _);
    }

    /// <summary>Decides who is asking. A refusal never falls back to a more trusted caller.</summary>
    internal (Caller Caller, string? Refusal) Stamp(Connection? c, string? pass, string? claim)
    {
        if (c is null || c.Closed) return (Caller.Unidentified, "connection is closed");
        Caller caller;
        switch (c.Kind)
        {
            case ConnectionKind.Tray or ConnectionKind.Screen: caller = Caller.Ben; break;
            case ConnectionKind.Device: caller = Caller.Device(c.Subject); break;
            default:
                if (string.IsNullOrEmpty(pass)) return (Caller.Unidentified, "no job pass");
                if (!_passes.TryGetValue(Hash(pass), out var info)) return (Caller.Unidentified, "job pass is not known");
                if (!ReferenceEquals(info.Connection, c)) return (Caller.Unidentified, "job pass belongs to another connection");
                if (info.Ends < clock()) return (Caller.Unidentified, "job pass has expired");
                caller = Caller.Job(c.Subject);
                break;
        }
        return claim is not null && claim != caller.Key ? (caller, "claimed to be someone else") : (caller, null);
    }

    internal void RequireBen(Connection c)
    {
        if (c is null || c.Closed || !c.IsBen) throw new NotBenException();
    }
}
