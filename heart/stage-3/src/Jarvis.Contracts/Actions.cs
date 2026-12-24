namespace Jarvis.Contracts;

public static class Contract
{
    /// <summary>An unknown version is refused; only that connection is affected.</summary>
    public const int Version = 1;
}

/// <summary>Checked separately, whatever a command calls itself (design 001 section 5).</summary>
[Flags]
public enum Rights { None = 0, Read = 1, Disclose = 2, Spend = 4, Change = 8 }

/// <summary>What a caller other than Ben needs. BenOnly beats Ask, Ask beats Free.</summary>
public enum Rule
{
    /// <summary>Runs when a live grant covers it.</summary>
    Free = 0,
    /// <summary>Needs Ben's yes for that exact action, every time.</summary>
    Ask = 1,
    /// <summary>Refused to everyone but Ben.</summary>
    BenOnly = 2,
}

/// <summary>Exactly the states in design 001 section 5. Only Core moves an action between them.</summary>
public enum ActionState { Requested, Refused, WaitingForBen, Allowed, Sent, Done, Failed, Unknown, Cancelled }

public enum CallerKind { Unidentified, Ben, Job, Device }

/// <summary>Who is asking. Made by the Door from the connection, never from a message.</summary>
public readonly record struct Caller(CallerKind Kind, long Id)
{
    public static readonly Caller Ben = new(CallerKind.Ben, 0);
    public static readonly Caller Unidentified = new(CallerKind.Unidentified, 0);
    public static Caller Job(long id) => new(CallerKind.Job, id);
    public static Caller Device(long id) => new(CallerKind.Device, id);

    public string Key => Kind switch
    {
        CallerKind.Ben => "ben",
        CallerKind.Job => $"job:{Id}",
        CallerKind.Device => $"device:{Id}",
        _ => "unidentified",
    };
}

/// <summary>One request (design 001 section 4). Core stamps the caller, job and time itself.</summary>
public sealed record ActionRequest
{
    /// <summary>Chosen by the sender. Sending the same number again only looks up the status.</summary>
    public required string RequestNo { get; init; }
    /// <summary>A claim only. A claim that does not match the connection is refused.</summary>
    public string? ClaimedCaller { get; init; }
    public string? Pass { get; init; }
    public long Command { get; init; }
    /// <summary>What the control meant when permission was given.</summary>
    public int EffectVersion { get; init; } = 1;
    public string Account { get; init; } = "";
    public string Target { get; init; } = "";
    public string Inputs { get; init; } = "";
    public long StopSeen { get; init; }
    /// <summary>Most it can cost, in millionths of an Australian dollar. Null means "cannot be bounded".</summary>
    public long? MaxCostMicros { get; init; }
}

public sealed record ActionReply(long ActionId, ActionState State, string Reason);

public enum StopOutcome { Stopped, AlreadySent, StillRunning, Unreachable }
public sealed record StopItem(string What, StopOutcome Outcome);
public sealed record StopReport(long Counter, double Milliseconds, IReadOnlyList<StopItem> Items)
{
    /// <summary>True only when every item answered that it stopped.</summary>
    public bool EverythingStopped => Items.All(i => i.Outcome == StopOutcome.Stopped);
}
