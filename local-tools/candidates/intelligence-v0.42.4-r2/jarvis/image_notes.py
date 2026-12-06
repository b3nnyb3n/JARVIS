"""Explicit human image descriptions in the existing reviewed-note family."""
import json,re,threading
from datetime import datetime
from .state import require,canon,fingerprint,uid,now
from .derived_notes import Proposal
from .project_policy import Policies,historical_review
from .projects import Projects,LINK

NOTICE='Human description of a locally reviewed public image; not model vision or factual verification.'

def reference(source):
    return dict(path=source.path,sha256=source.sha256,width=source.width,height=source.height,identity=list(source.identity))

def check_origin(o):
    from .resume import ident,text
    require(isinstance(o,dict) and set(o)=={'schema','path','sha256','width','height','identity','origin_session','policy_binding','description_sha256','notice','decoder','decoded_sha256'} and o['schema']=='jarvis.image-description/1','Unsupported image description provenance')
    ident(o['origin_session']);text(o['path'],32768)
    require('\0' not in o['path'] and o['path'].lower().endswith('.png'),'Image reference path')
    from pathlib import Path
    require(Path(o['path']).is_absolute() and str(Path(o['path']))==o['path'],'Image reference must retain canonical local path')
    for key in ('sha256','policy_binding','description_sha256'):require(isinstance(o[key],str) and re.fullmatch('[a-f0-9]{64}',o[key]),'Image reference digest')
    for key in ('width','height'):require(type(o[key]) is int and 0<o[key]<=1024,'Image reference dimensions')
    s=o['identity'];require(isinstance(s,list) and len(s)==5 and all(type(x) is int and x>=0 for x in s) and 0<s[2]<=1048576 and s[4]==1,'Image file identity')
    require(o['notice']==NOTICE,'Image description attribution')
    require(o['decoder']=='tk-png/1' and o['decoded_sha256']==o['sha256'],'Image decode identity')

def check_image_note(db,n):
    o=n['image_origin'];check_origin(o)
    from .resume import text
    text(n['text'],800)
    require(n['text'] and o['description_sha256']==fingerprint(n['text']),'Image description changed')
    require(n['author']=='user' and n['author_kind']=='user' and n['kind']=='user_note' and not n['dependencies'] and not n['supersedes'] and not n['exchange_ids'],'Image description lineage fields')
    row=db.execute('SELECT mode FROM sessions WHERE id=?',(o['origin_session'],)).fetchone()
    link=db.execute('SELECT value FROM settings WHERE key=?',(LINK+o['origin_session'],)).fetchone()
    require(row is not None and row[0]=='public' and link is not None and json.loads(link[0])==n['project_id'],'Image origin conversation/project changed')
    review=historical_review(db,n['project_id'],o['policy_binding'])
    require(review['rules']['reviewed_notes'] and datetime.fromisoformat(review['at'])<=datetime.fromisoformat(n['created']),'Image note lacked reviewed permission')

def admit(store,n):
    return Policies(store).admit(n['project_id'],'reviewed_notes',n['image_origin']['policy_binding'] if n['review'] is None else None)

def same_image(o,observed):
    return isinstance(observed,dict) and all(observed.get(k)==o[k] for k in ('path','sha256','width','height','identity'))

def context_text(n):
    o=n['image_origin']
    return NOTICE+'\nImage '+str(o['width'])+' x '+str(o['height'])+' | SHA256 '+o['sha256']+'\nDescription: '+n['text']

class ImageNotes:
    def __init__(self,store):self.store=store;self.owner=threading.get_ident();self.pending=None
    def _owner(self):require(threading.get_ident()==self.owner,'Image review belongs to Store owner thread')
    def preview(self,project,session,source,description,decoded_sha256):
        self._owner();require(Projects(self.store).bound(session)==project,'Image project/conversation changed')
        binding=Policies(self.store).admit(project,'reviewed_notes')
        from .resume import content,check_record,text
        text(description,800);o=dict(schema='jarvis.image-description/1',**reference(source),origin_session=session,policy_binding=binding,description_sha256=fingerprint(description),notice=NOTICE,decoder='tk-png/1',decoded_sha256=decoded_sha256)
        n=dict(schema='jarvis.project.resume/3',id=uid(),project_id=project,kind='user_note',text=description,author='user',author_kind='user',created=now(),dependencies=[],supersedes=[],exchange_ids=[],review=None,withdrawn=None,image_origin=o)
        n['binding']=fingerprint(content(n));check_record(n);check_image_note(self.store.db,n)
        require(len(context_text(n).encode())<=1200,'Image reference/description exceeds context budget; shorten description')
        self.pending=Proposal(canon(n));return self.pending
    def save(self,proposal,observed):
        self._owner();require(proposal is not None and proposal==self.pending,'Preview the exact image description first')
        n=proposal.data;check_image_note(self.store.db,n);admit(self.store,n)
        require(same_image(n['image_origin'],observed),'Image changed; reopen and review')
        from .resume import Resume
        r=Resume(self.store);require(len(r.list(n['project_id']))<200,'Project resume record limit')
        r._put(n,new=True);self.pending=None;return n
