"""Project-scoped public source references; transient SQLite FTS5 retrieval.

Original files remain authoritative. Only paths, hashes and revision metadata
persist in the conversation store. Search reads explicitly registered files;
no directory crawler, embeddings, external index or automatic model context.
"""
import hashlib
import json
import re
import sqlite3
from .knowledge import read_public, stage_source
from .state import GateError, canon, require, uid, now
from .provenance import source_revision
from .workspace_intent import valid_name

PREFIX = 'project:v1:'
LINK = 'project_session:v1:'

def check_project(d):
    require(isinstance(d,dict) and d.get('schema')=='jarvis.project/1','unsupported project schema')
    require(isinstance(d.get('id'),str) and re.fullmatch('[a-f0-9]{32}',d['id']),'invalid project id')
    require(isinstance(d.get('name'),str) and 0<len(d['name'])<=80 and d.get('scope')=='public','invalid project scope')
    require(isinstance(d.get('sources'),list) and len(d['sources'])<=20,'project source bound')
    ids=set()
    for s in d['sources']:
        require(set(s)=={'id','path','sha256','bytes','revisions'} and s['id'] not in ids,'invalid source reference')
        require(isinstance(s['id'],str) and re.fullmatch('[a-f0-9]{32}',s['id']),'invalid source identity')
        ids.add(s['id'])
        require(isinstance(s['path'],str) and re.fullmatch('[a-f0-9]{64}',s['sha256']) and type(s['bytes']) is int and 0<s['bytes']<=524288,'invalid source fingerprint')
        require(isinstance(s['revisions'],list) and 1<=len(s['revisions'])<=100,'source revision bound')
        require(s['revisions'][-1]['sha256']==s['sha256'],'source revision head mismatch')
        for rev in s['revisions']:
            require(set(rev)=={'sha256','observed'} and re.fullmatch('[a-f0-9]{64}',rev['sha256']) and isinstance(rev['observed'],str),'invalid source revision')
    require(sum(s['bytes'] for s in d['sources'])<=2*1024*1024,'project total source bound')
    return d

class Projects:
    def __init__(self,store):self.store=store
    def list(self):
        return [check_project(json.loads(r[0])) for r in self.store.db.execute('SELECT value FROM settings WHERE key LIKE ? ORDER BY rowid',(PREFIX+'%',))]
    def get(self,key):
        row=self.store.db.execute('SELECT value FROM settings WHERE key=?',(PREFIX+key,)).fetchone()
        require(row is not None,'project missing');return check_project(json.loads(row[0]))
    def _put(self,d):
        check_project(d)
        require(self.store.lane.current is None,'operation active; project changes held')
        with self.store.tx():self.store.db.execute('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(PREFIX+d['id'],canon(d)))
    def create(self,name):
        require(valid_name(name),'Choose a real project name of 1–80 characters. Placeholder text cannot be used.')
        d={'schema':'jarvis.project/1','id':uid(),'name':name.strip(),'scope':'public','sources':[]}
        self._put(d);return d
    def rename(self,key,name):
        require(valid_name(name),'Choose a real project name of 1–80 characters. Placeholder text cannot be used.')
        name=name.strip()
        require(not any(p['id']!=key and p['name'].casefold()==name.casefold() for p in self.list()),
                'Another project already has that name. Choose a different name.')
        project=self.get(key)
        project['name']=name
        self._put(project)
        return project
    def bind(self,project,session):
        self.get(project)
        require(self.store.session(session)['mode']=='public','project requires public session')
        previous=self.bound(session)
        if previous is None:
            skill_record = self.store.db.execute(
                "SELECT 1 FROM settings WHERE (key GLOB 'skill-*' OR key GLOB 'skills:*') "
                "AND (json_extract(value,'$.session')=? OR json_extract(value,'$.origin.session')=?) LIMIT 1",
                (session,session)).fetchone()
            require(skill_record is None,'Use a new conversation for a project after using standalone Skills.')
        require(previous in (None,project) or not self.store.history(session),'start a new conversation before changing its project')
        if previous not in (None,project):
            image=self.store.db.execute("SELECT 1 FROM settings WHERE key GLOB 'project:resume:*' AND json_extract(value,'$.image_origin.origin_session')=? LIMIT 1",(session,)).fetchone()
            require(image is None,'start a new conversation before rebinding retained image provenance')
            # Both ends of a retained context stage are historical identities.
            # Check before any write, including the legitimate note-only path.
            context=self.store.db.execute("SELECT 1 FROM settings WHERE key GLOB 'project:context_stage:*' AND (json_extract(value,'$.origin_session')=? OR json_extract(value,'$.session')=?) LIMIT 1",(session,session)).fetchone()
            require(context is None,'start a new conversation before changing a project with retained conversation context')
            tasks=self.store.db.execute("SELECT value FROM settings WHERE key LIKE 'project:task:%'").fetchall()
            require(not any(json.loads(r[0]).get('project_id')==previous for r in tasks),'start a new conversation before changing a project with retained tasks')
            stages=self.store.db.execute("SELECT value FROM settings WHERE key LIKE 'project:resume_stage:%'").fetchall()
            require(not any(json.loads(r[0]).get('session')==session for r in stages),'start a new conversation before changing a staged resume project')
        require(self.store.lane.current is None,'operation active')
        with self.store.tx():self.store.db.execute('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(LINK+session,canon(project)))
    def bound(self,session):
        row=self.store.db.execute('SELECT value FROM settings WHERE key=?',(LINK+session,)).fetchone()
        return json.loads(row[0]) if row else None
    def add(self,project,source):
        d=self.get(project);p=str(source.path)
        found=next((s for s in d['sources'] if s['path']==p),None)
        if found:
            if found['sha256']==source.digest:return found
            found.update(sha256=source.digest,bytes=source.metadata[2])
            found['revisions'].append({'sha256':source.digest,'observed':now()})
        else:
            found={'id':uid(),'path':p,'sha256':source.digest,'bytes':source.metadata[2],
                   'revisions':[{'sha256':source.digest,'observed':now()}]}
            d['sources'].append(found)
        self._put(d);return found
    def remove(self,project,source_id):
        d=self.get(project);require(any(s['id']==source_id for s in d['sources']),'source missing')
        d['sources']=[s for s in d['sources'] if s['id']!=source_id];self._put(d)
        # Original file and historical conversation receipts remain untouched.
    def stage(self,project,session,slot,draft,hit):
        from .project_policy import Policies
        Policies(self.store).admit(project,'search_excerpts')
        require(self.bound(session)==project,'conversation belongs to another project')
        d=self.get(project);s=next((s for s in d['sources'] if s['id']==hit['source_id']),None)
        require(s is not None and s['sha256']==hit['sha256'] and source_revision(s)==hit.get('revision_id'),'source removed or revision changed')
        current=read_public(s['path']);require(current.digest==s['sha256'],'source changed; review updated revision')
        text,locator=stage_source(self.store,session,slot,draft,current,hit['start'],hit['end'],project_id=project,project_source_id=s['id'],revision_id=source_revision(s))
        return text,locator

class SearchIndex:
    """Worker-owned ephemeral index. Build only on explicit Search/Refresh."""
    def __init__(self,project,*,read=read_public):
        check_project(project);self.project=project['id'];self.db=sqlite3.connect(':memory:')
        self.db.execute('CREATE VIRTUAL TABLE chunks USING fts5(text,source_id UNINDEXED,sha256 UNINDEXED,start UNINDEXED,end UNINDEXED,line UNINDEXED,revision_id UNINDEXED)')
        self.unresolved=[]
        for s in project['sources']:
            try:
                src=read(s['path']);require(src.digest==s['sha256'],'changed revision; review before indexing')
                offset=0
                for line,part in enumerate(src.text.splitlines(keepends=True),1):
                    # Bounded exact character spans, including long-line sources.
                    for start in range(0,len(part),700):
                        chunk=part[start:start+700]
                        self.db.execute('INSERT INTO chunks VALUES(?,?,?,?,?,?,?)',(chunk,s['id'],src.digest,offset+start,offset+start+len(chunk),line,source_revision(s)))
                    offset+=len(part)
            except (GateError,OSError,UnicodeError) as e:
                self.unresolved.append({'source_id':s['id'],'reason':str(e)[:160]})
    def search(self,query):
        require(isinstance(query,str) and 0<len(query)<=200,'search query bound')
        terms=re.findall(r'\w+',query,flags=re.UNICODE)
        require(0<len(terms)<=20,'search requires 1–20 words')
        match=' AND '.join('"'+t.replace('"','""')+'"' for t in terms)
        return [{'text':r[0],'source_id':r[1],'sha256':r[2],'start':r[3],'end':r[4],'line':r[5],'revision_id':r[6]}
                for r in self.db.execute('SELECT text,source_id,sha256,start,end,line,revision_id FROM chunks WHERE chunks MATCH ? ORDER BY rank LIMIT 30',(match,))]
    def close(self):self.db.close()

def graph(project):
    check_project(project)
    nodes=[{'id':project['id'],'label':project['name'],'kind':'project'}]
    edges=[]
    for s in project['sources']:
        nodes.append({'id':s['id'],'label':s['path'].replace('\\','/').split('/')[-1], 'kind':'source','sha256':s['sha256'],'versions':len(s['revisions'])})
        edges.append((project['id'],s['id']))
    return {'nodes':nodes,'edges':edges}
