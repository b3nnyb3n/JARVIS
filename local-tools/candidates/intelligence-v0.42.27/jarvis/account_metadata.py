"""Bounded account metadata with ownership of CLI background helpers."""
import json
import pathlib
import sys
import tempfile
import time
from .state import require, GateError
from .managed_job import OwnedJob

def checked_metadata(slot):
    from .account_runtime import env
    with tempfile.TemporaryDirectory(prefix='jarvis-owned-account-metadata-') as folder:
        work=pathlib.Path(folder);out=work/'result.json';log=work/'metadata.log'
        release=pathlib.Path(__file__).resolve().parents[1]
        bootstrap='import sys;sys.path.insert(0,'+repr(str(release))+');from jarvis.account_metadata import worker;worker()'
        job=OwnedJob(2048)
        try:
            job.start(pathlib.Path(sys.executable),['-I','-B','-c',bootstrap,slot,str(out)],work,env(),log)
            deadline=time.monotonic()+45
            while job.alive() and time.monotonic()<deadline:
                require(log.stat().st_size<=131072,'Account metadata output exceeded bound')
                time.sleep(.08)
        finally:
            cleanup=job.close()
        require(cleanup.get('verified') is True,'Account metadata cleanup not verified')
        require(out.is_file() and out.stat().st_size<=65536,'Account metadata unavailable or timed out; nothing sent')
        data=json.loads(out.read_text(encoding='utf-8'))
        require(data.get('slot')==slot,'Account metadata identity mismatch')
        require('error' not in data,data.get('error','Account metadata failed'))
        require(isinstance(data.get('metadata'),dict),'Account metadata malformed')
        return data['metadata']

def worker():
    from .account_runtime import executable, metadata_codex, metadata_google, is_codex, ACCOUNT
    slot,out=sys.argv[1:];result={'slot':slot}
    try:
        exe=executable(slot)
        result['metadata']=metadata_codex(exe,pathlib.Path.cwd(),ACCOUNT[slot][1]) if is_codex(slot) else metadata_google(exe,pathlib.Path.cwd())
    except Exception as exc:
        result['error']=str(exc)[:300] if isinstance(exc,GateError) else 'Account metadata failed: '+type(exc).__name__
    pathlib.Path(out).write_text(json.dumps(result),encoding='utf-8')
