using System.Security.Cryptography;
using Jarvis.Contracts;
using Jarvis.Records;

namespace Jarvis.Core;

/// <summary>Grants and withdrawals. Only Ben's connection can make, withdraw or release one.</summary>
public sealed class Permissions(RecordStore records, Door door, Func<DateTimeOffset> clock, Func<long> stopCounter)
{
    internal static long Insert(Tx tx, string subject, IndexEntry cmd, string target, string? digest, bool once, long? costCap, long stop, string? ends, string decision)
    {
        tx.Db.Run("""
            INSERT INTO "grant"(subject,command,effect_version,rights,target,digest,single_use,cost_cap,stop_counter,starts,ends,decision)
            VALUES(?1,?2,?3,?4,?5,?6,?7,?8,?9,?10,?11,?12)
            """, subject, cmd.Number, cmd.EffectVersion, cmd.Rights, target, digest, once, costCap, stop, tx.Now, ends, decision);
        long id = tx.Db.LastId;
        tx.Log("grant", ("grant", id), ("who", subject), ("num", cmd.Number), ("once", once));
        return id;
    }

    /// <summary>Standing permission for one caller, one command and one target ("*" at the end matches any ending).</summary>
    public long Grant(Connection ben, Caller who, IndexEntry command, string target, TimeSpan? lasts = null)
    {
        door.RequireBen(ben);
        if (who.Kind is CallerKind.Unidentified) throw new ArgumentException("nobody to grant to");
        if (command.Rule != Rule.Free && who.Kind != CallerKind.Ben) throw new ArgumentException("this command cannot have a standing grant");
        return records.Write(true, tx => Insert(tx, who.Key, command, target, null, false, null, stopCounter(), Ends(lasts), "Ben"));
    }

    /// <summary>Permission for one use of exactly this action by this caller.</summary>
    public long GrantOnce(Connection ben, Caller who, IndexEntry command, ActionRequest exact, TimeSpan? lasts = null)
    {
        door.RequireBen(ben);
        if (command.Rule == Rule.BenOnly) throw new ArgumentException("this command is Ben's alone");
        if (exact.Command != command.Number) throw new ArgumentException("the request is for another command");
        return records.Write(true, tx => Insert(tx, who.Key, command, exact.Target, Digest(who, exact), true, exact.MaxCostMicros, stopCounter(), Ends(lasts ?? TimeSpan.FromMinutes(10)), "Ben, once"));
    }

    /// <summary>Its own record, which always wins, also after a restore.</summary>
    public void Withdraw(Connection ben, long grant)
    {
        door.RequireBen(ben);
        records.Write(true, tx =>
        {
            if (tx.Db.Run("INSERT OR IGNORE INTO withdrawal(grant_id,at) VALUES(?1,?2)", grant, tx.Now) > 0) tx.Log("withdraw", ("grant", grant));
        });
    }

    /// <summary>Ben has looked at a grant that was held after an unclean end.</summary>
    public void Release(Connection ben, long grant)
    {
        door.RequireBen(ben);
        records.Write(true, tx => { tx.Db.Run("UPDATE \"grant\" SET held=0 WHERE id=?1", grant); tx.Log("grant-released", ("grant", grant)); });
    }

    string? Ends(TimeSpan? lasts) => lasts is { } l ? RecordStore.Stamp(clock() + l) : null;

    /// <summary>Everything a one-time permission is tied to: caller (which names the job), action, account, target, inputs, cost and meaning.</summary>
    internal static string Digest(Caller c, ActionRequest r) => Convert.ToHexString(SHA256.HashData(DeviceProof.Bytes(
        c.Key, r.Command.ToString(), r.EffectVersion.ToString(), r.Account, r.Target, r.Inputs, r.MaxCostMicros?.ToString() ?? "none")));

    internal static bool TargetFits(string granted, string asked) =>
        granted.EndsWith('*') ? asked.StartsWith(granted[..^1], StringComparison.Ordinal) : granted == asked;

    internal sealed record Fit(List<Row> Use, bool ExactYes, long? CostCap, string Why);

    /// <summary>The live grants that cover this action, read inside the deciding transaction.</summary>
    internal static Fit Find(Tx tx, Caller caller, IndexEntry cmd, string target, string digest, long stop, bool costUnbounded)
    {
        var why = "no permission for this";
        var use = new List<Row>(); var have = Rights.None; bool exact = false; long? cap = null;
        // Standing grants first, so a one-time permission is not used up when it is not needed. An "ask" command only accepts exact ones.
        foreach (var g in tx.Db.All("""
            SELECT g.*, w.grant_id AS withdrawn FROM "grant" g LEFT JOIN withdrawal w ON w.grant_id=g.id
            WHERE g.subject=?1 AND g.command=?2 ORDER BY g.single_use, g.id DESC
            """, caller.Key, cmd.Number))
        {
            bool once = g.B("single_use");
            if (once ? g.S("digest") != digest : cmd.Rule != Rule.Free && caller.Kind != CallerKind.Ben) continue;
            string? bad =
                g.LN("withdrawn") is not null ? "permission was withdrawn" :
                g.LN("used_by") is not null ? "one-time permission was already used" :
                g.B("held") ? "permission is held until Ben has looked" :
                g.L("effect_version") != cmd.EffectVersion ? "what this command does has changed since permission was given" :
                string.CompareOrdinal(g.S("starts"), tx.Now) > 0 || (g.SN("ends") is { } e && string.CompareOrdinal(e, tx.Now) <= 0) ? "permission has expired" :
                once && g.L("stop_counter") != stop ? "permission was given before the last Stop" :
                !TargetFits(g.S("target"), target) ? "permission does not cover this target" : null;
            if (bad is not null) { why = bad; continue; }
            var rights = (Rights)g.L("rights");
            // An unbounded cost also needs Ben's exact yes with its cap, even when a standing grant covers the rest.
            bool givesCap = once && costUnbounded && g.LN("cost_cap") is not null;
            if (use.Count > 0 && (rights & ~have) == 0 && !givesCap) continue;
            use.Add(g); have |= rights;
            if (once) { exact = true; if (g.LN("cost_cap") is { } c) cap = Math.Min(cap ?? c, c); }
        }
        bool covered = use.Count > 0 && (cmd.Rights & ~have) == 0;
        return new(covered ? use : [], covered && exact, cap, why);
    }
}
