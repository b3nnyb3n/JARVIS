using Jarvis.Contracts;

namespace Jarvis.Records;

/// <summary>
/// Brings an older database up to the log. It carries forward what must not be lost: withdrawals, Stop, used
/// permissions, money, cut-offs and every number handed out. It never re-creates a permission or a pairing,
/// and never sends anything: an action with no recorded end becomes Unknown.
/// </summary>
public static class Replay
{
    /// <summary>Entries that change nothing a restore has to carry forward. Any kind that is in neither place is reported, never skipped in silence.</summary>
    static readonly HashSet<string> NothingToDo = ["job-state", "grant", "grant-released", "unclean-end", "gap-accepted", "device", "device-released", "restored",
        "item", "screen-refused", "backup-key", "backup-folder"];

    /// <returns>The kinds of entry this program does not know, with how often each came. The caller must tell Ben.</returns>
    public static IReadOnlyDictionary<string, int> Apply(Db db, IEnumerable<LogEntry> entries)
    {
        var unknown = new Dictionary<string, int>();
        var max = new Dictionary<string, long>();
        void Seen(string table, long n) { if (n > max.GetValueOrDefault(table)) max[table] = n; }
        foreach (var e in entries)
        {
            long job = e.L("job"), act = e.L("act");
            Seen("job", job); Seen("action", act); Seen("grant", e.L("grant")); Seen("device", e.L("dev")); Seen("index_entry", e.L("num")); Seen("item", e.L("item"));
            switch (e.Kind)
            {
                case "index":
                    // OR IGNORE: after an earlier gap the same name can have an older number here. That one stays; the other is only never reused.
                    db.Run("INSERT OR IGNORE INTO index_entry(number,kind,key,effect_version,rule,rights) VALUES(?1,?2,?3,?4,?5,?6)",
                        e.L("num"), e.S("kind"), e.S("key"), e.L("ver"), e.L("rule"), e.L("rights"));
                    db.Run("UPDATE index_entry SET effect_version=?3, rule=?4, rights=?5 WHERE number=?1 AND key=?2",
                        e.L("num"), e.S("key"), e.L("ver"), e.L("rule"), e.L("rights"));
                    break;
                case "retire":
                    db.Run("UPDATE index_entry SET retired=1 WHERE number=?1", e.L("num"));
                    break;
                case "job":
                    db.Run("INSERT OR IGNORE INTO job(id,root,parent,name,goal,done_when,owner,unattended,state,reason,workspace,step_limit,created) VALUES(?1,?2,?3,'(details lost in restore)','','','ben',?4,'Stopped','restored from the log only',NULL,0,?5)",
                        job, e.L("root"), e.L("parent") is > 0 and var p ? p : null, e.L("unatt"), e.S("t"));
                    break;
                case "job-state" when e.S("st") is "Stopped" or "Finished":
                    db.Run("UPDATE job SET state=?2, reason='from the log' WHERE id=?1", job, e.S("st"));
                    break;
                case "withdraw":
                    db.Run("INSERT OR IGNORE INTO withdrawal(grant_id,at) VALUES(?1,?2)", e.L("grant"), e.S("t"));
                    break;
                case "intent":
                    db.Run("""
                        INSERT INTO action(id,request_no,caller,job,command,effect_version,account,target,inputs,max_cost,digest,stop_seen,state,reason,attempt,created,changed)
                        VALUES(?1,?2,?3,?4,?5,?6,'','','',NULL,'',0,'Unknown','restored from the log',?7,?8,?8)
                        ON CONFLICT(id) DO UPDATE SET state='Unknown', reason='restored from the log', attempt=?7, changed=?8
                        """, act, e.S("req"), e.S("caller"), job > 0 ? job : null, e.L("num"), e.L("ver"), e.S("attempt"), e.S("t"));
                    db.Run("INSERT OR IGNORE INTO reservation(action,root,unattended,month,amount,slot,state) VALUES(?1,?2,?3,?4,?5,?6,'held')", act, e.L("root"), e.L("unatt"), e.S("month"), e.L("amt"), e.L("slot"));
                    foreach (var g in e.S("once").Split(',', StringSplitOptions.RemoveEmptyEntries))
                        db.Run("UPDATE \"grant\" SET used_by=?2 WHERE id=?1 AND used_by IS NULL", long.Parse(g), act);
                    break;
                case "cost": // reported above what was reserved
                    RaiseCost(db, act, e.L("amt"));
                    break;
                case "action":
                    db.Run("UPDATE action SET state=?2, reason='from the log', changed=?3 WHERE id=?1", act, e.S("st"), e.S("t"));
                    Money(db, act, Enum.Parse<ActionState>(e.S("st")), e.L("cost"), e.S("t"));
                    break;
                case "stop":
                    db.Run("UPDATE stop_state SET counter=MAX(counter,?1), stopped=1", e.L("counter"));
                    break;
                case "resume": // one from before the last Stop does not undo it
                    db.Run("UPDATE stop_state SET counter=?1, stopped=0 WHERE counter<=?1", e.L("counter"));
                    break;
                case "delete":
                    db.Run("INSERT OR IGNORE INTO deletion(item,at) VALUES(?1,?2)", e.L("item"), e.S("t"));
                    db.Run("DELETE FROM item WHERE id=?1", e.L("item"));
                    break;
                case "cutoff":
                    db.Run("UPDATE device SET cut=1 WHERE id=?1", e.L("dev"));
                    break;
                default:
                    if (!NothingToDo.Contains(e.Kind)) unknown[e.Kind] = unknown.GetValueOrDefault(e.Kind) + 1;
                    break;
            }
        }
        foreach (var (table, n) in max) Numbers.GoOnAfter(db, table, n);
        return unknown;
    }

    /// <summary>No single amount above A$1,000,000 is believed or stored, so no sum of them can overflow.</summary>
    public const long MostMoney = 1_000_000L * 1_000_000;

    /// <summary>Holds more for an action than was reserved, because more was reported. Never less.</summary>
    public static void RaiseCost(Db db, long action, long cost) =>
        db.Run("UPDATE reservation SET amount=MAX(amount,?2) WHERE action=?1 AND state='held'", action, Math.Clamp(cost, 0, MostMoney));

    /// <summary>What a state means for the money held for an action. Used live and in replay, so both agree.</summary>
    public static void Money(Db db, long action, ActionState state, long cost, string now)
    {
        cost = Math.Clamp(cost, 0, MostMoney); // an older log may hold a value from before this limit
        switch (state)
        {
            case ActionState.Done or ActionState.Failed:
                if (db.Run("UPDATE reservation SET state='settled' WHERE action=?1 AND state='held'", action) > 0 && cost > 0)
                    db.Run("INSERT INTO spend(action,root,month,amount,at) SELECT action,root,month,?2,?3 FROM reservation WHERE action=?1", action, cost, now);
                break;
            case ActionState.Cancelled: // never sent, so neither money nor action slot was used
                db.Run("UPDATE reservation SET state='released' WHERE action=?1 AND state='held'", action);
                break;
            // Unknown: stays held until Ben settles it.
        }
    }
}
