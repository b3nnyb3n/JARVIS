using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Jarvis.Records;

/// <summary>The backup key, locked twice: by Windows for daily use, and by Ben's passphrase for another PC. The key and the passphrase are never stored open.</summary>
public sealed record KeyCopies(string Windows, string Salt, int Rounds, string Nonce, string ByPassphrase)
{
    const int MakeRounds = 1_000_000;
    static readonly byte[] For = "jarvis-backup-key"u8.ToArray();

    // The same passphrase typed on another keyboard can come in another Unicode form.
    static byte[] FromPassphrase(string passphrase, byte[] salt, int rounds) =>
        Rfc2898DeriveBytes.Pbkdf2(Encoding.UTF8.GetBytes(passphrase.Normalize(NormalizationForm.FormKC)), salt, rounds, HashAlgorithmName.SHA256, 32);

    public static (KeyCopies Copies, byte[] Key) Make(string passphrase)
    {
        byte[] key = RandomNumberGenerator.GetBytes(32), salt = RandomNumberGenerator.GetBytes(16), nonce = RandomNumberGenerator.GetBytes(12), sealedKey = new byte[48];
        using (var gcm = new AesGcm(FromPassphrase(passphrase, salt, MakeRounds), 16)) gcm.Encrypt(nonce, key, sealedKey.AsSpan(0, 32), sealedKey.AsSpan(32), For);
        var made = new KeyCopies(LockByWindows(key), Convert.ToBase64String(salt), MakeRounds, Convert.ToBase64String(nonce), Convert.ToBase64String(sealedKey));
        // Both copies must open before anything relies on them.
        if (!key.SequenceEqual(made.OpenByWindows() ?? []) || !key.SequenceEqual(made.OpenByPassphrase(passphrase) ?? [])) throw new CryptographicException("the new backup key could not be opened again");
        return (made, key);
    }

    public static string LockByWindows(byte[] key) => Convert.ToBase64String(ProtectedData.Protect(key, For, DataProtectionScope.CurrentUser));

    /// <summary>Null on another PC or for another Windows user.</summary>
    public byte[]? OpenByWindows()
    {
        try { return ProtectedData.Unprotect(Convert.FromBase64String(Windows), For, DataProtectionScope.CurrentUser) is { Length: 32 } k ? k : null; }
        catch (Exception e) when (e is CryptographicException or FormatException) { return null; }
    }

    /// <summary>Null when the passphrase is not the right one.</summary>
    public byte[]? OpenByPassphrase(string passphrase)
    {
        try
        {
            if (Rounds is < 100_000 or > 20_000_000) return null; // not one of ours; a huge number would only keep the PC busy
            var data = Convert.FromBase64String(ByPassphrase); var key = new byte[32];
            if (data.Length != 48) return null;
            using var gcm = new AesGcm(FromPassphrase(passphrase, Convert.FromBase64String(Salt), Rounds), 16);
            gcm.Decrypt(Convert.FromBase64String(Nonce), data.AsSpan(0, 32), data.AsSpan(32), key, For);
            return key;
        }
        catch (Exception e) when (e is CryptographicException or FormatException or ArgumentException) { return null; }
    }
}

/// <summary>What can be read of a backup without its key. No content. It is part of what the encryption protects, so a changed one is noticed.</summary>
/// <param name="Set">The same for all backups of one JARVIS, so that one never overwrites another's.</param>
/// <param name="LogHash">The last log entry in it; tells whether anything changed since.</param>
public sealed record BackupHeader(int Format, string Id, string Set, DateTimeOffset At, string Program, int Layout, long LogN, string LogHash, string Salt, KeyCopies Key);

/// <summary>
/// One encrypted file holding a whole set: database, action log, deletion markers, numbers. AES-256-GCM from .NET, in pieces of 1 MB.
/// Each piece is tied to the header, its place and whether it is the last, so a changed, moved, missing or cut off piece is refused.
/// </summary>
public static class BackupFile
{
    public const string Database = "core.db", Log = "action.log", Deletions = "deletions.json", Numbers = "numbers.json";
    static readonly string[] Names = [Database, Log, Deletions, Numbers];
    static readonly byte[] Magic = "JARVIS-BACKUP-1\n"u8.ToArray();
    const int Piece = 1 << 20;

    public sealed class NotUsableException(string why) : Exception(why);

    static byte[] KeyFor(BackupHeader h, byte[] key) => HKDF.DeriveKey(HashAlgorithmName.SHA256, key, 32, Convert.FromBase64String(h.Salt), "jarvis-backup-file"u8.ToArray());

    /// <summary>Encrypts and decrypts piece n. The key is used for one file only, so a counter is a safe nonce.</summary>
    sealed class Sealer(BackupHeader h, byte[] header, byte[] key) : IDisposable
    {
        readonly AesGcm _gcm = new(KeyFor(h, key), 16);
        readonly byte[] _nonce = new byte[12], _extra = [.. SHA256.HashData(header), 0];
        long _n;
        void Next(bool last) { BinaryPrimitives.WriteInt64LittleEndian(_nonce, _n++); _extra[^1] = last ? (byte)1 : (byte)0; }
        public void Seal(ReadOnlySpan<byte> open, Span<byte> closed, Span<byte> tag, bool last) { Next(last); _gcm.Encrypt(_nonce, open, closed, tag, _extra); }
        public void Open(ReadOnlySpan<byte> closed, ReadOnlySpan<byte> tag, Span<byte> open, bool last) { Next(last); _gcm.Decrypt(_nonce, closed, tag, open, _extra); }
        public void Dispose() => _gcm.Dispose();
    }

    public static void Write(string file, BackupHeader h, byte[] key, string folder, CancellationToken cancel)
    {
        var header = JsonSerializer.SerializeToUtf8Bytes(h);
        using var to = new FileStream(file, FileMode.CreateNew);
        to.Write(Magic); WriteInt(to, header.Length); to.Write(header);
        using (var s = new Sealer(h, header, key))
        {
            byte[] open = new byte[Piece], closed = new byte[Piece], tag = new byte[16]; int have = 0;
            void Flush(bool last)
            {
                cancel.ThrowIfCancellationRequested();
                s.Seal(open.AsSpan(0, have), closed.AsSpan(0, have), tag, last);
                to.WriteByte(last ? (byte)1 : (byte)0); WriteInt(to, have); to.Write(closed, 0, have); to.Write(tag);
                have = 0;
            }
            void Put(ReadOnlySpan<byte> b)
            {
                while (b.Length > 0) { int n = Math.Min(b.Length, Piece - have); b[..n].CopyTo(open.AsSpan(have)); have += n; b = b[n..]; if (have == Piece) Flush(false); }
            }
            foreach (var (name, i) in Names.Select((n, i) => (n, i)))
            {
                var path = Path.Combine(folder, name);
                if (!File.Exists(path)) continue;
                using var from = File.OpenRead(path);
                var about = new byte[9]; about[0] = (byte)i; BinaryPrimitives.WriteInt64LittleEndian(about.AsSpan(1), from.Length);
                Put(about);
                var part = new byte[81920]; long left = from.Length;
                while (left > 0) { int n = from.Read(part, 0, (int)Math.Min(part.Length, left)); if (n == 0) throw new EndOfStreamException(); Put(part.AsSpan(0, n)); left -= n; }
            }
            Flush(true);
            CryptographicOperations.ZeroMemory(open);
        }
        to.Flush(true);
    }

    static void WriteInt(Stream s, int v) { Span<byte> b = stackalloc byte[4]; BinaryPrimitives.WriteInt32LittleEndian(b, v); s.Write(b); }
    static int ReadInt(Stream s) { Span<byte> b = stackalloc byte[4]; s.ReadExactly(b); return BinaryPrimitives.ReadInt32LittleEndian(b); }

    static (BackupHeader Header, byte[] Bytes) ReadHeader(Stream s)
    {
        var magic = new byte[Magic.Length]; s.ReadExactly(magic);
        int n = magic.SequenceEqual(Magic) ? ReadInt(s) : 0;
        if (n is < 2 or > 65536) throw new NotUsableException("this is not a JARVIS backup");
        var bytes = new byte[n]; s.ReadExactly(bytes);
        return JsonSerializer.Deserialize<BackupHeader>(bytes) is { Format: 1, Id.Length: > 0, Set.Length: > 0, Salt: not null, Key: not null } h ? (h, bytes) : throw new NotUsableException("this backup is of a kind this program does not know");
    }

    /// <summary>Null when it is not there or not a backup.</summary>
    public static BackupHeader? TryHeader(string file)
    {
        try { using var f = File.OpenRead(file); return ReadHeader(f).Header; }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or NotUsableException or JsonException or NotSupportedException or ArgumentException) { return null; }
    }

    /// <summary>Unpacks into a new folder. Nothing in it may be used unless this returns.</summary>
    public static BackupHeader Extract(string file, Func<BackupHeader, byte[]?> open, string folder, CancellationToken cancel = default)
    {
        try
        {
            using var from = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.Read);
            var (h, header) = ReadHeader(from);
            var key = open(h) ?? throw new NotUsableException("the key does not open this backup");
            Directory.CreateDirectory(folder);
            using var s = new Sealer(h, header, key);
            byte[] plain = new byte[Piece], closed = new byte[Piece], tag = new byte[16], about = new byte[9];
            int aboutHave = 0; long left = 0; FileStream? to = null; int next = 0;
            try
            {
                for (bool last = false; !last;)
                {
                    cancel.ThrowIfCancellationRequested();
                    last = from.ReadByte() switch { 0 => false, 1 => true, _ => throw new EndOfStreamException() };
                    int n = ReadInt(from);
                    if (n is < 0 or > Piece) throw new NotUsableException("the backup is damaged");
                    from.ReadExactly(closed, 0, n); from.ReadExactly(tag);
                    s.Open(closed.AsSpan(0, n), tag, plain.AsSpan(0, n), last);
                    for (int at = 0; at < n;)
                    {
                        if (to is null)
                        {
                            int take = Math.Min(9 - aboutHave, n - at);
                            Array.Copy(plain, at, about, aboutHave, take); at += take; aboutHave += take;
                            if (aboutHave < 9) break;
                            aboutHave = 0; left = BinaryPrimitives.ReadInt64LittleEndian(about.AsSpan(1));
                            // Only our own names, each once and in order, so a file can never land anywhere else.
                            if (about[0] < next || about[0] >= Names.Length || left < 0) throw new NotUsableException("the backup is damaged");
                            next = about[0] + 1;
                            to = new FileStream(Path.Combine(folder, Names[about[0]]), FileMode.CreateNew);
                        }
                        int put = (int)Math.Min(left, n - at);
                        to.Write(plain, at, put); at += put; left -= put;
                        if (left == 0) { to.Flush(true); to.Dispose(); to = null; }
                    }
                }
                if (to is not null || aboutHave > 0 || from.ReadByte() >= 0) throw new NotUsableException("the backup is not complete");
            }
            finally { to?.Dispose(); }
            return h;
        }
        catch (Exception e) when (e is CryptographicException or EndOfStreamException or JsonException or FormatException) { throw new NotUsableException("the backup is damaged or was changed"); }
    }
}

/// <summary>backup.json. Holds the locked key copies and where the second copy goes. Not part of the database, so a restore does not change it.</summary>
public sealed record BackupSettings(string Set, KeyCopies? Key, string? Second)
{
    public const string Latest = "latest.jbk", Earlier = "earlier.jbk", Checked = "checked.jbk";

    /// <summary>If the file is lost, the newest backup itself still knows the key copies.</summary>
    public static BackupSettings Read(Paths p)
    {
        try { if (JsonSerializer.Deserialize<BackupSettings>(File.ReadAllText(p.BackupSettings)) is { Set.Length: > 0 } s) return s; }
        catch (Exception e) when (e is FileNotFoundException or DirectoryNotFoundException or JsonException) { }
        return Files(p, null).Select(BackupFile.TryHeader).FirstOrDefault(h => h is not null) is { } last
            ? new(last.Set, last.Key, null) : new(Guid.NewGuid().ToString("N"), null, null);
    }
    public void Write(string file) => SafeFile.Replace(file, JsonSerializer.Serialize(this));

    /// <summary>Newest first; the second drive last.</summary>
    public static IEnumerable<string> Files(Paths p, string? second) =>
        new[] { p.Backups, second }.OfType<string>().SelectMany(d => new[] { Path.Combine(d, Latest), Path.Combine(d, Earlier) }).Where(File.Exists);

    /// <summary>
    /// Puts a checked new backup in place. The one before is only replaced by one that is about a day newer, so two quick
    /// restarts or presses can never replace both good ones. A latest one that cannot be read never pushes out a good one.
    /// </summary>
    public static void Rotate(string folder, string fresh)
    {
        string latest = Path.Combine(folder, Latest), earlier = Path.Combine(folder, Earlier);
        if (BackupFile.TryHeader(latest) is { } l && (BackupFile.TryHeader(earlier) is not { } e || l.At - e.At >= RecordStore.AlmostADay)) File.Move(latest, earlier, true);
        File.Move(fresh, latest, true);
    }
}
