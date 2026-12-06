"""Current-owner projections and bounded filesystem metadata; no live probes."""
import stat,os
from pathlib import Path
import time
from .state import require
from .state_paths import directory,regular
from .review_recovery import review_store
from .local_inventory import inventory

FOLDERS=('snapshots','recoveries','operator-handoffs','account-runs','google-sdk-runs','managed-qwen27-runs')

def workspace_summary(store):
    report=inventory(store)
    states=report['request_states']
    return dict(schema='jarvis.workspace-readiness/1',database_allocated_bytes=report['database_allocated_bytes'],
        tables=report['tables'],categories=report['categories'],request_states=states,
        unresolved_requests=sum(states.get(k,0) for k in ('pending','running','cancel_requested','unknown')),
        scoped_operation_states=report['scoped_states'],unresolved_scoped_operations=sum(report['scoped_states'].get(k,0) for k in ('pending','running','cancel_requested','unknown')),
        retention='preserve-only; plaintext; no automatic expiry or erasure',
        recovery='Explicit paired snapshot verification and new-copy restore; no store switch or replay',
        native_voice='durable exact authority/consumption/receipt software connected; actual device/runtime qualification and activation held',
        vision='selected public PNG and human-reviewed description supported; model vision/capture held',
        remote='offline identity/session/single-use/revocation contract connected; verifier/transport/exposure NOT qualified; default denied',
        remote_requirements=['Authenticated participant bound to exact session and action',
                             'Exact local approval, expiry, revocation and single-use admission',
                             'Metadata minimisation, no arbitrary files, prompts or commands',
                             'Approved transport/origin and replay handling before exposure'],
        holds=['27B unloaded','No new live provider/native/device/private/remote operation','E03 unknown reconciliation remains deferred'],
        scope='Current owned Store only. No source read, provider/device probe, authentication or permission granted')

def copy_inventory(release,current,*,limit=256,seconds=.5):
    """Metadata only, at most two levels in fixed current-workspace directories.

    Never follow aliases or inspect file contents. Incomplete and rejected entries
    stay explicit; counts do not establish an integrity-verified backup census.
    """
    require(type(limit) is int and 1<=limit<=256 and type(seconds) in (int,float) and 0<seconds<=.5,'Copy observation bounds exceeded')
    current=review_store(release,current);end=time.monotonic()+seconds;count=0;groups={}
    for name in FOLDERS:
        folder=current.parent/name;g=dict(files=0,bytes=0,rejected_entries=0,complete=True,exists=False);groups[name]=g
        try:folder.lstat()
        except FileNotFoundError:continue
        except OSError:g.update(rejected_entries=1,complete=False);continue
        try:directory(folder)
        except Exception:g.update(rejected_entries=1,complete=False);continue
        g['exists']=True;queue=[(folder,0)]
        while queue:
            parent,depth=queue.pop()
            try:
                with os.scandir(parent) as entries:
                    for entry in entries:
                        if count>=limit or time.monotonic()>=end:g['complete']=False;queue=[];break
                        count+=1;p=Path(entry.path)
                        try:
                            s=p.lstat()
                            if stat.S_ISDIR(s.st_mode):
                                directory(p)
                                if depth<1:queue.append((p,depth+1))
                                else:g['complete']=False
                            else:
                                regular(p);g['files']+=1;g['bytes']+=s.st_size
                        except (OSError,ValueError,RuntimeError):g['rejected_entries']+=1;g['complete']=False
            except OSError:g['complete']=False
    return dict(schema='jarvis.current-copy-metadata/1',groups=groups,entries_observed=count,
                complete=all(g['complete'] for g in groups.values()),physical_copy_total='unknown',
                integrity='Not checked; partial files are not verified backups',
                scope='Fixed application-owned current workspace folders only; no contents, other releases or external copies read')
