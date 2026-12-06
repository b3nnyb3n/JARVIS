"""Durable references to owner-bound requests and untrusted returned evidence.
No scheduler, sender, task-master or self-acceptance authority is provided.
"""
import json
from .connections import PreparedCall, REGISTRY, prepare
from .state import canon, fingerprint, require, now
PREFIX='exchange:v1:'

def check_exchange(d):
    require(isinstance(d,dict) and d.get('schema')=='jarvis.exchange/1','unsupported exchange schema')
    p=d.get('plan',{})
    require(p.get('schema')=='jarvis.connection.plan/1' and p.get('connection') in REGISTRY and p.get('owner')==REGISTRY[p['connection']].owner,'invalid exchange owner')
    require(d.get('binding')==fingerprint(p) and d.get('id')==p.get('request_id'),'exchange identity mismatch')
    rebuilt=prepare(p['connection'],p['operation'],p['inputs'],p['request_id'])
    require(rebuilt.envelope()==p,'exchange execution identity or inputs changed')
    require(d.get('state') in ('prepared','returned_unverified','owner_verified','withdrawn'),'exchange state invalid')
    evidence=d.get('evidence')
    require((evidence is not None)==(d['state'] in ('returned_unverified','owner_verified')),'exchange evidence state mismatch')
    require(d.get('delivered') is False,'candidate cannot attest delivery')
    if evidence is not None:
        require(isinstance(evidence,dict) and d.get('evidence_sha256')==fingerprint(evidence),'exchange evidence changed')
        require(evidence.get('binding')==d['binding'] and evidence.get('owner')==p['owner'],'evidence owner/request mismatch')
    if d['state']=='owner_verified':
        proof=d.get('verification')
        require(isinstance(proof,dict) and proof.get('binding')==d['binding'] and proof.get('evidence_sha256')==d['evidence_sha256'] and proof.get('owner')==p['owner'] and proof.get('accepted') is True,'verification does not bind exact owner/evidence/request')
    return d

class Exchanges:
    def __init__(self,store,verifier=None):self.store=store;self.verifier=verifier
    def _put(self,d):
        check_exchange(d);require(self.store.lane.current is None,'operation active')
        with self.store.tx():self.store.db.execute('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(PREFIX+d['id'],canon(d)))
    def list(self):return [check_exchange(json.loads(r[0])) for r in self.store.db.execute('SELECT value FROM settings WHERE key LIKE ? ORDER BY rowid DESC',(PREFIX+'%',))]
    def get(self,ident):
        row=self.store.db.execute('SELECT value FROM settings WHERE key=?',(PREFIX+ident,)).fetchone();require(row is not None,'exchange absent');return check_exchange(json.loads(row[0]))
    def prepare(self,call):
        require(isinstance(call,PreparedCall),'typed connection plan required')
        require(not self.store.db.execute('SELECT 1 FROM settings WHERE key=?',(PREFIX+call.request_id,)).fetchone(),'request identity already retained; no replay')
        d={'schema':'jarvis.exchange/1','id':call.request_id,'plan':call.envelope(),'binding':call.binding,'state':'prepared','evidence':None,'evidence_sha256':None,'verification':None,'created':now(),'delivered':False}
        self._put(d);return d
    def attach(self,ident,evidence):
        d=self.get(ident);require(d['state']=='prepared','returned evidence already retained or request withdrawn')
        require(isinstance(evidence,dict) and len(canon(evidence).encode())<=65536,'evidence bound')
        require(evidence.get('binding')==d['binding'] and evidence.get('owner')==d['plan']['owner'],'returned evidence does not bind exact owner/request')
        d.update(state='returned_unverified',evidence=evidence,evidence_sha256=fingerprint(evidence))
        self._put(d);return d
    def verify(self,ident):
        d=self.get(ident);require(d['state']=='returned_unverified' and self.verifier is not None,'independent owner verification unavailable; no acceptance inferred')
        proof=self.verifier(json.loads(canon(d)))
        require(isinstance(proof,dict) and proof.get('binding')==d['binding'] and proof.get('evidence_sha256')==d['evidence_sha256'] and proof.get('owner')==d['plan']['owner'] and proof.get('accepted') is True,'owner proof mismatch')
        d.update(state='owner_verified',verification=proof);self._put(d);return d
    def withdraw(self,ident):
        d=self.get(ident);require(d['state']=='prepared','cannot cancel an external or returned effect')
        d['state']='withdrawn';self._put(d);return d
