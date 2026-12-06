"""Explicit exact-excerpt reuse in the existing reviewed-note store.

Completion is evidence of an answer, not its truth or task acceptance. No
provider, file reader, dispatch, automatic selection or separate knowledge store.
"""
from dataclasses import dataclass
import hashlib,json,threading
from .state import require,canon,fingerprint,uid,now

NOTICE='AI-derived assertion; user review permits reuse, not factual verification or execution.'
SCHEMA='jarvis.result-excerpt/1'
RULES=('task_context','reviewed_notes','search_excerpts','conversation_history')

def digest(s):return hashlib.sha256(s.encode('utf-8')).hexdigest()

def check_origin(o):
    from .resume import ident
    require(isinstance(o,dict) and set(o)=={'schema','preparation_id','preparation_binding','stage_id','stage_binding','request_id','request_binding','request_sha256','origin_session','answer_sha256','start','end','excerpt_sha256','policy_binding','required_rules','notice'} and o['schema']==SCHEMA,'Unsupported result-excerpt provenance')
    for k in ('preparation_id','stage_id','request_id','origin_session'):ident(o[k])
    import re
    for k in ('preparation_binding','stage_binding','request_binding','request_sha256','answer_sha256','excerpt_sha256','policy_binding'):
        require(isinstance(o[k],str) and re.fullmatch('[a-f0-9]{64}',o[k]),'Result provenance digest')
    require(type(o['start']) is int and type(o['end']) is int and 0<=o['start']<o['end'],'Result excerpt span')
    require(isinstance(o['required_rules'],list) and o['required_rules']==sorted(set(o['required_rules'])) and 'reviewed_notes' in o['required_rules'] and set(o['required_rules'])<=set(RULES),'Result reuse policy categories')
    require(o['notice']==NOTICE,'Result assertion label changed')

def origin(db,key):
    from .intelligence import PREFIX,LINK,check_record,stage_record,check_dispatch
    row=db.execute('SELECT value FROM settings WHERE key=?',(PREFIX+key,)).fetchone()
    require(row is not None,'Prepared result absent');p=check_record(json.loads(row[0]),db)
    require(p['id']==key,'Prepared result storage identity')
    row=db.execute('SELECT value FROM settings WHERE key=?',(LINK+key,)).fetchone()
    require(row is not None,'Result has not been executed');link=json.loads(row[0]);check_dispatch(db,LINK+key,link)
    r=dict(db.execute('SELECT * FROM requests WHERE id=?',(link['request_id'],)).fetchone())
    session=db.execute('SELECT mode FROM sessions WHERE id=?',(p['session'],)).fetchone()
    from .projects import LINK as PROJECT_LINK
    row=db.execute('SELECT value FROM settings WHERE key=?',(PROJECT_LINK+p['session'],)).fetchone()
    require(session is not None and session[0]=='public' and row is not None and json.loads(row[0])==p['project_id'],'Result public project/session binding changed')
    require(r['state']=='complete' and isinstance(r['answer'],str) and r['answer'].strip(),'Only completed public answers can be proposed for reuse')
    return p,r,stage_record(db,p['stage_id'])

def lineage(stage):
    p=stage['preview'];s=p['selection']['snapshots'];c=p['selection']['choices']
    required={'reviewed_notes'}
    for selected,rule in ((c['task_id'],'task_context'),(c['note_ids'],'reviewed_notes'),(c['hits'],'search_excerpts'),(c['history_ids'],'conversation_history')):
        if selected:required.add(rule)
    deps={}
    for n in s['records']:
        require('image_origin' not in n,'Image-derived answers require a lineage-preserving result contract; reuse and speech held')
        if 'derivation' in n:required.update(n['derivation']['required_rules'])
        for d in n['dependencies']:deps[canon(d)]=d
    for d in p['observed']['excerpts']:deps[canon(d)]=d
    return [deps[k] for k in sorted(deps)],sorted(required)

def check_derivation(db,n):
    """Historical cross-reference validation; never requires current permission."""
    o=n['derivation'];check_origin(o);p,r,s=origin(db,o['preparation_id'])
    require(n['project_id']==p['project_id'] and (o['preparation_binding'],o['stage_id'],o['stage_binding'],o['request_id'],o['request_binding'],o['origin_session'])==(p['binding'],s['id'],s['binding'],r['id'],r['binding'],p['session']),'Result provenance identity changed')
    require(o['request_sha256']==fingerprint(r) and o['answer_sha256']==digest(r['answer']),'Original result changed')
    require(o['end']<=len(r['answer']) and r['answer'][o['start']:o['end']]==n['text'] and o['excerpt_sha256']==digest(n['text']),'Result excerpt changed')
    deps,rules=lineage(s);require(n['dependencies']==deps and o['required_rules']==rules,'Result source/review lineage changed')
    from .project_policy import historical_review
    review=historical_review(db,n['project_id'],o['policy_binding'])
    from datetime import datetime
    require(datetime.fromisoformat(review['at'])<=datetime.fromisoformat(n['created']) and datetime.fromisoformat(s['created'])<=datetime.fromisoformat(n['created']),'Result reuse predates its evidence/review')
    require(isinstance(r['ended'],str) and datetime.fromisoformat(r['ended'])<=datetime.fromisoformat(n['created']),'Result reuse predates completion')
    require(all(review['rules'].get(k,False) for k in rules),'Result lacked reviewed reuse permission')
    require(n['author']=='JARVIS completed public response' and n['author_kind']=='derived' and n['kind']=='finding' and not n['supersedes'] and not n['exchange_ids'],'Result attribution changed')

def admit(store,n):
    from .project_policy import Policies
    o=n['derivation'];p=Policies(store)
    # An unreviewed proposal must still bind the policy the user previewed.
    expected=o['policy_binding'] if n['review'] is None else None
    for kind in o['required_rules']:p.admit(n['project_id'],kind,expected)

@dataclass(frozen=True)
class Proposal:
    wire:str
    @property
    def data(self):return json.loads(self.wire)

class DerivedNotes:
    def __init__(self,store):self.store=store;self.owner=threading.get_ident();self.pending=None
    def _owner(self):require(threading.get_ident()==self.owner,'Result reuse belongs to Store owner thread')
    def answer(self,project,preparation):
        self._owner();p,r,s=origin(self.store.db,preparation)
        require(p['project_id']==project,'Result belongs to another project')
        from .project_policy import Policies
        for rule in lineage(s)[1]:Policies(self.store).admit(project,rule)
        return dict(preparation_id=p['id'],request_id=r['id'],request_binding=r['binding'],answer=r['answer'],answer_sha256=digest(r['answer']),notice=NOTICE)
    def preview(self,project,preparation,start,end,answer_sha256):
        self._owner();a=self.answer(project,preparation);require(a['answer_sha256']==answer_sha256,'Displayed answer changed; load again')
        require(type(start) is int and type(end) is int and 0<=start<end<=len(a['answer']),'Select an exact answer excerpt')
        p,r,s=origin(self.store.db,preparation);deps,rules=lineage(s)
        from .project_policy import Policies
        binding=Policies(self.store).admit(project,'reviewed_notes')
        o=dict(schema=SCHEMA,preparation_id=p['id'],preparation_binding=p['binding'],stage_id=s['id'],stage_binding=s['binding'],request_id=r['id'],request_binding=r['binding'],request_sha256=fingerprint(r),origin_session=p['session'],answer_sha256=a['answer_sha256'],start=start,end=end,excerpt_sha256=digest(a['answer'][start:end]),policy_binding=binding,required_rules=rules,notice=NOTICE)
        from .resume import content,check_record,Resume
        n=dict(schema='jarvis.project.resume/2',id=uid(),project_id=project,kind='finding',text=a['answer'][start:end],author='JARVIS completed public response',author_kind='derived',created=now(),dependencies=deps,supersedes=[],exchange_ids=[],review=None,withdrawn=None,derivation=o)
        n['binding']=fingerprint(content(n));check_record(n);check_derivation(self.store.db,n);admit(self.store,n)
        require(not Resume(self.store).reasons(n),'Result source registration changed')
        self.pending=Proposal(canon(n));return self.pending
    def save(self,proposal):
        self._owner();require(isinstance(proposal,Proposal) and proposal==self.pending,'Preview this exact result excerpt first')
        from .resume import Resume
        n=proposal.data;r=Resume(self.store)
        require(len(r.list(n['project_id']))<200,'Project resume record limit')
        check_derivation(self.store.db,n);admit(self.store,n);require(not r.reasons(n),'Result source registration changed')
        r._put(n,new=True);self.pending=None;return n
