"""Focused regressions on disposable synthetic state. No live adapters."""
from contextlib import contextmanager, closing
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from jarvis.compatibility import inspect_state
from jarvis.conversation import ConversationService
from jarvis.commands import CommandEngine, Command, parse_command
from jarvis.interop import Broker, OPERATIONS, PREFIX, digest
from jarvis.multi import Router, ACCOUNT, LOCAL, compile_body
from jarvis.state import Store, GateError, UnknownOutcome, canon
from test_multi import Local, Cloud

RELEASE = Path(__file__).resolve().parents[1]


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'synthetic.sqlite'
        self.store = Store(self.path)
        self.session = self.store.new('public', 'Synthetic only')
        self.calls = []
        def handler(query):
            self.calls.append(query)
            return {'fixture': True, 'query': query}
        self.operations = {key: replace(spec, handler=handler) for key, spec in OPERATIONS.items()}
        self.broker = Broker(self.store, self.operations)
        self.engine = CommandEngine(self.store, self.broker)
        self.cloud = Cloud()
        self.router = Router({slot: Local(slot) for slot in LOCAL}, self.cloud)
        self.service = ConversationService(self.store, self.router)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def group(self):
        plan = self.engine.prepare(self.session, parse_command('check my systems'))
        self.engine.start(plan, True)
        return plan

    def turn(self):
        review = self.service.prepare(self.session, 'public-qwen4', 'synthetic marker')
        return self.service.start(review, approved=True)

    def test_model_reservation_excludes_native_and_command(self):
        turn = self.turn()
        ticket = self.broker.authorize(self.broker.prepare('rea.catalogue'), approved=True)
        with self.assertRaises(GateError): self.broker.reserve(ticket)
        with self.assertRaises(GateError): self.group()
        self.assertEqual(self.calls, [])
        self.store.finish(turn.request, turn.binding, self.service.execute(turn))
        self.group()

    def test_native_reservation_excludes_conversation(self):
        ticket = self.broker.authorize(self.broker.prepare('rea.catalogue'), approved=True)
        self.broker.reserve(ticket)
        with self.assertRaises(GateError): self.turn()
        self.broker.finish(ticket, self.broker.run(ticket))
        self.turn()

    def test_group_owns_lane_between_children(self):
        self.group()
        ticket = self.engine.next_ticket()
        self.engine.finish(ticket, self.broker.run(ticket))
        with self.assertRaises(GateError): self.turn()
        direct = self.broker.authorize(self.broker.prepare('rea.catalogue'), approved=True)
        with self.assertRaises(GateError): self.broker.reserve(direct)

    def test_exact_review_decline_tamper_and_one_shot(self):
        review = self.service.prepare(self.session, 'public-qwen4', 'synthetic')
        with self.assertRaises(GateError): self.service.start(review, approved=False)
        with self.assertRaises(GateError): self.service.start(replace(review, question='changed'), approved=True)
        self.assertEqual(self.store.history(self.session), [])
        turn = self.service.start(review, approved=True)
        with self.assertRaises(GateError): self.service.start(review, approved=True)
        self.store.finish(turn.request, turn.binding, self.service.execute(turn))
        with self.assertRaises(GateError): self.service.execute(turn)

    def test_review_body_copy_cannot_mutate_authorized_wire(self):
        review = self.service.prepare(self.session, 'public-qwen4', 'synthetic')
        body = review.body
        body['messages'][-1]['content'] = 'changed'
        turn = self.service.start(review, approved=True)
        result = self.service.execute(turn)
        self.assertEqual(self.router.local['public-qwen4'].calls[0]['messages'][-1]['content'], 'synthetic')
        self.store.finish(turn.request, turn.binding, result)

    def test_changed_context_rejects_review_before_dispatch(self):
        old = self.service.prepare(self.session, 'public-qwen4', 'old review')
        other = ConversationService(self.store, self.router)
        review = other.prepare(self.session, 'public-qwen4', 'intervening')
        turn = other.start(review, approved=True)
        self.store.finish(turn.request, turn.binding, other.execute(turn))
        with self.assertRaises(GateError): self.service.start(old, approved=True)
        self.assertEqual(len(self.router.local['public-qwen4'].calls), 1)

    def test_stop_before_issue_and_during_active_preserves_evidence(self):
        first = self.group()
        self.engine.stop()
        self.assertIsNone(self.engine.next_ticket())
        self.assertEqual(self.engine.view(first.id)['state'], 'stopped')
        second = self.group()
        ticket = self.engine.next_ticket()
        self.engine.stop()
        self.engine.finish(ticket, self.broker.run(ticket))
        self.assertIsNone(self.engine.next_ticket())
        result = self.engine.view(second.id)
        self.assertEqual(result['state'], 'stopped')
        self.assertEqual([r['state'] for r in result['links']], ['returned'] + ['not_run'] * 5)
        self.assertEqual(len(self.calls), 1)

    def test_native_exception_after_entry_is_unknown_and_stops_group(self):
        def failed(query):
            self.calls.append(query)
            raise GateError('synthetic failure after read began')
        operations = {key: replace(spec, handler=failed) for key, spec in OPERATIONS.items()}
        self.broker = Broker(self.store, operations)
        self.engine = CommandEngine(self.store, self.broker)
        plan = self.group()
        ticket = self.engine.next_ticket()
        result = self.broker.run(ticket)
        self.assertEqual(result['state'], 'unknown')
        self.engine.finish(ticket, result)
        self.assertIsNone(self.engine.next_ticket())
        self.assertEqual(self.engine.view(plan.id)['state'], 'interrupted')
        self.assertEqual(len(self.calls), 1)

    def test_grant_expiry_is_known_unissued(self):
        ticket = self.broker.authorize(self.broker.prepare('rea.catalogue'), approved=True)
        self.broker.reserve(ticket)
        with patch('jarvis.interop.time.monotonic', return_value=ticket.expiry + 1):
            result = self.broker.run(ticket)
        self.assertEqual(result['state'], 'blocked')
        self.broker.finish(ticket, result)
        self.assertEqual(self.calls, [])

    def test_group_review_and_execution_expire(self):
        clock = [0]
        self.engine = CommandEngine(self.store, self.broker, clock=lambda: clock[0])
        plan = self.engine.prepare(self.session, parse_command('check systems'))
        clock[0] = 121
        with self.assertRaises(GateError): self.engine.start(plan, True)
        plan = self.group()
        clock[0] = 242
        self.assertIsNone(self.engine.next_ticket())
        self.assertEqual(self.engine.view(plan.id)['state'], 'interrupted')
        self.assertEqual(self.calls, [])

    def test_duplicate_native_dispatch_and_adapter_mutation_prevented(self):
        ticket = self.broker.authorize(self.broker.prepare('rea.catalogue', 'synthetic'), approved=True)
        self.broker.reserve(ticket)
        self.operations['rea.catalogue'] = replace(self.operations['rea.catalogue'], handler=lambda q: self.fail('replacement invoked'))
        result = self.broker.run(ticket)
        with self.assertRaises(GateError): self.broker.run(ticket)
        self.broker.finish(ticket, result)
        self.assertEqual(self.calls, ['synthetic'])

    def test_invalid_filter_fails_before_read(self):
        plan = self.broker.prepare('rea.catalogue')
        with self.assertRaises(GateError): self.broker.authorize(replace(plan, query='bad\nfilter'), approved=True)
        self.assertEqual(self.calls, [])

    def test_failed_native_commit_keeps_lane_and_crash_recovers_unknown(self):
        plan = self.group()
        ticket = self.engine.next_ticket()
        result = self.broker.run(ticket)
        with patch.object(self.broker, '_put', side_effect=sqlite3.OperationalError('synthetic disk failure')):
            with self.assertRaises(sqlite3.OperationalError): self.engine.finish(ticket, result)
        with self.assertRaises(GateError): self.turn()
        self.store.close()
        self.store = Store(self.path)
        broker = Broker(self.store, self.operations)
        engine = CommandEngine(self.store, broker)
        self.assertEqual(engine.view(plan.id)['links'][0]['state'], 'unknown')
        self.assertEqual(engine.view(plan.id)['state'], 'interrupted')
        self.assertEqual(len(self.calls), 1)

    def test_failed_conversation_commit_keeps_lane(self):
        turn = self.turn()
        result = self.service.execute(turn)
        @contextmanager
        def failed_commit():
            self.store.db.execute('BEGIN IMMEDIATE')
            try:
                yield
                raise sqlite3.OperationalError('synthetic disk failure')
            finally:
                self.store.db.rollback()
        with patch.object(self.store, 'tx', failed_commit):
            with self.assertRaises(sqlite3.OperationalError): self.store.finish(turn.request, turn.binding, result)
        self.assertEqual(self.store.request(turn.request)['state'], 'running')
        with self.assertRaises(GateError): self.group()

    def test_cancelled_return_excluded_from_context_unknown_stays_unknown(self):
        turn = self.turn()
        self.store.cancel(turn.request)
        self.assertEqual(self.store.finish(turn.request, turn.binding, self.service.execute(turn)), 'cancelled')
        self.assertEqual(self.store.context(self.session)[0], [])
        turn = self.turn()
        self.store.cancel(turn.request)
        self.assertEqual(self.store.finish(turn.request, turn.binding, {'status': 'unknown'}), 'unknown')
        with self.assertRaises(GateError): self.turn()

    def test_second_state_owner_denied_without_recovery(self):
        turn = self.turn()
        before = self.path.read_bytes()
        with self.assertRaises(GateError): Store(self.path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.store.request(turn.request)['state'], 'running')

    def test_sealed_chain_tamper_refused_before_any_recovery(self):
        plan = self.group()
        while (ticket := self.engine.next_ticket()) is not None:
            self.engine.finish(ticket, self.broker.run(ticket))
        first = self.engine.view(plan.id)['children'][0]
        first['result']['fixture'] = False
        self.store.db.execute('UPDATE settings SET value=? WHERE key=?', (canon(first), PREFIX + first['id']))
        self.store.close()
        before = self.path.read_bytes()
        with self.assertRaises(GateError): Store(self.path)
        self.assertEqual(self.path.read_bytes(), before)

    def test_future_schema_slot_and_receipt_refused_without_mutation(self):
        self.store.close()
        for sql, params in [
            ('PRAGMA user_version=999', ()),
            ('PRAGMA user_version=2', ()),
        ]:
            with closing(sqlite3.connect(self.path, isolation_level=None)) as db: db.execute(sql, params)
            if '999' in sql:
                before = self.path.read_bytes()
                with self.assertRaises(GateError): Store(self.path)
                self.assertEqual(self.path.read_bytes(), before)
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            db.execute("INSERT INTO settings VALUES('interop:v99:future','{}')")
        before = self.path.read_bytes()
        with self.assertRaises(GateError): Store(self.path)
        self.assertEqual(self.path.read_bytes(), before)

    def test_unknown_provider_slot_refused_before_request_recovery(self):
        turn = self.turn()
        self.store.db.execute('UPDATE requests SET slot=? WHERE id=?', ('future-provider', turn.request))
        self.store.close()
        before = self.path.read_bytes()
        with self.assertRaises(GateError): Store(self.path)
        self.assertEqual(self.path.read_bytes(), before)

    def test_malformed_return_holds_router_known_account_gate_stays_blocked(self):
        class Account:
            def execute(self, *args): return {'status': 'complete', 'text': 'fixture', 'usage': {'input_tokens': True}}
        self.router = Router({}, account={'public-codex': Account()})
        body = compile_body('public-codex', 'synthetic', [])
        grant = self.router.approve('public-codex', 's', 'r', 'b', body, public_confirmed=True)
        with self.assertRaises(UnknownOutcome): self.router.send(grant, 's', 'r', 'b')
        self.assertTrue(self.router.uncertain)
        class Held:
            def execute(self, *args): raise GateError('account runtime changed; requalification required')
        router = Router({}, account={'public-gemini': Held()})
        body = compile_body('public-gemini', 'synthetic', [])
        grant = router.approve('public-gemini', 's', 'r', 'b', body, public_confirmed=True)
        with self.assertRaises(GateError): router.send(grant, 's', 'r', 'b')
        self.assertFalse(router.uncertain)


class BaselineCompatibilityTests(unittest.TestCase):
    def test_real_v09_v10_code_creates_readable_synthetic_state(self):
        code = '''
import sys
sys.path.insert(0, sys.argv[1])
from dataclasses import replace
from jarvis.state import Store
from jarvis.interop import Broker, OPERATIONS
from jarvis.commands import CommandEngine, parse_command
store = Store(sys.argv[2]); session = store.new('public','Synthetic compatibility fixture')
slot = sys.argv[3]
r,b = store.reserve(session,slot,'synthetic marker',[]); store.start(r,b)
store.finish(r,b,{'status':'complete','text':'synthetic answer','usage':{'input_tokens':1,'output_tokens':1}})
ops = {k:replace(v,handler=lambda q:{'fixture':True}) for k,v in OPERATIONS.items()}
broker=Broker(store,ops); engine=CommandEngine(store,broker)
p=engine.prepare(session,parse_command('check systems'));engine.start(p,True)
while (t:=engine.next_ticket()) is not None: engine.finish(t,broker.run(t))
store.close()
'''
        with tempfile.TemporaryDirectory() as tmp:
            for version, slot in [('0.9.0', 'public-gpt'), ('0.10.0', 'public-codex')]:
                with self.subTest(version=version):
                    path = Path(tmp) / (version + '.sqlite')
                    baseline = RELEASE.parent / ('intelligence-v' + version)
                    result = subprocess.run([sys.executable, '-B', '-c', code, str(baseline), str(path), slot], capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    before = path.read_bytes()
                    report = inspect_state(path)
                    self.assertEqual(report['native_receipts'], 6)
                    self.assertEqual(report['command_receipts'], 1)
                    self.assertEqual(before, path.read_bytes())
                    store = Store(path)
                    try:
                        broker = Broker(store, {})
                        engine = CommandEngine(store, broker)
                        session = store.sessions()[0]['id']
                        self.assertEqual(store.context(session)[0][-1]['content'], 'synthetic answer')
                        self.assertEqual(engine.recent(session)[0]['state'], 'complete')
                    finally: store.close()


if __name__ == '__main__':
    unittest.main()
