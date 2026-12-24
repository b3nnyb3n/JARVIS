using System.Collections.Concurrent;
using Jarvis.Contracts;
using Jarvis.Records;

namespace Jarvis.Core;

public sealed record IndexEntry(long Number, string Kind, string Key, int EffectVersion, Rule Rule, Rights Rights, bool Retired);

/// <summary>Permanent numbers for every command, control, add-on and check. Numbers are never reused; entries are only retired.</summary>
public sealed class Index(RecordStore records)
{
    readonly ConcurrentDictionary<string, IndexEntry> _byKey = new();

    /// <summary>Same key, same number, for ever. A raised effect version stops old grants from fitting.</summary>
    internal IndexEntry Register(string kind, string key, int version = 1, Rule rule = Rule.Free, Rights rights = Rights.None, bool benButton = false)
    {
        var entry = records.Write(true, tx =>
        {
            var old = tx.Db.One("SELECT * FROM index_entry WHERE key=?1", key);
            if (old is not null)
            {
                if (old.S("kind") != kind) throw new InvalidOperationException($"{key} is already a {old.S("kind")}");
                if (version < old.L("effect_version")) throw new InvalidOperationException($"{key}: effect version cannot go down");
                bool same = version == old.L("effect_version") && (long)rule == old.L("rule") && (long)rights == old.L("rights");
                if (same) return From(old);
                if (version == old.L("effect_version")) throw new InvalidOperationException($"{key}: what it does changed without a new effect version");
                tx.Db.Run("UPDATE index_entry SET effect_version=?2, rule=?3, rights=?4 WHERE key=?1", key, version, rule, rights);
            }
            else tx.Db.Run("INSERT INTO index_entry(kind,key,effect_version,rule,rights) VALUES(?1,?2,?3,?4,?5)", kind, key, version, rule, rights);
            var row = From(tx.Db.One("SELECT * FROM index_entry WHERE key=?1", key)!);
            tx.Log("index", ("num", row.Number), ("kind", kind), ("key", key), ("ver", version), ("rule", (int)rule), ("rights", (int)rights));
            // Ben's buttons carry his standing grant. A later effect version needs his fresh decision.
            if (old is null && benButton) Permissions.Insert(tx, "ben", row, "*", null, false, null, 0, null, "Ben's standing grant for his own buttons");
            return row;
        });
        return _byKey[key] = entry;
    }

    internal void Retire(string key)
    {
        records.Write(true, tx =>
        {
            if (tx.Db.One("SELECT number FROM index_entry WHERE key=?1 AND retired=0", key) is not { } row) return;
            tx.Db.Run("UPDATE index_entry SET retired=1 WHERE key=?1", key);
            tx.Log("retire", ("num", row.L("number"))); // so that a restore keeps it retired
        });
        if (_byKey.TryGetValue(key, out var e)) _byKey[key] = e with { Retired = true };
    }

    public IndexEntry this[string key] => _byKey[key];
    public IReadOnlyCollection<IndexEntry> All => [.. _byKey.Values.OrderBy(e => e.Number)];

    internal static IndexEntry From(Row r) =>
        new(r.L("number"), r.S("kind"), r.S("key"), (int)r.L("effect_version"), (Rule)r.L("rule"), (Rights)r.L("rights"), r.B("retired"));
}
