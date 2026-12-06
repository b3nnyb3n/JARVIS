"""Read-only current readiness; never rewrites recorded completion or authority."""
from .tasks import current,head,evidence,MAX_TASKS
from .resume import Resume
from .state import require

class Readiness:
    def __init__(self,tasks,records=None,observed=None):
        tasks._owner();self.tasks=tasks;self.db=tasks.store.db;self.records={d['id']:d for d in (records or [])}
        self.observed=observed;self.memo={};self.active=set();self.resume=Resume(tasks.store)
    def get(self,key):
        if key not in self.records:self.records[key]=self.tasks.get(key)
        require(len(self.records)<=MAX_TASKS,'task graph bound');return self.records[key]
    def assess(self,key):
        require(key not in self.active,'task dependency cycle')
        if key in self.memo:return self.memo[key]
        d=self.get(key);s=current(d);self.active.add(key);issues={};closure={key}
        def add(owner,kind,detail):issues[(owner,kind,detail)]=dict(task_id=owner,kind=kind,detail=detail)
        for dep in s['dependencies']:
            other=self.get(dep);require(other['project_id']==d['project_id'],'cross-project dependency')
            if current(other)['state']!='complete':add(dep,'dependency','Recorded prerequisite is '+current(other)['state'])
            child=self.assess(dep);closure.update(child['task_ids'])
            for issue in child['issues']:add(issue['task_id'],issue['kind'],issue['detail'])
        for ref in s['resume_ids']:
            record=self.resume.get(ref);require(record['project_id']==d['project_id'],'cross-project source reference')
            status=self.resume.status(record,self.observed)
            if status!='reviewed_snapshot':add(key,'evidence',ref+': '+status)
        for link in s['links']:
            status=evidence(self.db,d['project_id'],link)
            if status in ('running','pending','cancel_requested','unknown','interrupted'):
                add(key,'receipt',link['kind']+' '+link['id']+': '+status)
        from .work_coordination import WorkCoordination,UNRESOLVED
        for linked in WorkCoordination(self.tasks.store).inspect(key)['links']:
            if linked['status'] in UNRESOLVED:
                add(key,'intelligence',linked['preparation']['id']+': '+linked['status'])
        self.active.remove(key)
        result=dict(task_id=key,recorded_state=s['state'],clear=not issues,issues=list(issues.values()),task_ids=sorted(closure))
        self.memo[key]=result;return result
    def records_for_check(self,key):
        closure=self.assess(key)['task_ids'];refs={r for k in closure for r in current(self.get(k))['resume_ids']}
        return [self.resume.get(key) for key in sorted(refs)]

def queue(tasks,project,view='all',query=''):
    require(view in ('all','actionable','attention','unfinished','completed'),'unknown queue view')
    require(isinstance(query,str) and len(query)<=200,'task search bound')
    records=tasks.list(project);assessor=Readiness(tasks,records);rows=[];counts={k:0 for k in ('total','actionable','attention','unfinished','completed')}
    for d in records:
        s=current(d);r=assessor.assess(d['id']);terminal=s['state'] in ('complete','cancelled')
        category='attention' if r['issues'] or s['state'] in ('blocked','unknown') else 'completed' if terminal else 'actionable'
        counts['total']+=1;counts['completed']+=int(s['state']=='complete');counts['unfinished']+=int(not terminal)
        if category!='completed':counts[category]+=1
        matched=view=='all' or (view=='completed' and s['state']=='complete') or (view not in ('completed','unfinished') and view==category) or (view=='unfinished' and not terminal)
        searchable=' '.join([d['id'],s['objective'],s['next_action'],s['owner'],s['external_reference']]).casefold()
        if matched and query.casefold() in searchable:rows.append(dict(task=d,readiness=r,category=category))
    rows.sort(key=lambda r:({'actionable':0,'attention':1,'completed':2}[r['category']],r['task']['created'],r['task']['id']))
    return dict(rows=rows,counts=counts)
