"""Read-only counts from the already-owned Store; never follows source paths."""
import sqlite3
import time
from .state import GateError, require


def inventory(store):
    require(store.lane.current is None, 'Wait for the current operation to finish.')
    # Bound work on the owning UI thread, including unexpectedly large stores.
    deadline = time.monotonic() + .1
    store.db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
    try:
        counts = {table: store.db.execute('SELECT count(*) FROM '+table).fetchone()[0]
                  for table in ('sessions', 'requests', 'events', 'settings')}
        request_states={row[0]:row[1] for row in store.db.execute('SELECT state,count(*) FROM requests GROUP BY state')}
        scoped_states={row[0]:row[1] for row in store.db.execute("SELECT json_extract(value,'$.events[#-1].state'),count(*) FROM settings WHERE key LIKE 'project:scoped_operation:v1:%' GROUP BY 1")}
        require(time.monotonic() <= deadline, 'Local inventory exceeded its time budget; no data changed.')
        categories = {}
        for label, prefix in [('projects', 'project:v1:'), ('tasks', 'project:task:v1:'),
                              ('resume_notes', 'project:resume:v1:')]:
            row = store.db.execute('SELECT count(*),coalesce(sum(length(CAST(value AS BLOB))),0) FROM settings WHERE key GLOB ?', (prefix+'*',)).fetchone()
            categories[label] = dict(records=row[0], serialized_bytes=row[1])
        pages = store.db.execute('PRAGMA page_count').fetchone()[0]
        page_size = store.db.execute('PRAGMA page_size').fetchone()[0]
        require(time.monotonic() <= deadline, 'Local inventory exceeded its time budget; no data changed.')
        return dict(schema='jarvis.local-inventory/1', database=str(store.path),
                    database_allocated_bytes=pages*page_size, tables=counts, categories=categories,request_states=request_states,scoped_states=scoped_states,
                    scope='Current open database only; excludes snapshots, exports, source files and other releases.')
    except sqlite3.OperationalError as exc:
        if time.monotonic() > deadline:
            raise GateError('Local inventory exceeded its time budget; no data changed.') from exc
        raise
    finally:
        store.db.set_progress_handler(None, 0)
