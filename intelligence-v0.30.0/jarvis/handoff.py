"""User-operated artifact preparation. No subprocess, account or MCP transport."""
import json
from .connections import prepare
from .exchanges import Exchanges
from .projects import Projects
from .resume import STAGE, check_stage, text
from .state import uid, require, now, canon


class GoogleHandoff:
    def __init__(self, store): self.store=store; self.exchanges=Exchanges(store)

    def prepare(self, project, prompt, stage_id=None, observed=None):
        Projects(self.store).get(project); text(prompt,32768)
        if stage_id is not None:
            row=self.store.db.execute('SELECT value FROM settings WHERE key=?',(STAGE+stage_id,)).fetchone()
            require(row is not None,'staged resume missing')
            d=check_stage(json.loads(row[0]));require(d['project_id']==project and d['payload'] in prompt,'exact staged resume absent or cross-project')
            from .project_policy import require_stage_policy
            require_stage_policy(self.store,d)
            from .resume import Resume
            require(observed is not None and Resume(self.store).preview(project,d['records'],observed)==d['payload'],'staged context stale; preview and stage again')
        call=prepare('google-manual','review-public-draft',{'prompt':prompt,'project_id':project,'stage_id':stage_id},uid())
        for old in self.exchanges.list():
            if old['plan']['connection']=='google-manual' and old['plan']['inputs']==call.envelope()['inputs']:
                require(old['state']=='prepared','matching handoff already retained; inspect its result/outcome, no automatic resubmission')
                return old
        return self.exchanges.prepare(call,project)

    def import_result(self, request, body, source_reference):
        d=self.exchanges.get(request);require(d['plan']['connection']=='google-manual','not a manual Google handoff')
        text(body,32768);text(source_reference,1024)
        evidence=dict(schema='jarvis.manual-return/1',binding=d['binding'],owner=d['plan']['owner'],text=body,
                      source_reference=source_reference,attribution='user-supplied; provider/runtime identity unverified',
                      imported_at=now(),runtime_attested=False)
        return self.exchanges.attach(request,evidence)

    def release_records(self, request, project, binding):
        """Owner-thread preparation for a fresh bounded observation; no effect."""
        d=self.exchanges.get(request)
        require(d['plan']['connection']=='google-manual' and d['project_id']==project and d['binding']==binding,'handoff identity/project changed')
        require(d['state']=='prepared' and d['delivery'] is None,'handoff is no longer unissued preparation; historical inspection only')
        stage_id=d['plan']['inputs']['stage_id']
        if stage_id is None:return []
        row=self.store.db.execute('SELECT value FROM settings WHERE key=?',(STAGE+stage_id,)).fetchone()
        require(row is not None,'linked stage missing')
        stage=check_stage(json.loads(row[0]));require(stage['project_id']==project and stage['payload'] in d['plan']['inputs']['prompt'],'linked stage/prompt mismatch')
        from .project_policy import require_stage_policy
        require_stage_policy(self.store,stage)
        from .resume import Resume
        resume=Resume(self.store);records=[resume.get(key) for key in stage['records']]
        require(all(resume.status(record)=='reviewed_snapshot' for record in records),'linked context stale, withdrawn or superseded; release refused')
        return records

    def release_payload(self, request, project, binding, observed):
        """Actual copy admission; never attests delivery or invokes Google."""
        self.release_records(request,project,binding)
        d=self.exchanges.get(request);inputs=d['plan']['inputs'];stage_id=inputs['stage_id']
        if stage_id is not None:
            row=self.store.db.execute('SELECT value FROM settings WHERE key=?',(STAGE+stage_id,)).fetchone()
            stage=check_stage(json.loads(row[0]))
            from .resume import Resume
            require(observed is not None and Resume(self.store).preview(project,stage['records'],observed)==stage['payload'],'linked context stale; review and restage before release')
        require(self.store.lane.current is None,'operation active; release held')
        return inputs['prompt']

    def save_finding(self, request):
        from .resume import Resume
        d=self.exchanges.get(request)
        require(d['plan']['connection']=='google-manual' and d['state']=='returned_unverified','manual unverified return required')
        require(not any(request in r['exchange_ids'] for r in Resume(self.store).list(d['project_id'])),'return already linked to a project record; review the existing record')
        e=d['evidence'];text(e['text'],8000);deps=[]
        stage_id=d['plan']['inputs']['stage_id']
        if stage_id is not None:
            row=self.store.db.execute('SELECT value FROM settings WHERE key=?',(STAGE+stage_id,)).fetchone()
            require(row is not None,'source resume stage missing')
            payload=json.loads(check_stage(json.loads(row[0]))['payload'])
            for record in payload['records']:
                for dep in record['sources']:
                    if dep not in deps:deps.append(dep)
        return Resume(self.store).create(d['project_id'],'finding',e['text'],author='User-imported Google result: '+e['source_reference'][:180],author_kind='imported',dependencies=deps,exchange_ids=[request])
