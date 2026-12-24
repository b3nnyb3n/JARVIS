using System.Runtime.InteropServices;
using System.Text;

namespace Jarvis.Records;

public sealed class SqliteException(int code, string message) : Exception($"SQLite {code}: {message}")
{
    public int Code { get; } = code & 0xff;
    public bool IsDamage => Code is 11 or 26; // CORRUPT, NOTADB
}

public sealed class Row(Dictionary<string, object?> values)
{
    public long L(string c) => values[c] is long v ? v : throw new InvalidDataException($"{c} is not a number");
    public long? LN(string c) => (long?)values[c];
    public string S(string c) => (string?)values[c] ?? "";
    public string? SN(string c) => (string?)values[c];
    public bool B(string c) => L(c) != 0;
}

/// <summary>Smallest useful wrapper over winsqlite3.dll, which is part of Windows. Not safe for two threads at once.</summary>
public sealed unsafe class Db : IDisposable
{
    const string Dll = "winsqlite3";
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_open_v2(byte[] file, out nint db, int flags, nint vfs);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_close_v2(nint db);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_prepare_v2(nint db, byte* sql, int len, out nint stmt, out byte* tail);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_step(nint stmt);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_finalize(nint stmt);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_bind_int64(nint stmt, int i, long v);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_bind_null(nint stmt, int i);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_bind_text(nint stmt, int i, byte[] v, int n, nint destructor);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_column_count(nint stmt);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_column_type(nint stmt, int i);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern long sqlite3_column_int64(nint stmt, int i);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern nint sqlite3_column_text(nint stmt, int i);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_column_bytes(nint stmt, int i);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern nint sqlite3_column_name(nint stmt, int i);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern nint sqlite3_errmsg(nint db);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_changes(nint db);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern long sqlite3_last_insert_rowid(nint db);
    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int sqlite3_busy_timeout(nint db, int ms);

    [DllImport(Dll), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern void sqlite3_interrupt(nint db);

    nint _db;

    /// <summary>Ends what is running on this connection, from another thread. The caller makes sure it is not being closed.</summary>
    public void Interrupt() { if (_db != 0) sqlite3_interrupt(_db); }

    public Db(string file, int busyMs = 5000, bool readOnly = false)
    {
        int rc = sqlite3_open_v2(Encoding.UTF8.GetBytes(file + "\0"), out _db, (readOnly ? 0x1 : 0x2 | 0x4) | 0x10000, 0); // read-write and create, or read only; full mutex
        if (rc != 0) { var e = Error(rc); Dispose(); throw e; }
        sqlite3_busy_timeout(_db, busyMs);
    }

    SqliteException Error(int rc) => new(rc, _db == 0 ? "cannot open" : Marshal.PtrToStringUTF8(sqlite3_errmsg(_db)) ?? "");

    /// <summary>Runs one or more statements. Values fill ?1, ?2 and so on. Returns rows changed by the last one.</summary>
    public int Run(string sql, params object?[] values) { Execute(sql, values, null); return sqlite3_changes(_db); }

    public List<Row> All(string sql, params object?[] values) { var rows = new List<Row>(); Execute(sql, values, rows); return rows; }
    public Row? One(string sql, params object?[] values) => All(sql, values).FirstOrDefault();
    /// <summary>First column of the first row, named v.</summary>
    public long Num(string sql, params object?[] values) => One(sql, values)?.LN("v") ?? 0;
    public long LastId => sqlite3_last_insert_rowid(_db);

    void Execute(string sql, object?[] values, List<Row>? rows)
    {
        ObjectDisposedException.ThrowIf(_db == 0, this);
        var bytes = Encoding.UTF8.GetBytes(sql + "\0");
        fixed (byte* start = bytes)
        {
            byte* at = start, end = start + bytes.Length - 1;
            while (at < end)
            {
                int rc = sqlite3_prepare_v2(_db, at, (int)(end - at) + 1, out nint stmt, out byte* tail);
                if (rc != 0) throw Error(rc);
                at = tail;
                if (stmt == 0) continue;
                try
                {
                    for (int i = 0; i < values.Length; i++) Bind(stmt, i + 1, values[i]);
                    while ((rc = sqlite3_step(stmt)) == 100) rows?.Add(ReadRow(stmt));
                    if (rc != 101) throw Error(rc);
                }
                finally { sqlite3_finalize(stmt); }
            }
        }
    }

    void Bind(nint stmt, int i, object? v)
    {
        int rc = v switch
        {
            null => sqlite3_bind_null(stmt, i),
            long n => sqlite3_bind_int64(stmt, i, n),
            int n => sqlite3_bind_int64(stmt, i, n),
            bool b => sqlite3_bind_int64(stmt, i, b ? 1 : 0),
            Enum e when e is not Jarvis.Contracts.ActionState => sqlite3_bind_int64(stmt, i, Convert.ToInt64(e)),
            _ => Text(v.ToString()!),
        };
        if (rc != 0) throw Error(rc);
        int Text(string s) { var b = Encoding.UTF8.GetBytes(s + "\0"); return sqlite3_bind_text(stmt, i, b, b.Length - 1, -1); }
    }

    static Row ReadRow(nint stmt)
    {
        var d = new Dictionary<string, object?>();
        for (int i = 0, n = sqlite3_column_count(stmt); i < n; i++)
            d[Marshal.PtrToStringUTF8(sqlite3_column_name(stmt, i))!] = sqlite3_column_type(stmt, i) switch
            {
                1 => sqlite3_column_int64(stmt, i),
                5 => null,
                _ => Marshal.PtrToStringUTF8(sqlite3_column_text(stmt, i), sqlite3_column_bytes(stmt, i)),
            };
        return new Row(d);
    }

    public void Dispose() { if (_db != 0) { sqlite3_close_v2(_db); _db = 0; } }
}
