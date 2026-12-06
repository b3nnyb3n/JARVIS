"""Let an owner-published short draft use the same library and staging path as a returned set."""
from pathlib import Path
from tempfile import TemporaryDirectory

from . import skill_exchange as exchange
from .skills import Skills, guidance, owner_guard
from .state import canon, require


def _materialize(app, revision):
    owner_guard(app.store)
    actual = Skills(app.store).revision(revision['id'], revision['version'])
    require(actual == revision, 'Reopen the exact published draft revision.')
    data = actual['data']
    key = 'draft-' + actual['id']
    entry = 'skills/' + key + '/SKILL.md'
    header = '---\nname: ' + key + '\ndescription: Owner-published JARVIS short skill.\n---\n'
    body = guidance(actual)
    with TemporaryDirectory(prefix='jarvis-published-short-') as tmp:
        folder = Path(tmp)
        document = folder / entry
        document.parent.mkdir(parents=True)
        document.write_bytes((header + body).encode('utf-8'))
        sources = []
        for i, source in enumerate(data['sources'], 1):
            source_id = 'S' + str(i)
            member = 'originals/' + source_id + '.txt'
            path = folder / member
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(source['passage'].encode('utf-8'))
            sources.append(dict(id=source_id, label=source['locator'],
                                locator=source['locator'], path=member))
        skill = dict(id=key, title=data['title'], description=data['purpose'], entry=entry,
                     sources=[source['id'] for source in sources], tools=[])
        package = dict(schema='jarvis.skill-set/1', title=data['title'], sources=sources, skills=[skill],
                       short_draft={field:actual[field] for field in ('id','version','content')})
        (folder/'skill-set.json').write_bytes(canon(package).encode('utf-8'))
        admitted = exchange.import_set(folder, app.skill_library_path)
    selection = app.skills_trust.selection(admitted['revision'], key, len(header), len(header)+len(body))
    return selection


def pin_short(app, revision):
    trust = app.skills_trust
    trust._session(app.session)
    selection = _materialize(app, revision)
    current = trust.status(selection)
    if current['state'] == 'review_pending':
        anchors = []
        for i, source in enumerate(revision['data']['sources'], 1):
            quote = source['passage']
            anchor = trust.anchor(selection['revision'], selection['skill_id'], 'S'+str(i),
                                  0, len(quote), quote=quote)
            require(anchor['status'] == 'resolved', 'Open this revision in the Skills library to review the unreadable source excerpt.')
            anchors.append(anchor)
        trust.decide(app.session, selection, anchors, 'publish_qualified', owner=True,
                     note='Review covers the excerpts supplied by the owner. Original publications were not independently checked.')
    trust.pin(app.session, selection, owner=True)
    return selection


def stage_short(app, revision):
    selection = app.skills_trust.pinned(app.session)
    require(selection and selection['skill_id'] == 'draft-' + revision['id'],
            'Pin this short revision in the conversation before using it.')
    require(selection == _materialize(app, revision), 'Pin the selected revision before staging it.')
    return app.stage_published_skill(selection)
