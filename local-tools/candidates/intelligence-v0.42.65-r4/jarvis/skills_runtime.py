"""Conversation discovery and the link from an observed need to an authored skill set."""
import json
import re

from .multi import compile_body
from .projects import Projects
from .skills import Skills, field, guidance
from .state import GateError, canon, now, question_bound, require, uid


NEED_PREFIX = 'skill-need:v1:'


def stage_guidance(app, text):
    """Append to the current unsent draft, after checking the actual context."""
    require(not app.busy and app.store.lane.current is None, 'Wait for the current operation to finish.')
    require(app.store.session(app.session)['mode'] == 'public' and not getattr(app, 'selected_project', None)
            and not Projects(app.store).bound(app.session), 'Use a standalone public preview conversation for this excerpt.')
    original = app.prompt.get('1.0', 'end-1c')
    require(isinstance(text, str) and bool(text.strip()), 'Select a nonempty passage.')
    block = 'Reviewed skill guidance:\n' + text.strip()
    addition = ('\n\n' if original else '') + block
    draft = original + addition
    slot = app.slot()
    question_bound('public', slot, draft)
    ctx, _ = app.store.context(app.session, draft, slot)
    compile_body(slot, draft, ctx)
    app.prompt.insert('end-1c', addition)
    app.update_context()
    app.show_page('Command')
    return 'Selected guidance appended to the unsent Conversation draft.'


def commands(question):
    text = question.strip()
    text = re.sub(r'(?i)^(?:jarvis[, :]\s*|please\s+)', '', text)
    if text.casefold() in ('show skill needs', 'list skill needs'):
        return [{'op': 'skill_needs'}]
    if text.casefold() == 'use pinned skill':
        return [{'op': 'skill_pin_use'}]
    tool = re.fullmatch(r'(?i)review skill tool ([a-f0-9]{8,64}/[^\s/]+) ([-.\w]+)', text)
    if tool:
        return [{'op': 'skill_tool', 'ref': tool[1], 'text': tool[2]}]
    match = re.fullmatch(r'(?is)(?:need (?:a )?skill(?: for)?|create (?:a )?skill for|research (?:a )?skill for)\s+(.+)', text)
    if match:
        return [{'op': 'skill_need', 'text': match[1].strip()}]
    if re.match(r'(?i)^(?:find skills?\s|list skill sets(?:$|\s)|list skill sections\s|read skill\s|inspect skill\s)', text):
        return [{'op': 'skill_lookup', 'text': text}]
    return None


class Needs:
    def __init__(self, store):
        self.store = store

    def list(self, session=None):
        rows = self.store.db.execute('SELECT value FROM settings WHERE key GLOB ? ORDER BY rowid DESC',
                                     (NEED_PREFIX + '*',))
        records = [json.loads(row[0]) for row in rows]
        return [r for r in records if session is None or r['session'] == session]

    def _put(self, record):
        self.store.db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',
                              (NEED_PREFIX + record['id'], canon(record)))

    def record(self, session, objective):
        from .skills import owner_guard
        owner_guard(self.store)
        objective = field(objective, 'Skill objective', 500)
        require(self.store.session(session)['mode'] == 'public', 'Use a public preview conversation.')
        with self.store.tx():
            for record in self.list(session):
                if record['objective'].casefold() == objective.casefold() and not record['returns']:
                    return record
            record = dict(id=uid(), session=session, objective=objective, at=now(), requests=[], returns=[])
            self._put(record)
        return record

    def attach_packet(self, request, need):
        if not need:
            return
        with self.store.tx():
            record = next((r for r in self.list() if r['id'] == need), None)
            require(record is not None, 'Skill need was unavailable for linking.')
            if request not in record['requests']:
                record['requests'].append(request)
                self._put(record)

    def attach_return(self, request, revision):
        if not request:
            return
        with self.store.tx():
            for record in self.list():
                item = {'request': request, 'revision': revision}
                if request in record['requests'] and item not in record['returns']:
                    record['returns'].append(item)
                    self._put(record)


def act(app, action, model_proposed):
    name = action['op']
    if name == 'skill_need':
        record = app.skill_needs.record(app.session, action['text'])
        opened = app.open_need(record)
        message = 'Opened the research brief.' if opened else 'The existing authoring form is occupied. Open this need from Saved needs.'
        return {'text': 'Skill need saved to this conversation. ' + message, 'need': record['id'], 'stop_batch': True}
    if name == 'skill_needs':
        rows = app.skill_needs.list(app.session)
        return {'text': '\n'.join(need_label(r) for r in rows[:15]) or 'No skill needs in this conversation.'}
    if name == 'skill_pin_use':
        require(not model_proposed, 'Stage pinned guidance on an explicit owner request.')
        selection = app.skills_trust.pinned(app.session)
        require(selection, 'Pin a published passage or short revision in Skills first.')
        return {'text': app.stage_published_skill(selection), 'stop_batch': True}
    if name == 'skill_tool':
        from .combined_workbench import CAPABILITIES
        from .skill_exchange import list_sets
        ref = action.get('ref', '').split('/')
        require(len(ref) == 2 and re.fullmatch('[a-f0-9]{8,64}', ref[0]), 'Supply the skill revision and skill ID.')
        records = [r for r in list_sets(app.skill_library_path) if r['revision'].startswith(ref[0])]
        require(len(records) == 1, 'Choose a unique imported revision.')
        skill = next((s for s in records[0]['skills'] if s['id'] == ref[1]), None)
        tool = action.get('text')
        require(skill and tool in CAPABILITIES and any(t.get('id') == tool if isinstance(t, dict) else t == tool
                for t in skill['tools']), 'This skill must declare the exact registered Workbench tool.')
        app.combined.stage(tool)
        return {'text': 'Opened the existing review form for '+tool+'.', 'stop_batch': True}
    require(name == 'skill_lookup', 'Unknown Skills operation.')
    from .skill_exchange_ui import library_command
    text = action.get('text', '').strip()
    try:
        result = library_command(app.skill_library_path, text)
    except (ValueError, OSError) as exc:
        raise GateError(str(exc)) from None
    require(result is not None, 'Use find skill <phrase>, list skill sets, list skill sections or read skill.')
    if result == 'No matching imported skills.' and text.casefold().startswith('find skill'):
        topic = text.split(None, 2)[-1]
        result += ' Start a research brief in this conversation with “Need a skill for ' + topic + '”.'
    return {'text': result}


def need_label(record):
    if record['returns']:
        state = 'returned set ' + record['returns'][-1]['revision'][:12]
    elif record['requests']:
        state = 'research packet prepared'
    else:
        state = 'research needed'
    return record['objective'] + ' · ' + state
