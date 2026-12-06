"""Explicit, gated composition of retained adapters and the shared workspace.

No provider preflight, native read, state open or runtime startup on import/prepare.
Activation records are local operator evidence, not signed owner attestations.
"""
import argparse
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import tkinter as tk
from tkinter import simpledialog
from uuid import uuid4
from . import VERSION

from .account_runtime import AccountRuntime
from .app import safe_root, single_instance
from .candidate import IntegratedConsole, HeldAdapter, HeldVoice, held
from .interop import OPERATIONS
from .multi import Router,ACCOUNT
from .multi_local import DirectQwen
from .state import Store, GateError, require, canon, fingerprint

PROFILES={'local-public':('public-qwen4',), 'account-public':('public-qwen4','public-codex'), 'local-assistant':('public-qwen4',)}
ACCEPTANCE_FIELDS={'schema','plan_sha256','decision','accepted_by','acceptance_reference','issued_at','expires_at'}

def read_document(path):
    path=Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=32768,'invalid bounded activation document')
    try:
        with path.open('rb') as stream:raw=stream.read(32769)
        require(len(raw)<=32768,'activation document exceeds bound')
        data=json.loads(raw.decode('utf-8'))
        require(isinstance(data,dict),'activation document must be an object')
        return data
    except (OSError,ValueError,UnicodeError):raise GateError('invalid or unavailable activation JSON') from None

def package_identity(release):
    try:return _package_identity(release)
    except (OSError,ValueError,KeyError,TypeError):raise GateError('operational package unreadable or malformed; adapter not entered') from None

def _package_identity(release):
    release=Path(release).resolve();manifest=release/'MANIFEST.json'
    raw=manifest.read_bytes();data=json.loads(raw)
    require(data['release']=='intelligence-v'+VERSION,'wrong operational package')
    require(isinstance(data['files'],list) and bool(data['files']),'empty operational manifest')
    paths=set()
    for item in data['files']:
        path=release/item['path']
        require(item['path'] not in paths and path.resolve().is_relative_to(release) and path.is_file() and not path.is_symlink(),'invalid package member')
        paths.add(item['path'])
        with path.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
        require(digest==item['sha256'] and path.stat().st_size==item['bytes'],'operational package changed: '+item['path'])
    require({'jarvis/composition.py','jarvis/account_runtime.py','jarvis/multi_local.py','jarvis/interop_native.py'}<=paths,'incomplete operational manifest')
    # Unlisted Python code must not be able to change the verified runtime.
    require(all(p.relative_to(release).as_posix() in paths for p in (release/'jarvis').rglob('*.py')),'unlisted runtime module')
    vendor=release/'vendor/google_sdk'
    if vendor.exists():
        require(all(p.relative_to(release).as_posix() in paths for p in vendor.rglob('*') if p.is_file() and '__pycache__' not in p.parts),'unlisted SDK dependency')
    return hashlib.sha256(raw).hexdigest()

def prepare(release,name):
    release=Path(release).resolve();require(name in PROFILES,'unknown operational profile')
    return {'schema':'jarvis.operational.plan/1','release':str(release),
            'manifest_sha256':package_identity(release),'profile':name,
            'state':str(release/'operational-state'/'conversation.sqlite3'),
            'providers':list(PROFILES[name]),'native_operations':[] if name=='local-assistant' else sorted(OPERATIONS),
            'scope':'public/non-sensitive local text only' if name=='local-assistant' else 'public/non-sensitive text and individually approved retained native readbacks',
            'account_attempt_ceiling':3 if name=='account-public' else 0,
            'paid_attempt_ceiling':0,'capture':False,'voice':False,'specialist_dispatch':False,
            'gemini':False,'private_sources':False,'status':'HELD_PENDING_OWNER_AND_USER_ACCEPTANCE'}

class Activation:
    """Immutable exact plan and time-bounded operator acceptance, checked at entry."""
    def __init__(self,release,plan_path,acceptance_path,*,clock=time.time):
        self.release=Path(release).resolve();self.plan_path=Path(plan_path);self.acceptance_path=Path(acceptance_path);self.clock=clock
        self.plan=read_document(self.plan_path)
        require(canon(self.plan)==canon(prepare(self.release,self.plan.get('profile'))),'activation plan differs from exact supported composition')
        self.acceptance=read_document(self.acceptance_path)
        self.check()

    def check(self,*,provider=None,operation=None):
        require(canon(read_document(self.plan_path))==canon(self.plan) and canon(read_document(self.acceptance_path))==canon(self.acceptance),'activation changed or revoked; stop and review')
        a=self.acceptance
        require(set(a)==ACCEPTANCE_FIELDS and a['schema']=='jarvis.operational.acceptance/1' and a['decision']=='approved','owner/user activation acceptance absent')
        require(a['plan_sha256']==fingerprint(self.plan),'acceptance does not bind this plan')
        require(all(isinstance(a[k],str) and 0<len(a[k].strip())<=2000 for k in ('accepted_by','acceptance_reference')),'acceptance attribution missing')
        try:
            issued=datetime.fromisoformat(a['issued_at']);expiry=datetime.fromisoformat(a['expires_at'])
            require(issued.tzinfo is not None and expiry.tzinfo is not None,'acceptance timezone required')
            start,end=issued.timestamp(),expiry.timestamp()
        except (ValueError,TypeError,KeyError):raise GateError('invalid acceptance timestamp') from None
        require(0<end-start<=86400 and start<=self.clock()<end,'activation acceptance expired or not yet valid')
        if provider is not None:require(provider in self.plan['providers'],'provider held by this profile')
        if operation is not None:require(operation in self.plan['native_operations'],'native operation held by this profile')
        return True

    def check_runtime(self,**scope):
        self.check(**scope)
        require(package_identity(self.release)==self.plan['manifest_sha256'],'operational package changed since acceptance')
        # Recheck revocation after hashing, before the retained adapter is entered.
        self.check(**scope)

class ProfileRouter(Router):
    def __init__(self,activation,local,account,*,sdk=None):
        self.activation=activation
        super().__init__(local,cloud=HeldAdapter(),account=account,sdk=sdk)
        self.set_account_limit(0)
    def preflight(self,slot):
        self.activation.check_runtime(provider=slot)
        return super().preflight(slot)
    def before_dispatch(self,grant):self.activation.check_runtime(provider=grant.slot)
    def set_key(self,*args):raise GateError('Paid providers remain held')
    def set_limit(self,n):
        require(n==0,'Paid providers remain held');super().set_limit(n)
    def set_account_limit(self,n):
        require(type(n) is int and n>=0 and n+self.account_attempts<=self.activation.plan['account_attempt_ceiling'],'profile account attempt ceiling exceeded')
        super().set_account_limit(n)
    def prepare(self,slot,*args):
        self.activation.check(provider=slot)
        return super().prepare(slot,*args)
    def approve(self,slot,*args,**kwargs):
        self.activation.check(provider=slot)
        return super().approve(slot,*args,**kwargs)

def compose(activation,*,provider_factories=None,operations=None):
    """Injection point for deterministic qualification; CLI only uses retained adapters."""
    activation.check();release=activation.release;folder=Path(activation.plan['state']).parent
    factories=provider_factories if provider_factories is not None else {
        'public-qwen4':lambda:DirectQwen(release,folder/'managed-qwen-runs'),
        'public-codex':lambda:AccountRuntime('public-codex',folder/'account-runs'),
        'public-codex-sol':lambda:AccountRuntime('public-codex-sol',folder/'account-runs'),
        'public-gemini':lambda:AccountRuntime('public-gemini',folder/'account-runs')}
    local={};account={}
    for slot in activation.plan['providers']:
        require(slot in factories,'profile adapter missing')
        adapter=factories[slot]()
        (account if slot in ACCOUNT else local)[slot]=adapter
    native={}
    specs=OPERATIONS if operations is None else operations
    for key in activation.plan['native_operations']:
        require(key in specs and specs[key].id==key,'native adapter identity mismatch')
        def admit(key=key,prior=specs[key].before_dispatch):
            activation.check_runtime(operation=key)
            if prior is not None:prior()
        native[key]=replace(specs[key],before_dispatch=admit)
    return ProfileRouter(activation,local,account),native

class ComposedConsole(IntegratedConsole):
    def __init__(self,root,store,activation,*,provider_factories=None,operations=None,**kwargs):
        self.activation=activation
        router,native=compose(activation,provider_factories=provider_factories,operations=operations)
        super().__init__(root,store,router,activation.release,operations=native,monitor=False,
                         voiceio=HeldVoice(),fetch=held,capture_confirm=lambda:False,**kwargs)
        root.title('J.A.R.V.I.S. v'+VERSION+' | '+activation.plan['profile'])
        if self.slot() not in activation.plan['providers']:self.choose_brain(activation.plan['providers'][0])
        self.status.set('Operational profile active. Each send and native operation still requires exact approval. Public sources only.')
        self.local_notice.set('Retained native readbacks available through individual approval. Other owner gates remain held.')
    def key_dialog(self,slot):self.status.set('Paid providers remain held; no credentials accepted.')
    def limit_dialog(self):self.status.set('Paid attempt allowance remains zero.')
    def account_limit(self):
        if self.busy:return
        try:
            self.activation.check(provider='public-codex')
            maximum=self.activation.plan['account_attempt_ceiling']-self.router.account_attempts
            value=simpledialog.askinteger('Included-account allowance','Additional attempts in this launch; no paid fallback. Each request still requires review.',minvalue=0,maxvalue=maximum,initialvalue=self.router.account_remaining,parent=self.root)
            if value is not None:self.router.set_account_limit(value);self.refresh_status()
        except GateError as e:self.status.set(str(e))

@contextmanager
def open_state(activation):
    # Validation and authorization precede state directory creation and recovery.
    activation.check();folder=safe_root(Path(activation.plan['state']).parent)
    with single_instance(folder/'instance.lock'):
        activation.check()
        store=Store(folder/'conversation.sqlite3')
        try:
            evidence=safe_root(folder/'launch-evidence')
            record={'schema':'jarvis.operational.launch/1','plan':activation.plan,'acceptance':activation.acceptance,
                    'opened_at':datetime.now(timezone.utc).isoformat(),'purpose':'activation provenance only; operation outcomes remain in the authoritative Store'}
            with (evidence/(uuid4().hex+'.json')).open('x',encoding='utf-8') as stream:stream.write(canon(record)+'\n')
            yield store
        finally:store.close()

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare',choices=PROFILES);mode.add_argument('--activate',action='store_true')
    parser.add_argument('--plan',type=Path,required=True);parser.add_argument('--acceptance',type=Path)
    args=parser.parse_args(argv);release=Path(__file__).resolve().parents[1]
    try:
        if args.prepare:
            plan=prepare(release,args.prepare)
            with args.plan.open('x',encoding='utf-8') as stream:stream.write(canon(plan)+'\n')
            print(canon({'prepared':str(args.plan),'plan_sha256':fingerprint(plan),'status':plan['status'],'state_opened':False}));return 0
        require(args.acceptance is not None,'separate owner/user acceptance file required')
        activation=Activation(release,args.plan,args.acceptance)
        with open_state(activation) as store:
            root=tk.Tk();ComposedConsole(root,store,activation);root.mainloop()
        return 0
    except (GateError,OSError,ValueError,KeyError,TypeError) as e:
        print('Activation held: '+str(e));return 2

if __name__=='__main__':raise SystemExit(main())
