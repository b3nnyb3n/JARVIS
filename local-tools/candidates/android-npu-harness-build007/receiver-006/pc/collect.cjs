'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const v=require('./evidence.cjs'),r=require('../RELEASE.json');
const pub=()=>crypto.createPublicKey({key:fs.readFileSync(path.join(__dirname,'authority.spki')),type:'spki',format:'der'});
function classify(raw,release,g){
  const row={raw_sha256:v.sha(raw),examined_for:g?.hash||null};
  try{
    // The tablet preserves the signed failure from the preceding in-place version.
    // Only those exact archived bytes can be classified as historical.
    if(release.previous_failure && row.raw_sha256===release.previous_failure.sha256){
      const prior=v.packet(raw,release.previous_failure);
      v.requireThat(prior.h.phase==='failure'&&prior.h.device_key_sha256===release.maintenance_key&&
        prior.h.grant===''&&prior.h.session===''&&v.keys.slice(1).every(k=>prior.rec[k].publication==='ABSENT'),
        'previous diagnostic identity');
      return {...row,phase:'failure',classification:'HISTORICAL_PRE_ADMISSION_FAILURE'};
    }
    const p=v.packet(raw,release),{h,rec}=p;
    row.phase=h.phase;row.snapshot=h.snapshot;
    if(!g){
      if(h.phase==='preflight')return {...row,classification:'PREFLIGHT',preflight:v.preflight(p,release)};
      return {...row,classification:'SIGNED_UNENROLLED_DIAGNOSTIC'};
    }
    if(h.phase==='preflight'){
      const pf=v.preflight(p,release);
      return {...row,classification:pf.preflight===g.preflight&&pf.key===g.key&&pf.challenge===g.challenge?'BOUND_PREFLIGHT':'UNRELATED_SIGNED'};
    }
    if(h.device_key_sha256!==g.key||h.challenge!==g.challenge||h.preflight_sha256!==g.preflight||!v.profile(rec.device.value,release))
      return {...row,classification:'UNRELATED_SIGNED'};
    if(h.phase==='failure'&&h.grant===''&&h.session===''&&h.grant_sha256===''&&v.keys.slice(1).every(k=>rec[k].publication==='ABSENT'))
      return {...row,classification:'BOUND_PRE_ADMISSION_DIAGNOSTIC'};
    if(h.phase==='recovery')return {...row,classification:'RECOVERED_UNCONFIRMED'};
    if(h.grant!==g.id||h.grant_sha256!==g.hash||!v.uuid(h.session))return {...row,classification:'UNBOUND_DIAGNOSTIC'};
    row.session=h.session;
    const result=v.result(p,release,g);
    const confirmed=(k,kind)=>rec[k].publication==='CONFIRMED_IN_THIS_WRITER'&&rec[k].value?.kind===kind;
    row.admitted=confirmed('session','one_use_session_admission');
    if(result.outcome==='VERIFIED_APP_REPORTED_NORMAL_PILOT')
      return {...row,classification:'VERIFIED_NORMAL',receipt:rec.final.sha256,result};
    if(h.phase==='failure'&&row.admitted&&confirmed('final','session_end')&&rec.final.value.verdict==='WITHHELD')
      return {...row,classification:'CONFIRMED_ADMITTED_FAILURE',receipt:rec.final.sha256,reason:rec.final.value.stop_reason||rec.final.value.error||'WITHHELD'};
    return {...row,classification:'INCOMPLETE',unconfirmed:result.unconfirmed};
  }catch(err){return {...row,classification:'RAW_PRESERVED_INVALID',reason:err.message};}
}
function reconcile(rows,g,ended){
  const relevant=rows.filter(row=>row.examined_for===g.hash);
  const terminal=relevant.filter(row=>['VERIFIED_NORMAL','CONFIRMED_ADMITTED_FAILURE'].includes(row.classification));
  const sessions=new Set(relevant.filter(row=>row.admitted).map(row=>row.session));
  const distinct=new Set(terminal.map(row=>[row.session,row.classification,row.receipt].join('/')));
  const issues=relevant.filter(row=>!['VERIFIED_NORMAL','BOUND_PREFLIGHT'].includes(row.classification)).map(row=>({raw_sha256:row.raw_sha256,classification:row.classification}));
  const summary={grant:g.id,grant_sha256:g.hash,examined:relevant.length,issues};
  if(distinct.size>1||sessions.size>1)return {...summary,outcome:'CONFLICT_UNCONFIRMED'};
  if(terminal.length){
    const record=terminal[0];
    return {...summary,outcome:record.classification==='VERIFIED_NORMAL'?'VERIFIED_APP_REPORTED_NORMAL_PILOT':'CONFIRMED_ADMITTED_FAILURE',session:record.session,receipt_sha256:record.receipt,result:record.result,reason:record.reason};
  }
  return {...summary,outcome:ended?'INCOMPLETE_OR_UNKNOWN':'AWAITING_TERMINAL'};
}
function main([mode,file,grant,ended]){
  const g=grant?v.grantInfo(v.bytes(grant,4096),pub(),r):null;
  if(mode==='classify')return classify(v.bytes(file,v.budget),r,g);
  if(mode==='reconcile'&&g){
    const rows=fs.readdirSync(file).filter(n=>n.endsWith('.classification.json')).map(n=>JSON.parse(v.bytes(path.join(file,n),65536)));
    return reconcile(rows,g,ended==='ended');
  }
  throw Error('expected classify or reconcile with original grant');
}
if(require.main===module){try{console.log(JSON.stringify(main(process.argv.slice(2))));}catch(err){console.error(err.message);process.exitCode=2;}}
module.exports={classify,reconcile};
