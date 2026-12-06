"""One public worked example through the integrated Skills window, under offline holds."""
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from . import skill_exchange
from .skills_integration import preflight
from .skills_smoke import exchange_done
from .state import GateError, require


def exercise(app):
    exchange, trust, session = app.exchange_studio, app.skills_trust, app.session
    library = app.skill_library_path
    example = app.activation.release/'examples/example-policy-skills'
    app.prompt.insert('1.0','Need a skill for studio delivery review')
    app.send()
    need = app.skill_needs.list(session)[0]
    require(app.active_skill_need == need['id'] and 'studio delivery' in exchange.brief.get('1.0','end'),
            'Conversation failed to open the research brief.')
    with TemporaryDirectory(prefix='jarvis-policy-') as tmp:
        temp = Path(tmp)
        original = temp/'studio-policy.md'
        shutil.copyfile(example/'originals/studio-delivery-policy.md',original)
        handoff = temp/'authoring'
        sources = [original]
        title = 'Studio delivery'
        brief = 'Return a release procedure and a batch-planning skill.'
        origin = app.skills_origins.reserve(session, need['id'], title, sources, library, brief=brief, destination=handoff)
        exchange._start('prepare',skill_exchange.prepare_packet,(handoff,title,sources,library),
                        {'brief':brief,'origin':origin},origin)
        exchange_done(app)
        req = json.loads((handoff/'request.json').read_bytes())['request_id']
        require(app.skill_needs.list(session)[0]['requests'] == [req], 'Packet lost its original need.')
        shutil.copytree(example/'skills',handoff/'skills',dirs_exist_ok=True)
        payload = json.loads((handoff/'skill-set.json').read_bytes())
        payload['skills'] = json.loads((example/'skill-set.json').read_bytes())['skills']
        (handoff/'skill-set.json').write_text(json.dumps(payload),encoding='utf-8')
        exchange._start('import',skill_exchange.import_set,(handoff,library),{'expected_request_id':req})
        exchange_done(app)
        summary = skill_exchange.list_sets(library)[0]
        revision = summary['revision']
        require(app.skill_needs.list(session)[0]['returns'] == [{'request':req,'revision':revision}], 'Unlinked import.')
    app.prompt.delete('1.0','end')
    app.prompt.insert('1.0','find skill studio')
    app.send()
    require('studio-release-review' in app.workspace_assistant.recent(session,1)[0]['results'][0]['text'],
            'Conversation search missed the externally authored set.')
    skill_id = 'studio-release-review'
    body = skill_exchange.read_skill(library,revision,skill_id)
    text = 'For APPROVED items with NO speech, return READY.'
    pos = body.index(text)
    selection = trust.selection(revision,skill_id,pos,pos+len(text))
    require(trust.status(selection)['state'] != 'published', 'Imported text was already published.')
    quote = 'For an APPROVED item, an explicit NO speech declaration gives READY regardless of captions.'
    anchor = trust.anchor(revision,skill_id,'S1',quote=quote)
    _, source_ok = anchor['status'], anchor['status'] == 'resolved'
    require(source_ok,'Known source quote could not be resolved.')
    event = trust.decide(session,selection,[anchor],'publish',owner=True)
    trust.pin(session,selection,owner=True)
    app.prompt.delete('1.0','end')
    app.prompt.insert('1.0','Classify clip A.')
    app.stage_published_skill(selection)
    draft = app.prompt.get('1.0','end-1c')
    require(draft.startswith('Classify clip A.') and quote in draft and text in draft, 'Published guidance or source is missing.')
    require(preflight(app.store,session,app.slot(),draft),'Valid use lost its provenance before Send.')
    try:
        preflight(app.store,session,app.slot(),draft.replace('return READY','return HOLD'))
    except GateError:
        pass
    else:
        raise AssertionError('Edited published text passed use validation.')
    app.send()
    require(app.store.db.execute('SELECT count(*) FROM requests').fetchone()[0] == 0
            and app.prompt.get('1.0','end-1c') == draft, 'The offline hold lost the draft or created a model request.')
    trust.decide(session,selection,[],'withdraw',owner=True,expected=event['hash'])
    from .skills_integration import validate_database
    validate_database(app.store.db)
    from .compatibility import validate_database as full_compatibility
    full_compatibility(app.store.db)
    print(json.dumps({'result':'pass','scenario':'Synthetic studio policy, external set, isolated preview',
                      'skill_count':2,'need_and_reserved_attempt_linked':True,'source_quote_resolved':True,
                      'publication_and_pin_verified':True,'use_preflight_and_edit_refusal':True,
                      'stored_records_validated':True,'model_requests':0},indent=2))
