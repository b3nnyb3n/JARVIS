"""Offline remote-channel admission contract; no listener or dispatch path.

Keys are ephemeral and supplied by a future authenticated pairing adapter.
HMAC proves possession of that key, not external identity or task authority.
"""
import hashlib
import hmac
import time
import threading
from .state import canon, require

class ChannelAdmission:
    def __init__(self,peer,project,key,*,clock=time.time):
        require(isinstance(key,bytes) and len(key)>=32,'pairing key bound')
        self.peer=peer;self.project=project;self.key=key;self.clock=clock;self.seen=set();self.guard=threading.Lock()
    def accept(self,envelope,signature):
        with self.guard:return self._accept(envelope,signature)
    def _accept(self,envelope,signature):
        require(len(self.key)>=32,'channel pairing closed')
        require(isinstance(envelope,dict) and set(envelope)=={'schema','peer','project','nonce','expires','action','text'},'channel envelope schema')
        require(envelope['schema']=='jarvis.channel.draft/1' and envelope['peer']==self.peer and envelope['project']==self.project,'channel audience mismatch')
        require(type(envelope['expires']) in (int,float) and self.clock()<envelope['expires']<=self.clock()+120,'channel message expired')
        require(envelope['action']=='stage_draft' and isinstance(envelope['text'],str) and 0<len(envelope['text'].encode())<=6000,'remote operation not permitted')
        nonce=envelope['nonce'];require(isinstance(nonce,str) and 16<=len(nonce)<=128 and nonce not in self.seen and len(self.seen)<1000,'replayed/invalid channel nonce; pair again at limit')
        require(isinstance(signature,str) and hmac.compare_digest(hmac.new(self.key,canon(envelope).encode(),hashlib.sha256).hexdigest(),signature),'channel authentication failed')
        self.seen.add(nonce)
        return {'draft':envelope['text'],'project':self.project,'requires_local_review':True,'execution_authorized':False}
    def close(self):
        with self.guard:self.key=b'';self.seen.clear()
