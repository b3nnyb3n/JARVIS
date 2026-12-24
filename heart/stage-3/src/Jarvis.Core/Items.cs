using Jarvis.Records;

namespace Jarvis.Core;

public sealed record Item(long Id, string Text, DateTimeOffset Created);

/// <summary>Test items only, to show that deleting is for good. Real memories get their own store and add-on later (design 005).</summary>
public sealed class Items
{
    readonly JarvisCore _core;
    internal Items(JarvisCore core) => _core = core;

    public long Add(Connection ben, string text)
    {
        _core.Door.RequireBen(ben);
        text = text.Trim();
        if (text.Length is 0 or > 2000) throw new InvalidOperationException("type 1 to 2,000 characters");
        return _core.Records.Write(true, tx =>
        {
            tx.Db.Run("INSERT INTO item(text,source,created) VALUES(?1,'Ben, test',?2)", text, tx.Now);
            long id = tx.Db.LastId;
            tx.Db.Run("INSERT INTO item_search(rowid,text) VALUES(?1,?2)", id, text);
            tx.Log("item", ("item", id)); // the number only
            return id;
        });
    }

    /// <summary>Every word must be in it. No words: the newest ones.</summary>
    public List<Item> Find(Connection ben, string words)
    {
        _core.Door.RequireBen(ben);
        var match = string.Join(' ', words.Split(' ', StringSplitOptions.RemoveEmptyEntries).Select(w => $"\"{w.Replace("\"", "\"\"")}\"*"));
        return _core.Records.Read(true, db => match == ""
                ? db.All("SELECT id,text,created FROM item ORDER BY id DESC LIMIT 100")
                : db.All("SELECT i.id,i.text,i.created FROM item_search s JOIN item i ON i.id=s.rowid WHERE item_search MATCH ?1 ORDER BY i.id DESC LIMIT 100", match))
            .Select(r => new Item(r.L("id"), r.S("text"), DateTimeOffset.Parse(r.S("created"), System.Globalization.CultureInfo.InvariantCulture))).ToList();
    }

    public void Delete(Connection ben, long id)
    {
        _core.Door.RequireBen(ben);
        try { if (!_core.Records.Delete(id)) throw new InvalidOperationException($"there is no item {id}"); }
        catch (SqliteException) { throw new InvalidOperationException("the records are busy. The marker is saved, so the item goes at the next start at the latest"); }
    }
}
