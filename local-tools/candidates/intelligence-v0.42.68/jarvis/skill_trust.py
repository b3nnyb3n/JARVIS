"""Owner-reviewed imported skill passages and provenance for unsent draft use."""
import hashlib
import re
import threading
from datetime import datetime

from . import gui_intake as intake
from . import skill_exchange as exchange
from .skills import apply_reply, bind_owner, check_draft, owner_guard, packet, strict_json
from .state import PUBLIC_SLOTS, canon, fingerprint, now, require, uid


PREFIX = 'skill-trust:v1:'
SHA = re.compile(r'[a-f0-9]{64}')
ID = re.compile(r'[a-f0-9]{32}')
MARK = re.compile(r'\[JARVIS SKILL ([a-f0-9]{64})\]\n(.*?)\n\[/JARVIS SKILL \1\]', re.S)
COORDS = 'Unicode codepoints; start inclusive, end exclusive'
TEXT = 'UTF-8-sig/1; original newlines'
SCOPE = 'standalone_public'
DECISIONS = {'publish':'published', 'publish_qualified':'published', 'withdraw':'withdrawn', 'reject':'rejected'}


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def valid_id(value, regex=ID):
    return isinstance(value, str) and regex.fullmatch(value) is not None


def time_ok(value):
    return isinstance(value, str) and datetime.fromisoformat(value).tzinfo is not None


def _events(db, binding):
    rows = db.execute('SELECT value FROM settings WHERE key GLOB ? ORDER BY rowid',
                      (PREFIX+'event:'+binding+':*',))
    return [strict_json(row[0]) for row in rows]


def _issue(db, prefix, value):
    db.execute('INSERT INTO settings VALUES(?,?)', (PREFIX+prefix, canon(value)))


def _bound(record, key):
    return fingerprint({k:v for k,v in record.items() if k != key})


class Trust:
    def __init__(self, store, library):
        self.store = bind_owner(store)
        self.library = library

    def _session(self, session):
        from .projects import Projects
        require(self.store.session(session)['mode']=='public' and not Projects(self.store).bound(session),
                'Choose a standalone public conversation to review or use a skill.')

    def _scope(self, revision, skill_id):
        require(valid_id(revision,SHA), 'Choose an exact skill-set revision.')
        info = exchange._summary(self.library,revision)
        skill = next((s for s in info['skills'] if s['id']==skill_id), None)
        require(skill, 'Skill is absent from this revision.')
        return info, skill

    def selection(self, revision, skill_id, start=None, end=None):
        _, skill = self._scope(revision,skill_id)
        body = exchange.read_skill(self.library,revision,skill_id)
        if start is None and end is None:
            start, end = 0, len(body)
        require(type(start) is int and type(end) is int and 0<=start<end<=len(body),
                'Choose a nonempty passage inside the original skill.')
        text = body[start:end]
        require(text.strip(), 'Choose a meaningful skill passage.')
        obj = dict(revision=revision,skill_id=skill_id,member=skill['entry'],start=start,end=end,
                   text=text,excerpt_sha256=digest(text),extraction_sha256=digest(body),
                   units=COORDS,normalization=TEXT)
        obj['binding'] = fingerprint(obj)
        return obj

    def _check_selection(self, sel):
        _valid_selection(sel)  # Use the same structural contract as Store preflight.
        require(sel==self.selection(sel['revision'],sel['skill_id'],sel['start'],sel['end']),
                'Selected skill bytes, range or revision changed.')

    def anchor(self, revision, skill_id, source_id, start=None, end=None, *, quote=None, passage_id=None):
        info, skill = self._scope(revision,skill_id)
        ids = [r.get('id') if isinstance(r,dict) else r for r in skill['sources']]
        require(source_id in ids, 'The skill does not cite that source.')
        record = next(s for s in info['sources'] if s['id']==source_id)
        ref = next(r for r in skill['sources'] if (r.get('id') if isinstance(r,dict) else r)==source_id)
        item = dict(source_id=source_id,revision=revision,skill_id=skill_id,
                    locator=ref.get('locator','') if isinstance(ref,dict) else record.get('locator',''),
                    member=record.get('path'),url=record.get('url'),
                    source_sha256=record.get('sha256'),extraction_sha256=None,normalization=TEXT,
                    units=COORDS,status='unresolved',start=None,end=None,quote='',quote_sha256=None,
                    reason='External reference; no verified local extraction.')
        if passage_id is not None:
            return intake.evidence_anchor(self.library, item, record, passage_id, start, end, quote)
        if item['member']:
            # Verify binary originals too. Only a complete text extraction supplies character coordinates.
            payload, members = exchange._revision(self.library,revision)
            with exchange._open_checked(payload/item['member']) as stream:
                facts = exchange._copy_hash(stream,None,members[item['member']]['bytes'])
            require(facts==members[item['member']] and facts['sha256']==item['source_sha256'],
                    'Original member bytes differ from their admitted identity.')
            suffix = item['member'].rsplit('.',1)[-1].lower()
            if suffix in ('txt','md','rst','csv','tsv','json','html','htm','xml','yaml','yml','log'):
                try:
                    body = exchange.read_text_member(self.library,revision,item['member'])
                except (UnicodeDecodeError,ValueError) as exc:
                    if not isinstance(exc,UnicodeDecodeError) and 'Binary asset' not in str(exc):
                        raise
                    body = None
                if body is not None:
                    item['extraction_sha256'] = digest(body)
                    item['reason'] = 'Choose a unique exact quote, or mark its exact character range.'
                    if start is None and end is None and isinstance(quote,str) and quote.strip():
                        first = body.find(quote)
                        if first>=0 and body.find(quote,first+1)<0:
                            start,end=first,first+len(quote)
                    if type(start) is int and type(end) is int and 0<=start<end<=len(body):
                        actual = body[start:end]
                        if actual.strip() and (quote is None or quote==actual):
                            item.update(status='resolved',start=start,end=end,quote=actual,
                                        quote_sha256=digest(actual),reason='')
                else:
                    item['reason']='Original is binary or has no verified UTF-8 extraction.'
            else:
                item['reason']='Original retained; this format lacks a verified text extraction.'
        item['binding'] = fingerprint(item)
        return item

    def status(self, sel):
        self._check_selection(sel)
        chain = _events(self.store.db,sel['binding'])
        last = chain[-1] if chain else {}
        return dict(state=DECISIONS[last['decision']] if last else 'review_pending',
                    procedure_integrity='verified',source_evidence='not_rechecked_in_status',
                    head=last.get('hash'),anchors=last.get('anchors',[]),
                    note=last.get('note',''),decision=last.get('decision'),functional='unverified',
                    scope=SCOPE,reviewer=last.get('actor'))

    def _check_anchors(self, sel, anchors):
        for a in anchors:
            observed = self.anchor(sel['revision'],sel['skill_id'],a['source_id'],a['start'],a['end'],
                                   quote=a['quote'] or None,
                                   passage_id=a.get('derived_locator', {}).get('passage_id'))
            require(observed==a, 'Cited source, extraction or selected quote changed.')

    def decide(self, session, sel, anchors, decision, *, owner=False, expected=None, note=''):
        owner_guard(self.store)
        self._session(session)
        require(owner is True and decision in DECISIONS, 'An explicit local owner decision is required.')
        require(isinstance(note,str) and len(note.encode())<=8000 and isinstance(anchors,list),
                'Enter a bounded review note and source decisions.')
        self._check_selection(sel)
        self._check_anchors(sel,anchors)
        _, skill = self._scope(sel['revision'],sel['skill_id'])
        required = {r['id'] if isinstance(r,dict) else r for r in skill['sources']}
        if decision.startswith('publish'):
            require({a['source_id'] for a in anchors}==required,
                    'Review an exact passage or an explicitly unresolved entry for every declared source.')
            require(len({a['binding'] for a in anchors})==len(anchors), 'A source quote was selected twice.')
            if decision=='publish':
                require(all(a['status']=='resolved' for a in anchors), 'Resolve each source or publish with explicit limits.')
            if decision=='publish_qualified' or not required:
                require(note.strip(), 'Describe the source limitations or the owner-authored basis.')
        with self.store.tx():
            chain = _events(self.store.db,sel['binding'])
            prior = chain[-1] if chain else None
            require(expected==(prior['hash'] if prior else None), 'Review state changed. Refresh before deciding.')
            if decision=='withdraw':
                require(prior and prior['decision'].startswith('publish'), 'Only published guidance can be withdrawn.')
            row = dict(schema=1,selection=sel,seq=len(chain)+1,previous=expected,session=session,
                       scope=SCOPE,actor='workspace owner',at=now(),anchors=anchors,decision=decision,note=note,
                       functional='unverified')
            row['hash']=fingerprint(row)
            _issue(self.store.db,'event:'+sel['binding']+':'+row['hash'],row)
        return row

    def _published(self, sel):
        status=self.status(sel)
        require(status['state']=='published', 'Publish the exact reviewed selection first.')
        self._check_anchors(sel,status['anchors'])
        return status['head']

    def pin(self, session, sel, *, owner=False):
        owner_guard(self.store)
        self._session(session)
        require(owner is True,'Choose the revision to pin.')
        publication=self._published(sel)
        pin=dict(schema=1,session=session,selection=sel,publication=publication)
        with self.store.tx():
            self.store.db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(PREFIX+'pin:'+session,canon(pin)))
        return pin

    def pinned(self, session):
        self._session(session)
        row=self.store.db.execute('SELECT value FROM settings WHERE key=?',(PREFIX+'pin:'+session,)).fetchone()
        if row is None:
            return None
        pin=strict_json(row[0])
        require(self._published(pin['selection'])==pin['publication'], 'Pinned publication changed. Review and pin again.')
        return pin['selection']

    @staticmethod
    def _render(sel, anchors, note, decision):
        parts=[sel['text']]
        if note:
            label='Owner limitation' if decision=='publish_qualified' else 'Owner review note'
            parts.append(label+' — '+note)
        if anchors:
            parts.append('Reviewed sources')
        for anchor in anchors:
            subject=anchor['source_id']+' · '+(anchor['member'] or anchor['url'])
            if anchor['locator']:
                subject+=' · author locator: '+anchor['locator']
            if 'derived_locator' in anchor:
                row = anchor['derived_locator']
                passage_label = 'PDF evidence passage' if row.get('type')=='pdf-page-ocr' else 'normalized passage'
                subject += ' · ' + passage_label + ' ' + row['passage_id'] + ' · ' + intake.human_locator(row)
            if anchor['status']=='resolved':
                parts.append(subject+f" · characters {anchor['start']}–{anchor['end']} (end exclusive)\n"+anchor['quote'])
            else:
                parts.append(subject+' · unresolved · '+anchor['reason'])
        text='\n'.join(parts)
        require('[JARVIS SKILL' not in text and '[/JARVIS SKILL' not in text,
                'Selected guidance contains a reserved provenance delimiter.')
        return '[JARVIS SKILL '+sel['binding']+']\n'+text+'\n[/JARVIS SKILL '+sel['binding']+']'

    def marker(self,sel):
        status=self.status(sel)
        require(status['state']=='published','Only a published selection has a staging marker.')
        return self._render(sel,status['anchors'],status['note'],status['decision'])

    def record_use(self, session, sel, route, draft_before, draft_after, *, epoch=None):
        owner_guard(self.store)
        self._session(session)
        require(route in PUBLIC_SLOTS and isinstance(draft_before,str) and isinstance(draft_after,str)
                and draft_after.startswith(draft_before), 'Draft, destination or operation is outside its scope.')
        require(epoch is None or type(epoch) is int and epoch>=0 or isinstance(epoch,str) and 0<len(epoch)<=160,
                'Invalid route/session generation.')
        self.check_uses(session,route,draft_before,epoch=epoch)
        added=draft_after[len(draft_before):]
        require(added.strip()==self.marker(sel), 'Staged text differs from the reviewed selection.')
        publication=self._published(sel)
        reviewed=self.marker(sel)
        inner=reviewed.split('\n',1)[1].rsplit('\n',1)[0]
        item=dict(schema=1,id=uid(),session=session,route=route,epoch=epoch,selection=sel,publication=publication,
                  scope=SCOPE,at=now(),before_sha256=digest(draft_before),after_sha256=digest(draft_after),
                  marker_sha256=digest(reviewed),
                  unwrapped_sha256=digest(draft_before+added.replace(reviewed,inner)))
        item['hash']=fingerprint(item)
        with self.store.tx():
            _issue(self.store.db,'use:'+item['id'],item)
        return item

    def use_ids(self, session, route, draft, *, epoch=None):
        matches=list(MARK.finditer(draft))
        require(draft.count('[JARVIS SKILL')==len(matches)==draft.count('[/JARVIS SKILL'),
                'A staged skill marker was edited. Remove or restage the complete block.')
        rows=self.store.db.execute('SELECT value FROM settings WHERE key GLOB ? AND json_extract(value,\'$.session\')=?',
                                   (PREFIX+'use:*',session))
        uses=[strict_json(row[0]) for row in rows]
        require(not any(u['unwrapped_sha256']==digest(draft) for u in uses),
                'The provenance delimiters were removed. Remove the entire staged passage or restage it.')
        selected_ids=[]
        for m in matches:
            self._session(session)
            possible=[u for u in uses if u['route']==route and u['epoch']==epoch and u['selection']['binding']==m[1]
                      and u['marker_sha256']==digest(m[0])]
            require(possible,'Guidance differs from the staged text, route or conversation. Restage it.')
            publication=self._published(possible[-1]['selection'])
            require(self.marker(possible[-1]['selection'])==m[0], 'Published source context changed. Restage the passage.')
            current=next((u for u in reversed(possible) if u['publication']==publication),None)
            require(current, 'Publication changed. Restage the selection.')
            selected_ids.append(current['id'])
        return selected_ids

    def check_uses(self, session, route, draft, *, epoch=None):
        return len(self.use_ids(session,route,draft,epoch=epoch))

    def link_request(self, session, route, draft, request_id, *, epoch=None, in_transaction=False):
        """Bind the checked selection to the existing owner's already-reserved request."""
        require(self.store.skills_owner==threading.get_ident(),'Skills Store owner thread required.')
        ids=self.use_ids(session,route,draft,epoch=epoch)
        if not ids:
            return None
        require(valid_id(request_id), 'Invalid request identity.')
        req=self.store.request(request_id)
        require((req['session_id'],req['slot'],req['question'])==(session,route,draft),
                'Reserved request differs from staged skill use.')
        item=dict(schema=1,request_id=request_id,session=session,route=route,draft_sha256=digest(draft),
                  uses=ids,binding=req['binding'])
        item['hash']=fingerprint(item)
        key='send:'+request_id
        def write():
            prior=self.store.db.execute('SELECT value FROM settings WHERE key=?',(PREFIX+key,)).fetchone()
            if prior:
                require(strict_json(prior[0])==item,'Request already linked to different skill uses.')
            else:
                _issue(self.store.db,key,item)
        if in_transaction:
            require(self.store.db.in_transaction,'Join an active owner reservation transaction.')
            write()
        else:
            with self.store.tx():
                write()
        return item


def _valid_selection(sel):
    keys={'revision','skill_id','member','start','end','text','excerpt_sha256','extraction_sha256',
          'units','normalization','binding'}
    require(isinstance(sel,dict) and set(sel)==keys and valid_id(sel['revision'],SHA)
            and isinstance(sel['skill_id'],str) and exchange.SLUG.fullmatch(sel['skill_id'])
            and sel['member'] in ('SKILL.md','skills/'+sel['skill_id']+'/SKILL.md') and sel['units']==COORDS
            and sel['normalization']==TEXT and valid_id(sel['extraction_sha256'],SHA)
            and type(sel['start']) is int and type(sel['end']) is int and 0<=sel['start']<sel['end']
            and isinstance(sel['text'],str) and sel['text'].strip()
            and sel['end']-sel['start']==len(sel['text']) and sel['excerpt_sha256']==digest(sel['text'])
            and sel['binding']==_bound(sel,'binding'), 'Invalid stored skill passage.')


def _valid_anchor(a, sel):
    keys={'source_id','revision','skill_id','locator','member','url','source_sha256','extraction_sha256',
          'normalization','units','status','start','end','quote','quote_sha256','reason','binding'}
    derived = isinstance(a,dict) and 'derived_locator' in a
    if derived:
        keys.add('derived_locator')
    require(isinstance(a,dict) and set(a)==keys and a['revision']==sel['revision'] and a['skill_id']==sel['skill_id']
            and isinstance(a['source_id'],str) and a['source_id'].strip() and isinstance(a['locator'],str)
            and (intake.valid_derived(a) if derived else a['normalization']==TEXT) and a['units']==COORDS and a['binding']==_bound(a,'binding')
            and (a['member'] is None)!=(a['url'] is None), 'Invalid stored source anchor.')
    if a['member'] is not None:
        require(exchange._relative(a['member']).startswith('originals/') and valid_id(a['source_sha256'],SHA),
                'Invalid original source identity.')
    else:
        exchange._url(a['url'])
    if a['status']=='resolved':
        require(a['member'] and valid_id(a['extraction_sha256'],SHA) and type(a['start']) is int
                and type(a['end']) is int and 0<=a['start']<a['end'] and isinstance(a['quote'],str)
                and a['quote'].strip() and a['end']-a['start']==len(a['quote'])
                and a['quote_sha256']==digest(a['quote']) and a['reason']=='','Invalid resolved quotation.')
    else:
        require(a['status']=='unresolved' and a['start'] is None and a['end'] is None
                and not a['quote'] and a['quote_sha256'] is None and isinstance(a['reason'],str)
                and a['reason'].strip() and (a['extraction_sha256'] is None or valid_id(a['extraction_sha256'],SHA)),
                'Invalid unresolved quotation.')


def validate_skills(db):
    """Validate Store families before recovery. Recheck external file identities at actual use."""
    try:
        _validate_db(db)
    except (TypeError, KeyError, ValueError, IndexError, RecursionError, AttributeError) as exc:
        raise ValueError('Invalid persisted Skills data: '+str(exc)) from exc


def _validate_db(db):
    sessions={row[0]:row[1] for row in db.execute('SELECT id,mode FROM sessions')}
    cards, revs, short_pins, needs = {}, {}, [], {}
    events, heads, use_refs, raw_groups, uses, sends = {}, {}, [], {}, {}, []
    short_bases=[]
    scopes=('skills:', 'skill-need:', 'skill-trust:', 'skill-return:')
    rows=db.execute('SELECT key,value FROM settings WHERE '+ ' OR '.join('key GLOB ?' for _ in scopes)
                    +' ORDER BY rowid',tuple(prefix+'*' for prefix in scopes))
    for key, raw in rows:
        rec=strict_json(raw)
        require(isinstance(rec,dict),'Invalid Skills record.')
        parts=key.split(':')
        require(parts[1]=='v1', 'Unknown Skills record version.')
        if parts[0]=='skills':
            if len(parts)==4 and parts[2]=='card':
                ident=parts[3]
                require(set(rec)=={'id','token','head','data'} and valid_id(ident) and rec['id']==ident
                        and valid_id(rec['token']) and type(rec['head']) is int and rec['head']>=0,
                        'Malformed short skill card.')
                check_draft(rec['data'])
                cards[ident]=rec
            elif len(parts)==5 and parts[2]=='revision':
                ident,number=parts[3:]
                require(set(rec)=={'id','version','at','content','data'} and valid_id(ident)
                        and rec['id']==ident and type(rec['version']) is int and rec['version']>=1
                        and str(rec['version'])==number and time_ok(rec['at'])
                        and rec['content']==fingerprint(rec['data']), 'Malformed short skill revision.')
                check_draft(rec['data'],publish=True)
                revs[(ident,rec['version'])]=rec
            elif len(parts)==4 and parts[2]=='pin':
                require(sessions.get(parts[3])=='public' and set(rec)=={'id','version','content'}
                        and valid_id(rec['id']) and type(rec['version']) is int,'Invalid short skill pin.')
                short_pins.append(rec)
            else:
                require(False,'Unknown short skill record.')
        elif parts[0]=='skill-need':
            require(len(parts)==3 and valid_id(parts[2]) and set(rec)=={'id','session','objective','at','requests','returns'}
                    and rec['id']==parts[2] and sessions.get(rec['session'])=='public' and time_ok(rec['at'])
                    and isinstance(rec['objective'],str) and rec['objective'].strip() and len(rec['objective'].encode())<=500,
                    'Invalid skill need.')
            reqs=rec['requests']
            require(isinstance(reqs,list) and all(valid_id(x,SHA) for x in reqs) and len(reqs)==len(set(reqs))
                    and isinstance(rec['returns'],list),'Invalid skill need request links.')
            for req in reqs:
                require(req not in needs,'A research request belongs to more than one need.')
                needs[req]=rec['id']
            pairs=set()
            for ret in rec['returns']:
                require(isinstance(ret,dict) and set(ret)=={'request','revision'} and ret['request'] in reqs
                        and valid_id(ret['revision'],SHA) and (ret['request'],ret['revision']) not in pairs,
                        'A returned revision has no unique corresponding need request.')
                pairs.add((ret['request'],ret['revision']))
        elif parts[0]=='skill-return':
            base=rec['base']
            require(len(parts)==4 and rec['schema']==1 and parts[2]==fingerprint(base)
                    and set(base)=={'session','route','request','draft','card','token'} and sessions.get(base['session'])=='public'
                    and base['route'] in ('My GPT account','Local assistant') and valid_id(base['request'],SHA)
                    and valid_id(base['draft'],SHA) and time_ok(rec['at']) and rec['origin']=='operator-imported; producer unverified'
                    and ((base['card'] is None and base['token'] is None) or (valid_id(base['card']) and valid_id(base['token'])))
                    and isinstance(rec['raw'],str) and 0 < len(rec['raw'].encode()) <= 20000
                    and parts[3]==rec['raw_sha256']==digest(rec['raw']) and rec['hash']==_bound(rec,'hash')
                    and rec['disposition'] in ('accepted','invalid','alternative'),'Invalid original author receipt.')
            require(fingerprint(rec['base_data'])==base['draft'] and
                    packet(rec['base_data'],base['route'])[0]==base['request'], 'Short authoring base changed.')
            if base['card'] is not None:
                short_bases.append(base['card'])
            if rec['disposition']!='invalid':
                apply_reply(rec['base_data'],base['route'],rec['raw'])
                if rec['disposition']=='accepted':
                    require(parts[2] not in raw_groups,'Multiple accepted originals for this base.')
                    raw_groups[parts[2]]=rec
                else:
                    require(parts[2] in raw_groups,'Alternative with no accepted original.')
        elif parts[0]=='skill-trust':
            require(type(rec['schema']) is int and rec['schema']==1,'Unknown skill review schema.')
            if len(parts)==4 and parts[2]=='send':
                require(valid_id(parts[3]) and rec['request_id']==parts[3] and rec['hash']==_bound(rec,'hash')
                        and isinstance(rec['uses'],list) and rec['uses'] and all(valid_id(i) for i in rec['uses']),
                        'Malformed skill-to-request link.')
                sends.append(rec)
                continue
            sel=rec['selection']
            _valid_selection(sel)
            require(sessions.get(rec['session'])=='public','Skill review session is missing.')
            if len(parts)==5 and parts[2]=='event':
                binding,h=parts[3:]
                require(binding==sel['binding'] and h==rec['hash']==_bound(rec,'hash')
                        and rec['scope']==SCOPE and rec['actor']=='workspace owner' and rec['functional']=='unverified'
                        and time_ok(rec['at']) and rec['decision'] in DECISIONS and isinstance(rec['note'],str)
                        and isinstance(rec['anchors'],list),'Invalid skill review decision.')
                prior=heads.get(binding)
                require(rec['previous']==(prior['hash'] if prior else None) and type(rec['seq']) is int
                        and rec['seq']==(prior['seq']+1 if prior else 1),'Skill review sequence changed.')
                for a in rec['anchors']:
                    _valid_anchor(a,sel)
                if rec['decision']=='publish':
                    require(all(a['status']=='resolved' for a in rec['anchors']), 'Publication has an unresolved source.')
                if rec['decision']=='publish_qualified' or rec['decision']=='publish' and not rec['anchors']:
                    require(rec['note'].strip(),'Qualification basis absent.')
                if rec['decision']=='withdraw':
                    require(prior and prior['decision'].startswith('publish'),'Withdrawal without publication.')
                heads[binding]=rec
                events[h]=rec
            elif len(parts)==4 and parts[2] in ('pin','use'):
                if parts[2]=='pin':
                    require(parts[3]==rec['session'],'Skill pin identity changed.')
                else:
                    require(rec['id']==parts[3] and valid_id(rec['id']) and rec['scope']==SCOPE and time_ok(rec['at'])
                            and rec['route'] in PUBLIC_SLOTS and rec['hash']==_bound(rec,'hash')
                            and all(valid_id(rec[k],SHA) for k in ('before_sha256','after_sha256','unwrapped_sha256'))
                            and valid_id(rec['marker_sha256'],SHA),'Invalid staged passage receipt.')
                    require(rec['epoch'] is None or type(rec['epoch']) is int and rec['epoch']>=0
                            or isinstance(rec['epoch'],str) and 0<len(rec['epoch'])<=160,
                            'Malformed skill use route generation.')
                    uses[rec['id']]=rec
                use_refs.append(rec)
            else:
                require(False,'Unknown skill review record.')
    revisions_by_card={}
    require(all(ident in cards for ident in short_bases),'Short author return refers to a missing card.')
    for ident,number in revs:
        require(ident in cards,'Orphan short skill revision.')
        revisions_by_card.setdefault(ident, []).append(number)
    for ident,card in cards.items():
        versions=sorted(revisions_by_card.get(ident,[]))
        require(len(versions)==card['head'] and all(i==n for i,n in enumerate(versions,1)),
                'Short skill revision sequence is incomplete.')
    for pin in short_pins:
        rev=revs.get((pin['id'],pin['version']))
        require(rev and rev['content']==pin['content'],'Short skill pin target changed.')
    for r in use_refs:
        pub=events.get(r['publication'])
        require(pub and pub['decision'].startswith('publish') and r['selection']==pub['selection'],
                'Staged guidance or pin has no exact publication.')
        if 'marker_sha256' in r:
            require(r['marker_sha256']==digest(Trust._render(r['selection'],pub['anchors'],pub['note'],pub['decision'])),
                    'Staged source quotations and owner review changed.')
    for send in sends:
        row=db.execute('SELECT session_id,slot,question,binding FROM requests WHERE id=?',(send['request_id'],)).fetchone()
        require(row and tuple(row[:2])==(send['session'],send['route']) and digest(row[2])==send['draft_sha256']
                and row[3]==send['binding'],'Request and linked skill uses differ.')
        require(all(i in uses and uses[i]['session']==row[0] and uses[i]['route']==row[1] for i in send['uses'])
                and [digest(m[0]) for m in MARK.finditer(row[2])]==[uses[i]['marker_sha256'] for i in send['uses']],
                'Invalid reviewed skill use on request.')
