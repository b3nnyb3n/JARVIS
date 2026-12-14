'use strict';
const {isDeepStrictEqual:equal}=require('node:util');
const uint=x=>Number.isSafeInteger(x)&&x>=0;
function check(ok,label){if(!ok)throw Error('normal evidence: '+label);}
const exclusive='resumed=true top=true focus=true multi=false pip=false';
function resourceRows(end,rec){
  const rows=end.resource_samples, events=end.lifecycle;
  check(Array.isArray(events)&&events.length>=1&&events.length<=256&&events[0].event==='admission','missing admission lifecycle');
  let lastEvent=0;
  for(const [i,e] of events.entries()){
    check((i===0||['resume','window','top','multiwindow','picture-in-picture'].includes(e.event))&&e.value===exclusive&&
      uint(e.elapsed_ns)&&e.elapsed_ns>=lastEvent&&uint(e.utc_ms)&&e.utc_ms>0,'hold or unknown lifecycle');lastEvent=e.elapsed_ns;
  }
  check(Array.isArray(rows)&&rows.length>0&&rows.length<=720&&end.sample_count===rows.length&&end.valid_samples===rows.length&&
    end.invalid_samples===0&&end.unavailable_samples===0&&end.not_collected_at_gate===0&&end.sample_start_intervals===rows.length-1&&
    end.coverage_scope==='sample attempts; gaps between attempts unobserved','sample coverage');
  const scopes=new Set();let previous=null,maxGap=null,maxPss=0,maxThermal=0,minRam=Infinity,minFree=Infinity;
  for(const x of rows){
    const g=x.generation,i=x.ordinal,phase=x.phase;
    const phaseOK=phase==='prepare'?g===0&&i===0:phase==='initialize'||phase==='ready'?(g===1||g===2)&&i===0:
      ['job','run-preparation','run','read','release'].includes(phase)&&(g===1||g===2)&&uint(i)&&i>0&&i<=g;
    check(phaseOK&&x.job===(i===0?'':rec['g'+g+'-j'+i+'-job'].value.job),'sample job binding');
    check([x.utc_ms,x.phase_start_ns,x.sample_start_ns,x.sample_end_ns,x.sample_ns].every(uint)&&x.utc_ms>0&&
      x.phase_start_ns<=x.sample_start_ns&&x.sample_end_ns>=x.sample_start_ns&&x.sample_end_ns-x.sample_start_ns===x.sample_ns&&
      (!previous||x.sample_start_ns>=previous.sample_end_ns),'sample clock');
    const elapsed=x.sample_end_ns-x.phase_start_ns;
    check((phase!=='initialize'||elapsed<120e9)&&(!['run-preparation','run'].includes(phase)||elapsed<30e9)&&
      x.sample_end_ns-rows[0].phase_start_ns<600e9,'sample deadline');
    check([x.pss_kib,x.thermal,x.avail_ram_bytes,x.free_bytes].every(uint)&&x.coverage==='VALID'&&x.low_memory===false&&
      x.pss_kib>0&&x.pss_kib<524288&&x.thermal<=1&&x.avail_ram_bytes>=536870912&&x.free_bytes>=134217728,'resource gate');
    if(previous)maxGap=Math.max(maxGap||0,x.sample_start_ns-previous.sample_start_ns);
    previous=x;maxPss=Math.max(maxPss,x.pss_kib);maxThermal=Math.max(maxThermal,x.thermal);
    minRam=Math.min(minRam,x.avail_ram_bytes);minFree=Math.min(minFree,x.free_bytes);scopes.add([phase,g,i].join('/'));
  }
  check(rows[0].phase==='prepare'&&rows.at(-1).phase==='release'&&rows.at(-1).generation===2&&end.max_gap_ns===maxGap&&
    end.max_pss_kib===maxPss&&end.max_thermal===maxThermal&&end.min_available_ram_bytes===minRam&&end.min_free_bytes===minFree,'sample extent or extrema');
  for(const g of [1,2]){
    check(scopes.has('initialize/'+g+'/0'),'missing initialization sample');
    for(let j=1;j<=g;j++)for(const p of ['job','run-preparation','run','read'])check(scopes.has([p,g,j].join('/')),'missing '+p+' gate');
  }
}
function verify(rec,r){
  const v=k=>rec[k].value, libs=v('identity').libraries, expected=Object.entries(r.libraries);
  check(Array.isArray(libs)&&libs.length===expected.length&&expected.every(([n,h])=>libs.some(l=>l.name===n&&l.sha256===h)),'fixed library identities');
  check(v('identity').signature==='fixed model, signature index 0','fixed signature');
  for(const g of [1,2]){
    const b='g'+g,init=v(b+'-init'),n=init.native,rel=v(b+'-release');
    check(v(b+'-create').backend===(g===1?'CPU':'NPU')&&uint(init.duration_ns)&&init.duration_ns<120e9&&init.cache_state==='UNOBSERVED'&&
      typeof n.signature==='string','initialization');
    if(g===2){
      check(Array.isArray(n.dispatch)&&n.dispatch.length===1&&typeof n.dispatch[0]==='string'&&
        /^\/data\/app\/(?:~~[A-Za-z0-9_=-]+\/)?local\.jarvis\.npuharness-[A-Za-z0-9_=-]+\/lib\/arm64\/libLiteRtDispatch_MediaTek\.so$/.test(n.dispatch[0]),'loaded dispatcher path');
      check(Array.isArray(n.metrics)&&n.metrics.length>=1&&n.metrics.length<=16&&uint(n.graph_nodes),'delegation metrics');
      let nodes=0,partitions=0,other=0;
      for(const m of n.metrics){
        check(typeof m.name==='string'&&[m.hardware,m.nodes,m.partitions].every(uint)&&m.nodes<=n.graph_nodes&&m.partitions<=n.graph_nodes,'accelerator metric');
        if(m.hardware===4){nodes+=m.nodes;partitions+=m.partitions;}else other+=m.nodes;
      }
      check(nodes===n.npu_nodes&&partitions===n.partitions&&other===0&&n.other_nodes===other,'delegation totals');
    }
    check(uint(rel.duration_ns)&&rel.start_record_confirmed_in_writer===true&&rel.return_observed===true&&rel.receipt_confirmed_in_writer===null&&
      rel.physical_deallocation==='UNKNOWN'&&rel.process_exit==='UNKNOWN','release observation');
    for(let i=1;i<=g;i++){
      const slot=b+'-j'+i,o=v(slot+'-output'),t=o.native;
      check(v(slot+'-admit').invocation_observed===false&&o.initialization===(i===1?'first_use':'retained')&&(g!==1||o.comparison===null),'job admission and reuse');
      check(['called','returned','unlocked','read_started','read_finished','finite_output_copied'].every(k=>t[k]===true)&&
        ['input_lock_code','input_unlock_code','output_lock_code','output_unlock_code','run_status_code'].every(k=>t[k]===0)&&
        typeof t.prior_event_cleared==='boolean'&&(i>1||!t.prior_event_cleared)&&t.quarantined===false&&t.operation_completion==='SYNCHRONOUS_SUCCESS'&&
        uint(t.run_ns)&&t.run_ns<30e9&&uint(t.read_ns),'native return and read');
    }
  }
  const end=v('final'),last=end.last_release_observation,rel=v('g2-release');
  const expectedRelease={...rel,kind:'release_observation',receipt_confirmed_in_writer:true,receipt_sha256:rec['g2-release'].sha256};
  check(equal(last,expectedRelease)&&end.error===''&&end.physical_silicon==='UNOBSERVED'&&end.energy==='UNMEASURED'&&end.process_exit==='UNKNOWN','terminal observation');
  resourceRows(end,rec);
}
module.exports={verify};
