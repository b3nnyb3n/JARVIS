"""Immutable authorization consumption in the existing Store, not another lifecycle."""
import json,re
from pathlib import Path
from datetime import datetime
from .state import require,fingerprint,canon
from .resume import ident,timestamp,text
from .intelligence import PREFIX as PREPARED,check_record
from .tasks import PREFIX as TASK,check_task,head
from .work_coordination import PREFIX as LINKS,check_link

PREFIX='project:one_shot:v1:'
PLAN_FIELDS={'schema','release','manifest_sha256','state','state_identity','preparation_id','preparation_binding','session','project_id','task_id','task_head','task_link_id','task_link_binding','body','body_sha256','runtime','providers','native_operations','account_attempt_ceiling','paid_attempt_ceiling','capture','voice','specialist_dispatch','private_sources','fallback','automatic_retry','attempts'}

def digest(value):require(isinstance(value,str) and re.fullmatch('[a-f0-9]{64}',value),'one-shot digest invalid')

def check_plan(p):
    require(isinstance(p,dict),'unsupported one-shot plan')
    llama7=p.get('schema')=='jarvis.one-shot-plan/6'
    qwen4=p.get('schema')=='jarvis.one-shot-plan/5'
    local=p.get('schema') in ('jarvis.one-shot-plan/2','jarvis.one-shot-plan/4') or qwen4 or llama7
    google=p.get('schema')=='jarvis.one-shot-plan/3'
    api=google and p.get('providers')==['public-gemini-api']
    extra={'local_profile','local_registration_sha256'} if qwen4 or llama7 else {'local_resources','local_registration_sha256','review_low_resource_risk'} if local else set()
    if p.get('schema')=='jarvis.one-shot-plan/4' or qwen4 or llama7:
        extra.add('dispatch_admission_seconds');require(p.get('dispatch_admission_seconds')==300,'unsupported local dispatch budget')
    if google:extra.add('api_usage_approval_required');require(p.get('api_usage_approval_required') is api,'API usage gate changed')
    require(set(p)==PLAN_FIELDS|extra and p['schema'] in ('jarvis.one-shot-plan/1','jarvis.one-shot-plan/2','jarvis.one-shot-plan/3','jarvis.one-shot-plan/4','jarvis.one-shot-plan/5','jarvis.one-shot-plan/6'),'unsupported one-shot plan')
    for key in ('preparation_id','session','project_id','task_id','task_link_id'):ident(p[key])
    for key in ('manifest_sha256','preparation_binding','task_head','task_link_binding','body_sha256'):digest(p[key])
    for key in ('release','state'):require(isinstance(p[key],str) and Path(p[key]).is_absolute(),'absolute one-shot path required')
    require(isinstance(p['state_identity'],list) and len(p['state_identity'])==2 and all(type(x) is int and x>=0 for x in p['state_identity']) and p['state_identity'][1]>0,'physical Store identity required')
    require(p['providers']==(['public-llama7'] if llama7 else ['public-qwen4'] if qwen4 else ['public-qwen27'] if local else ['public-gemini-api'] if api else ['public-gemini'] if google else ['public-codex']) and p['native_operations']==[],'single exact route only')
    for key,n in (('account_attempt_ceiling',0 if local or api else 1),('paid_attempt_ceiling',1 if api else 0),('attempts',1)):
        require(type(p[key]) is int and p[key]==n,'one-shot attempt limit changed')
    for key in ('capture','voice','specialist_dispatch','private_sources','fallback','automatic_retry'):require(p[key] is False,'one-shot scope expanded')
    r=p['runtime'];require(isinstance(r,dict) and set(r)=={'adapter','executable','sha256','model','auth','reasoning'},'runtime identity fields')
    if llama7:
        from .llama7_one_shot import profile,EVIDENCE
        from .multi import LOCAL,expected_body
        require(p['local_registration_sha256']==EVIDENCE and canon(p['local_profile'])==canon(profile()),'Llama7 registration or profile changed')
        require(r['adapter']=='jarvis.llama7_one_shot.BoundLlama7' and r['auth']=='local-public-only' and r['reasoning']=='disabled' and r['model']==LOCAL['public-llama7'],'unsupported Llama7 identity')
        expected_body('public-llama7',p['body'])
    elif qwen4:
        from .qwen4_one_shot import profile,EVIDENCE
        from .multi import LOCAL,expected_body
        require(p['local_registration_sha256']==EVIDENCE and canon(p['local_profile'])==canon(profile()),'Qwen4 registration or profile changed')
        require(r['adapter']=='jarvis.qwen4_one_shot.BoundQwen4' and r['auth']=='local-public-only' and r['reasoning']=='disabled' and r['model']==LOCAL['public-qwen4'],'unsupported Qwen4 identity')
        expected_body('public-qwen4',p['body'])
    elif local:
        from .local_resources import validate
        validate(p['local_resources']);digest(p['local_registration_sha256'])
        require(type(p['review_low_resource_risk']) is bool,'resource risk review must be explicit boolean')
        require(r['adapter']=='jarvis.qwen27_runtime.DirectQwen27' and r['auth']=='local-public-only' and r['reasoning']=='disabled','unsupported local identity')
    elif google:
        require(r['adapter']==('jarvis.google_sdk.GoogleSDK' if api else 'jarvis.account_runtime.AccountRuntime') and r['auth']==('explicit-api-usage' if api else 'google-included-only') and r['reasoning']==('disabled' if api else 'medium'),'unsupported Google runtime identity')
    else:
        require(r['adapter']=='jarvis.account_runtime.AccountRuntime' and r['auth']=='chatgpt-included-only' and r['reasoning']=='low','unsupported account identity')
    require(isinstance(r['executable'],str) and Path(r['executable']).is_absolute(),'runtime executable path');digest(r['sha256']);text(r['model'],160)
    require(isinstance(p['body'],dict) and p['body_sha256']==fingerprint(p['body']),'exact body digest changed')
    return p

def targets(db,preparation,task):
    row=db.execute('SELECT value FROM settings WHERE key=?',(PREPARED+preparation,)).fetchone();require(row is not None,'prepared request missing')
    p=check_record(json.loads(row[0]),db)
    row=db.execute('SELECT value FROM settings WHERE key=?',(TASK+task,)).fetchone();require(row is not None,'task missing')
    t=check_task(json.loads(row[0]));require(t['project_id']==p['project_id'],'task/project mismatch')
    matches=[]
    for row in db.execute("SELECT value FROM settings WHERE key GLOB ? AND json_extract(value,'$.task_id')=? AND json_extract(value,'$.preparation_id')=?",(LINKS+'*',task,preparation)):
        matches.append(check_link(db,json.loads(row[0])))
    require(len(matches)==1,'exact retained task/preparation link required')
    return p,t,matches[0]

def match_targets(db,p,*,current):
    d,t,l=targets(db,p['preparation_id'],p['task_id'])
    require(d['slot']==p['providers'][0] and d['binding']==p['preparation_binding'] and d['session']==p['session'] and d['project_id']==p['project_id'] and d['body']==p['body'] and d['wire_sha256']==p['body_sha256'],'prepared identity or payload changed')
    require(l['id']==p['task_link_id'] and l['binding']==p['task_link_binding'] and l['task_head']==p['task_head'],'task association changed')
    if current:require(head(t)==p['task_head'],'task decision changed; do not execute')

def check_approval(a,p,role):
    extra={'currency','cost_limit_microusd','request_upper_bound_microusd','cost_basis_reference'} if role=='api_usage' else set()
    require(isinstance(a,dict) and set(a)=={'schema','role','plan_sha256','decision','reference','issued_at','expires_at'}|extra and a['schema']=='jarvis.one-shot-approval/1','unsupported one-shot approval')
    if extra:
        require(p['providers']==['public-gemini-api'] and a['currency']=='USD','API usage route/currency mismatch')
        require(all(type(a[k]) is int and 0<=a[k]<=10**12 for k in ('cost_limit_microusd','request_upper_bound_microusd')) and a['request_upper_bound_microusd']<=a['cost_limit_microusd'],'reviewed per-request cost bound exceeds permitted limit')
        text(a['cost_basis_reference'],2000)
    require(a['role']==role and a['decision']=='approved' and a['plan_sha256']==fingerprint(p),'approval does not bind exact plan/role')
    text(a['reference'],2000);timestamp(a['issued_at']);timestamp(a['expires_at'])
    start=datetime.fromisoformat(a['issued_at']).timestamp();end=datetime.fromisoformat(a['expires_at']).timestamp()
    require(0<end-start<=3600,'one-shot approval window exceeds one hour')
    return start,end

def validate_attempts(db):
    count=0
    for key,value in db.execute("SELECT key,value FROM settings WHERE key GLOB 'project:one_shot:*'"):
        a=json.loads(value)
        extra={'api_usage'} if a.get('schema')=='jarvis.one-shot-consumption/2' else set()
        require(key.startswith(PREFIX) and isinstance(a,dict) and set(a)=={'schema','plan','user','architecture','consumed_at','status','binding'}|extra and a['schema'] in ('jarvis.one-shot-consumption/1','jarvis.one-shot-consumption/2'),'unsupported one-shot consumption')
        p=check_plan(a['plan']);require(key==PREFIX+p['preparation_id'] and a['status']=='consumed_no_replay','consumption identity changed')
        require(bool(extra)==(p['providers']==['public-gemini-api']),'API usage evidence absent or unrelated')
        if extra:check_approval(a['api_usage'],p,'api_usage')
        timestamp(a['consumed_at']);check_approval(a['user'],p,'user');check_approval(a['architecture'],p,'architecture')
        require(a['binding']==fingerprint({k:v for k,v in a.items() if k!='binding'}),'consumption binding changed')
        match_targets(db,p,current=False);count+=1
    require(count<=1000,'one-shot consumption capacity')
