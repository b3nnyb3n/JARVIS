"""Public-text managed local backends. No arbitrary tools or offline certification."""
from __future__ import annotations
import datetime,hashlib,http.client,json,os,pathlib,threading,time,uuid
from .state import GateError,UnknownOutcome,require,canon
from .provider import powershell,windows_ram_mib
from .managed_runtime import WindowsRuntime,sha,linked,guarded_folder,gpu_free,check_port,socket_counts,invoke,fixed_tool
from .multi import expected_body,request_http,public_reply,LOCAL
from .qualified_contracts import decode
SLOT="public-qwen4";PORT=11435
EVIDENCE="28e5c6232c58c1597c0ac34e5c17046d77bfc164c383f2e95baf30834e615eb5"
NOW=lambda:datetime.datetime.now(datetime.timezone.utc).isoformat()
class PublicLlama:
    def __init__(self,release,runroot):self.runtime=WindowsRuntime(release,runroot)
    def preflight(self):return self.runtime.preflight()
    def execute(self,body):return self.runtime.execute(body,public=True)
class DirectHTTP:
    def request(self,path,body=None,timeout=5):
        require(path in ("/health","/v1/models","/v1/chat/completions"),"direct endpoint not allowed")
        require((body is not None)==(path=="/v1/chat/completions"),"direct method mismatch")
        return request_http(http.client.HTTPConnection("127.0.0.1",PORT,timeout=timeout),path,body,timeout=timeout)
    def object(self,path):return decode(self.request(path),262144)
def listener(exe,pid):
    script=r"""$ErrorActionPreference='Stop'; $l=@(Get-NetTCPConnection -State Listen -LocalPort 11435); $rows=@(foreach($x in $l){$p=Get-Process -Id $x.OwningProcess; [pscustomobject]@{address=$x.LocalAddress;pid=$x.OwningProcess;path=$p.Path;started=$p.StartTime.ToUniversalTime().ToString('o')}}); ConvertTo-Json -InputObject $rows -Compress"""
    rows=json.loads(powershell(script));require(isinstance(rows,list) and len(rows)==1,"dedicated listener ambiguous")
    r=rows[0];require(r["address"]=="127.0.0.1" and r["pid"]==pid and pathlib.Path(r["path"]).resolve()==exe.resolve(),"listener identity mismatch")
    return {"pid":pid,"started":r["started"],"exe_sha256":sha(exe)}
class DirectQwen:
    def __init__(self,release,runroot):
        self.release=pathlib.Path(release);self.runroot=pathlib.Path(runroot)
    def evidence(self):
        f=self.release/"evidence/qwen4-direct-identity.json";require(sha(f)==EVIDENCE,"direct identity evidence changed")
        d=json.loads(f.read_bytes());p=pathlib.Path(d["model"]);exe=pathlib.Path(d["exe"])
        require(p.is_file() and exe.is_file() and not any(linked(x) for q in (p,exe) for x in (q,*q.parents)),"linked or absent runtime/model")
        s=p.stat();require((s.st_size,s.st_mtime_ns,s.st_ino,s.st_dev)==(d["bytes"],d["mtime_ns"],d["inode"],d["device"]),"model changed; requalify")
        require(sha(exe)==d["exe_sha256"],"runtime changed");return d,p,exe
    def preflight(self):
        require(os.name=="nt","Windows required")
        d,p,exe=self.evidence();ram=windows_ram_mib();vram=gpu_free()
        require(ram>=8192 and vram>=3072,"Qwen requires 8 GiB available RAM and 3 GiB free VRAM")
        try:check_port()
        except OSError:raise GateError("Dedicated port occupied; no existing process will be adopted or stopped.") from None
        return {"status":"ready","ram_mib":ram,"vram_mib":vram,"model_sha256":d["model_sha256"],"no_runtime_started":True,"profile":"2048 context; 12 GPU layers; provisional until live qualification"}
    def execute(self,body):
        from .managed_job import OwnedJob
        expected_body(SLOT,body);pre=self.preflight();evidence,model,exe=self.evidence()
        run=guarded_folder(self.runroot)/(datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]);run.mkdir()
        receipt={"schema":1,"scope":"approved public/non-sensitive text only; no OS egress enforcement","started":NOW(),"profile":pre,"model":LOCAL[SLOT],"request_sha256":hashlib.sha256(canon(body).encode()).hexdigest(),"prior_messages":len(body["messages"])-2,"dispatch_started":False,"stage":"PREFLIGHT","cleanup":"NOT_STARTED","os_egress_enforced":False}
        def save():
            tmp=run/"receipt.tmp"
            with tmp.open("w",encoding="utf-8") as f:json.dump(receipt,f,indent=2,ensure_ascii=True);f.flush();os.fsync(f.fileno())
            os.replace(tmp,run/"receipt.json")
        save();job=None;monitor=None;stop=threading.Event();abort=[];samples=[];owned=set();result=None;err=None
        def watch():
            while not stop.is_set():
                try:
                    ids=job.pids();owned.update(ids);counts=socket_counts(invoke([fixed_tool("netstat.exe"),"-ano"]),ids)
                    ram=windows_ram_mib();vram=gpu_free();samples.append({"time":NOW(),"ram_mib":ram,"vram_mib":vram,"owned":len(ids),**counts})
                    if counts["nonloopback_tcp"] or counts["udp"] or ram<2560 or vram<256:
                        abort.append("unexpected socket or emergency resource floor breached");job.terminate(91);return
                    if not job.alive():abort.append("owned runtime exited");return
                except Exception as e:
                    abort.append("monitor failed "+type(e).__name__)
                    try:job.terminate(92)
                    except Exception:pass
                    return
                if stop.wait(.8):return
        try:
            allowed=("SYSTEMROOT","WINDIR","SYSTEMDRIVE","PATH","PATHEXT","COMSPEC","TEMP","TMP","USERPROFILE","HOMEDRIVE","HOMEPATH","USERNAME","APPDATA","LOCALAPPDATA","PROGRAMDATA","PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMW6432","NUMBER_OF_PROCESSORS","PROCESSOR_ARCHITECTURE","PROCESSOR_IDENTIFIER","OS")
            env={k:v for k,v in os.environ.items() if k.upper() in allowed}
            env.update({"HTTP_PROXY":"http://127.0.0.1:1","HTTPS_PROXY":"http://127.0.0.1:1","ALL_PROXY":"http://127.0.0.1:1","NO_PROXY":"127.0.0.1,localhost,::1"})
            args=["--offline","--model",str(model),"--alias",LOCAL[SLOT],"--host","127.0.0.1","--port",str(PORT),"--ctx-size","2048","--gpu-layers","12","--parallel","1","--threads","6","--threads-http","2","--no-mmproj","--no-webui","--no-ui-mcp-proxy","--no-warmup","--reasoning-budget","0","--chat-template-kwargs",'{"enable_thinking":false}']
            receipt["fixed_args"]=args;receipt["stage"]="STARTING";save()
            self.preflight();job=OwnedJob(8192);pid=job.start(exe,args,run,env,run/"runtime.log")
            receipt["pid"]=pid;receipt["assigned_before_resume"]=job.assigned and job.resumed
            monitor=threading.Thread(target=watch,daemon=True);monitor.start()
            http=DirectHTTP();deadline=time.monotonic()+80
            while True:
                require(not abort and job.alive(),"owned llama.cpp server unavailable")
                try:
                    if http.object("/health").get("status")=="ok":break
                except Exception:pass
                require(time.monotonic()<deadline,"startup deadline");time.sleep(.4)
            identity=listener(exe,pid);require(identity["exe_sha256"]==evidence["exe_sha256"],"executable identity mismatch")
            catalog=http.object("/v1/models").get("data")
            require(isinstance(catalog,list) and len(catalog)==1 and catalog[0].get("id")==LOCAL[SLOT],"model alias not verified")
            self.evidence();require(not abort and job.alive() and listener(exe,pid)==identity,"runtime changed before dispatch")
            require(windows_ram_mib()>=2560 and gpu_free()>=256,"emergency reserve unmet")
            receipt["identity"]=identity;receipt["stage"]="DISPATCHING";receipt["dispatch_started"]=True;save()
            t=time.monotonic();raw=http.request("/v1/chat/completions",body,timeout=90)
            result=public_reply(SLOT,raw);receipt["result"]=result;receipt["request_elapsed_s"]=round(time.monotonic()-t,3)
            (run/"response.json").write_bytes(raw);receipt["response_sha256"]=sha(run/"response.json")
            require(not abort and job.alive() and listener(exe,pid)==identity,"runtime drift after response")
            receipt["stage"]="RETURNED_PENDING_CLEANUP";save()
        except Exception as e:err=type(e).__name__;receipt["failure"]=err
        finally:
            stop.set()
            if monitor:monitor.join(timeout=20)
            if monitor and monitor.is_alive():abort.append("monitor termination unverified")
            if job:
                try:receipt["job_cleanup"]=job.close()
                except Exception as e:receipt["job_cleanup"]={"verified":False,"error":type(e).__name__}
            else:receipt["job_cleanup"]={"verified":True,"not_started":True}
            try:check_port();port_free=True
            except Exception:port_free=False
            receipt["cleanup"]="VERIFIED" if receipt["job_cleanup"]["verified"] and port_free and not (monitor and monitor.is_alive()) else "UNVERIFIED"
            receipt["samples"]=samples;receipt["monitor_abort"]=abort;receipt["owned_pids_observed"]=sorted(owned);receipt["ended"]=NOW()
            if samples:
                receipt["min_ram_mib"]=min(s["ram_mib"] for s in samples);receipt["min_vram_mib"]=min(s["vram_mib"] for s in samples)
            ok=err is None and not abort and receipt["cleanup"]=="VERIFIED" and result is not None and bool(samples)
            receipt["stage"]="RETURNED_AND_CLEANED" if ok else "FAILED_OR_UNCERTAIN"
            receipt["unloaded_by_owned_process_exit"]=receipt["cleanup"]=="VERIFIED" and job is not None
            try:save()
            except Exception as e:raise UnknownOutcome("Direct receipt persistence failed; no automatic retry.") from e
        if not ok:
            if receipt["dispatch_started"] or receipt["cleanup"]!="VERIFIED":raise UnknownOutcome("Direct inference/cleanup uncertain; no automatic retry. Receipt: "+run.name)
            raise GateError("Direct Qwen blocked before inference. Receipt: "+run.name)
        return result
