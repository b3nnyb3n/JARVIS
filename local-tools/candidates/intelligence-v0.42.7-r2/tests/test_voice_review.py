"""Synthetic voice ticket ownership and reviewed-draft contracts; no native I/O."""
import io,json,sys,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from jarvis.voice_io import VoiceIO
from jarvis.synthetic_voice import SyntheticVoice
from jarvis.lifecycle import OperationLane
from jarvis.state import GateError
from jarvis.voice_review import draft_preview

class VoiceTests(unittest.TestCase):
    def setUp(self):self.lane=OperationLane();self.adapter=SyntheticVoice();self.v=VoiceIO(lane=self.lane,synthetic=self.adapter,defer_release=True)
    def test_worker_return_holds_lane_until_owner_consumes(self):
        t=self.v.begin('listen')
        with ThreadPoolExecutor(1) as worker:
            r=worker.submit(self.v.run,t).result()
            self.assertTrue(t.finished);self.assertEqual(self.lane.current.owner,t.id)
            with self.assertRaises(GateError):worker.submit(self.v.finish,t).result()
        self.assertTrue(r['synthetic']);self.v.finish(t);self.assertIsNone(self.lane.current)
        with self.assertRaises(GateError):self.v.finish(t)
    def test_duplicate_dispatch_and_competing_lane_refused(self):
        t=self.v.begin('speak');r=self.v.run(t,'Exact synthetic reply')
        with self.assertRaises(GateError):self.v.run(t,'changed')
        with self.assertRaises(GateError):self.v.begin('listen')
        with self.assertRaises(GateError):self.lane.claim('other','review')
        self.assertEqual(len(self.adapter.calls),1);self.assertFalse(r['played']);self.v.finish(t)
    def test_stop_before_worker_and_after_return(self):
        t=self.v.begin('listen');self.v.stop();r=self.v.run(t)
        self.assertTrue(r['stopped']);self.assertFalse(self.adapter.calls);self.v.finish(t)
        t=self.v.begin('listen');self.v.run(t);self.v.stop();self.assertTrue(t.cancel.is_set());self.v.finish(t)
    def test_exception_preserves_ownership_for_owner_cleanup(self):
        t=self.v.begin('listen')
        with patch.object(self.adapter,'run',side_effect=RuntimeError('synthetic failure')):
            with self.assertRaises(RuntimeError):self.v.run(t)
        self.assertTrue(t.finished);self.assertIsNotNone(self.lane.current);self.v.finish(t)
    def test_worker_start_failure_can_abandon_only_unstarted_ticket(self):
        t=self.v.begin('listen');self.v.abandon(t);self.assertIsNone(self.lane.current)
        t=self.v.begin('listen');self.v.run(t)
        with self.assertRaises(GateError):self.v.abandon(t)
        self.v.finish(t)
    def test_default_voice_release_behavior_preserved_without_native_io(self):
        v=VoiceIO(lane=self.lane);t=v.begin('listen')
        with patch.object(v,'_recognize',return_value=dict(text='Injected old path',confidence=1)):
            r=v.run(t)
        self.assertEqual(r['text'],'Injected old path');self.assertIsNone(self.lane.current);self.assertIsNone(v.active)
    def test_exact_scope_edit_and_existing_budget(self):
        s=dict(project='p',session='s',slot='public-qwen4',draft='Existing 🧪 draft',policy_binding='h')
        p=json.loads(draft_preview(s,s,'original','Edited synthetic text','ticket'))
        self.assertEqual(p['combined'],'Existing 🧪 draft\nEdited synthetic text');self.assertTrue(p['synthetic'])
        for field in s:
            other={**s,field:'changed'}
            with self.assertRaises(GateError):draft_preview(s,other,'original','Edited','t')
        for edited in ('','x'*1400):
            with self.assertRaises(GateError):draft_preview(s,s,'original',edited,'t')
    def test_new_controller_has_no_durable_recovery_or_replay(self):
        t=self.v.begin('listen');self.v.run(t);self.v.stop();self.v.finish(t)
        fresh=VoiceIO(lane=OperationLane(),synthetic=SyntheticVoice(),defer_release=True)
        self.assertIsNone(fresh.active)
        with self.assertRaises(GateError):fresh.run(t)
        self.assertFalse(fresh.synthetic.calls)

if __name__=='__main__':
    log=io.StringIO()
    with patch('subprocess.Popen',side_effect=AssertionError('No native process')),patch('socket.socket',side_effect=AssertionError('No network')):
        r=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(VoiceTests))
    (ROOT/'engineering-evidence/voice-tests.txt').write_text(log.getvalue(),encoding='utf-8')
    d=dict(passed=r.wasSuccessful(),tests=r.testsRun,failures=len(r.failures),errors=len(r.errors),scope='Existing VoiceIO ticket/lane and new review contract; synthetic effects, native/network tripwires')
    (ROOT/'engineering-evidence/voice-tests.json').write_text(json.dumps(d,indent=2)+'\n');print(log.getvalue());raise SystemExit(not r.wasSuccessful())
