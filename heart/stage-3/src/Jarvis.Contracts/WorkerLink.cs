using System.Text.Json;
using System.Text.Json.Serialization;

namespace Jarvis.Contracts;

/// <summary>
/// One line of JSON on the private standard input/output connection between Core and a worker it started.
/// Core to worker: hello, pass, perform, reply, close. Worker to Core: ready, request, report, step, finished.
/// </summary>
public sealed record WorkerMessage
{
    public required string Type { get; init; }
    public int Version { get; init; } = Contract.Version;
    public long Job { get; init; }
    public string? Pass { get; init; }
    public string? Goal { get; init; }
    public string? Workspace { get; init; }
    /// <summary>Folder that stands in for the outside world in this stage.</summary>
    public string? Destination { get; init; }
    public long Stop { get; init; }
    /// <summary>Command numbers by name, only those the job may be told about.</summary>
    public Dictionary<string, long>? Commands { get; init; }

    public ActionRequest? Request { get; init; }
    public ActionReply? Reply { get; init; }
    public string? RequestNo { get; init; }

    public string? Attempt { get; init; }
    public string? Command { get; init; }
    public string? OriginalCaller { get; init; }
    public string? Target { get; init; }
    public string? Inputs { get; init; }
    /// <summary>With perform: the most this action may cost, in millionths of an Australian dollar. The worker must stay within it.</summary>
    public long? CostLimitMicros { get; init; }
    public bool Ok { get; init; }
    public long? CostMicros { get; init; }
    public string? Text { get; init; }

    static readonly JsonSerializerOptions Options = new() { DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingDefault };
    public string ToLine() => JsonSerializer.Serialize(this, Options);
    public static WorkerMessage? FromLine(string line)
    {
        try { return JsonSerializer.Deserialize<WorkerMessage>(line, Options); }
        catch (JsonException) { return null; }
    }
}
