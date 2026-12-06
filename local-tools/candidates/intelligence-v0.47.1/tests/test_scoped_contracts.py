"""Durable authority, recovery and identity boundaries; disposable/offline only."""
import io,json,sys,time,tempfile,unittest,types,threading
from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from jarvis.state import Store,GateError,canon,fingerprint
from jarvis.projects import Projects
from jarvis.tasks import Tasks,head
from jarvis.project_policy import Policies,head as policy_head
from jarvis.voice_review import scope
from jarvis.voice_contract import DurableVoice,unqualified_runtime
from jarvis.remote_contract import RemoteSession
from jarvis.scoped_operations import Records,ExactAuthority,PREFIX,validate_records
from jarvis.snapshots import logical_fingerprint
from policy_fixture import reviewed

class ContractTests(unittest.TestCase):
    def setUp(self):
        self.parent=ROOT/'review-sandboxes';self.parent.mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=self.parent,prefix='scoped-');self.folder=Path(self.tmp.name)
        self.s=Store(self.folder/'conversation.sqlite3');self.project=Projects(self.s).create('Synthetic')['id'];reviewed(self.s,self.project)
        self.sid=self.s.new('public','Synthetic');Projects(self.s).bind(self.project,self.sid)
        self.task=Tasks(self.s).create(self.project,'SECRET_MARKER synthetic objective','Synthetic next action')
        self.sc=scope(self.s,self.project,self.sid,'public-codex','Ephemeral draft should not be copied')
        self.offset=0;self.clock=lambda:time.time()+self.offset;self.h='1'*64;self.controllers=[]
        self.v=DurableVoice(self.s,ROOT,package_observer=lambda _:self.h);self.controllers.append(self.v)
        self.popen=patch('subprocess.Popen',side_effect=AssertionError('No native process')).start();self.socket=patch('socket.socket',side_effect=AssertionError('No network')).start()
    def tearDown(self):
        try:
            for v in self.controllers:
                if v.job and v.job['engine'] and not v.job['ticket'].started:v.job['engine'].abandon(v.job['ticket'])
            self.s.close();self.tmp.cleanup()
        finally:patch.stopall()
    def authority(self,p):
        paths=[]
        for role in ('user','architecture'):
            t=time.time();stamp=lambda x:datetime.fromtimestamp(x,timezone.utc).isoformat()
            d=dict(schema='jarvis.one-shot-approval/1',role=role,plan_sha256=fingerprint(p),decision='approved',reference='SYNTHETIC TEST ONLY: '+role,issued_at=stamp(t-2),expires_at=stamp(t+600))
            path=self.folder/(p['id']+'-'+role+'.json');path.write_text(canon(d),encoding='utf-8');paths.append(path)
        return ExactAuthority(p,*paths,clock=self.clock)
    def voice(self,mode='synthetic'):
        p=self.v.prepare('listen',self.sc,self.h,mode=mode);a=self.authority(p);return p,a
    def run_worker(self):
        with ThreadPoolExecutor(1) as worker:return worker.submit(self.v.execute).result()
    def state(self,key):return Records(self.s).get(key)['events'][-1]['state']
    def test_voice_durable_simulation_receipt_minimisation_and_replay(self):
        p,a=self.voice();self.v.reserve(p,self.sc,a);self.assertEqual(self.state(p['id']),'pending');self.v.dispatch()
        returned=self.run_worker();self.assertEqual(self.s.lane.current.owner,p['id']);result=self.v.commit(returned)
        self.assertEqual(result['receipt']['outcome'],'simulated');self.assertIn('Synthetic dictation',result['text'])
        self.assertNotIn('Synthetic dictation',self.s.path.read_bytes().decode('latin1'));self.assertNotIn(self.sc['draft'],canon(Records(self.s).get(p['id'])))
        with self.assertRaises(GateError):self.v.reserve(p,self.sc,a)
        self.assertIsNone(self.s.lane.current);validate_records(self.s.db);self.popen.assert_not_called()
    def test_voice_cancel_before_dispatch_and_discard_late_return(self):
        p,a=self.voice();self.v.reserve(p,self.sc,a);self.v.cancel();self.assertEqual(self.state(p['id']),'cancelled')
        p,a=self.voice();self.v.reserve(p,self.sc,a);self.v.dispatch();ret=self.run_worker();self.v.cancel();out=self.v.commit(ret)
        self.assertEqual(out['text'],'');self.assertEqual(out['receipt']['outcome'],'cancelled');self.assertIsNone(self.s.lane.current)
    def test_voice_revocation_before_worker_and_false_native_readiness(self):
        p,a=self.voice();self.v.reserve(p,self.sc,a);self.v.dispatch();a.paths[0].write_text('{}')
        ret=self.run_worker();self.assertEqual(ret['receipt']['outcome'],'blocked');self.v.commit(ret)
        p,a=self.voice('native');self.v.reserve(p,self.sc,a);self.v.dispatch();ret=self.run_worker()
        self.assertEqual(ret['receipt']['outcome'],'blocked');self.assertFalse(ret['receipt']['entered']);self.v.commit(ret);self.popen.assert_not_called()
    def test_voice_receipt_match_and_commit_only_after_failure(self):
        p,a=self.voice();self.v.reserve(p,self.sc,a);self.v.dispatch();ret=self.run_worker();bad=json.loads(canon(ret));bad['receipt']['operation_id']='0'*32
        with self.assertRaises(GateError):self.v.commit(bad)
        with patch.object(self.v.records,'transition',side_effect=OSError('Synthetic commit failure')):
            with self.assertRaises(OSError):self.v.commit(ret)
        self.assertIsNotNone(self.s.lane.current)
        with patch.object(self.v,'execute',side_effect=AssertionError('No replay')):self.v.commit_only()
        self.assertEqual(self.state(p['id']),'simulated');self.assertIsNone(self.s.lane.current)
    def test_voice_duplicate_worker_and_foreign_owner(self):
        p,a=self.voice();self.v.reserve(p,self.sc,a);self.v.dispatch()
        with ThreadPoolExecutor(2) as w:
            good=w.submit(self.v.execute).result()
            with self.assertRaises(GateError):w.submit(self.v.execute).result()
            with self.assertRaises(GateError):w.submit(self.v.commit,good).result()
        with self.assertRaises(GateError):Store(self.s.path)
        self.v.commit(good)
    def test_reopen_reserved_blocked_dispatched_unknown_no_replay(self):
        p,a=self.voice();self.v.reserve(p,self.sc,a);path=self.s.path;self.s.close();self.s=Store(path)
        self.assertEqual(self.state(p['id']),'blocked')
        self.v=DurableVoice(self.s,ROOT,package_observer=lambda _:self.h);self.controllers=[self.v]
        p,a=self.voice();self.v.reserve(p,self.sc,a);self.v.dispatch();self.v.job['engine'].abandon(self.v.job['ticket']);self.v.job['engine']=None
        self.s.close();self.s=Store(path);self.assertEqual(self.state(p['id']),'unknown')
        self.v=DurableVoice(self.s,ROOT,package_observer=lambda _:self.h);self.controllers=[self.v]
        newer,authority=self.voice()
        with self.assertRaises(GateError):self.v.reserve(newer,self.sc,authority)
        self.assertEqual(self.state(p['id']),'unknown')
    def test_new_family_old_reader_and_unsupported_version_fail_before_mutation(self):
        p,a=self.voice();self.v.reserve(p,self.sc,a);self.v.cancel();before=self.s.path.read_bytes()
        old=types.ModuleType('jarvis._old_compat');old.__package__='jarvis'
        code=(ROOT.parent/'intelligence-v0.37.0/jarvis/compatibility.py').read_text(encoding='utf-8')
        exec(compile(code,'old-accepted-compatibility','exec'),old.__dict__)
        with self.assertRaises(GateError):old.validate_database(self.s.db)
        self.assertEqual(before,self.s.path.read_bytes())
        d=Records(self.s).get(p['id']);d['schema']='jarvis.scoped-operation/99'
        with self.s.tx():self.s.db.execute('UPDATE settings SET value=? WHERE key=?',(canon(d),PREFIX+p['id']))
        before=self.s.path.read_bytes()
        with self.assertRaises(GateError):Store(self.s.path)
        self.assertEqual(before,self.s.path.read_bytes())
    def remote(self):
        self.proof_allowed=True
        identity=dict(principal_sha256='2'*64,issuer_reference='SYNTHETIC FIXTURE',credential_reference_sha256='3'*64)
        def verifier(assertion,p):
            require=__import__('jarvis.state',fromlist=['require']).require
            require(self.proof_allowed and assertion==b'opaque-synthetic-assertion','Synthetic revoked/invalid proof')
            d=p['payload'];return dict(identity=d['identity'],origin=d['origin'],transport=d['transport'],session_id=p['id'],nonce=d['nonce'],mode=d['mode'],authenticated=False)
        r=RemoteSession(self.s,ROOT,verifier=verifier,clock=self.clock,package_observer=lambda _:self.h)
        p=r.prepare(self.project,self.task['id'],self.h,identity=identity,origin='fixture://local',transport='in-process-fixture',mode='synthetic')
        return r,p,self.authority(p)
    def reserve_remote(self,r,p,a):r.reserve(p,a,b'opaque-synthetic-assertion',origin='fixture://local',transport='in-process-fixture',reviewed_binding=fingerprint(p))
    def respond(self,r):return r.respond(b'opaque-synthetic-assertion',origin='fixture://local',transport='in-process-fixture')
    def test_remote_exact_session_minimum_response_and_durable_replay_refusal(self):
        r,p,a=self.remote();self.reserve_remote(r,p,a);out=self.respond(r)
        self.assertEqual(set(out),{'task_id','recorded_state','readiness'});self.assertEqual(self.state(p['id']),'simulated')
        retained=canon(Records(self.s).get(p['id']));self.assertNotIn('SECRET_MARKER',retained);self.assertNotIn('opaque-synthetic-assertion',retained)
        with self.assertRaises(GateError):self.respond(r)
        r2=RemoteSession(self.s,ROOT,verifier=r.verifier,clock=self.clock,package_observer=lambda _:self.h)
        with self.assertRaises(GateError):self.reserve_remote(r2,p,a)
        self.socket.assert_not_called()
    def test_remote_wrong_origin_identity_and_default_verifier(self):
        r,p,a=self.remote()
        with self.assertRaises(GateError):r.reserve(p,a,b'opaque-synthetic-assertion',origin='https://wrong',transport='in-process-fixture',reviewed_binding=fingerprint(p))
        original=r.verifier
        def bad(token,plan):x=original(token,plan);x['nonce']='0'*32;return x
        r.verifier=bad
        self.reserve_remote(r,p,a)
        with self.assertRaises(GateError):self.respond(r)
        self.assertEqual(self.state(p['id']),'unknown')
        denied=RemoteSession(self.s,ROOT,package_observer=lambda _:self.h)
        with self.assertRaises(GateError):self.reserve_remote(denied,p,a)
        self.assertEqual(len(Records(self.s).list()),1)
    def test_expired_voice_admission_and_changed_remote_package(self):
        p,a=self.voice();self.v.reserve(p,self.sc,a);self.offset=601
        with self.assertRaises(GateError):self.v.dispatch()
        self.assertEqual(self.state(p['id']),'blocked');self.assertIsNone(self.s.lane.current);self.offset=0
        r,p,a=self.remote();self.reserve_remote(r,p,a);self.h='5'*64
        with self.assertRaises(GateError):self.respond(r)
        self.assertEqual(self.state(p['id']),'blocked');self.assertIsNone(self.s.lane.current)
    def test_remote_expiry_local_revocation_and_verifier_revocation_consumed(self):
        r,p,a=self.remote();self.reserve_remote(r,p,a);r.revoke();self.assertEqual(self.state(p['id']),'revoked')
        with self.assertRaises(GateError):self.respond(r)
        r,p,a=self.remote();self.reserve_remote(r,p,a);self.proof_allowed=False
        with self.assertRaises(GateError):self.respond(r)
        self.assertEqual(self.state(p['id']),'unknown')
        r,p,a=self.remote();self.reserve_remote(r,p,a);self.offset=121
        with self.assertRaises(GateError):self.respond(r)
        self.assertEqual(self.state(p['id']),'blocked')
    def test_remote_changed_task_refused_and_recovery_keeps_unknown(self):
        r,p,a=self.remote()
        Tasks(self.s).status(self.task['id'],head(self.task),'blocked','Synthetic change after preview')
        with self.assertRaises(GateError):self.reserve_remote(r,p,a)
        self.assertFalse(Records(self.s).list())
        self.task=Tasks(self.s).get(self.task['id']);r,p,a=self.remote();self.reserve_remote(r,p,a)
        with self.assertRaises(GateError):Tasks(self.s).status(self.task['id'],head(self.task),'pending','Concurrent task edit refused')
        r.revoke();self.assertEqual(self.state(p['id']),'revoked')
    def test_remote_commit_failure_never_reissues_identity_or_response(self):
        r,p,a=self.remote();self.reserve_remote(r,p,a);original=r.records.transition
        def fail(key,state,*args,**kwargs):
            if state in ('simulated','unknown'):raise OSError('Synthetic commitment failure')
            return original(key,state,*args,**kwargs)
        with patch.object(r.records,'transition',side_effect=fail):
            with self.assertRaises(OSError):self.respond(r)
        with patch.object(r,'verifier',side_effect=AssertionError('No identity reissue')):
            with self.assertRaises(GateError):self.respond(r)
        r.abandon_unknown();self.assertEqual(self.state(p['id']),'unknown');self.assertIsNone(self.s.lane.current)
    def test_speech_exact_source_and_runtime_identity_refusal(self):
        from test_derived_notes import DerivedTests
        f=DerivedTests();f.setUp()
        try:
            p,r=f.execute(answer='A bounded synthetic reply.');n=f.proposal(p,0,len(r['answer'])).data
            sc=scope(f.s,f.project,p['session'],'public-codex','Ephemeral')
            v=DurableVoice(f.s,ROOT,package_observer=lambda _:self.h);plan=v.prepare('speak',sc,self.h,source=n,mode='synthetic');a=self.authority(plan)
            v.reserve(plan,sc,a,source=n);v.dispatch()
            with ThreadPoolExecutor(1) as w:out=w.submit(v.execute).result()
            v.commit(out);validate_records(f.s.db);self.assertNotIn(r['answer'],canon(Records(f.s).get(plan['id'])))
            runtime=dict(unqualified_runtime(),qualified=True,executable_sha256='4'*64,device_reference='wasapi-render:{0.0.0.00000000}.{00000000-0000-0000-0000-000000000001}')
            v=DurableVoice(f.s,ROOT,package_observer=lambda _:self.h,runtime_observer=lambda _:dict(runtime,device_reference='CHANGED'))
            plan=v.prepare('speak',sc,self.h,source=n,runtime=runtime);a=self.authority(plan);v.reserve(plan,sc,a,source=n);v.dispatch()
            with ThreadPoolExecutor(1) as w:out=w.submit(v.execute).result()
            self.assertEqual(out['receipt']['outcome'],'blocked');self.assertFalse(out['receipt']['entered']);v.commit(out)
        finally:f.tearDown();f.doCleanups()
    def test_composed_held_previews_and_receipt_inspection_no_mutation(self):
        import tkinter as tk
        from jarvis.candidate import CandidateConsole
        root=tk.Tk();root.withdraw();ui=CandidateConsole(root,self.s,ROOT)
        try:
            ui.selected_project=self.project;ui.refresh_projects();ui.refresh_sessions(self.sid);ui.task_id=self.task['id'];ui.refresh_tasks()
            before=logical_fingerprint(self.s.db)
            with patch('jarvis.composition.package_identity',return_value=self.h):
                for kind in ('listen','remote'):
                    ui.preview_scoped(kind);end=time.monotonic()+5
                    while ui.busy and time.monotonic()<end:root.update();time.sleep(.005)
                    self.assertFalse(ui.busy);self.assertIsNotNone(ui.scoped_plan,ui.status.get());self.assertIn('NOT_AUTHORIZED',ui.scoped_view.get('1.0','end'))
            ui.inspect_scoped();self.assertEqual(before,logical_fingerprint(self.s.db));self.assertFalse(Records(self.s).list())
        finally:ui.close()

if __name__=='__main__':
    log=io.StringIO();start=time.perf_counter();suite=unittest.defaultTestLoader.loadTestsFromNames(sys.argv[1:],sys.modules[__name__]) if len(sys.argv)>1 else unittest.defaultTestLoader.loadTestsFromTestCase(ContractTests)
    r=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    data=dict(passed=r.wasSuccessful(),tests=r.testsRun,failures=len(r.failures),errors=len(r.errors),elapsed_seconds=time.perf_counter()-start,scope='Disposable synthetic authority and runtime/identity fixtures, real Store/lane/receipts, hidden composed UI; no native process/network/credential/device operation')
    suffix='affected' if len(sys.argv)>1 else 'initial'
    (ROOT/('engineering-evidence/scoped-contracts-'+suffix+'.txt')).write_text(log.getvalue(),encoding='utf-8');(ROOT/('engineering-evidence/scoped-contracts-'+suffix+'.json')).write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    print(log.getvalue());print(json.dumps(data));raise SystemExit(not r.wasSuccessful())
