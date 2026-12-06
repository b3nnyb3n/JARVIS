"""Model-independent public-text pilot. Credentials are memory only; no tools or fallback."""
from __future__ import annotations
from dataclasses import dataclass
from types import MappingProxyType
import datetime, hashlib, http.client, json, math, os, pathlib, secrets, socket, ssl, threading, time
from .state import GateError,UnknownOutcome,canon,require
from .qualified_contracts import decode
from .provider import request_body
LABELS={"public-gpt":"GPT-6.2 Sol  •  OpenAI","public-venice":"DeepSeek V4.1 Flash  •  Venice","public-qwen4":"Qwen 3.5 4B  •  direct GGUF","public-llama7":"Llama 7B  •  Ollama"}
CLOUD={"public-gpt":("api.openai.com","/v1/responses","gpt-6.2-sol","OPENAI_API_KEY"),"public-venice":("api.venice.ai","/api/v1/chat/completions","deepseek-v4-1-flash-1017-uncensored","VENICE_API_KEY")}
LOCAL={"public-qwen4":"jarvis-qwen35-4b","public-llama7":"llama2-uncensored:7b"}
ACCOUNT={"public-codex":("codex_cli","gpt-6-astra","low"),"public-gemini":("antigravity_cli","gemini-4-hydrogen-medium","medium")}
ACCOUNT_LABELS={"public-codex":"GPT-6 Astra | ChatGPT account","public-gemini":"Gemini 4 Hydrogen | Google account"}
ALL_LABELS={**LABELS,**ACCOUNT_LABELS,"public-qwen27":"Qwen 3.8 27B | acquired, not qualified"}
IDENTITY="You are JARVIS, a helpful, concise and accurate assistant. You are in a public/non-sensitive text conversation. Do not claim access to private records, tools, files, external actions or live sources. Answer the user's question; distinguish uncertainty. No tools."
MAX_WIRE=32768;MAX_RESPONSE=262144;CLOUD_OUTPUT=2048
def messages(question,context):
    require(isinstance(question,str) and question.strip() and len(question.encode("utf-8"))<=8192,"blank or oversized question")
    require(isinstance(context,list) and len(context)%2==0,"invalid history")
    for i,m in enumerate(context):
        require(isinstance(m,dict) and set(m)=={"role","content"} and m["role"]==("user" if i%2==0 else "assistant") and isinstance(m["content"],str),"invalid history role")
    return [{"role":"system","content":IDENTITY},*context,{"role":"user","content":question}]
def compile_body(slot,q,context):
    m=messages(q,context)
    if slot=="public-gpt":
        body={"model":CLOUD[slot][2],"input":[{"role":"developer","content":IDENTITY},*m[1:]],"reasoning":{"effort":"low"},"max_output_tokens":CLOUD_OUTPUT,"store":False,"stream":False,"background":False,"tools":[],"truncation":"disabled"}
    elif slot=="public-venice":
        body={"model":CLOUD[slot][2],"messages":m,"stream":False,"n":1,"max_completion_tokens":CLOUD_OUTPUT,"store":False,"fallbacks":[],"tools":[],"venice_parameters":{"enable_web_search":"off","enable_web_scraping":False,"enable_web_citations":False,"enable_x_search":False,"include_venice_system_prompt":False,"strip_thinking_response":True}}
    elif slot in ACCOUNT:
        route,model,effort=ACCOUNT[slot]
        require(len(q.encode("utf8"))<=6000,"account question exceeds 6000 UTF-8 bytes")
        body={"route":route,"model":model,"reasoning_effort":effort,"messages":m,"quota_only":True,"tools":[]}
        require(len(canon(body).encode("utf8"))<=12000,"account context transport bound")
    elif slot=="public-llama7":
        body=request_body("ollama-llama7",q,context);body["messages"][0]["content"]=IDENTITY
        require(len(canon(body["messages"]).encode())+128+192<=2048,"local context budget exceeded")
    elif slot=="public-qwen4":
        require(len(canon(m).encode())+256+192<=2048,"local context budget exceeded")
        body={"model":LOCAL[slot],"messages":m,"stream":False,"n":1,"max_tokens":256,"temperature":0.2}
    else:raise GateError("brain not enabled; no fallback")
    require(len(canon(body).encode())<=MAX_WIRE,"outbound request too large")
    return body
def expected_body(slot,body):
    require(isinstance(body,dict),"invalid request body")
    m=body.get("input") if slot=="public-gpt" else body.get("messages")
    require(isinstance(m,list) and len(m)>=2 and isinstance(m[-1],dict),"invalid message list")
    require(canon(compile_body(slot,m[-1]["content"],m[1:-1]))==canon(body),"approved payload mismatch")
    return body
def count(v):
    require(type(v) is int and v>=0,"invalid usage count");return v
def public_reply(slot,data):
    d=decode(data,MAX_RESPONSE)
    require(not d.get("error"),"provider returned error")
    model=CLOUD[slot][2] if slot in CLOUD else LOCAL[slot]
    require(d.get("model")==model,"provider returned unexpected model identity")
    status="complete";texts=[]
    if slot=="public-gpt":
        require(d.get("status") in ("completed","incomplete") and isinstance(d.get("output"),list),"nonterminal response")
        if d["status"]=="incomplete":status="incomplete"
        for item in d["output"]:
            require(isinstance(item,dict),"invalid response item")
            if item.get("type")=="reasoning":continue
            require(item.get("type")=="message" and item.get("role")=="assistant" and item.get("status") in ("completed","incomplete") and isinstance(item.get("content"),list),"unexpected action or message")
            if item["status"]=="incomplete":status="incomplete"
            for part in item["content"]:
                require(isinstance(part,dict) and part.get("type") in ("output_text","refusal"),"unexpected output content")
                if part["type"]=="refusal":status="refusal"
                text=part.get("refusal" if part["type"]=="refusal" else "text")
                require(isinstance(text,str),"invalid text");texts.append(text)
        u=d.get("usage");require(isinstance(u,dict),"missing usage")
        usage={"input_tokens":count(u.get("input_tokens")),"output_tokens":count(u.get("output_tokens"))}
    elif slot=="public-llama7":
        require(d.get("done") is True and d.get("done_reason") in ("stop","length"),"unfinished Ollama response")
        m=d.get("message");require(isinstance(m,dict) and m.get("role")=="assistant" and not m.get("tool_calls"),"unexpected model action")
        status="incomplete" if d["done_reason"]=="length" else "complete";texts=[m.get("content")]
        usage={"input_tokens":count(d.get("prompt_eval_count")),"output_tokens":count(d.get("eval_count"))}
    else:
        cs=d.get("choices");require(isinstance(cs,list) and len(cs)==1 and isinstance(cs[0],dict),"unexpected completion choices")
        c=cs[0];m=c.get("message");require(isinstance(m,dict) and m.get("role")=="assistant" and not m.get("tool_calls") and not m.get("function_call"),"unexpected model action")
        require(c.get("finish_reason") in ("stop","length","content_filter"),"unexpected finish reason")
        status={"stop":"complete","length":"incomplete","content_filter":"refusal"}[c["finish_reason"]]
        texts=[m.get("content")];u=d.get("usage");require(isinstance(u,dict),"missing usage")
        usage={"input_tokens":count(u.get("prompt_tokens")),"output_tokens":count(u.get("completion_tokens"))}
    # A reasoning-only or truncated response is a known incomplete result, not a successful context turn.
    require(all(t is None or isinstance(t,str) for t in texts),"invalid response text")
    text="\n".join(t for t in texts if isinstance(t,str)).strip()
    if not text:
        require(status in ("incomplete","refusal"),"empty complete reply")
        text="[No visible reply returned; this turn is not included in future context.]"
    require(len(text.encode("utf-8"))<=32768,"reply exceeds state bound")
    require(usage["output_tokens"]<=(CLOUD_OUTPUT if slot in CLOUD else 128 if slot=="public-llama7" else 256),"provider exceeded output cap")
    if slot in LOCAL:require(sum(usage.values())<=2048,"provider exceeded context cap")
    return {"status":status,"text":text,"usage":usage,"model":model}
def request_http(conn,path,body=None,headers=None,timeout=90,limit=MAX_RESPONSE):
    wire=None if body is None else canon(body).encode("utf-8")
    require(wire is None or len(wire)<=MAX_WIRE,"request exceeds wire cap")
    deadline=time.monotonic()+timeout;timer=None;expired=threading.Event()
    try:
        conn.connect();sock=conn.sock
        remaining=deadline-time.monotonic()
        if remaining<=0:raise TimeoutError("connection deadline")
        def interrupt():
            expired.set()
            try:sock.shutdown(socket.SHUT_RDWR)
            except OSError:pass
        timer=threading.Timer(remaining,interrupt);timer.daemon=True;timer.start()
        h={"Accept":"application/json","Connection":"close"}
        if wire is not None:h["Content-Type"]="application/json"
        if headers:h.update(headers)
        conn.request("GET" if wire is None else "POST",path,body=wire,headers=h);r=conn.getresponse()
        if r.status!=200:raise RuntimeError("HTTP "+str(r.status))
        if r.length is not None and r.length>limit:raise RuntimeError("response exceeds cap")
        data=r.read(limit+1)
        if expired.is_set() or time.monotonic()>deadline:raise TimeoutError("transport deadline")
        if len(data)>limit:raise RuntimeError("response exceeds cap")
        return data
    finally:
        if timer:timer.cancel();timer.join()
        conn.close()
class CloudHTTP:
    def send(self,slot,body,key):
        require(slot in CLOUD,"cloud route not allowed");expected_body(slot,body)
        host,path,_,_=CLOUD[slot]
        # Fixed HTTPS endpoints, system trust, no redirect/proxy/automatic retry. No raw error body or credentials logged.
        return request_http(http.client.HTTPSConnection(host,443,timeout=20,context=ssl.create_default_context()),path,body,{"Authorization":"Bearer "+key},timeout=90)
@dataclass(frozen=True)
class Grant:
    id:str;slot:str;session:str;request:str;binding:str;wire:bytes;expires:float;epoch:int
    preparation_expires:float|None=None
class Router:
    def __init__(self,local,cloud=None,clock=time.monotonic,*,account=None):
        self.local=MappingProxyType(dict(local));self.cloud=cloud or CloudHTTP();self.clock=clock
        self.account=MappingProxyType(dict(account or {}));self.account_remaining=5 if self.account else 0;self.account_attempts=0;self.account_observed={}
        require(set(self.account)<=set(ACCOUNT),"unknown authenticated account route")
        self.keys={};self.remaining=0;self.attempts=0;self.epoch=0;self.grants={};self.lock=threading.Lock();self.uncertain=False
    def key_present(self,slot):
        return slot in self.keys
    def set_key(self,slot,key):
        require(slot in CLOUD and isinstance(key,str) and 8<=len(key)<=4096 and key.isascii() and not any(c.isspace() or ord(c)<33 or ord(c)>126 for c in key),"invalid key format")
        require(not self.lock.locked(),"request active")
        self.keys[slot]=key;self.epoch+=1;self.grants.clear()
    def clear_keys(self):
        require(not self.lock.locked(),"request active");self.keys.clear();self.epoch+=1;self.grants.clear()
    def set_limit(self,n):
        require(type(n) is int and 0<=n<=100,"invalid request limit")
        require(not self.lock.locked(),"request active")
        self.remaining=n;self.epoch+=1;self.grants.clear()
    def set_account_limit(self,n):
        require(type(n) is int and 0<=n<=100,"invalid account attempt limit")
        require(not self.lock.locked(),"request active")
        self.account_remaining=n;self.epoch+=1;self.grants.clear()
    def preflight(self,slot):
        require(not self.uncertain,"previous outcome uncertain; no automatic retry")
        if slot in CLOUD:
            require(self.key_present(slot),"Enter the provider API key locally first.")
            require(self.remaining>0,"Set a user-approved cloud request limit first.")
            return {"status":"ready","scope":"public text only; key present, entitlement unverified; no request sent"}
        if slot in ACCOUNT:
            require(slot in self.account,"authenticated account route not enabled")
            d=self.account[slot].preflight();self.account_observed[slot]=d
            return d
        require(slot in self.local,"brain not enabled")
        return self.local[slot].preflight()
    def prepare(self,slot,question,context):
        require(not self.uncertain,"previous outcome uncertain; no automatic retry")
        if slot in CLOUD:
            require(self.key_present(slot) and self.remaining>0,"Provider key and explicit cloud request limit required.")
        elif slot in ACCOUNT:
            require(slot in self.account and self.account_remaining>0,"Set an included-account attempt allowance; no paid fallback.")
        else:require(slot in self.local,"brain not enabled")
        return compile_body(slot,question,context)
    def approve(self,slot,session,rid,binding,body,*,public_confirmed,preparation_expires=None):
        require(public_confirmed is True,"public/non-sensitive disclosure approval missing")
        require(not self.lock.locked() and not self.uncertain,"request active or uncertain")
        require(all(isinstance(v,str) and v for v in (session,rid,binding)),"request identity missing")
        expected_body(slot,body);require(slot in CLOUD or slot in self.local or slot in self.account,"brain unavailable")
        if slot in CLOUD:require(self.key_present(slot) and self.remaining>0,"cloud request not enabled")
        if slot in ACCOUNT:require(slot in self.account and self.account_remaining>0,"included-account request not enabled")
        require(preparation_expires is None or (type(preparation_expires) in (int,float) and math.isfinite(preparation_expires) and time.monotonic()<preparation_expires),'prepared approval expired or invalid')
        self.grants.clear()
        g=Grant(secrets.token_hex(16),slot,session,rid,binding,canon(body).encode(),self.clock()+120,self.epoch,preparation_expires)
        self.grants[g.id]=g;return g
    def send(self,g,session,rid,binding):
        require(self.lock.acquire(False),"another request active")
        started=False
        try:
            require(isinstance(g,Grant) and self.grants.get(g.id)==g and g.epoch==self.epoch and self.clock()<g.expires and not self.uncertain,"missing, stale, or consumed approval")
            require((g.session,g.request,g.binding)==(session,rid,binding),"request approval binding mismatch")
            require(g.preparation_expires is None or time.monotonic()<g.preparation_expires,'prepared approval expired before admission')
            body=decode(g.wire,MAX_WIRE);expected_body(g.slot,body)
            del self.grants[g.id] # consume before any dispatch
            admission=getattr(self,'before_dispatch',None)
            if admission is not None:
                admission(g)
                require(self.clock()<g.expires and g.epoch==self.epoch,'approval expired or changed during admission')
            require(g.preparation_expires is None or time.monotonic()<g.preparation_expires,'prepared approval expired during admission')
            if g.slot in CLOUD:
                require(self.remaining>0 and self.key_present(g.slot),"cloud disabled")
                self.remaining-=1;self.attempts+=1
                started=True
                return public_reply(g.slot,self.cloud.send(g.slot,body,self.keys[g.slot]))
            if g.slot in ACCOUNT:
                require(g.slot in self.account and self.account_remaining>0,"included-account route disabled")
                self.account_remaining-=1;self.account_attempts+=1
                result=self.account[g.slot].execute(body,g.request,g.binding,g.session)
                result=self._returned(g.slot,result)
                self.account_observed[g.slot]={"status":result['status'],"model":ACCOUNT[g.slot][1],"returned":result['status']=='complete'}
                return result
            require(g.slot in self.local,"local runtime unavailable")
            return self._returned(g.slot,self.local[g.slot].execute(body))
        except GateError:
            if started:
                self.uncertain=True;raise UnknownOutcome("Cloud result could not be validated; no automatic retry. Check provider usage.") from None
            raise
        except UnknownOutcome:
            self.uncertain=True;raise
        except Exception as e:
            self.uncertain=True
            raise UnknownOutcome("Provider outcome uncertain ("+type(e).__name__+"); no automatic retry or fallback.") from None
        finally:self.lock.release()
    def _returned(self,slot,result):
        # Adapters raise GateError only for known pre-dispatch blocks. Once a
        # payload returns, malformed data is uncertain, never a safe non-send.
        try:
            require(isinstance(result,dict) and result.get('status') in ('complete','incomplete','refusal','unknown','blocked'),'invalid provider result status')
            if result['status'] in ('complete','incomplete','refusal'):
                require(isinstance(result.get('text'),str) and 0<len(result['text'].encode('utf-8'))<=32768,'invalid provider text')
                expected=ACCOUNT[slot][1] if slot in ACCOUNT else LOCAL[slot]
                require(result.get('model')==expected,'unexpected normalized model identity')
                usage=result.get('usage')
                require(isinstance(usage,dict) and {'input_tokens','output_tokens'}<=set(usage) and all(type(v) is int and 0<=v<=2**63-1 for v in usage.values()),'invalid provider usage')
                if slot in LOCAL:
                    require(usage['output_tokens']<=(128 if slot=='public-llama7' else 256) and usage['input_tokens']+usage['output_tokens']<=2048,'local token contract exceeded')
                result=dict(result)
                result['identity_basis']='requested_route' if slot=='public-codex' else 'adapter_validated'
                if slot=='public-codex':result['provider_reported_model']=None
            if result['status']=='unknown':self.uncertain=True
            return result
        except (GateError,TypeError,ValueError):
            self.uncertain=True
            raise UnknownOutcome('Provider returned an invalid result; no automatic retry or fallback.') from None
