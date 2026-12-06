"""Skills publication, conversation use, and read-only compatibility hooks."""
from .multi import compile_body
from .projects import Projects
from .skill_origins import Origins, validate_origins
from .skill_trust import Trust, validate_skills
from .skills import bind_owner, owner_guard
from .state import GateError, canon, question_bound, require, uid


PDF_WRITER = 'project:skills-writer:v4'
PDF_WRITER_VALUE = {'minimum_family': 'jarvis.skills-store/4'}
OLD_WRITER = 'project:skills-writer:v2'
WRITER_KEY = 'project:skills-writer:v3'
WRITER_VALUE = {'minimum_family': 'jarvis.skills-store/3'}


def validate_database(db):
    record = db.execute('SELECT value FROM settings WHERE key=?', (WRITER_KEY,)).fetchone()
    if record:
        require(record[0] == canon(WRITER_VALUE), 'Unknown Skills writer marker.')
    previous = db.execute('SELECT value FROM settings WHERE key=?', (OLD_WRITER,)).fetchone()
    require(not previous or previous[0] == canon({'minimum_family':'jarvis.skills-store/2'}), 'Unknown prior Skills writer marker.')
    require(record or not db.execute("SELECT 1 FROM settings WHERE key GLOB 'skill-history:*' LIMIT 1").fetchone(),
            'History lineage requires the current Skills writer.')
    validate_skills(db)
    pdf_marker = db.execute('SELECT value FROM settings WHERE key=?', (PDF_WRITER,)).fetchone()
    if pdf_marker:
        require(record and pdf_marker[0] == canon(PDF_WRITER_VALUE), 'Invalid PDF Skills writer marker.')
    else:
        import json
        events = db.execute("SELECT value FROM settings WHERE key GLOB 'skill-trust:v1:event:*'")
        for (value,) in events:
            for anchor in json.loads(value).get('anchors', ()):
                require(anchor.get('derived_locator', {}).get('type') != 'pdf-page-ocr',
                        'PDF Skills evidence requires its writer marker.')
    validate_origins(db)
    from .skills_history import validate_history_links
    validate_history_links(db)
    rows = db.execute("SELECT key FROM settings WHERE key GLOB 'skill-*' OR key GLOB 'skills:*'").fetchall()
    require(not rows or record or previous, 'Store with Skills records requires its writer marker.')


def bind_workspace(app):
    bind_owner(app.store)
    owner_guard(app.store)
    with app.store.tx():
        app.store.db.execute('INSERT OR IGNORE INTO settings VALUES(?,?)', (WRITER_KEY, canon(WRITER_VALUE)))
        app.store.db.execute('INSERT OR IGNORE INTO settings VALUES(?,?)', (PDF_WRITER, canon(PDF_WRITER_VALUE)))
    app.skills_trust = Trust(app.store, app.skill_library_path)
    app.skills_origins = Origins(app.store)
    app.skill_epoch = uid()
    app.store.active_skill_trust = app.skills_trust
    app.store.active_skill_epoch = app.skill_epoch
    app.skills_origins.reconcile(app.skill_library_path)


def switch_route(app, previous):
    if getattr(app, 'skills_trust', None) is not None and app.slot() != previous:
        app.skill_epoch = uid()
        app.store.active_skill_epoch = app.skill_epoch


def stage_published(app, selection):
    require(not app.busy and app.store.lane.current is None, 'Wait for the current operation.')
    owner_guard(app.store)
    require(not getattr(app, 'selected_project', None) and not Projects(app.store).bound(app.session),
            'Use a standalone public conversation for published guidance.')
    trust = app.skills_trust
    require(trust.pinned(app.session) == selection, 'Pin this exact published passage for this conversation.')
    before = app.prompt.get('1.0', 'end-1c')
    addition = ('\n\n' if before else '') + trust.marker(selection)
    after = before + addition
    slot = app.slot()
    from .state import question_bytes_limit
    limit = question_bytes_limit('public',slot)
    size = len(after.encode('utf-8'))
    require(size <= limit, f'This draft uses {size} UTF-8 bytes. {slot} accepts {limit}. In the Skills library select a shorter procedure passage and supporting quotes, then pin and stage it.')
    question_bound('public', slot, after)
    context, _ = app.store.context(app.session, after, slot)
    compile_body(slot, after, context)
    trust.record_use(app.session, selection, slot, before, after, epoch=app.skill_epoch)
    app.prompt.insert('end-1c', addition)
    app.update_context()
    app.show_page('Command')
    return 'Pinned published guidance appended to the unsent Conversation draft.'


def preflight(store, session, route, text):
    trust = getattr(store, 'active_skill_trust', None)
    if trust is None:
        require('[JARVIS SKILL' not in text and '[/JARVIS SKILL' not in text,
                'Published Skills guidance requires the Skills workspace.')
        return []
    return trust.use_ids(session, route, text, epoch=store.active_skill_epoch)


def bind_reserved(store, session, route, text, request_id):
    used = preflight(store, session, route, text)
    if used:
        store.active_skill_trust.link_request(session, route, text, request_id,
                                            epoch=store.active_skill_epoch, in_transaction=True)
