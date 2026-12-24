using System.Globalization;
using System.Text.Json.Nodes;

namespace Jarvis.Records;

public sealed class Paths(string dir)
{
    public string Dir { get; } = Path.GetFullPath(dir);
    public string Database => Path.Combine(Dir, "core.db");
    public string Log => Path.Combine(Dir, "action.log");
    public string Lock => Path.Combine(Dir, "core.lock");
    public string StopFile => Path.Combine(Dir, "stop.json");
    public string Snapshots => Path.Combine(Dir, "snapshots");
    public string LastSnapshot => Path.Combine(Snapshots, "last.db");
    public string PreviousSnapshot => Path.Combine(Snapshots, "previous.db");
    /// <summary>The highest numbers that may have been given out, apart from the database and the log.</summary>
    public string Numbers => Path.Combine(Dir, "numbers.json");
    /// <summary>Markers of deleted items, apart from the database and the log.</summary>
    public string Deletions => Path.Combine(Dir, "deletions.json");
    public string Backups => Path.Combine(Dir, "backups");
    public string BackupSettings => Path.Combine(Dir, "backup.json");
    public string Workspaces => Path.Combine(Dir, "workspaces");

    /// <summary>Held by whichever program is using the records, so Core and Starter never run on them together.</summary>
    public FileStream TakeLock()
    {
        Directory.CreateDirectory(Dir);
        try { return new FileStream(Lock, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None); }
        catch (IOException e) when ((e.HResult & 0xffff) is 32 or 33) { throw new RecordsInUseException(e); }
    }
}

public sealed class RecordsInUseException(IOException e) : IOException("the records are in use by another JARVIS program", e);

public enum StoreProblem { None, Fresh, DatabaseMissing, DatabaseDamaged, DatabaseBehindLog, LogBroken, RestoreUnfinished, NewerLayout }
public sealed record StoreState(StoreProblem Problem, string Detail, LogCheck Log);

public sealed class StoreDamagedException(StoreState state) : Exception($"{state.Problem}: {state.Detail}")
{ public StoreState State { get; } = state; }

/// <summary>Work inside one transaction. Log entries commit with the change they describe.</summary>
public sealed class Tx(Db db, string now)
{
    public Db Db { get; } = db;
    public string Now { get; } = now;
    public void Log(string kind, params (string Name, object? Value)[] fields)
    {
        var id = Guid.NewGuid().ToString("N");
        var o = new JsonObject { ["id"] = id, ["t"] = Now, ["k"] = kind };
        foreach (var (name, value) in fields)
            if (value is not null) o[name] = value switch { long l => l, int i => i, bool b => b ? 1 : 0, _ => value.ToString() };
        Db.Run("INSERT INTO log_pending(id,json) VALUES(?1,?2)", id, o.ToJsonString());
    }
}

/// <summary>The only writer of the core database and the action log.</summary>
public sealed class RecordStore : IDisposable
{
    readonly Db _db;
    readonly ActionLog _log;
    readonly PriorityLock _lock = new();
    readonly Func<DateTimeOffset> _clock;
    public Paths Paths { get; }

    public static string Stamp(DateTimeOffset t) => t.UtcDateTime.ToString("yyyy-MM-ddTHH:mm:ss.fffZ", CultureInfo.InvariantCulture);

    RecordStore(Paths paths, Db db, ActionLog log, Func<DateTimeOffset> clock) => (Paths, _db, _log, _clock) = (paths, db, log, clock);

    /// <summary>Opens a good set of records. Anything doubtful is thrown to the Starter instead.</summary>
    public static RecordStore Open(Paths paths, Func<DateTimeOffset> clock)
    {
        var state = Inspect(paths);
        if (state.Problem is not (StoreProblem.None or StoreProblem.Fresh)) throw new StoreDamagedException(state);
        if (state.Problem is StoreProblem.Fresh) MakeFirst(paths);
        else if (Layout(paths.Database) is { } old && old < Schema.Version) KeepBeforeUpgrade(paths, old);
        var db = OpenDatabase(paths.Database);
        ActionLog? log = null;
        try { log = new ActionLog(paths.Log, state.Log); return Ready(new RecordStore(paths, db, log, clock), state); }
        catch { log?.Dispose(); db.Dispose(); throw; }
    }

    static RecordStore Ready(RecordStore store, StoreState state)
    {
        var db = store._db;
        // A crash between writing the log and noting it leaves entries that are already in the file.
        var done = state.Log.Entries.TakeLast(1000).Select(e => e.Id).ToHashSet();
        foreach (var r in db.All("SELECT seq,id FROM log_pending"))
            if (done.Contains(r.S("id"))) db.Run("DELETE FROM log_pending WHERE seq=?1", r.L("seq"));
        store.NoteLog();
        store.SyncDeletions();
        store.Flush();
        store.StartNumbers();
        return store;
    }

    /// <summary>Empty when deletions.json is as it should be.</summary>
    public string DeletionsFault { get; private set; } = "";

    /// <summary>Whatever set of records was opened: an item with a marker in either place goes.</summary>
    void SyncDeletions()
    {
        var file = Deletions.Read(Paths.Deletions);
        if (file is null)
        {
            File.Move(Paths.Deletions, $"{Paths.Deletions}.unreadable-{DateTime.Now:yyyyMMdd-HHmmss-fff}");
            file = [];
        }
        var known = Deletions.In(_db);
        var fresh = file.Where(f => !known.ContainsKey(f.Key)).ToDictionary();
        if (fresh.Count > 0 || _db.One("SELECT 1 AS v FROM item WHERE id IN (SELECT item FROM deletion)") is not null)
            InTransaction(true, () =>
            {
                var tx = new Tx(_db, Stamp(_clock()));
                foreach (var item in fresh.Keys) tx.Log("delete", ("item", item));
                Deletions.Apply(_db, fresh);
                return 0;
            });
        foreach (var (item, at) in file) known.TryAdd(item, at);
        if (known.Count > file.Count) WriteDeletions(known);
    }

    void WriteDeletions(Dictionary<long, string> all)
    {
        try { Deletions.Write(Paths.Deletions, all); DeletionsFault = ""; }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { DeletionsFault = $"deletions.json could not be written: {e.Message}"; }
    }

    /// <summary>
    /// Deletes a test item for good. The marker goes to its own file first: if JARVIS ends right after that, the next start finishes it.
    /// </summary>
    public bool Delete(long item)
    {
        using var _ = _lock.Enter(true);
        if (_db.One("SELECT 1 AS v FROM item WHERE id=?1", item) is null) return false;
        var now = Stamp(_clock());
        var all = Deletions.In(_db);
        all[item] = now;
        Deletions.Write(Paths.Deletions, all); // throws when it cannot: then nothing has been deleted and Ben is told
        DeletionsFault = "";
        InTransaction(true, () =>
        {
            Deletions.Apply(_db, new Dictionary<long, string> { [item] = now });
            new Tx(_db, now).Log("delete", ("item", item));
            return 0;
        });
        Flush();
        try { _db.Run("PRAGMA wal_checkpoint(TRUNCATE)"); } catch (SqliteException) { } // so that its text does not stay in the side file; later will do too
        return true;
    }

    /// <summary>The last entry in the log, to see whether anything changed since a backup.</summary>
    public (long N, string Hash) LogEnd { get { using var _ = _lock.Enter(false); return (_log.LastN, _log.LastHash); } }

    /// <summary>The very first database is made beside its place, so a crash here leaves no half-made one that looks like damage.</summary>
    static void MakeFirst(Paths paths)
    {
        var first = paths.Database + ".first";
        foreach (var f in new[] { first, first + "-wal", first + "-shm", first + "-journal" }) File.Delete(f); // our own unfinished attempt; it never held anything
        OpenDatabase(first).Dispose();
        File.Move(first, paths.Database);
    }

    /// <summary>A whole copy in the old layout, kept until Ben or a later stage clears it.</summary>
    static void KeepBeforeUpgrade(Paths paths, int layout)
    {
        var kept = Path.Combine(paths.Snapshots, $"before-upgrade-from-{layout}.db");
        if (File.Exists(kept)) return;
        Directory.CreateDirectory(paths.Snapshots);
        File.Delete(kept + ".new");
        using (var db = new Db(paths.Database)) db.Run("VACUUM INTO ?1", kept + ".new");
        File.Move(kept + ".new", kept);
    }

    /// <summary>Opens or makes a database and brings an older layout up to this program's, all in one transaction.</summary>
    public static Db OpenDatabase(string file)
    {
        var db = new Db(file);
        try
        {
            db.Run("PRAGMA journal_mode=WAL"); db.Run("PRAGMA synchronous=FULL");
            db.One("PRAGMA secure_delete=ON"); // what is deleted is also wiped from the file
            db.Run("BEGIN IMMEDIATE");
            if (db.Num("SELECT COUNT(*) AS v FROM sqlite_master WHERE type='table' AND name='marker'") == 0)
            {
                db.Run(Schema.First);
                db.Run("INSERT INTO marker(key,value) VALUES('schema','1'),('last_log_n','0'),('last_log_hash',?1)", ActionLog.Start);
            }
            int have = int.Parse(Marker(db, "schema")!);
            if (have > Schema.Version) throw new InvalidDataException($"layout {have} is newer than this program's, {Schema.Version}");
            for (int v = have; v < Schema.Version; v++) db.Run(Schema.Steps[v - 1].Sql);
            if (have < Schema.Version) SetMarker(db, "schema", Schema.Version.ToString());
            db.Run("COMMIT");
            return db;
        }
        catch { db.Dispose(); throw; }
    }

    /// <summary>Null when the file is whole; otherwise why not.</summary>
    public static string? DatabaseFault(string file)
    {
        try
        {
            using var db = new Db(file);
            var found = db.All("PRAGMA integrity_check").Select(r => r.S("integrity_check")).ToList();
            if (found is not ["ok"]) return string.Join("; ", found.Take(3));
            var tables = db.All("SELECT name FROM sqlite_master WHERE type='table'").Select(r => r.S("name")).ToHashSet();
            if (!tables.Contains("marker")) return "table marker is missing";
            // An older layout is not damage: it is upgraded when opened. It cannot have tables that came later.
            if (!int.TryParse(Marker(db, "schema"), out int layout) || layout < 1 || layout > Schema.Version) return $"layout '{Marker(db, "schema")}' is not known";
            if (Schema.TablesOf(layout).FirstOrDefault(t => !tables.Contains(t)) is { } gone) return $"table {gone} is missing";
            if (!long.TryParse(Marker(db, "last_log_n"), out long n) || n < 0 || Marker(db, "last_log_hash") is null) return "the note of the last log entry is missing";
            if (db.One("SELECT 1 AS v FROM stop_state") is null) return "the Stop state is missing";
            return null;
        }
        catch (SqliteException e) when (e.IsDamage || e.Code == 1) { return e.Message; } // 1: something in it is not as it should be
    }

    /// <summary>The layout number a database was made with, or null when it cannot be read.</summary>
    public static int? Layout(string file)
    {
        try { using var db = new Db(file); return int.TryParse(Marker(db, "schema"), out int v) ? v : null; }
        catch (SqliteException e) when (e.IsDamage || e.Code == 1) { return null; }
    }
    public static int LayoutNow => Schema.Version;
    public static bool IsNewer(string file) => File.Exists(file) && Layout(file) > Schema.Version;

    public const string SwapPlan = "swap.json";
    /// <summary>A restore that was interrupted after its new database was finished but before that was put in its place.</summary>
    public static string? UnfinishedSwap(Paths p) => !Directory.Exists(p.Dir) ? null :
        Directory.GetDirectories(p.Dir, "restore-*").OrderDescending().FirstOrDefault(d => File.Exists(Path.Combine(d, SwapPlan)) && File.Exists(Path.Combine(d, "core.db")));

    /// <summary>A first start only when nothing at all is left of an earlier one.</summary>
    static bool NothingEarlier(Paths p) => !Directory.Exists(p.Dir) ||
        !File.Exists(p.Database) && !File.Exists(p.Log) && !Directory.Exists(p.Snapshots) && !File.Exists(p.Numbers) && !File.Exists(p.StopFile)
        && !File.Exists(p.Deletions) && !File.Exists(p.BackupSettings) && !Directory.Exists(p.Backups)
        && Directory.GetDirectories(p.Dir, "damaged-*").Length == 0 && Directory.GetDirectories(p.Dir, "restore-*").Length == 0;

    public static StoreState Inspect(Paths p)
    {
        var log = ActionLog.Check(p.Log);
        if (UnfinishedSwap(p) is { } swap) return new(StoreProblem.RestoreUnfinished, $"a restore was interrupted ({Path.GetFileName(swap)})", log);
        if (NothingEarlier(p)) return new(StoreProblem.Fresh, "", log);
        if (!File.Exists(p.Database)) return new(StoreProblem.DatabaseMissing, "the database file is gone but there are signs of earlier records", log);
        if (IsNewer(p.Database)) return new(StoreProblem.NewerLayout, "the records were made by a newer JARVIS", log);
        if (DatabaseFault(p.Database) is { } fault) return new(StoreProblem.DatabaseDamaged, fault, log);
        if (log.Problem is not null) return new(StoreProblem.LogBroken, log.Problem, log);
        using var db = new Db(p.Database);
        long n = long.Parse(Marker(db, "last_log_n")!);
        if (log.LastN < n) return new(StoreProblem.LogBroken, $"log ends at {log.LastN}, database has seen {n}", log);
        if (n > 0 && log.Entries[(int)n - 1].Hash != Marker(db, "last_log_hash")) return new(StoreProblem.LogBroken, $"entry {n} is not the one the database saw", log);
        var pending = db.All("SELECT id FROM log_pending").Select(r => r.S("id")).ToHashSet();
        if (log.Entries.Skip((int)n).Any(e => !pending.Contains(e.Id)))
            return new(StoreProblem.DatabaseBehindLog, $"database stops at log entry {n}, log goes on to {log.LastN}", log);
        return new(StoreProblem.None, "", log);
    }

    public static string? Marker(Db db, string key) => db.One("SELECT value FROM marker WHERE key=?1", key)?.S("value");
    public static void SetMarker(Db db, string key, string value) => db.Run("INSERT INTO marker(key,value) VALUES(?1,?2) ON CONFLICT(key) DO UPDATE SET value=?2", key, value);

    /// <summary>One transaction, then its log entries onto the disk, before returning. Ben's own requests go ahead of others.</summary>
    /// <param name="mayBeLost">True only when losing this change in a power cut leaves a safe state. Saves a disk flush.</param>
    public T Write<T>(bool ben, Func<Tx, T> work, bool mayBeLost = false)
    {
        using var _ = _lock.Enter(ben);
        var result = InTransaction(!mayBeLost, () => work(new Tx(_db, Stamp(_clock()))));
        WatchNumbers();
        Flush();
        return result;
    }
    public void Write(bool ben, Action<Tx> work) => Write(ben, tx => { work(tx); return 0; });
    public T Read<T>(bool ben, Func<Db, T> work) { using var _ = _lock.Enter(ben); return work(_db); }

    void Flush()
    {
        // If noting an earlier batch failed (database busy), those entries are already in the file and must not go in twice.
        var rows = _db.All("SELECT seq,json FROM log_pending ORDER BY seq");
        if (rows.Count == 0) return;
        var fresh = rows.Where(r => r.L("seq") > _inFile).Select(r => r.S("json")).ToList();
        if (fresh.Count > 0) { _log.Append(fresh); _inFile = rows[^1].L("seq"); }
        // If a power cut loses this note, start matches the entries by their ids.
        InTransaction(false, () => { _db.Run("DELETE FROM log_pending WHERE seq<=?1", _inFile); NoteLog(); return 0; });
    }
    long _inFile;

    /// <summary>One transaction. Without a flush it is still all-or-nothing and in order, but a power cut may lose it.</summary>
    T InTransaction<T>(bool flush, Func<T> work)
    {
        if (!flush) _db.Run("PRAGMA synchronous=NORMAL"); // cannot change inside a transaction
        try
        {
            _db.Run("BEGIN IMMEDIATE");
            try { var result = work(); _db.Run("COMMIT"); return result; }
            catch { try { _db.Run("ROLLBACK"); } catch (SqliteException) { } throw; }
        }
        finally { if (!flush) _db.Run("PRAGMA synchronous=FULL"); }
    }

    void NoteLog()
    {
        SetMarker(_db, "last_log_n", _log.LastN.ToString());
        SetMarker(_db, "last_log_hash", _log.LastHash);
    }

    // ---- numbers.json ----
    readonly object _numbers = new();
    Dictionary<string, long> _ahead = [];
    volatile bool _raising, _closed; long _tried;
    /// <summary>Empty when numbers.json is up to date.</summary>
    public string NumbersFault { get; private set; } = "";

    void StartNumbers()
    {
        _ahead = Numbers.Read(Paths.Numbers) ?? Numbers.Kept.ToDictionary(k => k.Table, _ => 0L);
        WatchNumbers();
    }

    /// <summary>Called before a new number is used. Normally the file is far enough ahead, or is moved on by another thread.</summary>
    void WatchNumbers()
    {
        var used = Numbers.InUse(_db);
        var ahead = _ahead;
        if (Numbers.Kept.All(k => used[k.Table] + k.Block / 2 <= ahead[k.Table])) return;
        var next = Numbers.Kept.ToDictionary(k => k.Table, k => Math.Max(ahead[k.Table], used[k.Table] + k.Block));
        if (Numbers.Kept.Any(k => used[k.Table] > ahead[k.Table]))
        {
            // The file is behind. Write it now, but if that keeps failing do not hold up every request for it.
            if (NumbersFault != "" && Environment.TickCount64 - _tried < 5000) return;
            _tried = Environment.TickCount64;
            Raise(next);
        }
        else if (!_raising) { _raising = true; Task.Run(() => { try { Raise(next); } finally { _raising = false; } }); }
    }

    void Raise(Dictionary<string, long> next)
    {
        lock (_numbers)
        {
            if (_closed) return;
            var merged = next.ToDictionary(n => n.Key, n => Math.Max(n.Value, _ahead[n.Key]));
            try { Numbers.Write(Paths.Numbers, merged); _ahead = merged; NumbersFault = ""; }
            catch (Exception e) when (e is IOException or UnauthorizedAccessException) { NumbersFault = $"numbers.json could not be written: {e.Message}"; }
        }
    }

    readonly object _snapshot = new();
    /// <summary>
    /// A copy taken while running. It replaces the last one only after it passes the same check as at start.
    /// It reads over a connection of its own, so a button never waits for it, however large the records are.
    /// </summary>
    public void Snapshot()
    {
        lock (_snapshot)
        {
            Directory.CreateDirectory(Paths.Snapshots);
            var fresh = Path.Combine(Paths.Snapshots, "new.db");
            CopyTo(fresh);
            // Quick restarts must not replace both: the older one is only replaced by one that is a day newer.
            if (File.Exists(Paths.LastSnapshot) && (!File.Exists(Paths.PreviousSnapshot)
                || File.GetLastWriteTimeUtc(Paths.LastSnapshot) - File.GetLastWriteTimeUtc(Paths.PreviousSnapshot) >= AlmostADay))
                File.Move(Paths.LastSnapshot, Paths.PreviousSnapshot, true);
            File.Move(fresh, Paths.LastSnapshot, true);
        }
    }
    /// <summary>A little less, so that a copy made every day counts.</summary>
    public static readonly TimeSpan AlmostADay = TimeSpan.FromHours(23);

    /// <summary>A checked copy of the database as it is now, over a connection of its own.</summary>
    public void CopyTo(string file)
    {
        using (_lock.Enter(false)) Flush();
        File.Delete(file);
        using (var db = new Db(Paths.Database))
        {
            lock (_copyLock) _copy = db;
            try { db.Run("VACUUM INTO ?1", file); }
            finally { lock (_copyLock) _copy = null; }
        }
        if (DatabaseFault(file) is { } fault) throw new InvalidDataException($"the copy is not usable: {fault}");
    }
    readonly object _copyLock = new(); Db? _copy;
    /// <summary>Gives up a copy that is being made, so that closing does not wait for it. The records themselves are not touched.</summary>
    public void InterruptCopy() { lock (_copyLock) _copy?.Interrupt(); }

    /// <summary>"ok", or what is wrong. Also over its own connection.</summary>
    public string QuickCheck()
    {
        try { using var db = new Db(Paths.Database, readOnly: true); return db.One("PRAGMA quick_check")!.S("quick_check"); }
        catch (SqliteException e) { return e.Message; }
    }

    public void Dispose()
    {
        lock (_numbers) _closed = true;
        using var _ = _lock.Enter(true);
        _db.Dispose(); _log.Dispose();
    }
}

/// <summary>One holder at a time; Ben's requests are taken before any others that are waiting.</summary>
sealed class PriorityLock
{
    readonly object _m = new();
    bool _held; int _benWaiting; int _owner;

    public Holder Enter(bool ben)
    {
        lock (_m)
        {
            if (_held && _owner == Environment.CurrentManagedThreadId) throw new InvalidOperationException("records are already open on this thread");
            if (ben) _benWaiting++;
            while (_held || (!ben && _benWaiting > 0)) Monitor.Wait(_m);
            if (ben) _benWaiting--;
            (_held, _owner) = (true, Environment.CurrentManagedThreadId);
        }
        return new Holder(this);
    }
    void Leave() { lock (_m) { _held = false; Monitor.PulseAll(_m); } }
    public readonly struct Holder(PriorityLock l) : IDisposable { public void Dispose() => l.Leave(); }
}
