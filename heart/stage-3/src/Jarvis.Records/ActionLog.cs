using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;

namespace Jarvis.Records;

public sealed record LogEntry(long N, string Hash, JsonObject Data)
{
    public string Id => (string)Data["id"]!;
    public string Kind => (string)Data["k"]!;
    public long L(string f) => (long?)Data[f] ?? 0;
    public string S(string f) => (string?)Data[f] ?? "";
}

/// <param name="Problem">Null when every entry is numbered and chained correctly.</param>
/// <param name="GoodLength">Bytes up to the end of the last whole entry.</param>
public sealed record LogCheck(string? Problem, List<LogEntry> Entries, long GoodLength, bool TornTail)
{
    public long LastN => Entries.Count == 0 ? 0 : Entries[^1].N;
    public string LastHash => Entries.Count == 0 ? ActionLog.Start : Entries[^1].Hash;
}

/// <summary>
/// Append-only text file kept beside the database. Each line: hash, hash of the line before, number, data.
/// A changed, missing or reordered line breaks the chain. It holds numbers and states, never content.
/// </summary>
public sealed class ActionLog : IDisposable
{
    public static readonly string Start = new('0', 64);
    readonly FileStream _file;
    public long LastN { get; private set; }
    public string LastHash { get; private set; }

    public ActionLog(string path, LogCheck state)
    {
        _file = new FileStream(path, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.Read);
        if (state.TornTail)
        {
            // Cut short by a crash while being written, so nothing was sent on the strength of it. Kept beside the log.
            _file.Position = state.GoodLength;
            var torn = new byte[_file.Length - state.GoodLength];
            _file.ReadExactly(torn);
            File.WriteAllBytes($"{path}.torn-{DateTime.Now:yyyyMMdd-HHmmss-fff}", torn);
            _file.SetLength(state.GoodLength);
        }
        _file.Position = _file.Length;
        LastN = state.LastN;
        LastHash = state.LastHash;
    }

    static string HashOf(string prev, long n, string json) =>
        Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes($"{prev} {n} {json}")));

    /// <summary>Adds entries and returns only once Windows says they are on the disk.</summary>
    public void Append(IEnumerable<string> entries)
    {
        var sb = new StringBuilder();
        long n = LastN; string hash = LastHash;
        foreach (var json in entries)
        {
            n++;
            var h = HashOf(hash, n, json);
            sb.Append(h).Append(' ').Append(hash).Append(' ').Append(n).Append(' ').Append(json).Append('\n');
            hash = h;
        }
        long before = _file.Length;
        try { _file.Write(Encoding.UTF8.GetBytes(sb.ToString())); _file.Flush(flushToDisk: true); }
        catch { try { _file.SetLength(before); } catch (IOException) { } throw; }
        (LastN, LastHash) = (n, hash);
    }

    public static LogCheck Check(string path)
    {
        var entries = new List<LogEntry>();
        if (!File.Exists(path)) return new(null, entries, 0, false);
        byte[] all;
        using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
        { all = new byte[f.Length]; f.ReadExactly(all); }
        string prev = Start; long n = 0; int at = 0;
        while (at < all.Length)
        {
            int nl = Array.IndexOf(all, (byte)'\n', at);
            if (nl < 0) return new(null, entries, at, true);
            var parts = Encoding.UTF8.GetString(all, at, nl - at).Split(' ', 4);
            if (parts.Length != 4 || parts[1] != prev || parts[2] != (n + 1).ToString() || HashOf(prev, n + 1, parts[3]) != parts[0])
                return new($"entry {n + 1} does not follow from the one before", entries, at, false);
            entries.Add(new(++n, parts[0], JsonNode.Parse(parts[3])!.AsObject()));
            prev = parts[0];
            at = nl + 1;
        }
        return new(null, entries, at, false);
    }

    /// <summary>The last entries, for showing. Reads only the end of the file and does not check the chain.</summary>
    public static List<JsonObject> Tail(string path, int bytes = 512 * 1024)
    {
        if (!File.Exists(path)) return [];
        byte[] end; bool cut;
        using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
        { cut = f.Length > bytes; f.Position = cut ? f.Length - bytes : 0; end = new byte[f.Length - f.Position]; f.ReadExactly(end); }
        var found = new List<JsonObject>();
        foreach (var line in Encoding.UTF8.GetString(end).Split('\n').Skip(cut ? 1 : 0))
            try { if (line.Split(' ', 4) is [_, _, _, var json]) found.Add(JsonNode.Parse(json)!.AsObject()); }
            catch (System.Text.Json.JsonException) { } // the last line may still be being written
        return found;
    }

    public void Dispose() => _file.Dispose();
}
