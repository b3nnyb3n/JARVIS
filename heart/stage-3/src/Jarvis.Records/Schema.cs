namespace Jarvis.Records;

static class Schema
{
    // Tables from design 001 section 8, plus log_pending (log entries committed with their change, not yet in the log file).
    // This is layout 1. It never changes: a later layout is a new step in Steps, so old records are upgraded and not thrown away.
    // AUTOINCREMENT: a number is never handed out twice, even if a row were lost.
    public const string First = """
        CREATE TABLE IF NOT EXISTS marker(key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS index_entry(number INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, key TEXT NOT NULL UNIQUE,
            effect_version INTEGER NOT NULL, rule INTEGER NOT NULL, rights INTEGER NOT NULL, retired INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS job(id INTEGER PRIMARY KEY AUTOINCREMENT, root INTEGER NOT NULL, parent INTEGER, name TEXT NOT NULL, goal TEXT NOT NULL,
            done_when TEXT NOT NULL, owner TEXT NOT NULL, unattended INTEGER NOT NULL, state TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
            workspace TEXT, step_limit INTEGER NOT NULL, created TEXT NOT NULL);
        CREATE UNIQUE INDEX IF NOT EXISTS job_workspace ON job(workspace COLLATE NOCASE) WHERE state IN ('Running','Paused') AND workspace IS NOT NULL;
        CREATE TABLE IF NOT EXISTS step(id INTEGER PRIMARY KEY AUTOINCREMENT, job INTEGER NOT NULL, at TEXT NOT NULL, text TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS action(id INTEGER PRIMARY KEY AUTOINCREMENT, request_no TEXT NOT NULL, caller TEXT NOT NULL, job INTEGER, command INTEGER NOT NULL,
            effect_version INTEGER NOT NULL, account TEXT NOT NULL, target TEXT NOT NULL, inputs TEXT NOT NULL, max_cost INTEGER, digest TEXT NOT NULL,
            stop_seen INTEGER NOT NULL, state TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '', attempt TEXT UNIQUE, created TEXT NOT NULL, changed TEXT NOT NULL);
        CREATE UNIQUE INDEX IF NOT EXISTS action_request ON action(caller, request_no) WHERE caller <> 'unidentified';
        CREATE INDEX IF NOT EXISTS action_state ON action(state);
        CREATE TABLE IF NOT EXISTS "grant"(id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT NOT NULL, command INTEGER NOT NULL, effect_version INTEGER NOT NULL,
            rights INTEGER NOT NULL, target TEXT NOT NULL, digest TEXT, single_use INTEGER NOT NULL, used_by INTEGER, cost_cap INTEGER, stop_counter INTEGER NOT NULL,
            starts TEXT NOT NULL, ends TEXT, decision TEXT NOT NULL, held INTEGER NOT NULL DEFAULT 0);
        CREATE INDEX IF NOT EXISTS grant_subject ON "grant"(subject, command);
        CREATE TABLE IF NOT EXISTS withdrawal(grant_id INTEGER PRIMARY KEY, at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS approval_wait(id INTEGER PRIMARY KEY AUTOINCREMENT, action INTEGER NOT NULL UNIQUE, why TEXT NOT NULL, state TEXT NOT NULL, at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS reservation(action INTEGER PRIMARY KEY, root INTEGER NOT NULL, unattended INTEGER NOT NULL, month TEXT NOT NULL,
            amount INTEGER NOT NULL, slot INTEGER NOT NULL, state TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS reservation_root ON reservation(root);
        CREATE TABLE IF NOT EXISTS spend(action INTEGER PRIMARY KEY, root INTEGER NOT NULL, month TEXT NOT NULL, amount INTEGER NOT NULL, at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS addon(number INTEGER PRIMARY KEY, version TEXT NOT NULL, state TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS device(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, public_key TEXT NOT NULL, paired TEXT NOT NULL,
            cut INTEGER NOT NULL DEFAULT 0, held INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS schedule(id INTEGER PRIMARY KEY AUTOINCREMENT, command INTEGER NOT NULL, rule TEXT NOT NULL, paused INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS stop_state(one INTEGER PRIMARY KEY CHECK(one=1), counter INTEGER NOT NULL, stopped INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS log_pending(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL, json TEXT NOT NULL);
        INSERT OR IGNORE INTO stop_state(one,counter,stopped) VALUES(1,1,0);
        """;

    /// <summary>Steps[0] goes from layout 1 to 2, and so on. Each runs once, inside the transaction that also notes the new number.</summary>
    /// <remarks>Tables are the ones the step adds. A database is only asked for the tables of the layout it says it has.</remarks>
    public static readonly (string Sql, string[] Tables)[] Steps =
    [
        // The month limit is checked for every paid action and must not slow down as records grow.
        ("CREATE INDEX IF NOT EXISTS reservation_month ON reservation(month);", []),
        // Test items, their word search, and the markers of deleted ones. A marker holds only the number and the time.
        ("""
        CREATE TABLE item(id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, source TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE deletion(item INTEGER PRIMARY KEY, at TEXT NOT NULL);
        CREATE VIRTUAL TABLE item_search USING fts5(text);
        """, ["item", "deletion", "item_search"]),
    ];
    public static readonly int Version = Steps.Length + 1;

    /// <summary>A missing one is damage. Making it again empty would silently lose what it held.</summary>
    static readonly string[] FirstTables = ["marker", "index_entry", "job", "step", "action", "grant", "withdrawal", "approval_wait", "reservation", "spend",
        "addon", "device", "schedule", "stop_state", "log_pending"];
    public static IEnumerable<string> TablesOf(int layout) => FirstTables.Concat(Steps.Take(layout - 1).SelectMany(s => s.Tables));
}
