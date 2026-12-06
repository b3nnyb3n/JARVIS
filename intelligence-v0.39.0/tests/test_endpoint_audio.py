"""Changed endpoint bridge and durable receipts; synthetic authority only."""
import hashlib,io,json,sys,tempfile,time,unittest,wave
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_scoped_contracts import ContractTests
from test_derived_notes import DerivedTests
from jarvis.state import GateError,canon,fingerprint
from jarvis.voice_review import scope
from jarvis.voice_contract import DurableVoice,unqualified_runtime,check_receipt
from jarvis.on_demand_voice import OnDemandVoice
from jarvis.endpoint_audio import PREFIX,play,check_playback
from jarvis.scoped_operations import Records,validate_records
from jarvis.snapshots import logical_fingerprint

REF=PREFIX+'{0.0.0.00000000}.{00000000-0000-0000-0000-000000000001}'
PROOF=dict(route='wasapi-exact/1',endpoint=REF,frames=101,drained=True,wav_sha256='a'*64)

class EndpointTests(ContractTests):
    def native(self):
        f=DerivedTests();f.setUp();self.addCleanup(f.doCleanups);self.addCleanup(f.tearDown)
        prep,request=f.execute(answer='Synthetic reviewed speech fixture.')
        note=f.proposal(prep,0,len(request['answer'])).data
        sc=scope(f.s,f.project,prep['session'],'public-codex','')
        runtime=dict(unqualified_runtime(),qualified=True,executable_sha256='4'*64,device_reference=REF)
        v=DurableVoice(f.s,ROOT,package_observer=lambda _:self.h,runtime_observer=lambda _:runtime)
        self.controllers.append(v)
        plan=v.prepare('speak',sc,self.h,source=note,runtime=runtime)
        v.reserve(plan,sc,self.authority(plan),source=note);v.dispatch()
        return f,v,plan
    def execute_fake(self,v,proof):
        def run(engine,t,text):
            engine.before_run(t,text,True);v.job['entered']=True
            t.started=True;t.finished=True
            return dict(played=True,microphone_used=False,playback_evidence=proof)
        with patch.object(OnDemandVoice,'run',run),ThreadPoolExecutor(1) as pool:return pool.submit(v.execute).result()
    def test_new_receipt_persists_endpoint_and_old_reader_refuses_before_write(self):
        f,v,p=self.native();out=self.execute_fake(v,PROOF);v.commit(out)
        r=Records(f.s).get(p['id'])['events'][-1]['metadata']['receipt']
        self.assertEqual(r['schema'],'jarvis.voice-receipt/2');self.assertEqual(r['playback'],PROOF)
        validate_records(f.s.db);before=logical_fingerprint(f.s.db)
        # The exact old receipt validator, with shared unchanged dependencies.
        old=(ROOT.parent/'intelligence-v0.38.2/jarvis/voice_contract.py').read_text()
        code=old[old.index('def check_receipt('):old.index('\ndef validate_source(')]
        import jarvis.voice_contract as module
        env=dict(vars(module));exec(compile(code,'frozen-v0382-check_receipt','exec'),env)
        with self.assertRaises(GateError):env['check_receipt'](r,p)
        self.assertEqual(before,logical_fingerprint(f.s.db))
        # Existing historical v1 receipt retains its original readability.
        legacy={k:v for k,v in r.items() if k!='playback'};legacy['schema']='jarvis.voice-receipt/1'
        check_receipt(legacy,p)
    def test_missing_or_mismatched_proof_stays_unknown(self):
        f,v,p=self.native();out=self.execute_fake(v,dict(PROOF,endpoint=REF[:-2]+'2}'))
        self.assertEqual(out['receipt']['outcome'],'unknown');self.assertIsNone(out['receipt']['playback'])
        v.commit(out);self.assertEqual(Records(f.s).get(p['id'])['events'][-1]['state'],'unknown')
    def test_changed_bound_endpoint_blocks_before_native_entry(self):
        f,v,p=self.native();v.job['engine'].output_endpoint=REF[:-2]+'2}'
        out=self.execute_fake(v,PROOF);self.assertEqual(out['receipt']['outcome'],'blocked');self.assertFalse(out['receipt']['entered']);v.commit(out)
        self.popen.assert_not_called()
    def test_late_cancel_discards_playback_success_without_replay(self):
        f,v,p=self.native();out=self.execute_fake(v,PROOF);v.cancel();r=v.commit(out)['receipt']
        self.assertEqual(r['outcome'],'unknown');self.assertIsNone(r['playback'])
        with self.assertRaises(GateError):v.dispatch()
    def test_bridge_requires_matching_complete_frame_report(self):
        class Fake:
            result=None
            def _process(self,*args):return self.result
        voice=Fake()
        with tempfile.TemporaryDirectory(dir=self.parent) as folder:
            path=Path(folder)/'reply.wav'
            with wave.open(str(path),'wb') as w:w.setparams((1,2,8000,101,'NONE','not compressed'));w.writeframes(b'\x01\x00'*101)
            voice.result=json.dumps(dict(endpoint=REF[len(PREFIX):],frames=101,drained=True))
            p=play(voice,None,folder,REF);self.assertEqual(p['wav_sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
            voice.result=json.dumps(dict(endpoint=REF[len(PREFIX):],frames=100,drained=True))
            with self.assertRaises(GateError):play(voice,None,folder,REF)
            voice.result=None;self.assertIsNone(play(voice,None,folder,REF))
            with self.assertRaises(GateError):check_playback(dict(PROOF,drained=False),REF)
    def test_missing_endpoint_refuses_before_synthesis(self):
        engine=OnDemandVoice(lane=None,admission=lambda _:True)
        # Direct fixed-proposal composition cannot fall back to legacy default output.
        from jarvis.on_demand_voice import proposal
        t=engine.begin_plan(proposal('speak',self.sc,'Exact text','1'*64))
        with patch.object(engine,'_synthesize',side_effect=AssertionError('Must not synthesize')) as synth:
            with self.assertRaises(GateError):engine.run(t,'Exact text')
            synth.assert_not_called()
        engine.finish(t)

if __name__=='__main__':
    names=[x for x in EndpointTests.__dict__ if x.startswith('test_')]
    suite=unittest.TestSuite(EndpointTests(x) for x in names)
    # Reuse prior focused ownership/recovery tests without a broad suite replay.
    suite.addTests(ContractTests(x) for x in ('test_voice_durable_simulation_receipt_minimisation_and_replay','test_voice_cancel_before_dispatch_and_discard_late_return','test_speech_exact_source_and_runtime_identity_refusal'))
    log=io.StringIO();start=time.perf_counter();r=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    report=dict(passed=r.wasSuccessful(),tests=r.testsRun,errors=len(r.errors),failures=len(r.failures),seconds=time.perf_counter()-start,scope='Synthetic authority/renderer, real isolated Store/lane/receipt; no native audio/network entry')
    (ROOT/'engineering-evidence/endpoint-python.txt').write_text(log.getvalue(),encoding='utf-8')
    (ROOT/'engineering-evidence/endpoint-python.json').write_text(json.dumps(report,indent=2)+'\n')
    print(log.getvalue());print(json.dumps(report));raise SystemExit(not r.wasSuccessful())
