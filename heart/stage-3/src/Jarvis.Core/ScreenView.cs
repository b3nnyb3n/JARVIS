using System.Text.Json;
using System.Text.Json.Nodes;
using Jarvis.Contracts;
using Jarvis.Records;

namespace Jarvis.Core;

public sealed record HistoryLine(string At, string What, string Who, string Result, string Detail);

/// <summary>What the screen shows. Read from the records each time; the screen keeps nothing of its own.</summary>
public sealed partial class Screen
{
    static readonly JsonSerializerOptions Camel = new(JsonSerializerDefaults.Web);
    static readonly Dictionary<string, string> Titles = new()
    {
        ["fake.write"] = "Pretend write", ["fake.ask"] = "Pretend write that needs your yes", ["fake.paid"] = "Pretend paid action", ["fake.fail"] = "Pretend failure",
        ["fake.silent"] = "Pretend write without an answer", ["fake.twice"] = "Pretend double write", ["addon.fake-worker"] = "Pretend worker",
        ["tray.test-button"] = "Test button in the tray", ["tray.stop-all"] = "Stop all in the tray", ["tray.resume"] = "Resume in the tray", ["tray.quit"] = "Quit in the tray", ["tray.open-screen"] = "Open screen in the tray",
        ["check.database"] = "Database", ["check.action-log"] = "Action log", ["check.stop"] = "Stop", ["check.workers"] = "Workers", ["check.snapshot"] = "Quick copy on this PC",
        ["check.backup"] = "Encrypted backup", ["check.second-copy"] = "Second copy on another drive",
    };
    string Title(string key) => Commands.FirstOrDefault(c => c.Key == key)?.Title ?? Titles.GetValueOrDefault(key, key);
    const int Shown = 2000;
    static string Cut(string s) => s.Length <= Shown ? s : s[..Shown];
    static string Who(string caller) => caller switch { "ben" => "Ben", "unidentified" => "someone unknown", _ => caller.Replace(':', ' ') };

    JsonObject State(Connection me)
    {
        _core.Door.RequireBen(me);
        var live = _core.Jobs.Live.Where(j => !j.Cancelled).Select(j => j.Id).ToHashSet();
        var names = _core.Index.All.ToDictionary(e => e.Number, e => Title(e.Key));
        string Command(long n) => names.GetValueOrDefault(n, $"command {n}");
        var stop = _core.Stop;
        var now = _core.Records.Read(false, db =>
        {
            var waiting = db.All("SELECT a.id,a.caller,a.job,a.command,a.account,a.target,a.inputs,a.max_cost,w.why,w.at,j.state AS jobstate FROM approval_wait w JOIN action a ON a.id=w.action LEFT JOIN job j ON j.id=a.job WHERE w.state='open' AND a.state='WaitingForBen' ORDER BY w.id LIMIT 100");
            var unknown = db.All("SELECT a.id,a.caller,a.command,a.target,a.inputs,a.reason,a.changed,COALESCE(r.amount,0) AS amount FROM action a LEFT JOIN reservation r ON r.action=a.id WHERE a.state='Unknown' ORDER BY a.id DESC LIMIT 100");
            var grants = db.All("""SELECT g.id,g.subject,g.command,g.target,g.held,g.ends,g.decision,g.single_use FROM "grant" g WHERE g.used_by IS NULL AND NOT (g.single_use=1 AND g.stop_counter<>?2) AND (g.ends IS NULL OR g.ends>?1) AND g.id NOT IN (SELECT grant_id FROM withdrawal) ORDER BY g.held DESC, g.id DESC LIMIT 200""", RecordStore.Stamp(_core.Now), stop.Counter);
            var spent = Ledger.Month(db, _core.Now.ToLocalTime().ToString("yyyy-MM"));
            var stopped = db.All("SELECT id FROM job WHERE state IN ('Stopped','Finished')").Select(r => $"job:{r.L("id")}").ToHashSet();
            return new
            {
                waiting = waiting.Select(r => new { action = r.L("id"), who = Who(r.S("caller")), command = Command(r.L("command")), number = r.L("command"), account = r.S("account"), target = Cut(r.S("target")), inputs = Cut(r.S("inputs")),
                    longer = r.S("target").Length > Shown || r.S("inputs").Length > Shown, cost = r.LN("max_cost") is { } m ? Ledger.Aud(m) : null, needsMost = r.S("why").Contains("cost"), why = r.S("why"), at = r.S("at"), paused = r.SN("jobstate") == "Paused" }).ToList(),
                waitingCount = db.Num("SELECT COUNT(*) AS v FROM approval_wait w JOIN action a ON a.id=w.action WHERE w.state='open' AND a.state='WaitingForBen'"),
                unknown = unknown.Select(r => new { action = r.L("id"), who = Who(r.S("caller")), command = Command(r.L("command")), target = Cut(r.S("target")), reason = r.S("reason"), at = r.S("changed"), reserved = (r.L("amount") / (decimal)Ledger.Dollar).ToString("0.00####", System.Globalization.CultureInfo.InvariantCulture) }).ToList(),
                unknownCount = db.Num("SELECT COUNT(*) AS v FROM action WHERE state='Unknown'"),
                // A permission of a job that has ended can do nothing any more.
                grants = grants.Where(r => !stopped.Contains(r.S("subject"))).Select(r => new { id = r.L("id"), who = Who(r.S("subject")), command = Command(r.L("command")), target = r.S("target"), held = r.B("held"), until = r.SN("ends"), decision = r.S("decision") }).ToList(),
                devices = db.All("SELECT id,name,cut,held,paired FROM device ORDER BY id DESC").Select(r => new { id = r.L("id"), name = r.S("name"), cut = r.B("cut"), held = r.B("held"), paired = r.S("paired") }).ToList(),
                jobs = db.All("SELECT id,name,state,reason,created FROM job ORDER BY state NOT IN ('Running','Paused'), id DESC LIMIT 100").Select(r => new { id = r.L("id"), name = r.S("name"), state = r.S("state"), reason = r.S("reason"), created = r.S("created"), live = live.Contains(r.L("id")) }).ToList(),
                money = new { spent = Ledger.Aud(spent.Confirmed), reserved = Ledger.Aud(spent.Reserved), left = Ledger.Aud(Math.Max(0, Ledger.MonthLimit - spent.Confirmed - spent.Reserved)), limit = Ledger.Aud(Ledger.MonthLimit), run = Ledger.Aud(Ledger.RunLimit) },
                gap = RecordStore.Marker(db, "history_gap") == "1",
            };
        });
        var b = _core.Backups.State;
        object? Copy(BackupCopy? c) => c is null ? null : new { at = c.At, kb = (c.Bytes + 1023) / 1024 };
        var all = new
        {
            stop = new { stopped = stop.Stopped, jobsPaused = stop.JobsPaused, counter = stop.Counter },
            records = now,
            moneyNote = _core.MoneyNote(),
            health = _core.LastHealth.Select(h => new { h.Number, check = Title($"check.{h.Check}"), h.Ok, h.Detail }),
            controls = _core.Index.All.Where(e => !e.Retired).Select(e =>
            {
                var c = Commands.FirstOrDefault(x => x.Key == e.Key);
                return new { e.Number, title = Title(e.Key), category = e.Kind == "command" ? (e.Key.StartsWith("core.") ? "Your commands" : "Commands for jobs") : e.Kind == "control" ? "Tray buttons" : e.Kind == "check" ? "Health checks" : "Add-ons",
                    needs = c is { InBox: true } ? string.Join(' ', c.Inputs.Select(i => i.EndsWith('?') ? $"[{i.TrimEnd('?', '*')}]" : i.TrimEnd('*'))) : null, box = c is { InBox: true } };
            }),
            backup = new { b.HasKey, b.Busy, latest = Copy(b.Latest), earlier = Copy(b.Earlier), b.Fault, b.Note, b.Second, secondLatest = Copy(b.SecondLatest), b.SecondFault, ready = _core.Backups.Ready?.Text },
            messages = _core.RecentNotices.Select(n => new { at = n.At, text = n.Text }).Reverse(),
        };
        return JsonSerializer.SerializeToNode(all, Camel)!.AsObject();
    }

    /// <summary>What happened and who asked: every action, and from the log everything else that changed something.</summary>
    List<HistoryLine> History(string words)
    {
        var names = _core.Index.All.ToDictionary(e => e.Number, e => Title(e.Key));
        var lines = _core.Records.Read(false, db => db.All("SELECT id,caller,command,target,state,reason,created FROM action ORDER BY id DESC LIMIT 1000"))
            .Select(r => new HistoryLine(r.S("created"), $"{names.GetValueOrDefault(r.L("command"), $"command {r.L("command")}")} (action {r.L("id")})", Who(r.S("caller")), r.S("state") == "WaitingForBen" ? "Waiting for Ben" : r.S("state"), $"{Cut(r.S("target"))}{(r.S("reason") == "" ? "" : $" {r.S("reason")}")}".Trim()));
        var log = ActionLog.Tail(_core.Paths.Log).Select(o => new LogEntry(0, "", o)).Select(Event).OfType<HistoryLine>();
        var want = words.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        return lines.Concat(log).Where(l => want.All(w => $"{l.What} {l.Who} {l.Result} {l.Detail}".Contains(w, StringComparison.OrdinalIgnoreCase))).OrderByDescending(l => l.At, StringComparer.Ordinal).Take(300).ToList();
    }

    static HistoryLine? Event(LogEntry e)
    {
        HistoryLine Line(string what, string who, string detail = "") => new(e.S("t"), what, who, "", detail);
        var by = e.S("by") is { Length: > 0 } b ? b : "Ben";
        return e.Kind switch
        {
            "stop" => Line("Stop all", by), "resume" => Line("Resume", by),
            "job" => Line($"Job {e.L("job")} made", "Ben"), "job-state" => Line($"Job {e.L("job")}: {e.S("st").ToLowerInvariant()}", "JARVIS"),
            "grant" => Line($"Permission {e.L("grant")} given to {Who(e.S("who"))}", "Ben", e.L("once") == 1 ? "for one use" : ""),
            "withdraw" => Line($"Permission {e.L("grant")} withdrawn", "Ben"), "grant-released" => Line($"Permission {e.L("grant")} released", "Ben"),
            "device" => Line($"Device {e.L("dev")} paired", "Ben"), "device-released" => Line($"Device {e.L("dev")} released", "Ben"), "cutoff" => Line($"Device {e.L("dev")} cut off", "Ben"),
            "item" => Line($"Test item {e.L("item")} stored", "Ben"), "delete" => Line($"Test item {e.L("item")} deleted", "Ben"),
            "gap-accepted" => Line("Missing history accepted", "Ben"), "backup-key" => Line("Backup passphrase set", "Ben"), "backup-folder" => Line("Folder for the second copy chosen", "Ben"),
            "restored" => Line($"Records restored from {e.S("from")}", e.S("why") == "Ben asked for it" ? "Ben" : "JARVIS", e.L("gap") == 1 ? "part of the history is missing" : ""),
            "unclean-end" => Line("JARVIS had not closed properly", "JARVIS"), "screen-refused" => Line("A false screen was refused", "someone unknown", e.S("why")),
            "cost" => Line($"Action {e.L("act")} cost more than was reserved", "JARVIS", Ledger.Aud(e.L("amt"))),
            _ => null, // actions are above, from the database
        };
    }
}
