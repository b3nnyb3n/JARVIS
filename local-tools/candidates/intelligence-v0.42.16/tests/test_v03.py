from __future__ import annotations
import datetime,json,pathlib,tempfile,threading,unittest,sys,subprocess,os,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from jarvis.state import Store,GateError,UnknownOutcome,canon,SLOTS,MAX_PROMPT_BYTES
from jarvis.provider import LocalProvider,Loopback,MODELS,PORT,request_body,demo_reply
from jarvis.qualified_contracts import fixture_reply
from jarvis.app import single_instance,safe_root

SLOT='ollama-llama7';MODEL='llama2-uncensored:7b';SHA=MODELS[SLOT][0]
OBS={'pid':1234,'started':'fixture-start','exe_sha256':'a'*64,'ram_mib':16384,'vram_mib':7000}
def activation():
    return dict(schema=1,scope='synthetic-local-text-only',host='127.0.0.1',port=PORT,operator_verified_offline=True,operator_verified_isolation=True,operator_verified_profile=True,receipt='fixture only',verified_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),pid=OBS['pid'],started=OBS['started'],exe_sha256=OBS['exe_sha256'],version='fixture-version',profiles={SLOT:dict(model=MODEL,digest=SHA,context=2048,max_output=128,ram_required_mib=6144,vram_required_mib=4096)})
class Wire:
    def __init__(self):self.calls=[];self.mutations={};self.ps_after=[];self.chats=0
    def serve(self):
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):self.handle_req()
            def do_POST(self):self.handle_req()
            def handle_req(self):
                body=None
                if self.command=='POST':body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                owner.calls.append((self.command,self.path,body))
                if self.path=='/api/chat':owner.chats+=1
                d={'/api/version':{'version':'fixture-version'},'/api/tags':{'models':[{'name':MODEL,'digest':SHA,'details':{'format':'gguf'}}]},'/api/ps':{'models':owner.ps_after if owner.chats else []},'/api/chat':fixture_reply(SLOT,'Synthetic actual HTTP fixture reply 42.')}[self.path]
                if self.path in owner.mutations:d=owner.mutations[self.path]
                if isinstance(d,tuple):status,data=d
                else:status,data=200,canon(d).encode()
                self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();return Loopback(self.server.server_port)
    def close(self):self.server.shutdown();self.server.server_close();self.thread.join()
class StateTests(unittest.TestCase):
    def setUp(self):self.t=tempfile.TemporaryDirectory();self.p=pathlib.Path(self.t.name)/'state.sqlite';self.db=Store(self.p);self.d=self.db.new('demo','Demo');self.l=self.db.new('local','Local')
    def tearDown(self):self.db.close();self.t.cleanup()
    def submit(self,s,slot,q='marker 42'):
        c=self.db.context(s,q)[0];r,b=self.db.reserve(s,slot,q,c);self.db.start(r,b);return r,b,c
    def complete(self,s,slot,q='marker 42',answer='reply'):
        r,b,c=self.submit(s,slot,q);self.db.finish(r,b,{'status':'complete','text':answer,'usage':{'input_tokens':1}});return r
    def test_restart_persists_sessions_and_history(self):
        self.complete(self.d,'demo');self.db.close();self.db=Store(self.p);self.assertEqual(len(self.db.sessions()),2);self.assertEqual(self.db.context(self.d)[0][1]['content'],'reply')
    def test_demo_local_isolation(self):
        self.complete(self.d,'demo',answer='DEMO_SECRET_MARKER');self.assertEqual(self.db.context(self.l)[0],[])
        with self.assertRaisesRegex(GateError,'mode mismatch'):self.db.reserve(self.l,'demo','hello',[])
        with self.assertRaisesRegex(GateError,'mode mismatch'):self.db.reserve(self.d,SLOT,'hello',[])
    def test_cloud_reserved_locked(self):
        for slot in ('gpt','venice','llama-qwen27'):
            with self.assertRaisesRegex(GateError,'locked'):self.db.reserve(self.l,slot,'hello',[])
        self.assertEqual(self.db.history(self.l),[])
    def test_switch_local_model_retains_successful_history(self):
        self.complete(self.l,SLOT);r,b,c=self.submit(self.l,'ollama-qwen14','recall marker');self.assertEqual(c[0]['content'],'marker 42')
    def test_reject_stale_context(self):
        self.complete(self.d,'demo');with_old=[]
        with self.assertRaisesRegex(GateError,'stale'):self.db.reserve(self.d,'demo','new',with_old)
    def test_duplicate_dispatch_and_parallel_denied(self):
        r,b,c=self.submit(self.d,'demo')
        with self.assertRaisesRegex(GateError,'duplicate'):self.db.start(r,b)
        with self.assertRaisesRegex(GateError,'active'):self.db.reserve(self.l,SLOT,'new',[])
    def test_cancel_discards_late_result(self):
        r,b,c=self.submit(self.l,SLOT);self.db.cancel(r);self.assertEqual(self.db.finish(r,b,{'status':'complete','text':'late','usage':{}}),'cancelled');self.assertIsNone(self.db.request(r)['answer']);self.assertEqual(self.db.context(self.l)[0],[])
    def test_cancel_unknown_still_blocks(self):
        r,b,c=self.submit(self.l,SLOT);self.db.cancel(r);self.db.finish(r,b,{'status':'unknown','reason':'timeout'});self.assertEqual(self.db.request(r)['state'],'unknown')
        with self.assertRaisesRegex(GateError,'reconciliation'):self.db.reserve(self.l,SLOT,'next',[])
    def test_crash_recovery_no_replay(self):
        r,b,c=self.submit(self.l,SLOT);self.db.close();self.db=Store(self.p);self.assertEqual(self.db.request(r)['state'],'unknown');self.assertEqual(self.db.context(self.l)[0],[])
        with self.assertRaisesRegex(GateError,'reconciliation'):self.db.reserve(self.l,SLOT,'again',[])
        self.complete(self.d,'demo')
    def test_real_abrupt_process_exit_recovered_without_replay(self):
        self.db.close()
        code="from jarvis.state import Store; import sys,os; s=Store(sys.argv[1]); r,b=s.reserve(sys.argv[2], 'ollama-llama7','crash marker',[]); s.start(r,b); print(r,flush=True); os._exit(13)"
        r=subprocess.run([sys.executable,'-B','-c',code,str(self.p),self.l],capture_output=True,text=True,timeout=5)
        self.assertEqual(r.returncode,13);self.db=Store(self.p);self.assertEqual(self.db.request(r.stdout.strip())['state'],'unknown')
        self.assertEqual(self.db.context(self.l)[0],[])
        with self.assertRaisesRegex(GateError,'reconciliation'):self.db.reserve(self.l,SLOT,'again',[])
    def test_incomplete_refusal_blocked_not_context(self):
        for status in ('incomplete','refusal','blocked'):
            r,b,c=self.submit(self.l,SLOT);self.db.finish(r,b,{'status':status,'text':'partial','usage':{}})
        self.assertEqual(self.db.context(self.l)[0],[])
    def test_binding_mismatch_no_mutation(self):
        r,b,c=self.submit(self.d,'demo')
        with self.assertRaisesRegex(GateError,'stale result'):self.db.finish(r,'wrong',{'status':'complete','text':'bad','usage':{}})
        self.assertEqual(self.db.request(r)['state'],'running')
    def test_invalid_usage_no_commit(self):
        r,b,c=self.submit(self.d,'demo')
        with self.assertRaisesRegex(GateError,'invalid usage'):self.db.finish(r,b,{'status':'complete','text':'bad','usage':{'input_tokens':True}})
        self.assertEqual(self.db.request(r)['state'],'running')
    def test_byte_bound_and_blank(self):
        for q in ('',' '*3,'界'*600):
            with self.assertRaisesRegex(GateError,'input'):self.db.reserve(self.d,'demo',q,[])
    def test_rolling_context_recent_suffix_and_wire_budget(self):
        for i in range(8):self.complete(self.l,SLOT,q='turn '+str(i),answer='answer '+str(i)+'z'*300)
        ctx,omitted=self.db.context(self.l,'next');self.assertGreater(omitted,0);self.assertEqual(ctx[-2]['content'],'turn 7');self.assertLessEqual(len(canon(request_body(SLOT,'next',ctx)).encode()),4096)
    def test_unknown_cannot_self_approve_reconciliation(self):
        r,b,c=self.submit(self.l,SLOT);self.db.finish(r,b,{'status':'unknown'})
        with self.assertRaisesRegex(GateError,'cannot be cleared'):self.db.reconcile_unknown(r,receipt={'verified':True})
    def test_sqlite_integrity_and_rollback_journal(self):
        self.assertEqual(self.db.db.execute('pragma integrity_check').fetchone()[0],'ok');self.assertEqual(self.db.db.execute('pragma journal_mode').fetchone()[0],'delete')
class ProviderTests(unittest.TestCase):
    def setUp(self):self.t=tempfile.TemporaryDirectory();self.p=pathlib.Path(self.t.name)/'activation.json';self.record=activation();self.write();self.w=Wire();self.http=self.w.serve();self.obs=dict(OBS);self.client=LocalProvider(self.p,self.http,lambda:dict(self.obs))
    def tearDown(self):self.w.close();self.t.cleanup()
    def write(self):self.p.write_text(canon(self.record),encoding='utf-8')
    def denied(self,pattern):
        with self.assertRaisesRegex(GateError,pattern):self.client.respond(SLOT,'marker 42',[])
        self.assertEqual(self.w.chats,0)
    def test_real_loopback_http_and_normalization(self):
        r=self.client.respond(SLOT,'marker 42',[]);self.assertEqual(r['status'],'complete');self.assertIn('42',r['text']);self.assertEqual(self.w.chats,1)
        wire=[x[2] for x in self.w.calls if x[0]=='POST'][0];self.assertEqual(wire['keep_alive'],0);self.assertEqual(wire['options']['num_predict'],128);self.assertNotIn('tools',wire);self.assertEqual(self.w.calls[-1][1],'/api/ps')
    def test_no_activation(self):self.p.unlink();self.denied('No accepted')
    def test_wrong_port(self):self.record['port']=11434;self.write();self.denied('scope mismatch')
    def test_false_isolation(self):self.record['operator_verified_isolation']=False;self.write();self.denied('qualification required')
    def test_stale_record(self):self.record['verified_at']='2020-01-01T00:00:00+00:00';self.write();self.denied('stale')
    def test_no_measured_profile(self):self.record['profiles']={};self.write();self.denied('profile/identity')
    def test_pid_drift(self):self.obs['pid']=999;self.denied('identity changed')
    def test_executable_drift(self):self.obs['exe_sha256']='b'*64;self.denied('identity changed')
    def test_low_ram(self):self.obs['ram_mib']=100;self.denied('insufficient')
    def test_low_vram(self):self.obs['vram_mib']=0;self.denied('insufficient')
    def test_version_drift(self):self.w.mutations['/api/version']={'version':'other'};self.denied('version changed')
    def test_model_digest_mismatch(self):self.w.mutations['/api/tags']={'models':[{'name':MODEL,'digest':'x','details':{'format':'gguf'}}]};self.denied('identity not verified')
    def test_remote_model_denied(self):self.w.mutations['/api/tags']={'models':[{'name':MODEL,'digest':SHA,'remote_host':'example.invalid','details':{'format':'gguf'}}]};self.denied('identity not verified')
    def test_running_workload_denied(self):self.w.mutations['/api/ps']={'models':[{'name':'busy'}]};self.denied('existing dedicated')
    def test_cloud_reserved_no_http(self):
        for slot in ('gpt','venice','llama-qwen27'):
            with self.assertRaisesRegex(GateError,'not enabled'):self.client.respond(slot,'hello',[])
        self.assertEqual(self.w.calls,[])
    def test_invalid_roles(self):
        with self.assertRaisesRegex(GateError,'invalid history'):self.client.respond(SLOT,'hello',[{'role':'system','content':'bad'},{'role':'assistant','content':'x'}])
        self.assertEqual(self.w.calls,[])
    def test_provider_redirect_not_followed(self):
        self.w.mutations['/api/chat']=(302,b'');
        with self.assertRaisesRegex(UnknownOutcome,'uncertain'):self.client.respond(SLOT,'hi',[])
        self.assertEqual(self.w.chats,1)
    def test_malformed_reply_no_retry(self):
        self.w.mutations['/api/chat']=(200,b'{"bad":1,"bad":2}')
        with self.assertRaisesRegex(UnknownOutcome,'uncertain'):self.client.respond(SLOT,'hi',[])
        self.assertEqual(self.w.chats,1)
    def test_model_action_rejected(self):
        r=fixture_reply(SLOT);r['message']['tool_calls']=[{'name':'shell'}];self.w.mutations['/api/chat']=r
        with self.assertRaises(UnknownOutcome):self.client.respond(SLOT,'hi',[])
        self.assertEqual(self.w.chats,1)
    def test_truncation_label(self):
        r=fixture_reply(SLOT);r['done_reason']='length';self.w.mutations['/api/chat']=r;self.assertEqual(self.client.respond(SLOT,'hi',[])['status'],'incomplete')
    def test_preflight_transport_failure_no_chat(self):self.w.mutations['/api/version']=(503,b'');self.denied('preflight unavailable')
    def test_activation_changed_after_metadata_denied(self):
        original=self.http.object
        def change(path):
            value=original(path)
            if path=='/api/ps':self.record['receipt']='changed during preflight';self.write()
            return value
        self.http.object=change;self.denied('activation evidence changed')
    def test_listener_drift_at_dispatch(self):
        count=0
        def observe():
            nonlocal count
            count+=1
            return dict(self.obs,pid=999 if count>1 else self.obs['pid'])
        self.client.observe=observe;self.denied('runtime identity changed before dispatch')
    def test_resource_drift_at_dispatch(self):
        count=0
        def observe():
            nonlocal count
            count+=1
            return dict(self.obs,ram_mib=50 if count>1 else self.obs['ram_mib'])
        self.client.observe=observe;self.denied('insufficient resources before dispatch')
    def test_absolute_transport_deadline(self):
        class Slow(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):
                self.send_response(200);self.send_header('Content-Length','80');self.end_headers()
                try:
                    for _ in range(80):self.wfile.write(b'x');self.wfile.flush();time.sleep(.04)
                except OSError:pass
        h=ThreadingHTTPServer(('127.0.0.1',0),Slow);th=threading.Thread(target=h.serve_forever,daemon=True);th.start()
        try:
            start=time.monotonic()
            with self.assertRaisesRegex(TimeoutError,'transport deadline'):Loopback(h.server_port).request('/api/version',timeout=.3)
            elapsed=time.monotonic()-start
            self.assertGreaterEqual(elapsed,.2)
            self.assertLess(elapsed,1.5)
        finally:h.shutdown();h.server_close();th.join()
    def test_early_connection_abort_is_not_a_deadline(self):
        from unittest.mock import patch
        with patch('jarvis.provider.http.client.HTTPConnection') as factory:
            factory.return_value.connect.side_effect=ConnectionAbortedError('synthetic early abort')
            with self.assertRaisesRegex(ConnectionAbortedError,'synthetic early abort'):
                Loopback(self.w.server.server_port).request('/api/version',timeout=5)
            factory.return_value.close.assert_called_once()
        self.assertEqual(self.w.calls,[])
    def test_no_unlisted_path(self):
        with self.assertRaisesRegex(GateError,'allowlist'):self.http.request('/api/pull',{})
        self.assertEqual(self.w.calls,[])
class LockTests(unittest.TestCase):
    def test_second_process_denied(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'lock';code='from jarvis.app import single_instance; from pathlib import Path; import sys;\nwith single_instance(Path(sys.argv[1])): print("unexpected")'
            with single_instance(p):
                r=subprocess.run([sys.executable,'-B','-c',code,str(p)],capture_output=True,text=True,timeout=5);self.assertNotEqual(r.returncode,0);self.assertIn('already open',r.stderr)
            with single_instance(p):pass
    @unittest.skipIf(os.name=='nt','symlink creation needs platform-specific authority')
    def test_linked_state_file_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);target=p/'other';target.write_text('preserved');(p/'conversation.sqlite3').symlink_to(target)
            with self.assertRaisesRegex(GateError,'Linked'):safe_root(p)
            self.assertEqual(target.read_text(),'preserved')
if __name__=='__main__':unittest.main(verbosity=2)
