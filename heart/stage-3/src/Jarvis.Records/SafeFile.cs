using System.Text.Json;

namespace Jarvis.Records;

/// <summary>Replaces a small file whole: after an interruption either the old or the new one is there, never half of one.</summary>
public static class SafeFile
{
    public static void Replace(string path, string text)
    {
        var temp = path + ".new";
        using (var f = new FileStream(temp, FileMode.Create)) { f.Write(System.Text.Encoding.UTF8.GetBytes(text)); f.Flush(true); }
        File.Move(temp, path, true);
    }
}

/// <summary>
/// numbers.json: the highest numbers that may have been given out, kept apart from the database and the log.
/// It runs ahead in blocks, so it is written rarely and is never behind; a restore goes on after it.
/// </summary>
public static class Numbers
{
    /// <summary>Tables whose numbers are never reused, and how far the file runs ahead for each.</summary>
    public static readonly (string Table, long Block)[] Kept = [("index_entry", 100), ("job", 100), ("action", 1000), ("grant", 100), ("device", 100), ("item", 100)];
    /// <summary>Anything above this is damage, not a number JARVIS could have reached.</summary>
    public const long Limit = 1_000_000_000_000_000;

    /// <summary>Null when the file is missing or cannot be believed.</summary>
    public static Dictionary<string, long>? Read(string file)
    {
        try
        {
            var d = JsonSerializer.Deserialize<Dictionary<string, long>>(File.ReadAllText(file));
            // A file from an older program does not have every table yet.
            return d is { Count: > 0 } && d.Values.All(v => v is >= 0 and <= Limit) ? Kept.ToDictionary(k => k.Table, k => d.GetValueOrDefault(k.Table)) : null;
        }
        catch (Exception e) when (e is IOException or JsonException or UnauthorizedAccessException) { return null; }
    }
    public static void Write(string file, Dictionary<string, long> highest) => SafeFile.Replace(file, JsonSerializer.Serialize(highest));

    public static Dictionary<string, long> InUse(Db db)
    {
        var rows = db.All("SELECT name,seq FROM sqlite_sequence").ToDictionary(r => r.S("name"), r => r.L("seq"));
        return Kept.ToDictionary(k => k.Table, k => rows.GetValueOrDefault(k.Table));
    }

    /// <summary>The next number for this table will be above n.</summary>
    public static void GoOnAfter(Db db, string table, long n)
    {
        if (n <= 0) return;
        if (db.Run("UPDATE sqlite_sequence SET seq=MAX(seq,?2) WHERE name=?1", table, n) == 0) db.Run("INSERT INTO sqlite_sequence(name,seq) VALUES(?1,?2)", table, n);
    }
}

/// <summary>
/// Markers of deleted items: number and time, no content. They are kept in the database, in the action log and in a small
/// file of their own, so that no single old copy can bring an item back.
/// </summary>
public static class Deletions
{
    /// <summary>Null when the file is there but cannot be believed.</summary>
    public static Dictionary<long, string>? Read(string file)
    {
        if (!File.Exists(file)) return [];
        try { return JsonSerializer.Deserialize<Dictionary<long, string>>(File.ReadAllText(file)) is { } d && d.Keys.All(k => k is > 0 and <= Numbers.Limit) ? d : null; }
        catch (JsonException) { return null; }
    }
    public static void Write(string file, IReadOnlyDictionary<long, string> markers) => SafeFile.Replace(file, JsonSerializer.Serialize(markers));

    public static Dictionary<long, string> In(Db db) => db.All("SELECT item,at FROM deletion").ToDictionary(r => r.L("item"), r => r.S("at"));

    /// <summary>Removes every marked item and makes the word search again from what is left. Can be repeated.</summary>
    public static void Apply(Db db, IReadOnlyDictionary<long, string> markers)
    {
        foreach (var (item, at) in markers) db.Run("INSERT OR IGNORE INTO deletion(item,at) VALUES(?1,?2)", item, at);
        db.Run("DELETE FROM item WHERE id IN (SELECT item FROM deletion)");
        Numbers.GoOnAfter(db, "item", db.Num("SELECT MAX(item) AS v FROM deletion")); // or a new item could fall under an old marker
        RebuildSearch(db);
    }

    public static void RebuildSearch(Db db)
    {
        db.Run("DROP TABLE item_search");
        db.Run("CREATE VIRTUAL TABLE item_search USING fts5(text)");
        db.Run("INSERT INTO item_search(rowid,text) SELECT id,text FROM item");
    }
}
