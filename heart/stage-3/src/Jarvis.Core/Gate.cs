using System.Collections.Concurrent;
using Jarvis.Contracts;
using Jarvis.Records;

namespace Jarvis.Core;

public sealed record HandlerCall(string Attempt, string Target, string Inputs, CancellationToken Cancel);

/// <param name="Handler">Runs inside Core. Null means the calling job's worker carries it out.</param>
/// <param name="Receipts">Counts matching receipts at the destination. Null only for commands that change nothing.</param>
public sealed record CommandSpec(IndexEntry Entry, Func<HandlerCall, bool>? Handler, Func<string, string, string, int>? Receipts, TimeSpan Timeout);

public sealed record WaitingItem(long Action, string Caller, long Command, string Target, string Inputs, long? MaxCostMicros, string Why);

/// <summary>Allows or refuses every action, and is the only thing that moves one between states.</summary>
public sealed class Gate
{
    internal sealed record Go(long Action, string Attempt, Caller Caller, CommandSpec Command, ActionRequest Request, long Stop, long Reserved, long[] Grants);

    readonly JarvisCore _core;
    readonly ConcurrentDictionary<long, CommandSpec> _commands = new();
    readonly ConcurrentDictionary<string, Go> _inFlight = new();
    internal Gate(JarvisCore core) => _core = core;

    /// <summary>A job's refused requests that are written down. After that it is paused and further ones leave no trace on the disk.</summary>
    public const int RefusalLimit = 100;
    /// <summary>Requests from one job that can wait for Ben at the same time.</summary>
    public const int WaitingLimit = 50;

    internal void Add(CommandSpec c) => _commands[c.Entry.Number] = c;
    internal IReadOnlyCollection<Go> InFlight => [.. _inFlight.Values];
    internal void Forget(Go g) => _inFlight.TryRemove(g.Attempt, out _);

    static readonly Dictionary<ActionState, ActionState[]> Moves = new()
    {
        [ActionState.Requested] = [ActionState.Refused, ActionState.WaitingForBen, ActionState.Allowed, ActionState.Cancelled],
        [ActionState.WaitingForBen] = [ActionState.Allowed, ActionState.Refused, ActionState.Cancelled],
        [ActionState.Allowed] = [ActionState.Sent, ActionState.Cancelled, ActionState.Unknown],
        // Sent to Cancelled only when Core itself held it back after marking it.
        [ActionState.Sent] = [ActionState.Done, ActionState.Failed, ActionState.Unknown, ActionState.Cancelled],
        // Only Ben's own finding ends an Unknown. Nothing sends it again.
        [ActionState.Unknown] = [ActionState.Done, ActionState.Failed],
    };

    internal static bool Move(Tx tx, long action, ActionState to, string reason, long cost = 0)
    {
        var from = Enum.Parse<ActionState>(tx.Db.One("SELECT state FROM action WHERE id=?1", action)!.S("state"));
        if (!Moves.TryGetValue(from, out var next) || !next.Contains(to)) return false;
        tx.Db.Run("UPDATE action SET state=?2, reason=?3, changed=?4 WHERE id=?1", action, to, reason, tx.Now);
        if (from == ActionState.WaitingForBen) tx.Db.Run("UPDATE approval_wait SET state=?2 WHERE action=?1", action, to == ActionState.Allowed ? "approved" : "closed");
        Replay.Money(tx.Db, action, to, cost, tx.Now);
        if (to is not (ActionState.Allowed or ActionState.Sent)) tx.Log("action", ("act", action), ("st", to), ("cost", cost));
        return true;
    }

    /// <summary>One request from any connection. The answer is its state now, not always its final one.</summary>
    public ActionReply Submit(Connection? from, ActionRequest r)
    {
        var (caller, refusal) = _core.Door.Stamp(from, r.Pass, r.ClaimedCaller);
        if (r.RequestNo is not { Length: > 0 and <= 64 } || !r.RequestNo.All(c => char.IsAsciiLetterOrDigit(c) || c is '-')) refusal ??= "request number is not valid";
        if (r.Account is null || r.Target is null || r.Inputs is null || r.Account.Length + r.Target.Length + r.Inputs.Length > 65536) refusal ??= "request is not valid";
        bool ben = caller.Kind == CallerKind.Ben;
        // Counted by connection, so requests with a missing or false pass count too.
        long floods = from is { Kind: ConnectionKind.Worker } ? from.Subject : 0;
        if (floods > 0 && Volatile.Read(ref from!.Refusals) >= RefusalLimit) return new(0, ActionState.Refused, FloodReason);
        long id = 0; Go? go = null; bool full = false;
        var reply = _core.Records.Write(ben, tx =>
        {
            var answer = Judge(tx);
            if (floods > 0 && id > 0 && answer.State == ActionState.Refused && ++from!.Refusals == RefusalLimit)
            {
                Jobs.SetState(tx, floods, "Paused", FloodReason);
                full = true;
            }
            return answer;
        });
        if (full) _core.Notice($"Job {floods} is paused: {FloodReason}.");
        return go is null ? reply : Send(go, from);

        ActionReply Judge(Tx tx)
        {
            if (refusal is not null)
            {
                // Content of a request that could not be trusted is not kept.
                id = Insert(tx, caller, new ActionRequest { RequestNo = $"refused-{Guid.NewGuid():N}", Command = r.Command }, "");
                Move(tx, id, ActionState.Refused, refusal);
                return new ActionReply(id, ActionState.Refused, refusal);
            }
            var digest = Permissions.Digest(caller, r);
            if (tx.Db.One(FindRequest, caller.Key, r.RequestNo) is { } old)
                return old.S("digest") == digest
                    ? new ActionReply(old.L("id"), Enum.Parse<ActionState>(old.S("state")), old.S("reason"))
                    : new ActionReply(0, ActionState.Refused, "request number was already used for something else");
            id = Insert(tx, caller, r, digest);
            return Decide(tx, id, caller, r, digest, out go);
        }
    }
    /// <summary>The last part is what lets it use the index action_request; without it every request reads the whole table.</summary>
    internal const string FindRequest = "SELECT id,state,reason,digest FROM action WHERE caller=?1 AND request_no=?2 AND caller<>'unidentified'";
    static readonly string FloodReason = $"{RefusalLimit} of its requests were refused, so it was stopped from asking more";

    static long Insert(Tx tx, Caller caller, ActionRequest r, string digest)
    {
        tx.Db.Run("""
            INSERT INTO action(request_no,caller,job,command,effect_version,account,target,inputs,max_cost,digest,stop_seen,state,created,changed)
            VALUES(?1,?2,?3,?4,?5,?6,?7,?8,?9,?10,?11,'Requested',?12,?12)
            """, r.RequestNo, caller.Key, caller.Kind == CallerKind.Job ? caller.Id : null, r.Command, r.EffectVersion, r.Account, r.Target, r.Inputs,
            r.MaxCostMicros, digest, r.StopSeen, tx.Now);
        return tx.Db.LastId;
    }

    /// <summary>Steps 2 to 4 of design 001 section 5, all inside one transaction.</summary>
    ActionReply Decide(Tx tx, long id, Caller caller, ActionRequest r, string digest, out Go? go)
    {
        go = null;
        ActionReply End(ActionState s, string why) { Move(tx, id, s, why); return new(id, s, why); }
        bool ben = caller.Kind == CallerKind.Ben;

        if (_core.Stop.Stopped) return End(ActionState.Refused, "JARVIS is stopped");
        long stop = _core.Stop.Counter;
        if (r.StopSeen != stop) return End(ActionState.Refused, "request is from before the last Stop");
        if (!_commands.TryGetValue(r.Command, out var cmd) || _core.Index[cmd.Entry.Key].Retired) return End(ActionState.Refused, "no such command");
        var entry = _core.Index[cmd.Entry.Key];
        if (r.EffectVersion != entry.EffectVersion) return End(ActionState.Refused, "what this command does has changed");
        if (entry.Rule == Rule.BenOnly && !ben) return End(ActionState.Refused, "only Ben can do this");
        bool spends = entry.Rights.HasFlag(Rights.Spend);
        if (RecordStore.Marker(tx.Db, "history_gap") == "1" && (!ben || spends)) return End(ActionState.Refused, "part of the history is missing; held until Ben has looked");

        long root = 0; bool unattended = false;
        if (caller.Kind == CallerKind.Job)
        {
            if (_core.Stop.JobsPaused) return End(ActionState.Refused, "jobs are paused");
            var job = tx.Db.One("SELECT j.state, j.root, r.unattended FROM job j JOIN job r ON r.id=j.root WHERE j.id=?1", caller.Id)!;
            if (job.S("state") != "Running") return End(ActionState.Refused, $"job is {job.S("state").ToLowerInvariant()}");
            (root, unattended) = (job.L("root"), job.B("unattended"));
        }
        if (caller.Kind == CallerKind.Device && tx.Db.Num("SELECT COUNT(*) AS v FROM device WHERE id=?1 AND cut=0 AND held=0", caller.Id) == 0)
            return End(ActionState.Refused, "device is cut off or held");
        if (cmd.Handler is null && caller.Kind != CallerKind.Job) return End(ActionState.Refused, "only a job's worker can carry this out");

        ActionReply Wait(string why)
        {
            if (caller.Kind == CallerKind.Job && tx.Db.Num("SELECT COUNT(*) AS v FROM action WHERE caller=?1 AND state='WaitingForBen'", caller.Key) >= WaitingLimit)
                return End(ActionState.Refused, $"{WaitingLimit} requests of this job are already waiting for Ben");
            tx.Db.Run("INSERT INTO approval_wait(action,why,state,at) VALUES(?1,?2,'open',?3) ON CONFLICT(action) DO UPDATE SET why=?2, state='open', at=?3", id, why, tx.Now);
            return End(ActionState.WaitingForBen, why);
        }
        var fit = Permissions.Find(tx, caller, entry, r.Target, digest, stop, spends && r.MaxCostMicros is null);
        if (fit.Use.Count == 0) return entry.Rule == Rule.Ask ? Wait("this command needs Ben's yes") : End(ActionState.Refused, fit.Why);

        long amount = 0;
        if (spends)
        {
            if (r.MaxCostMicros is null && fit.CostCap is null) return Wait("its cost cannot be bounded");
            amount = Math.Min(r.MaxCostMicros ?? long.MaxValue, fit.CostCap ?? long.MaxValue); // the lower of what was asked and what Ben allowed
        }
        var month = _core.Now.ToLocalTime().ToString("yyyy-MM");
        bool slot = entry.Rights.HasFlag(Rights.Change);
        if (Ledger.Reserve(tx, id, root, unattended, month, amount, slot) is { } over)
        {
            if (over.StartsWith("limit of")) Jobs.SetState(tx, caller.Id, "Paused", over);
            return End(ActionState.Refused, over);
        }
        var once = fit.Use.Where(g => g.B("single_use")).Select(g => g.L("id")).ToArray();
        foreach (var g in once) tx.Db.Run("UPDATE \"grant\" SET used_by=?2 WHERE id=?1", g, id);
        var attempt = Guid.NewGuid().ToString("N");
        tx.Db.Run("UPDATE action SET attempt=?2 WHERE id=?1", id, attempt);
        Move(tx, id, ActionState.Allowed, "");
        tx.Log("intent", ("act", id), ("job", root == 0 ? null : caller.Id), ("caller", caller.Key), ("req", r.RequestNo), ("attempt", attempt), ("num", entry.Number),
            ("ver", entry.EffectVersion), ("root", root), ("unatt", unattended), ("month", month), ("amt", amount), ("slot", slot), ("once", string.Join(',', once)));
        go = new(id, attempt, caller, cmd, r, stop, amount, [.. fit.Use.Select(g => g.L("id"))]);
        return new(id, ActionState.Allowed, "");
    }

    /// <summary>Step 5: the intent is on the disk. Check again, then send once.</summary>
    ActionReply Send(Go g, Connection? from)
    {
        bool ben = g.Caller.Kind == CallerKind.Ben;
        var worker = g.Command.Handler is null ? _core.Jobs.Running(g.Caller.Id) : null;
        string? Blocked() =>
            _core.Stop.Stopped || _core.Stop.Counter != g.Stop ? "stopped before it was sent" :
            from is { Closed: true } ? "connection closed before it was sent" :
            g.Caller.Kind == CallerKind.Job && _core.Jobs.Running(g.Caller.Id) is null ? "job ended before it was sent" : null;

        _core.Options.Probe?.Invoke("before-send");
        string? block = Blocked();
        try
        {
            block ??= _core.Records.Write(ben, tx =>
            {
                // A job paused by reaching a limit keeps what was already allowed inside that limit. Any other pause or end holds it back.
                if (g.Caller.Kind == CallerKind.Job && tx.Db.One("SELECT state,reason FROM job WHERE id=?1", g.Caller.Id) is { } job
                    && job.S("state") != "Running" && !(job.S("state") == "Paused" && job.S("reason").StartsWith("limit of"))) return "job is no longer running";
                if (g.Grants.Any(id => tx.Db.One("SELECT 1 AS v FROM withdrawal WHERE grant_id=?1", id) is not null)) return "permission was withdrawn";
                return Move(tx, g.Action, ActionState.Sent, "") ? null : "stopped before it was sent";
            }, mayBeLost: true); // if a power cut loses this note, the saved intent still makes it Unknown
        }
        catch (SqliteException) { block = "records were busy, so it was not sent"; }
        if (block is null) { _inFlight[g.Attempt] = g; block = Blocked(); }
        if (block is not null)
        {
            _inFlight.TryRemove(g.Attempt, out _);
            _core.Recorder.Add(tx => Move(tx, g.Action, ActionState.Cancelled, block));
            return new(g.Action, ActionState.Cancelled, block);
        }

        if (g.Command.Handler is { } handler)
        {
            var cancel = _core.Stop.Token;
            var run = Task.Run(() => { _core.Options.Probe?.Invoke("handler-start"); return handler(new(g.Attempt, g.Request.Target, g.Request.Inputs, cancel)); });
            try { return run.Wait(g.Command.Timeout, cancel) ? Finish(g, run.Result, null) : GiveUp(g, "no answer in time"); }
            catch (OperationCanceledException) { return GiveUp(g, "stopped while running"); }
            catch (AggregateException) { return GiveUp(g, "it broke while running"); }
        }

        // Handed to the job's own writer, so nobody waits for a worker that has stopped reading.
        if (!worker!.TrySend(new WorkerMessage
            {
                Type = "perform", Job = worker.Id, Attempt = g.Attempt, Command = g.Command.Entry.Key, OriginalCaller = g.Caller.Key,
                Target = g.Request.Target, Inputs = g.Request.Inputs, Stop = g.Stop, CostLimitMicros = g.Reserved,
            }))
        {
            if (!_inFlight.TryRemove(g.Attempt, out _)) return Status(g.Action);
            const string why = "its worker is not reading, so it was not sent";
            _core.Recorder.Add(tx => Move(tx, g.Action, ActionState.Cancelled, why));
            return new(g.Action, ActionState.Cancelled, why);
        }
        _ = Task.Delay(g.Command.Timeout).ContinueWith(_ => { if (_inFlight.ContainsKey(g.Attempt)) GiveUp(g, "no answer in time"); });
        return new(g.Action, ActionState.Sent, "");
    }

    /// <summary>A worker's report counts only from the connection the action was sent to.</summary>
    internal void Report(long job, string attempt, bool ok, long? cost)
    {
        if (_inFlight.TryGetValue(attempt, out var g)) { if (g.Caller == Caller.Job(job)) Finish(g, ok, cost); return; }
        // Too late to change what happened, but a charge above the money held must still count. Once per action.
        if (cost is not { } late || late <= 0 || !Ledger.Believable(late)) return;
        string? fault = null;
        _core.Records.Write(false, tx =>
        {
            if (tx.Db.One("""
                SELECT a.id, r.amount FROM action a JOIN reservation r ON r.action=a.id
                WHERE a.attempt=?1 AND a.caller=?2 AND a.state='Unknown' AND r.state='held' AND r.amount<?3 AND a.reason NOT LIKE '%reserved%'
                """, attempt, Caller.Job(job).Key, late) is not { } a) return;
            fault = OverCost(late, a.L("amount"));
            tx.Db.Run("UPDATE action SET reason=reason || '; ' || ?2 WHERE id=?1", a.L("id"), fault);
            CostFault(tx, a.L("id"), job, late, fault);
        });
        if (fault is not null) _core.Notice($"Job {job} is paused: {fault}.");
    }

    static string OverCost(long cost, long reserved) => $"its worker reported a cost of {Ledger.Aud(cost)}, more than the {Ledger.Aud(reserved)} reserved";

    /// <summary>Counts the reported cost in full, whatever the action's own end is, and pauses the job.</summary>
    static void CostFault(Tx tx, long action, long job, long cost, string fault)
    {
        Replay.RaiseCost(tx.Db, action, cost);
        tx.Log("cost", ("act", action), ("amt", cost));
        Jobs.SetState(tx, job, "Paused", fault);
    }

    /// <summary>Step 6: believe the destination, not the report.</summary>
    ActionReply Finish(Go g, bool ok, long? cost)
    {
        if (!_inFlight.TryRemove(g.Attempt, out _)) return Status(g.Action);
        var (state, why) = (ActionState.Unknown, "");
        try
        {
            int? found = g.Command.Receipts?.Invoke(g.Attempt, g.Request.Target, g.Request.Inputs);
            (state, why) = found switch
            {
                null => (ok ? ActionState.Done : ActionState.Failed, ""),
                1 => (ActionState.Done, ""),
                > 1 => (ActionState.Unknown, "several matching receipts: possible duplicate"),
                _ => ok ? (ActionState.Unknown, "reported done but no receipt was found") : (ActionState.Failed, "reported failed and no receipt was found"),
            };
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { why = "the destination could not be read"; }
        // A worker's word never lowers a charge: until there are receipts from providers, at least the reservation is counted.
        long actual = g.Reserved; string? fault = null;
        if (cost is { } c && !Ledger.Believable(c)) fault = $"its worker reported a cost that cannot be right; the {Ledger.Aud(g.Reserved)} reserved is counted";
        else if (cost > g.Reserved) { actual = cost.Value; fault = OverCost(actual, g.Reserved); }
        if (fault is not null) why = why == "" ? fault : $"{why}; {fault}";
        bool Record(Tx tx)
        {
            if (fault is not null) CostFault(tx, g.Action, g.Caller.Id, actual, fault);
            return Move(tx, g.Action, state, why, state is ActionState.Unknown ? 0 : actual);
        }
        if (fault is not null && g.Caller.Kind == CallerKind.Job) _core.Notice($"Job {g.Caller.Id} is paused: {fault}.");
        try { _core.Records.Write(g.Caller.Kind == CallerKind.Ben, Record); }
        catch (SqliteException) { _core.Recorder.Add(tx => Record(tx)); } // busy: the result is known, so keep trying to write it
        return new(g.Action, state, why);
    }

    internal ActionReply GiveUp(Go g, string why)
    {
        if (!_inFlight.TryRemove(g.Attempt, out _)) return Status(g.Action);
        _core.Recorder.Add(tx => Move(tx, g.Action, ActionState.Unknown, why));
        return new(g.Action, ActionState.Unknown, why);
    }

    public ActionReply Status(long action) => _core.Records.Read(false, db =>
        db.One("SELECT state,reason FROM action WHERE id=?1", action) is { } r ? new ActionReply(action, Enum.Parse<ActionState>(r.S("state")), r.S("reason")) : new(action, ActionState.Refused, "no such action"));

    public List<WaitingItem> Waiting(Connection ben)
    {
        _core.Door.RequireBen(ben);
        return _core.Records.Read(true, db => db.All("SELECT a.*, w.why FROM approval_wait w JOIN action a ON a.id=w.action WHERE w.state='open' ORDER BY w.id")
            .Select(r => new WaitingItem(r.L("id"), r.S("caller"), r.L("command"), r.S("target"), r.S("inputs"), r.LN("max_cost"), r.S("why"))).ToList());
    }

    /// <summary>Ben's yes to one waiting action: a one-time permission for exactly that, then the normal checks again.</summary>
    /// <remarks>
    /// While the job is paused the item keeps waiting. A yes that did not work is taken back whole, so it leaves no permission behind.
    /// </remarks>
    /// <param name="costCap">Needed when the cost could not be bounded: the most Ben allows.</param>
    public ActionReply Approve(Connection ben, long action, long? costCap = null)
    {
        _core.Door.RequireBen(ben);
        if (costCap is { } most && !Ledger.Believable(most)) throw new ArgumentOutOfRangeException(nameof(costCap));
        Go? go = null;
        var reply = _core.Records.Write(true, tx =>
        {
            var a = tx.Db.One("SELECT * FROM action WHERE id=?1 AND state='WaitingForBen'", action);
            if (a is null) return new ActionReply(action, ActionState.Refused, "nothing is waiting under this number");
            var r = new ActionRequest
            {
                RequestNo = a.S("request_no"), Command = a.L("command"), EffectVersion = (int)a.L("effect_version"), Account = a.S("account"),
                Target = a.S("target"), Inputs = a.S("inputs"), StopSeen = a.L("stop_seen"), MaxCostMicros = a.LN("max_cost"),
            };
            var caller = ParseCaller(a.S("caller"));
            if (NotNow(tx, caller) is { } later) return new(action, ActionState.WaitingForBen, later);
            if (!_commands.TryGetValue(r.Command, out var command)) { Move(tx, action, ActionState.Refused, "no such command"); return new(action, ActionState.Refused, "no such command"); }
            var entry = command.Entry;
            // Asking twice about the same thing would only loop, so say what is missing instead.
            if (entry.Rights.HasFlag(Rights.Spend) && r.MaxCostMicros is null && costCap is null) return new(action, ActionState.WaitingForBen, "give the most it may cost");
            tx.Db.Run("SAVEPOINT yes");
            tx.Db.Run("UPDATE approval_wait SET state='approved' WHERE action=?1", action);
            Permissions.Insert(tx, caller.Key, entry with { EffectVersion = r.EffectVersion }, r.Target, a.S("digest"), true, costCap, _core.Stop.Counter,
                RecordStore.Stamp(_core.Now.AddMinutes(10)), "Ben's yes to one waiting action");
            var answer = Decide(tx, action, caller, r, a.S("digest"), out go);
            if (go is null) tx.Db.Run("ROLLBACK TO yes");
            tx.Db.Run("RELEASE yes");
            if (go is not null || answer.State == ActionState.WaitingForBen) return answer;
            if (answer.Reason.StartsWith("limit of") && caller.Kind == CallerKind.Job) Jobs.SetState(tx, caller.Id, "Paused", answer.Reason);
            Move(tx, action, ActionState.Refused, answer.Reason);
            return answer;
        });
        return go is null ? reply : Send(go, null);
    }

    /// <summary>Why a yes cannot work at this moment although it can later. Null when it can.</summary>
    string? NotNow(Tx tx, Caller caller)
    {
        if (_core.Stop.Stopped) return "JARVIS is stopped; it keeps waiting";
        if (RecordStore.Marker(tx.Db, "history_gap") == "1") return "part of the history is missing; look at that first. It keeps waiting";
        if (caller.Kind == CallerKind.Device && tx.Db.Num("SELECT held AS v FROM device WHERE id=?1", caller.Id) == 1) return "the device is held; release it first. It keeps waiting";
        if (caller.Kind != CallerKind.Job) return null;
        if (_core.Stop.JobsPaused) return "jobs are paused; press Resume first. It keeps waiting";
        return tx.Db.One("SELECT state FROM job WHERE id=?1", caller.Id)?.S("state") == "Paused" ? "the job is paused; resume it first. It keeps waiting" : null;
    }

    public bool Refuse(Connection ben, long action)
    {
        _core.Door.RequireBen(ben);
        return _core.Records.Write(true, tx => tx.Db.One("SELECT 1 AS v FROM action WHERE id=?1 AND state='WaitingForBen'", action) is not null && Move(tx, action, ActionState.Refused, "Ben said no"));
    }

    /// <summary>Ben has looked at an Unknown action and says whether it happened and what it cost. Nothing is sent.</summary>
    public bool Settle(Connection ben, long action, bool happened, long cost)
    {
        _core.Door.RequireBen(ben);
        if (!Ledger.Believable(cost)) throw new ArgumentOutOfRangeException(nameof(cost));
        return _core.Records.Write(true, tx => tx.Db.One("SELECT 1 AS v FROM action WHERE id=?1 AND state='Unknown'", action) is not null
            && Move(tx, action, happened ? ActionState.Done : ActionState.Failed, "settled by Ben", cost));
    }

    static Caller ParseCaller(string key) => key.Split(':') switch
    {
        ["ben"] => Caller.Ben,
        ["job", var n] => Caller.Job(long.Parse(n)),
        ["device", var n] => Caller.Device(long.Parse(n)),
        _ => Caller.Unidentified,
    };
}
