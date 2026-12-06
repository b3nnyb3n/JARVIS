"""Prepared request integration: existing lifecycle, disposable synthetic effects."""
import copy,io,json,sys,time,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import contextmanager
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(Path(__file__).resolve().parent)]
from test_workbench import Workbench
from policy_fixture import reviewed
from jarvis.state import Store,GateError,UnknownOutcome,canon,fingerprint
from jarvis.context_preview import ContextPreview
from jarvis.intelligence import IntelligenceRequests,PREFIX,LINK
from jarvis.conversation import ConversationService
from jarvis.multi import Router,LOCAL,ACCOUNT
from jarvis.candidate import review_router
from jarvis.compatibility import inspect_state
from jarvis.snapshots import logical_fingerprint,snapshot,restore

class FakeAdapter:
    def __init__(self,slot):self.slot=slot;self.calls=[];self.mode='complete'
    def execute(self,*args):
        self.calls.append(args)
        if self.mode=='unknown':raise UnknownOutcome('Synthetic uncertain result')
        return dict(status=self.mode,text='Synthetic response; not model inference',usage={'input_tokens':12,'output_tokens':6},model=(LOCAL|{k:v[1] for k,v in ACCOUNT.items()})[self.slot])

class IntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.f=Workbench();self.f.setUp();self.s=self.f.store;self.i=IntelligenceRequests(self.s)
        self.cp=ContextPreview(self.s);self.stage=self.make_stage()
    def tearDown(self):self.i.close();self.cp.close();self.f.tearDown();self.f.doCleanups()
    def make_stage(self,slot='public-qwen4',note=None):
        if note is None:
            note=self.f.r.create(self.f.orchard,'user_note','Synthetic target17 and observation19; explain the difference.')
            note=self.f.r.review(note['id'],note['binding'],{})
        sel=self.cp.select(self.f.orchard,self.f.session,slot,note_ids=[note['id']]);v=self.cp.finish(sel,self.cp.observe(sel))
        return self.cp.stage(v,self.cp.observe(sel))
    def bound(self,stage=None):
        d=stage or self.stage
        return self.i.prepare(d['session'],d['preview']['model']['slot'],d['preview']['payload'])
    def save(self,stage=None):
        b=self.bound(stage);return self.i.save(b,self.i.observe(b))
    def service(self,slot='public-qwen4'):
        a=FakeAdapter(slot);r=Router({slot:a} if slot in LOCAL else {},account={slot:a} if slot in ACCOUNT else {})
        return ConversationService(self.s,r),a
    def execution(self,d,service):
        b=self.i.load_for_execution(d['id']);return service.prepare_bound(self.i,b,self.i.observe(b))
    def test_preview_readonly_and_retained_preparation_not_request(self):
        before=logical_fingerprint(self.s.db);raw=self.f.path.read_bytes();b=self.bound();d=self.i.preview(b,self.i.observe(b))
        self.assertEqual(before,logical_fingerprint(self.s.db));self.assertEqual(raw,self.f.path.read_bytes())
        self.assertEqual(d['body']['messages'][-1]['content'],self.stage['preview']['payload'])
        self.i.save(b,self.i.observe(b));self.assertEqual(self.i.inspect(d['id'])['status'],'prepared_not_authorized')
        self.assertFalse(self.s.history(d['session']));inspect_state(self.f.path)
    def test_unstaged_edited_or_wrong_route_refused_before_io(self):
        for sid,slot,text in ((self.f.session,'public-qwen4','test'),(self.stage['session'],'public-qwen4','changed'),(self.stage['session'],'public-codex',self.stage['preview']['payload']),(self.stage['session'],'public-qwen27','test')):
            with self.assertRaises(GateError):self.i.prepare(sid,slot,text)
    def test_changed_policy_and_source_block_retention(self):
        b=self.bound();token=self.i.observe(b);reviewed(self.s,self.f.orchard,reviewed_notes=False)
        with self.assertRaises(GateError):self.i.save(b,token)
        self.assertEqual(self.i.list(self.stage['session']),[])
    def test_physical_source_change_refuses_prepared_execution(self):
        stage=self.make_stage(note=self.f.note());d=self.save(stage)
        self.f.change()
        with self.assertRaises(GateError):self.i.load_for_execution(d['id'])
    def test_duplicate_save_and_duplicate_attempt_refused(self):
        d=self.save()
        with self.assertRaises(GateError):self.bound()
        c,a=self.service();r=self.execution(d,c);x=c.start(r,approved=True)
        result=c.execute(x);self.s.finish(x.request,x.binding,result)
        with self.assertRaises(GateError):self.i.load_for_execution(d['id'])
        with self.assertRaises(GateError):c.execute(x)
        self.assertEqual(len(a.calls),1)
    def test_exact_existing_lifecycle_for_both_established_routes(self):
        for slot in ('public-qwen4','public-codex'):
            stage=self.stage if slot=='public-qwen4' else self.make_stage(slot)
            d=self.save(stage);c,a=self.service(slot);r=self.execution(d,c)
            self.assertEqual(r.body,d['body']);x=c.start(r,approved=True)
            self.assertEqual(self.i.inspect(d['id'])['status'],'running');result=c.execute(x);self.s.finish(x.request,x.binding,result)
            inspected=self.i.inspect(d['id']);self.assertEqual(inspected['status'],'complete');self.assertIn('Synthetic response',inspected['request']['answer'])
            self.assertEqual(len(a.calls),1);inspect_state(self.f.path)
    def test_candidate_router_cannot_activate_prepared_request(self):
        d=self.save();c=ConversationService(self.s,review_router())
        with self.assertRaises(GateError):self.execution(d,c)
        self.assertFalse(self.s.history(d['session']))
    def test_approval_false_and_late_policy_change_no_reservation(self):
        d=self.save();c,a=self.service();r=self.execution(d,c)
        with self.assertRaises(GateError):c.start(r,approved=False)
        reviewed(self.s,self.f.orchard,reviewed_notes=False)
        with self.assertRaises(GateError):c.start(r,approved=True)
        self.assertFalse(a.calls);self.assertFalse(self.s.history(d['session']))
    def test_expired_review_and_worker_deadline_block_no_adapter(self):
        d=self.save();c,a=self.service();r=self.execution(d,c)
        with patch('jarvis.conversation.time.monotonic',return_value=10**20):
            with self.assertRaises(GateError):c.start(r,approved=True)
        r=self.execution(d,c);x=c.start(r,approved=True)
        with patch('jarvis.conversation.time.monotonic',return_value=10**20):
            with self.assertRaises(GateError):c.execute(x)
        self.s.finish(x.request,x.binding,{'status':'blocked','reason':'expired before adapter'})
        self.assertEqual(self.i.inspect(d['id'])['status'],'blocked');self.assertFalse(a.calls)
    def test_discarded_result_and_unknown_remain_distinct(self):
        d=self.save();c,a=self.service();x=c.start(self.execution(d,c),approved=True);self.s.cancel(x.request)
        self.s.finish(x.request,x.binding,c.execute(x));self.assertEqual(self.i.inspect(d['id'])['status'],'cancelled');self.assertIsNone(self.s.request(x.request)['answer'])
        other=self.make_stage();d2=self.save(other);c,a=self.service();a.mode='unknown';x=c.start(self.execution(d2,c),approved=True)
        with self.assertRaises(UnknownOutcome):c.execute(x)
        self.s.finish(x.request,x.binding,{'status':'unknown','reason':'synthetic uncertain'})
        self.assertEqual(self.i.inspect(d2['id'])['status'],'unknown')
        with self.assertRaises(GateError):self.i.load_for_execution(d2['id'])
    def test_reservation_link_failure_rolls_back(self):
        d=self.save();before=logical_fingerprint(self.s.db)
        import jarvis.intelligence as module
        original=module.attach_request
        def failure(*args):original(*args);raise GateError('Synthetic transaction fault')
        with patch.object(module,'attach_request',side_effect=failure):
            c,a=self.service()
            with self.assertRaises(GateError):c.start(self.execution(d,c),approved=True)
        self.assertEqual(before,logical_fingerprint(self.s.db));self.assertIsNone(self.s.lane.current)
    def test_result_commit_failure_holds_lane(self):
        d=self.save();c,a=self.service();x=c.start(self.execution(d,c),approved=True);result=c.execute(x)
        @contextmanager
        def fail():raise GateError('Synthetic commit fault');yield
        with patch.object(self.s,'tx',fail):
            with self.assertRaises(GateError):self.s.finish(x.request,x.binding,result)
        self.assertIsNotNone(self.s.lane.current);self.assertEqual(self.s.request(x.request)['state'],'running')
        self.s.finish(x.request,x.binding,result)
    def test_restart_unknown_no_replay_and_exact_snapshot(self):
        d=self.save();c,a=self.service();x=c.start(self.execution(d,c),approved=True)
        self.s.close();self.f.store=None;self.s=Store(self.f.path);self.f.store=self.s
        self.assertEqual(self.s.request(x.request)['state'],'unknown');self.assertFalse(a.calls)
        snap=self.f.folder/'snapshot.sqlite3';restored=self.f.folder/'restored.sqlite3';receipt=snapshot(self.f.path,snap);restore(snap,restored,receipt)
        r=Store(restored)
        try:self.assertEqual(logical_fingerprint(r.db),logical_fingerprint(self.s.db))
        finally:r.close()
    def test_unknown_record_version_refuses_before_recovery(self):
        d=self.save();d['schema']='jarvis.intelligence-request/99'
        with self.s.tx():self.s.db.execute('UPDATE settings SET value=? WHERE key=?',(canon(d),PREFIX+d['id']))
        self.s.close();self.f.store=None;raw=self.f.path.read_bytes()
        with self.assertRaises(GateError):Store(self.f.path)
        self.assertEqual(raw,self.f.path.read_bytes())
    def test_rebind_remains_refused_after_request_preparation(self):
        d=self.save()
        for sid in (self.stage['origin_session'],self.stage['session']):
            with self.assertRaises(GateError):self.f.p.bind(self.f.harbour,sid)
        inspect_state(self.f.path)
    def test_physical_source_changed_without_registration_refused(self):
        note=self.f.note();stage=self.make_stage(note=note);d=self.save(stage);bound=self.i.load_for_execution(d['id'])
        path=Path(note['dependencies'][0]['path']);path.write_text('Synthetic changed bytes',encoding='utf-8')
        token=self.i.observe(bound)
        with self.assertRaises(GateError):self.i.execution_review(bound,token)
        self.assertFalse(self.s.history(stage['session']))
    def test_pending_reservation_recovers_as_unissued_blocked(self):
        d=self.save();rid,binding=self.s.reserve(d['session'],d['slot'],d['question'],[],prepared_request=d['id'])
        self.s.close();self.f.store=None;self.s=Store(self.f.path);self.f.store=self.s
        self.assertEqual(self.s.request(rid)['state'],'blocked');self.assertIn('never started',self.s.request(rid)['reason'])
        inspect_state(self.f.path)
    def test_altered_link_refused_without_mutation(self):
        d=self.save();c,a=self.service();x=c.start(self.execution(d,c),approved=True)
        row=json.loads(self.s.db.execute('SELECT value FROM settings WHERE key=?',(LINK+d['id'],)).fetchone()[0]);row['request_binding']='a'*64
        row['binding']=fingerprint({k:v for k,v in row.items() if k!='binding'})
        with self.s.tx():self.s.db.execute('UPDATE settings SET value=? WHERE key=?',(canon(row),LINK+d['id']))
        self.s.close();self.f.store=None;raw=self.f.path.read_bytes()
        with self.assertRaises(GateError):Store(self.f.path)
        self.assertEqual(raw,self.f.path.read_bytes());self.assertFalse(a.calls)
    def test_frozen_reader_refuses_new_preparation_before_mutation(self):
        import importlib.util
        self.save();folder=ROOT.parent/'intelligence-v0.22.1/jarvis'
        spec=importlib.util.spec_from_file_location('frozen_v0221',folder/'__init__.py',submodule_search_locations=[str(folder)])
        mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
        old=__import__('frozen_v0221.state',fromlist=['Store']);raw=self.f.path.read_bytes()
        with self.assertRaises(old.GateError):old.Store(self.f.path)
        self.assertEqual(raw,self.f.path.read_bytes())
    def test_plain_conversation_interface_preserved(self):
        c,a=self.service();review=c.prepare(self.f.session,'public-qwen4','Synthetic plain question');x=c.start(review,approved=True)
        self.s.finish(x.request,x.binding,c.execute(x));self.assertEqual(self.s.request(x.request)['state'],'complete')
        self.assertFalse(self.s.db.execute('SELECT 1 FROM settings WHERE key GLOB ?',(LINK+'*',)).fetchone())

if __name__=='__main__':
    log=io.StringIO();result=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(IntelligenceTests))
    (ROOT/'engineering-evidence/intelligence-tests.txt').write_text(log.getvalue(),encoding='utf-8')
    summary=dict(passed=result.wasSuccessful(),tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),live_dispatches=0)
    (ROOT/'engineering-evidence/intelligence-tests.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(log.getvalue());print(json.dumps(summary));raise SystemExit(not result.wasSuccessful())
