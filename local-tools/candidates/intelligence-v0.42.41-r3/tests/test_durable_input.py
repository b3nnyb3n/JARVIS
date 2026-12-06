"""Actual durable owner/Store/worker with synthetic authority and input only."""
import copy,io,json,sys,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_scoped_contracts import ContractTests
from jarvis.voice_contract import DurableVoice,check_receipt
from jarvis.on_demand_voice import OnDemandVoice,proposal
from jarvis.voice_io import VoiceIO
from jarvis import input_contract as ic
from jarvis.state import GateError,Store,canon,fingerprint
from jarvis.scoped_operations import Records,check_plan,check_record,validate_records
from jarvis.snapshots import logical_fingerprint

BINDING=dict(endpoint='{0.0.1.00000000}.{11111111-1111-1111-1111-111111111111}',recognizer='SYNTHETIC-RECOGNIZER',culture='en-US')
TEXT='Synthetic exact input transcript'

class InputTests(ContractTests):
    def setUp(self):
        super().setUp();self.selection=dict(scope=copy.deepcopy(self.sc),input_binding=copy.deepcopy(BINDING))
        self.runtime=dict(ic.unqualified_input(BINDING),qualified=True,executable_sha256='7'*64,device_reference='wasapi-capture:'+BINDING['endpoint'])
        self.v=DurableVoice(self.s,ROOT,package_observer=lambda _:self.h,runtime_observer=lambda _:copy.deepcopy(self.runtime),selection_observer=lambda _:copy.deepcopy(self.selection))
        self.controllers=[self.v]
    def prepare_bound(self,mode='synthetic'):
        return self.v.prepare('listen',self.sc,self.h,input_binding=BINDING,mode=mode,runtime=self.runtime if mode=='native' else None)
    def ready(self,mode='synthetic'):
        p=self.prepare_bound(mode);a=self.authority(p);self.v.reserve(p,self.sc,a);self.v.dispatch();return p,a
    def native_result(self,**changes):
        return dict(dict(BINDING,text=TEXT,confidence=.7,pcm_frames=16000,route=ic.CONTRACT['route'],audio_file_saved=False),**changes)
    def native_worker(self,result=None,side_effect=None):
        with patch.object(VoiceIO,'_process',return_value=json.dumps(result or self.native_result()),side_effect=side_effect) as process:
            returned=self.run_worker()
        return returned,process
    def test_exact_proposal_bound_to_plan_approvals_receipt_and_unsent_draft(self):
        p,a=self.ready();self.assertEqual(p['schema'],ic.PLAN)
        self.assertEqual(p['payload']['media_proposal_sha256'],fingerprint(proposal('listen',self.sc,input_binding=BINDING)))
        self.assertEqual(a.plan,p);self.assertNotIn(self.sc['draft'],canon(p))
        result=self.v.commit(self.run_worker());r=result['receipt'];self.assertEqual(r['schema'],ic.RECEIPT)
        self.assertEqual(r['input_binding'],BINDING);self.assertEqual(r['scope_sha256'],fingerprint(self.sc));self.assertIsNone(r['capture'])
        before=logical_fingerprint(self.s.db)
        with self.assertRaises(GateError):self.v.accept_draft(TEXT)
        preview=json.loads(self.v.preview_draft(TEXT));self.assertEqual(preview['input_binding'],BINDING)
        combined=self.v.accept_draft(TEXT);self.assertEqual(combined,self.sc['draft']+'\n'+TEXT)
        self.assertEqual(before,logical_fingerprint(self.s.db));self.assertNotIn(TEXT,canon(Records(self.s).get(p['id'])))
        with self.assertRaises(GateError):self.v.accept_draft(TEXT)
        self.assertIsNone(self.v.draft_pending);validate_records(self.s.db);self.popen.assert_not_called();self.socket.assert_not_called()
    def test_reviewed_identity_changes_before_reserve_do_not_consume_approval(self):
        p=self.prepare_bound();a=self.authority(p);before=logical_fingerprint(self.s.db)
        for key in ('endpoint','recognizer','culture'):
            self.selection['input_binding']=dict(BINDING,**{key:'changed'})
            with self.assertRaises(GateError):self.v.reserve(p,self.sc,a)
            self.assertEqual(before,logical_fingerprint(self.s.db));self.assertIsNone(self.s.lane.current)
        self.selection['input_binding']=copy.deepcopy(BINDING)
        for key in ('project','session','slot','draft','policy_binding'):
            self.selection['scope']=dict(self.sc,**{key:'changed'})
            with self.assertRaises(GateError):self.v.reserve(p,self.sc,a)
        self.assertEqual(before,logical_fingerprint(self.s.db))
    def test_approval_cannot_be_reused_for_other_input_or_scope(self):
        p=self.prepare_bound();a=self.authority(p)
        changed=self.v.prepare('listen',self.sc,self.h,input_binding=dict(BINDING,recognizer='OTHER'),mode='synthetic')
        self.selection['input_binding']=changed['payload']['input_binding']
        with self.assertRaises(GateError):self.v.reserve(changed,self.sc,a)
        self.assertEqual(Records(self.s).list(),[]);self.assertIsNone(self.s.lane.current)
    def test_current_draft_changes_before_dispatch_are_consumed_as_blocked(self):
        p=self.prepare_bound();a=self.authority(p);self.v.reserve(p,self.sc,a);self.selection['scope']['draft']='changed'
        with self.assertRaises(GateError):self.v.dispatch()
        self.assertEqual(self.state(p['id']),'blocked');self.assertIsNone(self.v.job);self.assertIsNone(self.s.lane.current)
    def test_ordinary_owner_default_observers_do_not_admit_bound_native(self):
        v=DurableVoice(self.s,ROOT,package_observer=lambda _:self.h);p=v.prepare('listen',self.sc,self.h,input_binding=BINDING)
        with self.assertRaisesRegex(GateError,'observer not configured'):v.reserve(p,self.sc,self.authority(p))
        self.assertEqual(Records(self.s).list(),[]);self.popen.assert_not_called()
    def test_unqualified_native_runtime_stops_before_worker(self):
        p=self.v.prepare('listen',self.sc,self.h,input_binding=BINDING);self.v.reserve(p,self.sc,self.authority(p))
        with self.assertRaises(GateError):self.v.dispatch()
        self.assertEqual(self.state(p['id']),'blocked');self.assertIsNone(self.s.lane.current);self.popen.assert_not_called()
    def test_native_wire_uses_exact_bridge_and_matching_capture_receipt(self):
        p,a=self.ready('native');ret,process=self.native_worker();result=self.v.commit(ret)
        self.assertEqual(process.call_count,1);self.assertEqual(ret['receipt']['outcome'],'returned')
        self.assertEqual(ret['receipt']['capture']['recognizer'],BINDING['recognizer'])
        self.assertEqual(result['text'],TEXT);self.assertFalse(ret['receipt']['capture']['audio_file_saved'])
        self.assertNotIn('SetInputToDefaultAudioDevice',process.call_args.args[1])
        self.v.preview_draft(TEXT);self.assertEqual(self.v.accept_draft(TEXT),self.sc['draft']+'\n'+TEXT)
        self.assertNotIn(TEXT,canon(Records(self.s).get(p['id'])));self.popen.assert_not_called()
    def test_runtime_or_adapter_identity_changes_before_worker_block_entry(self):
        for change in ('runtime','adapter','selection','draft'):
            with self.subTest(change=change):
                p,a=self.ready('native');original=copy.deepcopy(self.runtime)
                if change=='runtime':self.runtime['input_binding']['culture']='en-AU'
                elif change=='adapter':self.v.job['engine'].input_binding['recognizer']='other'
                elif change=='selection':self.selection['input_binding']['endpoint']='other'
                else:self.selection['scope']['draft']='changed'
                out,process=self.native_worker();self.assertEqual(out['receipt']['outcome'],'blocked');self.assertFalse(out['receipt']['entered']);self.assertFalse(process.called)
                self.v.commit(out);self.runtime=original;self.selection=dict(scope=copy.deepcopy(self.sc),input_binding=copy.deepcopy(BINDING))
    def test_revocation_at_worker_is_blocked_no_process(self):
        p,a=self.ready('native');a.paths[0].write_text('{}');out,process=self.native_worker();self.assertEqual(out['receipt']['outcome'],'blocked');self.v.commit(out);self.assertFalse(process.called)
    def test_recheck_immediately_before_process_refuses_changed_binding(self):
        p,a=self.ready('native');original=OnDemandVoice._recognize
        def switch(engine,t,folder,from_file=False):
            self.selection['input_binding']['recognizer']='changed just before process';return original(engine,t,folder,from_file)
        with patch.object(OnDemandVoice,'_recognize',switch):out,process=self.native_worker()
        self.assertEqual(out['receipt']['outcome'],'blocked');self.assertFalse(out['receipt']['entered']);self.assertFalse(process.called);self.v.commit(out)
    def test_mismatched_or_missing_capture_result_is_unknown_and_no_text(self):
        p,a=self.ready('native');out,process=self.native_worker(self.native_result(endpoint='other'))
        self.assertEqual(out['receipt']['outcome'],'unknown');self.assertEqual(out['text'],'');self.assertIsNone(out['receipt']['capture']);self.v.commit(out)
        self.assertIsNone(self.v.draft_pending)
        q=self.prepare_bound()
        with self.assertRaises(GateError):self.v.reserve(q,self.sc,self.authority(q))
    def test_capture_proof_all_identity_fields_and_downgrades_refused(self):
        p,a=self.ready('native');ret,_=self.native_worker();r=ret['receipt']
        for key,value in [('endpoint','other'),('recognizer','other'),('culture','en-AU'),('pcm_frames',0),('audio_file_saved',True)]:
            bad=copy.deepcopy(r);bad['capture'][key]=value
            with self.assertRaises(GateError):check_receipt(bad,p)
        for key in ('input_binding','scope_sha256'):
            bad=copy.deepcopy(r);bad[key]='changed'
            with self.assertRaises(GateError):check_receipt(bad,p)
        bad={k:v for k,v in r.items() if k not in ('input_binding','scope_sha256','capture')};bad['schema']='jarvis.voice-receipt/1'
        with self.assertRaises(GateError):check_receipt(bad,p)
        self.v.commit(ret);record=Records(self.s).get(p['id']);record['events'][-1]['metadata']['receipt']=bad
        event=record['events'][-1];event['hash']=fingerprint({k:v for k,v in event.items() if k!='hash'})
        with self.assertRaises(GateError):check_record(record)
    def test_cancel_before_dispatch_and_before_worker_no_capture(self):
        p=self.prepare_bound('native');self.v.reserve(p,self.sc,self.authority(p));self.v.cancel();self.assertEqual(self.state(p['id']),'cancelled')
        p,a=self.ready('native');self.v.cancel();self.selection['scope']['draft']='changed while cancelled';out,process=self.native_worker();result=self.v.commit(out)
        self.assertEqual(result['receipt']['outcome'],'cancelled');self.assertFalse(process.called);self.assertEqual(result['text'],'');self.assertIsNone(self.s.lane.current)
    def test_cancel_after_entry_stays_unknown_and_cannot_replay(self):
        p,a=self.ready('native');entered=threading.Event();release=threading.Event()
        def process(*args):entered.set();assert release.wait(5);return json.dumps(self.native_result())
        with patch.object(VoiceIO,'_process',side_effect=process),ThreadPoolExecutor(1) as pool:
            work=pool.submit(self.v.execute);self.assertTrue(entered.wait(5));self.v.cancel();release.set();out=work.result()
        result=self.v.commit(out);self.assertEqual(result['receipt']['outcome'],'unknown');self.assertIsNone(result['receipt']['capture']);self.assertEqual(result['text'],'')
        with self.assertRaises(GateError):self.v.dispatch()
        with self.assertRaises(GateError):self.v.reserve(p,self.sc,a)
        self.assertIsNone(self.v.draft_pending);self.assertIsNone(self.s.lane.current)
    def test_late_cancel_discards_successful_return_and_proof(self):
        p,a=self.ready('native');out,_=self.native_worker();self.v.cancel();result=self.v.commit(out)
        self.assertEqual(result['receipt']['outcome'],'unknown');self.assertEqual(result['text'],'');self.assertIsNone(result['receipt']['capture'])
    def test_late_scope_or_authority_change_discards_result(self):
        p,a=self.ready();out=self.run_worker();self.selection['scope']['draft']='later draft';result=self.v.commit(out)
        self.assertEqual(result['receipt']['outcome'],'blocked');self.assertEqual(result['text'],'');self.assertIsNone(self.v.draft_pending)
        self.selection['scope']=copy.deepcopy(self.sc);p,a=self.ready('native');out,_=self.native_worker();a.paths[1].write_text('{}');result=self.v.commit(out)
        self.assertEqual(result['receipt']['outcome'],'unknown');self.assertEqual(result['text'],'');self.assertIsNone(result['receipt']['capture'])
    def assert_unknown_without_draft(self,p,result):
        self.assertEqual(result['receipt']['outcome'],'unknown');self.assertEqual(result['text'],'')
        self.assertIsNone(result['receipt']['capture']);self.assertEqual(result['receipt']['output_bytes'],0)
        self.assertIsNone(self.v.draft_pending);self.assertIsNone(self.s.lane.current)
        record=Records(self.s).get(p['id']);self.assertEqual(record['events'][-1]['state'],'unknown')
        self.assertEqual(record['events'][-1]['metadata']['receipt'],result['receipt'])
        self.popen.assert_not_called();self.socket.assert_not_called()
    def test_runtime_drift_during_injected_response_discards_result(self):
        p,a=self.ready('native')
        def response(*args):
            self.runtime['executable_sha256']='8'*64;return json.dumps(self.native_result())
        out,process=self.native_worker(side_effect=response)
        self.assertEqual(out['receipt']['outcome'],'unknown');self.assertEqual(process.call_count,1)
        self.assert_unknown_without_draft(p,self.v.commit(out))
    def test_package_drift_during_injected_response_discards_result(self):
        p,a=self.ready('native')
        def response(*args):
            self.v.package_observer=lambda _:'8'*64;return json.dumps(self.native_result())
        out,process=self.native_worker(side_effect=response)
        self.assertEqual(out['receipt']['outcome'],'unknown');self.assertEqual(process.call_count,1)
        self.assert_unknown_without_draft(p,self.v.commit(out))
    def test_package_drift_after_worker_before_commit_discards_result(self):
        p,a=self.ready('native');out,process=self.native_worker();self.assertEqual(out['receipt']['outcome'],'returned')
        self.v.package_observer=lambda _:'8'*64
        self.assert_unknown_without_draft(p,self.v.commit(out));self.assertEqual(process.call_count,1)
    def test_runtime_drift_after_worker_before_commit_discards_result(self):
        p,a=self.ready('native');out,process=self.native_worker();self.assertEqual(out['receipt']['outcome'],'returned')
        self.runtime['executable_sha256']='8'*64
        self.assert_unknown_without_draft(p,self.v.commit(out));self.assertEqual(process.call_count,1)
    def test_rejected_return_stays_rejected_across_failed_write_and_restored_scope(self):
        p,a=self.ready('native');out,process=self.native_worker();self.selection['scope']['draft']='changed'
        with patch.object(self.v.records,'transition',side_effect=OSError('synthetic storage failure')) as write:
            with self.assertRaises(OSError):self.v.commit(out)
        self.assertEqual(write.call_args.args[1],'unknown')
        self.assertEqual(self.v.job['returned']['receipt']['outcome'],'unknown')
        self.assertEqual(self.v.job['returned']['text'],'');self.assertIsNone(self.v.job['returned']['receipt']['capture'])
        self.assertIsNone(self.v.draft_pending);self.assertIsNotNone(self.s.lane.current)
        self.selection['scope']=copy.deepcopy(self.sc)
        with patch.object(self.v,'execute',side_effect=AssertionError('No worker replay')),patch.object(VoiceIO,'_process',side_effect=AssertionError('No process replay')):
            result=self.v.commit_only()
        self.assert_unknown_without_draft(p,result);self.assertEqual(process.call_count,1)
        with self.assertRaises(GateError):self.v.commit_only()
    def test_draft_edit_selection_and_original_scope_need_fresh_review(self):
        p,a=self.ready();self.v.commit(self.run_worker());self.v.preview_draft(TEXT)
        with self.assertRaises(GateError):self.v.accept_draft('Changed edit')
        self.assertIsNone(self.v.draft_review)
        self.v.preview_draft(TEXT);self.selection['input_binding']['recognizer']='other'
        with self.assertRaises(GateError):self.v.accept_draft(TEXT)
        self.selection['input_binding']=copy.deepcopy(BINDING);self.v.preview_draft(TEXT);self.selection['scope']['draft']='new draft'
        with self.assertRaises(GateError):self.v.accept_draft(TEXT)
        self.v.discard_draft();self.assertIsNone(self.v.draft_pending)
    def test_pending_text_cannot_be_substituted_after_receipt_commit(self):
        p,a=self.ready();self.v.commit(self.run_worker());self.v.draft_pending['text']='Unreceipted text'
        before=logical_fingerprint(self.s.db)
        with self.assertRaisesRegex(GateError,'differs from its durable receipt'):self.v.preview_draft(TEXT)
        self.assertEqual(before,logical_fingerprint(self.s.db));self.assertIsNone(self.v.draft_review)
    def test_commit_failure_retries_only_persistence_and_consumption_is_once(self):
        p,a=self.ready();out=self.run_worker()
        with patch.object(self.v.records,'transition',side_effect=OSError('synthetic storage failure')):
            with self.assertRaises(OSError):self.v.commit(out)
        self.assertIsNone(self.v.draft_pending);self.assertIsNotNone(self.s.lane.current)
        with patch.object(self.v,'execute',side_effect=AssertionError('No replay')):self.v.commit_only()
        self.assertIsNotNone(self.v.draft_pending)
        with self.assertRaises(GateError):self.v.commit_only()
    def test_recovery_blocks_reserved_and_preserves_unknown_after_dispatch(self):
        p=self.prepare_bound();self.v.reserve(p,self.sc,self.authority(p))
        path=self.s.path;self.s.close();self.s=Store(path)
        self.assertEqual(Records(self.s).get(p['id'])['events'][-1]['state'],'blocked')
        self.v=DurableVoice(self.s,ROOT,package_observer=lambda _:self.h,selection_observer=lambda _:copy.deepcopy(self.selection));self.controllers=[self.v]
        p,a=self.ready();self.v.job['engine'].abandon(self.v.job['ticket']);self.v.job=None
        path=self.s.path;self.s.close();self.s=Store(path)
        self.assertEqual(Records(self.s).get(p['id'])['events'][-1]['state'],'unknown')
        self.v=DurableVoice(self.s,ROOT,package_observer=lambda _:self.h,selection_observer=lambda _:copy.deepcopy(self.selection));self.controllers=[self.v]
        q=self.prepare_bound()
        with self.assertRaises(GateError):self.v.reserve(q,self.sc,self.authority(q))
        self.assertIsNone(self.v.draft_pending);validate_records(self.s.db)
    def test_frozen_0426_reader_rejects_v3_before_store_mutation(self):
        p=self.prepare_bound();self.v.reserve(p,self.sc,self.authority(p));self.v.cancel()
        import jarvis.scoped_operations as module
        frozen=(ROOT.parent/'intelligence-v0.42.6/jarvis/scoped_operations.py').read_text(encoding='utf-8')
        fragment=frozen[frozen.index('def check_plan('):frozen.index('\ndef new_plan(')]
        env=dict(vars(module));exec(compile(fragment,'frozen0426-plan-parser','exec'),env)
        path=self.s.path;self.s.close();before=path.read_bytes()
        with patch('jarvis.scoped_operations.check_plan',env['check_plan']):
            with self.assertRaises(GateError):Store(path)
        self.assertEqual(path.read_bytes(),before);self.s=Store(path);validate_records(self.s.db)
    def test_legacy_unbound_native_stays_held(self):
        p=self.v.prepare('listen',self.sc,self.h);self.v.reserve(p,self.sc,self.authority(p))
        with self.assertRaisesRegex(GateError,'default-microphone'):self.v.dispatch()
        self.assertEqual(self.state(p['id']),'blocked');self.popen.assert_not_called()

if __name__=='__main__':
    suite=unittest.TestSuite(InputTests(n) for n in InputTests.__dict__ if n.startswith('test_'))
    log=io.StringIO();result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    target=ROOT/'engineering-evidence/durable-input-001';target.mkdir(exist_ok=True)
    report=dict(passed=result.wasSuccessful(),tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),scope='Actual durable owner, isolated Store, approval, worker and receipt; synthetic fixture authority and injected process only; no microphone or network')
    (target/'contracts.txt').write_text(log.getvalue(),encoding='utf-8');(target/'contracts.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report));print(log.getvalue() if not result.wasSuccessful() else 'All durable input tests passed')
    raise SystemExit(not result.wasSuccessful())
