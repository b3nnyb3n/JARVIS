"""One prepared request through existing activation, Router and Store contracts.

No live entry point: composition requires explicit adapter injection. Review
launchers remain held. Worker results are immutable; only the Store owner commits.
"""
from dataclasses import dataclass
import json,threading,time
from pathlib import Path
from .state import GateError,UnknownOutcome,require,canon
from .composition import ProfileRouter
from .conversation import ConversationService
from .intelligence import IntelligenceRequests,ROUTES
from .multi import LOCAL,ACCOUNT,SDK

@dataclass(frozen=True)
class Returned:
    dispatch:object
    wire:str

class _GuardedAdapter:
    def __init__(self,adapter,guard):self.adapter=adapter;self.guard=guard
    def execute(self,body,*identity):
        self.guard(body)
        return self.adapter.execute(body,*identity,before_effect=self.guard)

class PreparedRouter(ProfileRouter):
    """No ordinary/unbound approval or alternative route in this composition."""
    def __init__(self,activation,record,adapter,stop):
        self.record_wire=canon(record);self.stop=stop;self.authorized=None;self.active_grant=None
        require(getattr(adapter,'supports_effect_guard',False) is True,'adapter lacks final effect admission contract')
        wrapped=_GuardedAdapter(adapter,self.effect_guard);slot=record['slot']
        super().__init__(activation,{slot:wrapped} if slot in LOCAL else {},{slot:wrapped} if slot in ACCOUNT else {},sdk={slot:wrapped} if slot in SDK else {})
        if slot in ACCOUNT:self.set_account_limit(1)
    def prepare(self,slot,question,context):
        d=json.loads(self.record_wire)
        require((slot,question,context)==(d['slot'],d['question'],[]),'unbound request or implicit history refused')
        return super().prepare(slot,question,context)
    def approve(self,slot,session,rid,binding,body,**kwargs):
        d=json.loads(self.record_wire)
        require(self.authorized is not None and self.authorized==(session,slot,canon(body),kwargs.get('preparation_expires')),'prepared workflow approval missing')
        self.authorized=None
        require((session,slot,canon(body))==(d['session'],d['slot'],canon(d['body'])),'prepared execution identity changed')
        return super().approve(slot,session,rid,binding,body,**kwargs)
    def before_dispatch(self,grant):
        self.active_grant=grant
        super().before_dispatch(grant)
        self.effect_guard(json.loads(grant.wire))
    def effect_guard(self,body):
        g=self.active_grant
        require(g is not None and g.preparation_expires is not None,'prepared grant absent at effect boundary')
        require(canon(body).encode()==g.wire and canon(body)==canon(json.loads(self.record_wire)['body']),'effect payload changed')
        require(not self.stop.is_set(),'stopped before effect; no subsequent work')
        require(time.monotonic()<g.preparation_expires and self.clock()<g.expires and g.epoch==self.epoch,'approval expired at effect boundary')
        self.activation.check_runtime(provider=g.slot)
        # Package hashing/admission may take time: expiry must survive that delay.
        require(not self.stop.is_set() and time.monotonic()<g.preparation_expires and self.clock()<g.expires and g.epoch==self.epoch,'approval expired or stopped during final admission')

class PreparedExecution:
    """Owner: load/review/start/cancel/commit. Worker: observe/execute only."""
    def __init__(self,activation,store,key,*,provider_factories=None):
        require(provider_factories is not None,'Live prepared composition held; explicit injected verification required')
        activation.check()
        require(Path(activation.plan['state']).resolve()==store.path.resolve(),'activation and conversation Store differ')
        self.owner=threading.get_ident();self.store=store;self.activation=activation
        self.preparations=IntelligenceRequests(store)
        try:
            d=self.preparations.get(key)
            require(d['slot'] in ROUTES and d['slot'] in activation.plan['providers'],'prepared route held')
            require(set(provider_factories)=={d['slot']},'exactly one selected adapter required')
            self.stop=threading.Event();self.router=PreparedRouter(activation,d,provider_factories[d['slot']](),self.stop)
        except BaseException:self.preparations.close();raise
        self.key=key;self.conversation=ConversationService(store,self.router)
        self.current=None;self.returned=None;self.worker_claimed=False;self.lock=threading.Lock()
    def _owner(self):require(threading.get_ident()==self.owner,'execution owner thread required')
    def load(self):
        self._owner();require(self.current is None,'prepared operation active or retained result uncommitted')
        self.activation.check(provider=self.preparations.get(self.key)['slot'])
        return self.preparations.load_for_execution(self.key)
    def observe(self,bound):return self.preparations.observe(bound)
    def review(self,bound,observation):
        self._owner();require(bound.record['id']==self.key,'different preparation refused')
        return self.conversation.prepare_bound(self.preparations,bound,observation,admission_seconds=self.activation.plan.get('dispatch_admission_seconds',30))
    def start(self,review,*,approved):
        self._owner();require(self.current is None,'request already started; no replay')
        require(approved is True and review is self.conversation.pending and self.conversation.prepared is not None,'exact prepared review approval required')
        self.activation.check(provider=review.slot)
        expiry=self.conversation.prepared[2]
        self.router.authorized=(review.session,review.slot,review.body_wire,expiry)
        try:self.current=self.conversation.start(review,approved=True)
        finally:self.router.authorized=None
        return self.current
    def execute(self,dispatch):
        with self.lock:
            require(dispatch is self.current and not self.worker_claimed,'duplicate or foreign dispatch refused')
            self.worker_claimed=True
        try:result=self.conversation.execute(dispatch)
        except GateError as e:result={'status':'blocked','reason':str(e)[:300]}
        except UnknownOutcome as e:result={'status':'unknown','reason':str(e)[:300]}
        except Exception as e:result={'status':'unknown','reason':'Unclassified worker failure: '+type(e).__name__+'; no replay'}
        returned=Returned(dispatch,canon(result))
        with self.lock:self.returned=returned
        return returned
    def cancel(self):
        self._owner();require(self.current is not None,'no current prepared operation')
        self.store.cancel(self.current.request);self.stop.set()
    def commit(self,returned):
        self._owner()
        require(returned is self.returned and returned is not None and returned.dispatch is self.current,'foreign or consumed worker result')
        status=self.store.finish(self.current.request,self.current.binding,json.loads(returned.wire))
        # Only clear after successful durable commitment. Retry commit explicitly,
        # never dispatch, after a write failure. Existing Store retains lane ownership.
        self.returned=None;self.current=None
        return status
    def inspect(self):self._owner();return self.preparations.inspect(self.key)
    def close(self):
        self._owner();require(self.current is None,'operation or uncommitted result remains; close held')
        self.preparations.close()
