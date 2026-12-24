using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;
using Jarvis.Contracts;
using Jarvis.Records;

namespace Jarvis.Core;

/// <summary>Stop waits for nothing. Line: one after the other. Slow: beside the others, also one after the other.</summary>
public enum Lane { Line, Slow, Stop }

/// <param name="Inputs">Names of what it needs, in the order they are typed in the command box. One ending in ? may be left out; one ending in * takes the rest of the line.</param>
/// <param name="InBox">False when it must be done with its own button, such as anything with a passphrase.</param>
public sealed record ScreenCommand(string Key, string Title, string[] Inputs, Lane Lane, Func<Connection, IReadOnlyDictionary<string, string>, (string Text, JsonNode? Data)> Run, bool InBox = true);

public sealed partial class Screen
{
    /// <summary>Every button on the screen is one of these, each with a permanent number.</summary>
    internal IReadOnlyList<ScreenCommand> Commands { get; }

    static long Number(string s) => long.TryParse(s.TrimStart('#'), NumberStyles.None, CultureInfo.InvariantCulture, out var n) ? n : throw new InvalidOperationException($"'{s}' is not a number");
    static long Money(string s) => decimal.TryParse(s.Trim().Replace("A$", "").Replace("$", ""), NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture, out var d) && d <= 1_000_000
        ? (long)Math.Round(d * Ledger.Dollar) : throw new InvalidOperationException($"'{s}' is not an amount. Type it like 0.20");

    List<ScreenCommand> MakeCommands()
    {
        var c = _core;
        ScreenCommand Do(string key, string title, string inputs, Func<Connection, IReadOnlyDictionary<string, string>, string> run, Lane lane = Lane.Line, bool box = true) =>
            new($"core.{key}", title, inputs.Split(' ', StringSplitOptions.RemoveEmptyEntries), lane, (me, a) => (run(me, a), null), box);
        ScreenCommand Get(string key, string title, string inputs, Func<Connection, IReadOnlyDictionary<string, string>, (string, JsonNode?)> run, Lane lane = Lane.Line, bool box = true) =>
            new($"core.{key}", title, inputs.Split(' ', StringSplitOptions.RemoveEmptyEntries), lane, run, box);
        static JsonNode? Json(object o) => JsonSerializer.SerializeToNode(o, Camel);

        return
        [
            Do("stop-all", "Stop all", "", (me, _) => Tell(c.Stop.All(me)), Lane.Stop),
            Do("stop-job", "Stop one job", "job", (me, a) => Tell(c.Stop.Job(me, Number(a["job"]))), Lane.Stop),
            // From the button: only if no Stop came after what Ben was looking at.
            Do("resume", "Resume after Stop or a restart", "seen?", (me, a) => { c.Stop.Resume(me, a.TryGetValue("seen", out var s) ? Number(s) : null); return "JARVIS is running again. Stopped jobs stay stopped."; }),
            Do("quit", "Quit JARVIS", "", (_, _) => c.AskHost(new("quit")) ? "JARVIS closes." : throw new InvalidOperationException("the program that runs JARVIS does not answer")),
            Do("test-button", "Test button", "", (me, _) =>
            {
                var e = c.Index["core.test-button"];
                var r = c.Gate.Submit(me, new() { RequestNo = Guid.NewGuid().ToString("N"), Command = e.Number, EffectVersion = e.EffectVersion, StopSeen = c.Stop.Counter });
                return r.State == ActionState.Done ? "Test button worked." : $"Test button: {r.State}. {r.Reason}";
            }),
            Do("pause-job", "Pause a job", "job", (me, a) => { c.Jobs.Pause(me, Number(a["job"])); return $"Job {a["job"]} is {c.Jobs.State(Number(a["job"])).ToLowerInvariant()}."; }),
            Do("resume-job", "Resume a paused job", "job", (me, a) => { c.Jobs.Resume(me, Number(a["job"])); return $"Job {a["job"]} is running."; }),
            Do("approve", "Yes to a waiting action", "action most?", (me, a) =>
            {
                var r = c.Gate.Approve(me, Number(a["action"]), a.TryGetValue("most", out var m) && m.Trim() != "" ? Money(m) : null);
                return r.State switch
                {
                    ActionState.WaitingForBen => $"Action {a["action"]} still waits: {r.Reason}.",
                    ActionState.Refused or ActionState.Cancelled => $"Your yes did not work, and no permission was left behind: {r.Reason}.",
                    _ => $"Yes to action {a["action"]}: {(r.State == ActionState.Sent ? "it was sent" : r.State.ToString())}.",
                };
            }),
            Do("refuse", "No to a waiting action", "action", (me, a) => c.Gate.Refuse(me, Number(a["action"])) ? $"Action {a["action"]} was refused." : throw new InvalidOperationException("nothing is waiting under this number")),
            Do("settle", "Settle an Unknown action", "action happened cost", (me, a) =>
            {
                bool yes = a["happened"].ToLowerInvariant() switch { "yes" => true, "no" => false, _ => throw new InvalidOperationException("say yes or no: did it happen?") };
                return c.Gate.Settle(me, Number(a["action"]), yes, Money(a["cost"])) ? $"Action {a["action"]} is settled: it {(yes ? "happened" : "did not happen")}, {Ledger.Aud(Money(a["cost"]))} counted. Nothing was sent."
                    : throw new InvalidOperationException("no Unknown action has this number");
            }),
            Do("release-permission", "Release a held permission", "permission", (me, a) => { c.Permissions.Release(me, Number(a["permission"])); return $"Permission {a["permission"]} is no longer held."; }),
            Do("withdraw", "Withdraw a permission", "permission", (me, a) => { c.Permissions.Withdraw(me, Number(a["permission"])); return $"Permission {a["permission"]} is withdrawn for good."; }),
            Do("release-device", "Release a held device", "device", (me, a) => { c.Devices.Release(me, Number(a["device"])); return $"Device {a["device"]} is no longer held."; }),
            Do("cut-off", "Cut off a device", "device", (me, a) => { c.Devices.CutOff(me, Number(a["device"])); return $"Device {a["device"]} is cut off. It must be paired again."; }),
            Do("accept-gap", "Accept that history is missing", "", (me, _) => $"Accepted. Held permissions and devices still wait to be released one by one. {c.AcceptHistoryGap(me)}".TrimEnd()),
            Get("health", "Check health now", "", (_, _) => (c.CheckHealth().All(h => h.Ok) ? "All checks are fine." : "Some checks need a look. See Health.", null), Lane.Slow),
            Get("history", "Show history", "words*?", (_, a) => ("", Json(History(a.GetValueOrDefault("words", "")))), Lane.Slow, false),
            Get("show-inputs", "Show everything an action holds", "action", (_, a) => ("", Json(c.Records.Read(true, db => db.One("SELECT target,inputs FROM action WHERE id=?1", Number(a["action"])) is { } r
                ? new { target = r.S("target"), inputs = r.S("inputs") } : throw new InvalidOperationException("no such action")))), Lane.Line, false),

            Do("set-passphrase", "Set the backup passphrase", "passphrase", (me, a) => c.Backups.SetPassphrase(me, a["passphrase"]), Lane.Slow, false),
            Do("backup", "Back up now", "", (me, _) => c.Backups.Now(me), Lane.Slow),
            Do("second-copy", "Choose the folder for the second copy", "folder*", (me, a) => c.Backups.SetSecond(me, a["folder"]), Lane.Slow),
            Get("check-backup", "Open and check a backup", "source passphrase?", (me, a) => { var r = c.Backups.Prepare(me, a["source"], a.GetValueOrDefault("passphrase")); return ("The backup is ready. Nothing has been changed yet.", null); }, Lane.Slow, false),
            Do("restore", "Go back to the checked backup", "", (me, _) => c.Backups.Swap(me), Lane.Slow, false),
            Do("cancel-restore", "Leave the checked backup", "", (me, _) => { c.Backups.Cancel(me); return "Nothing was changed."; }, Lane.Slow, false),

            Do("add-item", "Add a test item", "text*", (me, a) => $"Test item {c.Items.Add(me, a["text"])} is stored."),
            Get("find-items", "Find test items", "words*?", (me, a) => { var f = c.Items.Find(me, a.GetValueOrDefault("words", "")); return ($"{f.Count} found.", Json(f)); }),
            Do("delete-item", "Delete a test item for good", "item", (me, a) => { c.Items.Delete(me, Number(a["item"])); return $"Test item {a["item"]} is deleted. It cannot come back, also not with a backup."; }),
            Do("test-job", "Start a pretend job", "kind", (me, a) => TestJob(me, a["kind"])),
        ];
    }

    static string Tell(StopReport r)
    {
        int Of(StopOutcome o) => r.Items.Count(i => i.Outcome == o);
        return $"Stopped: {Of(StopOutcome.Stopped)}. Already sent: {Of(StopOutcome.AlreadySent)}. Still running: {Of(StopOutcome.StillRunning)}. Not reachable: {Of(StopOutcome.Unreachable)}.";
    }

    string TestJob(Connection me, string kind)
    {
        var (name, goal, command) = kind switch
        {
            "works" => ("Pretend job that works", "loop:2000:fake.write", "fake.write"),
            "asks" => ("Pretend job that asks you", "once:fake.ask", ""),
            "unclear" => ("Pretend job with an unclear end", "once:fake.silent", "fake.silent"),
            _ => throw new InvalidOperationException("the kinds are: works, asks, unclear"),
        };
        long id = _core.Jobs.Create(me, new(name, goal) { Unattended = false });
        if (command != "") _core.Permissions.Grant(me, Caller.Job(id), _core.Index[command], "pretend"); // before it starts, because it asks only once
        _core.Jobs.Launch(id);
        return $"Job {id} runs: {name.ToLowerInvariant()}.";
    }

    internal sealed record Found(ScreenCommand Command, IReadOnlyDictionary<string, string> Args);

    /// <summary>Turns a button press or a typed line into one command with its inputs. No guessing and no AI: a number, then what it needs.</summary>
    internal Found? Find(string op, JsonObject args, out string why)
    {
        why = "";
        if (op == "box") return Typed(args["text"] is JsonValue t && t.TryGetValue(out string? line) ? line! : "", out why);
        if (Commands.FirstOrDefault(c => c.Key == op) is not { } command) { why = "The screen asked for something JARVIS does not have."; return null; }
        var given = args.Where(a => a.Value is JsonValue).ToDictionary(a => a.Key, a => a.Value is JsonValue v && v.TryGetValue(out string? s) ? s! : a.Value!.ToJsonString());
        return Complete(command, given, ref why);
    }

    Found? Typed(string line, out string why)
    {
        why = "";
        var parts = line.Trim().Split(' ', 2, StringSplitOptions.TrimEntries);
        if (!long.TryParse(parts[0].TrimStart('#'), NumberStyles.None, CultureInfo.InvariantCulture, out var number)) { why = "Type the number of a command first. The numbers are under Controls."; return null; }
        // A control in the tray has its own number and does the same as the command of that name.
        var entry = _core.Index.All.FirstOrDefault(e => e.Number == number && !e.Retired);
        var command = entry is null ? null : Commands.FirstOrDefault(c => c.Key == entry.Key || (entry.Kind == "control" && c.Key == entry.Key.Replace("tray.", "core.")));
        if (command is null) { why = entry is null ? $"There is no command {number}." : $"{number} ({Title(entry.Key)}) cannot be typed here."; return null; }
        if (!command.InBox) { why = $"{number} ({command.Title}) has its own button on the screen."; return null; }
        var rest = parts.Length > 1 ? parts[1] : ""; var given = new Dictionary<string, string>();
        foreach (var i in command.Inputs)
        {
            if (rest == "") break;
            if (i.Contains('*')) { given[i.TrimEnd('?', '*')] = rest; rest = ""; break; }
            var cut = rest.Split(' ', 2, StringSplitOptions.TrimEntries);
            given[i.TrimEnd('?')] = cut[0]; rest = cut.Length > 1 ? cut[1] : "";
        }
        if (rest != "") { why = $"{command.Title} does not take '{rest}'. Nothing was done."; return null; }
        return Complete(command, given, ref why);
    }

    static Found? Complete(ScreenCommand command, Dictionary<string, string> given, ref string why)
    {
        if (command.Inputs.FirstOrDefault(i => !i.EndsWith('?') && !given.ContainsKey(i.TrimEnd('*'))) is { } missing)
        { why = $"{command.Title} also needs: {string.Join(", ", command.Inputs.Where(i => !i.EndsWith('?')).Select(i => i.TrimEnd('*')))}. Nothing was done."; return null; }
        return new(command, given);
    }
}
