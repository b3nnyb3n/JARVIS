"""Reserve authoring on the existing Store owner and recover file-to-need links without replay."""
from __future__ import annotations

import json
from pathlib import Path
import re
import threading

from . import skill_exchange as exchange
from .projects import Projects
from .skills import strict_json
from .state import canon, fingerprint, now, require, uid


PREFIX = 'skill-origin:v1:'
NEEDS = 'skill-need:v1:'
HEX32 = re.compile(r'[0-9a-f]{32}')
HEX64 = re.compile(r'[0-9a-f]{64}')


def _need_revision(need):
    return fingerprint({key:need[key] for key in ('id','session','objective','at')})


def _json(db, key):
    row = db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
    return json.loads(row[0]) if row is not None else None


def _digest(value):
    return isinstance(value, str) and HEX64.fullmatch(value)


def _id(value):
    return isinstance(value, str) and HEX32.fullmatch(value)


def _check_record(db, key, record):
    require(set(record) == {'origin','library','destination','facts'}, 'Invalid authoring attempt fields.')
    o = record['origin']
    fields = {'schema','attempt_id','need_id','need_revision','session','scope','project_id','policy_binding',
              'selection_digest','brief_digest','library_digest','destination_digest','base_revision',
              'route','at','binding'}
    require(isinstance(o, dict) and set(o) == fields and o['schema']=='jarvis.skill-origin/1'
            and _id(o['attempt_id']) and key == PREFIX+o['attempt_id'] and _id(o['session'])
            and o['scope']=='public-standalone' and o['project_id'] is None and o['policy_binding'] is None
            and isinstance(o['route'],str) and o['route'].strip() and isinstance(o['at'],str)
            and (o['base_revision'] is None or _digest(o['base_revision']))
            and all(_digest(o[k]) for k in ('selection_digest','brief_digest','library_digest','binding'))
            and o['binding']==fingerprint({k:v for k,v in o.items() if k!='binding'}),
            'Invalid authoring origin binding.')
    require(isinstance(record['library'],str) and fingerprint(record['library'])==o['library_digest']
            and ((record['destination'] is None and o['destination_digest'] is None) or
                 (isinstance(record['destination'],str) and fingerprint(record['destination'])==o['destination_digest'])),
            'Invalid authoring destination binding.')
    session = db.execute('SELECT mode FROM sessions WHERE id=?',(o['session'],)).fetchone()
    require(session is not None and session[0]=='public','Authoring origin lost its public session.')
    need = None
    if o['need_id'] is not None:
        require(_id(o['need_id']) and _digest(o['need_revision']),'Invalid originating need.')
        need = _json(db, NEEDS+o['need_id'])
        require(need is not None and need['session']==o['session'],'Authoring need origin is missing.')
    else:
        require(o['need_revision'] is None,'Standalone authoring cannot have a need revision.')
    unique, requests = set(), set()
    require(isinstance(record['facts'], list),'Invalid authoring facts.')
    for fact in record['facts']:
        require(isinstance(fact,dict) and set(fact)=={'request','revision','inventory','status'}
                and _digest(fact['request']) and _digest(fact['inventory'])
                and (fact['revision'] is None or _digest(fact['revision']))
                and fact['status'] in ('pending_link','linked','stale-base'),'Invalid admission fact.')
        identity=(fact['request'],fact['revision'])
        require(identity not in unique,'Duplicate authoring admission fact.')
        unique.add(identity); requests.add(fact['request'])
        if need and fact['status']=='linked':
            require(fact['request'] in need['requests'],'Need lost its linked packet.')
            if fact['revision']:
                require({'request':fact['request'],'revision':fact['revision']} in need['returns'],
                        'Need lost its linked return.')
    require(len(requests)<=1, 'Multiple issues for one authoring attempt.')
    return record


def validate_origins(db):
    """Startup integrity check over the additive record family; never reads source files."""
    for key, raw in db.execute("SELECT key,value FROM settings WHERE key GLOB 'skill-origin:*'"):
        require(key.startswith(PREFIX), 'Unsupported Skills authoring origin version.')
        _check_record(db, key, strict_json(raw))


class Origins:
    def __init__(self, store):
        self.store = store
        self.owner = threading.get_ident()

    def _owner(self):
        require(self.owner == threading.get_ident(), 'Skills linkage requires the Store owner thread.')

    def reserve(self, session, need_id, title, sources, library, *, brief='', destination=None,
                base_revision=None, route='external'):
        """Reserve this exact explicit selection. Absolute source paths are not sent in the origin."""
        self._owner()
        require(self.store.lane.current is None, 'A workspace operation is active.')
        title = title.strip()
        require(title and isinstance(brief,str) and isinstance(route,str) and route.strip(),
                'Give the authoring request a title and route.')
        require(base_revision is None or _digest(base_revision), 'Invalid base set revision.')
        selection = exchange.selection_digest(sources)
        lib = str(Path(library).absolute())
        dest = str(Path(destination).absolute()) if destination is not None else None
        with self.store.tx():
            require(self.store.session(session)['mode']=='public' and not Projects(self.store).bound(session),
                    'Whole-original authoring currently requires a standalone public conversation.')
            need = None
            if need_id is not None:
                require(_id(need_id),'Invalid selected need.')
                need = _json(self.store.db,NEEDS+need_id)
                require(need is not None and need['session']==session, 'The need belongs to another conversation.')
            origin = dict(schema='jarvis.skill-origin/1', attempt_id=uid(), session=session, need_id=need_id,
                          need_revision=_need_revision(need) if need else None, scope='public-standalone',
                          project_id=None, policy_binding=None, base_revision=base_revision, route=route,
                          selection_digest=selection, brief_digest=fingerprint([title,brief]),
                          library_digest=fingerprint(lib), destination_digest=fingerprint(dest) if dest else None,
                          at=now())
            origin['binding']=fingerprint(origin)
            key=PREFIX+origin['attempt_id']
            value=dict(origin=origin,library=lib,destination=dest,facts=[])
            _check_record(self.store.db,key,value)
            self.store.db.execute('INSERT INTO settings(key,value) VALUES(?,?)',(key,canon(value)))
        return origin

    def _save(self, key, old, updated):
        _check_record(self.store.db,key,updated)
        cursor=self.store.db.execute('UPDATE settings SET value=? WHERE key=? AND value=?',
                                     (canon(updated),key,canon(old)))
        require(cursor.rowcount==1,'Authoring record changed during linkage.')

    def reconcile(self, library):
        """Read issued/admitted files, record pending linkage, then apply a need CAS in a separate tx."""
        self._owner()
        result=dict(linked_requests=0,linked_returns=0,stale=0,deferred=False)
        if self.store.lane.current is not None:
            result['deferred']=True
            return result
        lib = str(Path(library).absolute())
        attempts={}
        for key, raw in self.store.db.execute('SELECT key,value FROM settings WHERE key GLOB ?',(PREFIX+'*',)):
            record=_check_record(self.store.db,key,json.loads(raw))
            if record['library']==lib:
                attempts[record['origin']['attempt_id']]=record
        if not attempts:
            return result
        requests=exchange.list_requests(lib)
        request_ids={r['request_id'] for r in requests if isinstance(r.get('origin'),dict)
                     and r['origin'].get('attempt_id') in attempts}
        returns={}
        if request_ids:
            for item in exchange.bound_sets(lib, request_ids):
                returns.setdefault(item['request_id'],[]).append(item)
        for issue in requests:
            origin=issue.get('origin')
            if not isinstance(origin,dict):
                continue
            record=attempts.get(origin.get('attempt_id'))
            if not record or record['origin']!=origin:
                continue
            req=issue['request_id']
            known={(f['request'],f['revision']) for f in record['facts']}
            returned=[i for i in returns.get(req,[]) if i['origin']==origin]
            new=[]
            if (req,None) not in known and (returned or exchange.confirms_issue(lib,issue,record['destination'])):
                new.append(None)
            for item in returned:
                if (req,item['revision']) not in known:
                    exchange.verify_members(lib,item['revision'])
                    new.append(item['revision'])
            if new:
                key=PREFIX+origin['attempt_id']
                with self.store.tx():
                    old=_json(self.store.db,key)
                    additions=[dict(request=req,revision=rev,inventory=issue['source_inventory'],status='pending_link')
                               for rev in new if not any((req,rev)==(f['request'],f['revision']) for f in old['facts'])]
                    self._save(key,old,{**old,'facts':old['facts']+additions})
        for ident in attempts:
            self._link_pending(PREFIX+ident,result)
        return result

    def _link_pending(self,key,counts):
        db=self.store.db
        if not any(f['status']=='pending_link' for f in _json(db,key)['facts']):
            return
        with self.store.tx():
            old=_json(db,key)
            origin=old['origin']
            need_key=NEEDS+origin['need_id'] if origin['need_id'] else None
            raw=db.execute('SELECT value FROM settings WHERE key=?',(need_key,)).fetchone() if need_key else None
            need=json.loads(raw[0]) if raw else None
            same=(not Projects(self.store).bound(origin['session']) and
                  (not need_key or (need and need['session']==origin['session'] and _need_revision(need)==origin['need_revision'])))
            next_facts=[]
            for fact in old['facts']:
                if fact['status']!='pending_link':
                    next_facts.append(fact)
                    continue
                if same:
                    if need:
                        if fact['request'] not in need['requests']:
                            need['requests'].append(fact['request'])
                        pair={'request':fact['request'],'revision':fact['revision']}
                        if fact['revision'] and pair not in need['returns']:
                            need['returns'].append(pair)
                    status='linked'
                    counts['linked_returns' if fact['revision'] else 'linked_requests']+=1
                else:
                    status='stale-base'
                    counts['stale']+=1
                next_facts.append({**fact,'status':status})
            if need and same:
                updated=db.execute('UPDATE settings SET value=? WHERE key=? AND value=?',(canon(need),need_key,raw[0]))
                require(updated.rowcount==1,'Originating skill need changed before linkage.')
            self._save(key,old,{**old,'facts':next_facts})
