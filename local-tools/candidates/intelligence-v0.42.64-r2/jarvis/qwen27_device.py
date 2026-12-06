"""Exact, read-only NVIDIA visibility probe; no model argument or global change."""
import hashlib,re,subprocess
from datetime import datetime,timezone
from .state import require
OVERRIDES={'GGML_VK_VISIBLE_DEVICES':'0'}
EXPECTED='NVIDIA GeForce RTX 5070 Laptop GPU'
def parse_devices(output):
    # Installed CLI inventory is exactly this stdout header plus one device.
    # Diagnostics belong to stderr; any extra/partial/unknown stdout line fails.
    lines=[line.strip() for line in output.splitlines() if line.strip()]
    require(len(lines)==2 and lines[0]=='Available devices:','unexpected device inventory; no model load')
    row=re.fullmatch(r'(Vulkan\d+):\s*(.+?)\s*\((\d+) MiB,\s*(\d+) MiB free\)',lines[1])
    require(row is not None,'incomplete device record; no model load')
    name,label,total,free=row.groups()
    require(name=='Vulkan0' and label==EXPECTED,'NVIDIA-only device identity not confirmed; no model load')
    require(7000<=int(total)<=9000,'unexpected NVIDIA memory capacity; no model load')
    return dict(device=name,name=label,total_mib=int(total),free_mib=int(free))
def probe_nvidia(executable,base):
    allowed=('SYSTEMROOT','WINDIR','SYSTEMDRIVE','PATH','PATHEXT','COMSPEC','TEMP','TMP','USERPROFILE','APPDATA','LOCALAPPDATA','PROGRAMDATA','PROGRAMFILES','PROGRAMFILES(X86)','PROGRAMW6432')
    env={k:v for k,v in base.items() if k.upper() in allowed};env.update(OVERRIDES)
    args=[str(executable),'--offline','--list-devices']
    r=subprocess.run(args,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
    require(r.returncode==0,'NVIDIA device probe failed; no model load')
    output=r.stdout.decode('utf-8',errors='replace');device=parse_devices(output)
    return dict(observed_utc=datetime.now(timezone.utc).isoformat(),**device,environment_overrides=dict(OVERRIDES),command=args,output_sha256=hashlib.sha256(r.stdout+r.stderr).hexdigest(),model_loaded=False,scope='Device probe immediately before owned runtime startup; exact process environment only.')
