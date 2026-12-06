"""Run retained adapter code with all process/network/resource effects stubbed."""
import io,json,sys,tempfile,unittest
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from jarvis.state import GateError,UnknownOutcome
from jarvis.multi import compile_body,LOCAL
from jarvis.multi_local import DirectQwen
from jarvis.account_runtime import AccountRuntime

class EffectAdmission(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT,prefix='effect-test-');self.folder=Path(self.tmp.name);self.calls=[];self.guard_calls=0
        self.stack=ExitStack();self.stack.enter_context(patch('subprocess.Popen',side_effect=AssertionError('real process forbidden')));self.stack.enter_context(patch('socket.socket',side_effect=AssertionError('real socket forbidden')))
    def tearDown(self):self.stack.close();self.tmp.cleanup()
    def guard(self,limit):
        def check(body):
            self.guard_calls+=1
            if self.guard_calls==limit:raise GateError('Synthetic final admission expired')
        return check
    def jobs(self,fail=False):
        outer=self
        class Job:
            assigned=True;resumed=True
            def __init__(self,*a):pass
            def start(self,*a):
                outer.calls.append('process')
                if fail:raise OSError('Synthetic ambiguous launch')
                return 17
            def alive(self):return True
            def close(self):return {'verified':True,'exit_code':0}
        return Job
    def account(self,limit,fail=False):
        adapter=AccountRuntime('public-codex',self.folder/'account')
        self.stack.enter_context(patch.object(adapter,'_check',return_value=(self.folder/'synthetic.exe',{'status':'ready'})))
        self.stack.enter_context(patch('jarvis.account_runtime.OwnedJob',self.jobs(fail)))
        self.stack.enter_context(patch('jarvis.account_runtime.env',return_value={}))
        adapter.execute(compile_body('public-codex','synthetic',[]),'a'*32,'b'*64,'c'*32,before_effect=self.guard(limit))
    def test_account_initial_refusal_no_metadata_or_receipt(self):
        with self.assertRaises(GateError):self.account(1)
        self.assertFalse(self.calls);self.assertFalse((self.folder/'account').exists())
    def test_account_after_metadata_refusal_before_launch(self):
        with self.assertRaises(GateError):self.account(3)
        d=json.loads((self.folder/'account'/('a'*32+'.json')).read_text());self.assertEqual(d['state'],'BLOCKED');self.assertEqual(d['native_invocations'],0);self.assertFalse(self.calls)
    def test_account_final_refusal_after_receipt_write(self):
        with self.assertRaises(GateError):self.account(4)
        d=json.loads((self.folder/'account'/('a'*32+'.json')).read_text());self.assertEqual(d['state'],'BLOCKED');self.assertEqual(d['native_invocations'],0);self.assertFalse(self.calls)
    def test_account_ambiguous_launch_stays_unknown(self):
        with self.assertRaises(UnknownOutcome):self.account(999,True)
        d=json.loads((self.folder/'account'/('a'*32+'.json')).read_text());self.assertEqual(d['state'],'UNKNOWN');self.assertEqual(self.calls,['process'])
    def qwen(self,limit,ambiguous=False):
        adapter=DirectQwen(ROOT,self.folder/'qwen');exe=self.folder/'synthetic.exe';model=self.folder/'synthetic.gguf'
        self.stack.enter_context(patch.object(adapter,'preflight',return_value={'status':'ready'}))
        self.stack.enter_context(patch.object(adapter,'evidence',return_value=({'exe_sha256':'a'*64},model,exe)))
        self.stack.enter_context(patch('jarvis.managed_job.OwnedJob',self.jobs()))
        self.stack.enter_context(patch('jarvis.multi_local.listener',return_value={'exe_sha256':'a'*64}))
        self.stack.enter_context(patch('jarvis.multi_local.windows_ram_mib',return_value=8192))
        self.stack.enter_context(patch('jarvis.multi_local.gpu_free',return_value=4096))
        self.stack.enter_context(patch('jarvis.multi_local.check_port',return_value=None))
        class NoThread:
            def __init__(self,*a,**k):pass
            def start(self):pass
            def join(self,**k):pass
            def is_alive(self):return False
        self.stack.enter_context(patch('jarvis.multi_local.threading.Thread',NoThread))
        outer=self
        class Http:
            def object(self,path):return {'status':'ok'} if path=='/health' else {'data':[{'id':LOCAL['public-qwen4']}]}
            def request(self,*a,**k):outer.calls.append('inference');raise OSError('Synthetic ambiguous inference')
        self.stack.enter_context(patch('jarvis.multi_local.DirectHTTP',Http))
        adapter.execute(compile_body('public-qwen4','synthetic',[]),before_effect=self.guard(limit))
    def test_qwen_initial_refusal_no_setup(self):
        with self.assertRaises(GateError):self.qwen(1)
        self.assertFalse(self.calls);self.assertFalse((self.folder/'qwen').exists())
    def test_qwen_runtime_start_guard(self):
        with self.assertRaises(GateError):self.qwen(2)
        self.assertFalse(self.calls)
        d=json.loads(next((self.folder/'qwen').glob('*/receipt.json')).read_text());self.assertFalse(d['dispatch_started']);self.assertEqual(d['cleanup'],'VERIFIED')
    def test_qwen_ready_runtime_final_guard_no_inference(self):
        with self.assertRaises(GateError):self.qwen(4)
        self.assertEqual(self.calls,['process'])
        d=json.loads(next((self.folder/'qwen').glob('*/receipt.json')).read_text());self.assertFalse(d['dispatch_started']);self.assertEqual(d['cleanup'],'VERIFIED')
    def test_qwen_postentry_uncertainty_preserved(self):
        with self.assertRaises(UnknownOutcome):self.qwen(999)
        self.assertEqual(self.calls,['process','inference'])
        d=json.loads(next((self.folder/'qwen').glob('*/receipt.json')).read_text());self.assertTrue(d['dispatch_started']);self.assertEqual(d['cleanup'],'VERIFIED')

if __name__=='__main__':
    log=io.StringIO();r=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(EffectAdmission))
    (ROOT/'engineering-evidence/effect-admission.txt').write_text(log.getvalue(),encoding='utf-8')
    result=dict(passed=r.wasSuccessful(),tests=r.testsRun,failures=len(r.failures),errors=len(r.errors),scope='Actual adapter code with fully stubbed runtime/process/network/resource inputs; no runtime qualification')
    (ROOT/'engineering-evidence/effect-admission.json').write_text(json.dumps(result,indent=2)+'\n');print(log.getvalue());print(json.dumps(result));raise SystemExit(not r.wasSuccessful())
