"""Immutable links from retained task decisions to existing prepared requests.

No copied outcomes, task transitions, scheduler, execution authority or replay.
Associations deliberately do not change a task head reviewed in staged context.
"""
import json
from contextlib import contextmanager
from .state import require,canon,fingerprint,uid,now
from .resume import ident,text,timestamp
from .tasks import Tasks,check_task,validate_tasks,head,current,PREFIX as TASK
from .intelligence import PREFIX as PREPARED,check_record,stage_record,inspect_request

PREFIX='project:task_request:v1:'
SCHEMA='jarvis.task-request-link/1'
MAX_LINKS=1000
UNRESOLVED=('pending','running','cancel_requested','unknown')

def targets(db,d):
    t=db.execute('SELECT value FROM settings WHERE key=?',(TASK+d['task_id'],)).fetchone()
    p=db.execute('SELECT value FROM settings WHERE key=?',(PREPARED+d['preparation_id'],)).fetchone()
    require(t is not None and p is not None,'Coordination target missing')
    return check_task(json.loads(t[0])),check_record(json.loads(p[0]),db)

def check_link(db,d,*,_read=None):
    require(isinstance(d,dict) and set(d)=={'schema','id','created','project_id','task_id','task_head','preparation_id','preparation_binding','context_task_head','reason','binding'} and d['schema']==SCHEMA,'Unsupported task/request link')
    for k in ('id','project_id','task_id','preparation_id'):ident(d[k])
    timestamp(d['created']);text(d['reason'],1000)
    require(d['binding']==fingerprint({k:v for k,v in d.items() if k!='binding'}),'Task/request link binding changed')
    if _read is None:t,p=targets(db,d)
    else:
        require(isinstance(_read,_ReadView) and _read.store.db is db,'Invalid coordination read view');_read.check()
        t,p=_read.task(d['task_id']),_read.outcome(d['preparation_id'])['preparation']
    require(t['project_id']==p['project_id']==d['project_id'],'Cross-project task/request link')
    require(d['preparation_binding']==p['binding'],'Linked preparation changed')
    require(any(e['hash']==d['task_head'] for e in t['events']),'Linked task decision missing')
    stage=stage_record(db,p['stage_id']) if _read is None else _read.stage(p['stage_id'])
    selected=stage['preview']['selection']['snapshots']['task']
    expected=None if selected is None else head(selected)
    require(d['context_task_head']==expected,'Task context attribution changed')
    if selected is not None:
        require(selected['id']==t['id'] and expected==d['task_head'],'Prepared context belongs to another task decision')
    return d

def validate_coordination(db):
    pairs=set();records=[]
    for key,value in db.execute("SELECT key,value FROM settings WHERE key GLOB 'project:task_request:*'"):
        require(key.startswith(PREFIX),'Unsupported task/request family')
        d=check_link(db,json.loads(value));require(key==PREFIX+d['id'],'Task/request storage identity')
        pair=(d['task_id'],d['preparation_id']);require(pair not in pairs,'Duplicate task/request link');pairs.add(pair);records.append(d)
    require(len(records)<=MAX_LINKS,'Task/request link capacity');return records

class WorkCoordination:
    def __init__(self,store):self.store=store;self.tasks=Tasks(store)
    def preparations(self,project):
        self.tasks._owner()
        return [check_record(json.loads(r[0]),self.store.db) for r in self.store.db.execute("SELECT value FROM settings WHERE key GLOB ? AND json_extract(value,'$.project_id')=? ORDER BY rowid",(PREPARED+'*',project))]
    def link(self,task_id,expected,preparation_id,reason):
        self.tasks._owner();require(self.store.lane.current is None,'Operation active; coordination mutation held')
        t=self.tasks.get(task_id);require(head(t)==expected,'Task decision changed; refresh before linking')
        p=inspect_request(self.store,preparation_id)['preparation']
        selected=stage_record(self.store.db,p['stage_id'])['preview']['selection']['snapshots']['task']
        d=dict(schema=SCHEMA,id=uid(),created=now(),project_id=t['project_id'],task_id=task_id,task_head=expected,
               preparation_id=preparation_id,preparation_binding=p['binding'],context_task_head=None if selected is None else head(selected),reason=reason)
        d['binding']=fingerprint(d);check_link(self.store.db,d)
        # The task and link share the one Store transaction/owner. No task event
        # is rewritten or appended merely because execution evidence was linked.
        with self.store.tx():
            require(head(self.tasks.get(task_id))==expected,'Task decision changed')
            self.store.db.execute('INSERT INTO settings VALUES(?,?)',(PREFIX+d['id'],canon(d)))
            validate_coordination(self.store.db)
        return d
    def inspect(self,task_id):
        with self.read() as view:return view.inspect(task_id)
    @contextmanager
    def read(self):
        """One owner-thread SQLite snapshot. Never retain it across refreshes."""
        self.tasks._owner();db=self.store.db
        require(not db.in_transaction,'Finish the current transaction before inspecting coordination')
        old=db.execute('PRAGMA query_only').fetchone()[0];view=_ReadView(self)
        db.execute('PRAGMA query_only=ON')
        try:
            db.execute('BEGIN');view.active=True;yield view
        finally:
            view.active=False;view.clear()
            if db.in_transaction:db.rollback()
            db.execute('PRAGMA query_only='+str(int(old)))

class _ReadView:
    """Private validated read projection. Inputs always come from this snapshot."""
    def __init__(self,owner):
        self.owner=owner;self.store=owner.store;self.active=False;self.clear()
    def clear(self):self._tasks={};self._outcomes={};self._stages={};self._all_tasks=False
    def check(self):
        self.owner.tasks._owner();require(self.active and self.store.db.in_transaction,'Coordination read view expired')
    def tasks_for_project(self,project):
        self.check()
        from .projects import Projects
        Projects(self.store).get(project)
        if not self._all_tasks:self._tasks=validate_tasks(self.store.db);self._all_tasks=True
        return [d for d in self._tasks.values() if d['project_id']==project]
    def task(self,key):
        self.check();ident(key)
        if key not in self._tasks:self._tasks[key]=self.owner.tasks.get(key)
        d=self._tasks[key];require(d['id']==key,'Task storage identity changed');return d
    def outcome(self,key):
        self.check();ident(key)
        if key not in self._outcomes:self._outcomes[key]=inspect_request(self.store,key)
        d=self._outcomes[key];require(d['preparation']['id']==key,'Prepared storage identity changed');return d
    def stage(self,key):
        self.check();ident(key)
        if key not in self._stages:self._stages[key]=stage_record(self.store.db,key)
        d=self._stages[key];require(d['id']==key,'Context storage identity changed');return d
    def inspect(self,task_id):
        self.check();t=self.task(task_id);links=[]
        # Startup and writes validate the whole family. A queue refresh only
        # expands this task's links, rather than every project's prompt per row.
        for key,value in self.store.db.execute("SELECT key,value FROM settings WHERE key GLOB ? AND json_extract(value,'$.task_id')=? ORDER BY rowid",(PREFIX+'*',task_id)):
            d=check_link(self.store.db,json.loads(value),_read=self);require(key==PREFIX+d['id'],'Task/request storage identity')
            outcome=self.outcome(d['preparation_id'])
            links.append(dict(status=outcome['status'],decision_is_current=d['task_head']==head(t),task_was_context=d['context_task_head'] is not None,
                              link=d,request=outcome['request'],preparation=outcome['preparation'],notice=outcome['notice']))
        return dict(task_id=task_id,project_id=t['project_id'],current_task_head=head(t),recorded_task_state=current(t)['state'],links=links,
                    notice='Task status is a retained local decision, separate from execution. Cancelled may mean returned result discarded; unknown is unresolved. No automatic completion or replay.')
