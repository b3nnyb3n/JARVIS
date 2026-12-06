"""Opt-in, bounded private HTTPS host for a newly isolated public workspace.

Default CLI action only reviews the exact configuration. Activation requires a
separately authorised exact plan hash; this program is not an authority grant.
No service, startup item, tunnel, firewall rule or provider is configured here.
"""
import argparse, hashlib, ipaddress, json, threading, time
from pathlib import Path
from .state import Store, require, canon, fingerprint
from .state_paths import directory, database, absolute, VerifiedFile
from .projects import Projects
from .mobile_auth import DeviceAuthority
from .mobile_application import NativeApplication
from .mobile_transport import OwnerGateway, ASGIApplication, object_body


def plan(path,release):
    release=directory(release)
    with VerifiedFile(path) as record:
        wire=record.stream.read(32769);record.check()
    d=object_body(wire)
    require(set(d)=={'schema','release','workspace','project_title','principal','device_label','bind','port','host','certificate','key','duration_seconds','live_effects'},'Unsupported connection configuration')
    require(d['schema']=='jarvis.private-connection-plan/1' and absolute(d['release'])==release and d['live_effects'] is False,'Connection release/scope mismatch')
    state=absolute(d['workspace'])
    require(state.name=='conversation.sqlite3' and state.parent.is_relative_to(release/'review-sandboxes') and state.parent!=release/'review-sandboxes','New isolated public workspace required')
    address=ipaddress.ip_address(d['bind'])
    require(address in ipaddress.ip_network('100.64.0.0/10') if address.version==4 else address in ipaddress.ip_network('fd7a:115c:a1e0::/48'),'Bind only the explicitly selected Tailscale interface')
    require(type(d['port']) is int and 1024<=d['port']<=65535 and isinstance(d['host'],str) and d['host'].endswith('.ts.net') and '/' not in d['host'] and ':' not in d['host'],'Private TLS endpoint required')
    require(type(d['duration_seconds']) is int and 60<=d['duration_seconds']<=3600,'Host lifetime bound')
    for key in ('project_title','principal','device_label'):require(isinstance(d[key],str) and 1<=len(d[key].encode())<=100,'Setup text bound')
    for key in ('certificate','key'):absolute(d[key])
    return d,hashlib.sha256(wire).hexdigest()


def open_workspace(d):
    """First opening must create a new database; reopening binds its physical ID.

    Never adopt another review, canonical, imported or historical user Store.
    """
    release=directory(d['release']);path=absolute(d['workspace'])
    require(d.get('live_effects') is False and path.name=='conversation.sqlite3' and path.parent.is_relative_to(release/'review-sandboxes') and path.parent!=release/'review-sandboxes','Isolated public workspace scope required before opening')
    directory(path.parent,create=True)
    marker=path.parent/'native-workspace.json'
    existing=database(path,missing=True)
    if existing is not None:
        with VerifiedFile(marker) as record:
            raw=record.stream.read(4097);record.check()
        saved=object_body(raw);stat=path.stat()
        require(set(saved)=={'schema','path','file_id','project','release','binding'} and saved['schema']=='jarvis.native-workspace/1','Workspace marker fields')
        require(saved['binding']==fingerprint({k:v for k,v in saved.items() if k!='binding'}) and saved['path']==str(path) and saved['file_id']==[stat.st_dev,stat.st_ino] and saved['release']==str(release),'Workspace physical identity changed; no adoption')
    else:
        require(not marker.exists(),'Workspace marker exists without database')
        require(not any(path.parent.iterdir()),'New workspace directory must be empty')
    store=Store(path)
    try:
        if existing is None:
            project=Projects(store).create(d['project_title'])['id'];stat=path.stat()
            saved=dict(schema='jarvis.native-workspace/1',path=str(path),file_id=[stat.st_dev,stat.st_ino],project=project,release=str(release))
            saved['binding']=fingerprint(saved)
            with VerifiedFile(marker,create=True,writable=True) as record:
                record.stream.write(canon(saved).encode());record.stream.flush();record.check()
        else:project=saved['project']
        require(Projects(store).get(project)['sources']==[],'Source registrations are outside this connection scope')
        require(len(Projects(store).list())==1,'Unexpected workspace project membership')
        return store,project
    except BaseException:store.close();raise


def serve(d,approved_hash):
    """Called only after the exact plan has its required operational approval."""
    import uvicorn
    require(uvicorn.__version__=='0.55.0','Pinned optional server runtime required')
    store,project=open_workspace(d);authority=DeviceAuthority(store)
    app=NativeApplication(store,d['release'],verify_identity=authority.verify)
    gateway=OwnerGateway(app,authority);host=d['host']+(':'+str(d['port']) if d['port']!=443 else '')
    server=uvicorn.Server(uvicorn.Config(ASGIApplication(gateway,host=host),host=d['bind'],port=d['port'],
        ssl_certfile=d['certificate'],ssl_keyfile=d['key'],proxy_headers=False,workers=1,reload=False,
        access_log=False,server_header=False,date_header=False,lifespan='off',ws='none',http='h11',
        limit_concurrency=32,limit_max_requests=2000,timeout_keep_alive=5,timeout_graceful_shutdown=5))
    worker=threading.Thread(target=server.run,name='jarvis-private-http',daemon=False)
    deadline=time.monotonic()+d['duration_seconds']
    try:
        worker.start();started=time.monotonic()
        while not server.started and worker.is_alive() and time.monotonic()-started<15:time.sleep(.02)
        require(server.started,'Private TLS host did not start')
        invitation=authority.invite(d['principal'],d['device_label'],(project,))
        # The code is displayed locally once, never written to receipts/log files.
        print('Private connection active for the approved bounded window. Model/native execution held.')
        print('Plan:',approved_hash,'\nProject:',project,'\nOne-use invitation (5 minutes):',invitation['invitation'],flush=True)
        while worker.is_alive() and time.monotonic()<deadline:
            gateway.drain(1);time.sleep(.02)
    except KeyboardInterrupt:pass
    finally:
        # Invalidate release authority first, then stop network intake and owner.
        authority.close();gateway.close();server.should_exit=True
        if worker.ident is not None:worker.join(timeout=10)
        app.close();store.close()
        require(not worker.is_alive(),'HTTP host did not stop; inspect the process before another start')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('configuration');parser.add_argument('--activate-exact-plan')
    args=parser.parse_args();release=Path(__file__).resolve().parents[1]
    d,digest=plan(Path(args.configuration),release)
    if args.activate_exact_plan is None:
        print(canon(dict(status='HELD_REVIEW_ONLY',plan_sha256=digest,configuration=d,notice='Obtain exact user/Architecture operational scope before activation. No listener or Store opened.')));return
    require(args.activate_exact_plan==digest,'Exact approved plan changed')
    serve(d,digest)

if __name__=='__main__':main()
