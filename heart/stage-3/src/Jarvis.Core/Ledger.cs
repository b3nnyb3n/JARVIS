using Jarvis.Contracts;
using Jarvis.Records;

namespace Jarvis.Core;

/// <summary>Money (pretend in this stage) and action-count reservations. Amounts are millionths of an Australian dollar.</summary>
public static class Ledger
{
    public const long Dollar = 1_000_000;
    public const long RunLimit = Dollar / 2;
    public const long MonthLimit = 15 * Dollar;
    public const int ActionLimit = 20;

    /// <summary>A reported cost above this (A$1,000,000) or below zero is not believed: it is treated as unknown.</summary>
    public const long MostBelieved = Replay.MostMoney;
    internal static bool Believable(long cost) => cost is >= 0 and <= MostBelieved;

    // TOTAL cannot overflow, and is exact far beyond any amount that can occur. Amounts stored before the limit existed are cut to it.
    static string Sum(string amount) => $"CAST(MIN(TOTAL(MIN(MAX({amount},0),{MostBelieved})),4e18) AS INTEGER) AS v";
    // Settled actions count what they cost, held ones what was reserved.
    static readonly string Counted = $"SELECT {Sum("CASE r.state WHEN 'held' THEN r.amount WHEN 'settled' THEN COALESCE(s.amount,0) ELSE 0 END")} FROM reservation r LEFT JOIN spend s ON s.action=r.action WHERE ";

    /// <summary>Called inside the deciding transaction. Limits are per root job, so helpers and restarts share them. Null when reserved.</summary>
    internal static string? Reserve(Tx tx, long action, long root, bool unattended, string month, long amount, bool slot)
    {
        if (amount < 0) return "cost is not valid";
        if (slot && unattended && tx.Db.Num("SELECT COALESCE(SUM(slot),0) AS v FROM reservation WHERE root=?1 AND state<>'released'", root) >= ActionLimit)
            return $"limit of {ActionLimit} changing actions reached";
        if (amount > 0)
        {
            if (amount > MonthLimit || tx.Db.Num(Counted + "r.month=?1", month) > MonthLimit - amount) return "over the A$15 monthly limit";
            if (unattended && (amount > RunLimit || tx.Db.Num(Counted + "r.root=?1", root) > RunLimit - amount)) return "over the A$0.50 limit for an unattended run";
        }
        tx.Db.Run("INSERT INTO reservation(action,root,unattended,month,amount,slot,state) VALUES(?1,?2,?3,?4,?5,?6,'held')", action, root, unattended, month, amount, slot);
        return null;
    }

    public sealed record Money(long Confirmed, long Reserved);
    internal static string Aud(long micros) => "A$" + (micros / (decimal)Dollar).ToString("0.00####", System.Globalization.CultureInfo.InvariantCulture);
    internal static Money Month(Db db, string month) => new(
        db.Num($"SELECT {Sum("amount")} FROM spend WHERE month=?1", month),
        db.Num($"SELECT {Sum("amount")} FROM reservation WHERE month=?1 AND state='held'", month));
}
