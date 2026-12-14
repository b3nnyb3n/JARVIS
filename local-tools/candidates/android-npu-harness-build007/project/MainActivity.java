package local.jarvis.npuharness;

import android.app.*;
import android.content.*;
import android.content.res.Configuration;
import android.os.*;
import android.system.Os;
import android.system.OsConstants;
import android.widget.*;
import org.json.*;
import java.io.*;
import java.nio.*;
import java.nio.file.NoSuchFileException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

/** Fixed, manually admitted, prospective pilot. All native calls belong to one worker. */
public final class MainActivity extends Activity {
    private static final String PLAN="retained-fixed-cpu1-npu2-v1";
    private static final long SEC=1_000_000_000L;
    private static final AtomicBoolean processClaim=new AtomicBoolean();
    private final Pilot pilot=new Pilot();
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private final ScheduledExecutorService sampler=Executors.newSingleThreadScheduledExecutor();
    private final ArrayList<JSONObject> observations=new ArrayList<>();
    private final Object metricsLock=new Object();
    private final ArrayList<JSONObject> lifecycle=new ArrayList<>();
    private String apk="",grant="",session="";
    private Journal journal;
    private JSONObject device,identity;
    private boolean resumed,top,focus;
    private volatile boolean active;
    private volatile long start;
    private volatile SampleScope scope=new SampleScope("idle",0,0,"",0);
    private int validSamples,invalidSamples,unavailableSamples,uncollectedSamples,sampleStarts;
    private JSONObject lastRelease;
    private long maxGap,lastSample,minRam=Long.MAX_VALUE,minSpace=Long.MAX_VALUE,maxPss,maxThermal=-1;
    private Exchange exchange;
    private String challenge="",keyHash="",preflightHash="";
    private volatile Grant readyGrant;
    private Grant approved;
    private byte[] issuer;
    private int sequence;
    private boolean approvalFailureReported;
    private TextView status;
    private Button begin,stop;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private native String initialize(long gen,String model,String libraries,boolean npu);
    private native String invoke(long gen,int job,byte[] input,float[] output);
    private native String release(long gen);

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        LinearLayout box=new LinearLayout(this);box.setOrientation(LinearLayout.VERTICAL);
        int pad=(int)(16*getResources().getDisplayMetrics().density);box.setPadding(pad,pad,pad,pad);
        ScrollView scroll=new ScrollView(this);scroll.addView(box);setContentView(scroll);
        label(box,"Detached NPU qualification • fixed synthetic pilot");
        status=label(box,"Waiting · checking this tablet and preparing the evidence folder.");
        status.setAccessibilityLiveRegion(android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE);
        begin=button(box,"Start approved pilot",this::request);begin.setMinHeight(72*pad/16);begin.setTextSize(22);begin.setEnabled(false);
        stop=button(box,"Stop further runs",()->{signal("OPERATOR_STOP");status.setText("Stopping further runs. Waiting for any active call to return.");});
        stop.setMinHeight(56*pad/16);stop.setEnabled(false);
        worker.execute(this::prepare);
    }
    private TextView label(LinearLayout box,String s){TextView v=new TextView(this);v.setText(s);v.setTextIsSelectable(true);box.addView(v);return v;}
    private Button button(LinearLayout box,String s,Runnable action){Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setOnClickListener(v->action.run());box.addView(b);return b;}
    private boolean exclusive(){return resumed&&top&&focus&&!isInMultiWindowMode()&&!isInPictureInPictureMode();}
    @Override protected void onResume(){super.onResume();resumed=true;visibility("resume");}
    @Override protected void onPause(){resumed=false;visibility("pause");super.onPause();}
    @Override public void onWindowFocusChanged(boolean f){super.onWindowFocusChanged(f);focus=f;visibility("window");}
    @Override public void onTopResumedActivityChanged(boolean t){super.onTopResumedActivityChanged(t);top=t;visibility("top");}
    @Override public void onMultiWindowModeChanged(boolean m,Configuration c){super.onMultiWindowModeChanged(m,c);visibility("multiwindow");}
    @Override public void onPictureInPictureModeChanged(boolean m,Configuration c){super.onPictureInPictureModeChanged(m,c);visibility("picture-in-picture");}
    @Override protected void onDestroy(){ui.removeCallbacksAndMessages(null);if(active)signal("ACTIVITY_DESTROYED");worker.shutdown();sampler.shutdown();super.onDestroy();}
    private synchronized void visibility(String kind){
        pilot.focus(exclusive());
        if(active)event(kind,"resumed="+resumed+" top="+top+" focus="+focus+" multi="+isInMultiWindowMode()+" pip="+isInPictureInPictureMode());
    }
    private synchronized void signal(String reason){pilot.hold(reason);event("hold",reason);}
    private synchronized void event(String kind,String value){
        try{if(lifecycle.size()<256)lifecycle.add(new JSONObject().put("elapsed_ns",now()).put("utc_ms",System.currentTimeMillis()).put("event",kind).put("value",value));
            else pilot.hold("LIFECYCLE_RECORD_BOUND");
        }catch(JSONException e){pilot.hold("EVENT_RECORD_FAILED");}
    }
    private static long now(){return SystemClock.elapsedRealtimeNanos();}
    private void show(String prefix,String message,boolean ready){
        runOnUiThread(()->{
            if(isDestroyed()||isFinishing()||active)return;
            String line=prefix+" · "+message;
            if(!line.contentEquals(status.getText()))status.setText(line);
            begin.setEnabled(ready);stop.setEnabled(false);
        });
    }
    private void checkPackage(String expected)throws Exception{
        android.content.pm.PackageInfo info=getPackageManager().getPackageInfo(getPackageName(),android.content.pm.PackageManager.GET_SIGNING_CERTIFICATES);
        android.content.pm.Signature[] signers=info.signingInfo.getApkContentsSigners();
        if(!"local.jarvis.npuharness".equals(getPackageName())||info.getLongVersionCode()!=4||
            !"0.2.3-harness".equals(info.versionName)||signers.length!=1||
            !Journal.digest(signers[0].toByteArray()).equals(ProbeConfig.SIGNER)||
            (getApplicationInfo().splitSourceDirs!=null&&getApplicationInfo().splitSourceDirs.length!=0)||
            !expected.equals(shaFile(new File(getApplicationInfo().sourceDir))))throw new IOException("installed identity mismatch");
    }
    private String snapshot(String phase)throws Exception{
        Map<String,String> meta=new LinkedHashMap<>();
        meta.put("apk",apk);meta.put("scope",ProbeConfig.SCOPE);meta.put("challenge",challenge);
        meta.put("device_key_sha256",keyHash);meta.put("preflight_sha256",preflightHash);
        meta.put("grant",grant);meta.put("grant_sha256",approved==null?"":approved.hash);meta.put("session",session);
        meta.put("sequence",Integer.toString(++sequence));meta.put("time_ms",Long.toString(System.currentTimeMillis()));
        return exchange.save(phase,meta,EvidencePack.collect(getFilesDir(),journal,device.toString().getBytes(StandardCharsets.UTF_8)));
    }
    private void prepare(){
        try{
            apk=shaFile(new File(getApplicationInfo().sourceDir));device=deviceFacts();
            journal=new Journal(getFilesDir(),apk,Exchange::syncDir);exchange=new Exchange(this);
            keyHash=Journal.digest(exchange.evidence.getPublic().getEncoded());issuer=readBounded(getAssets().open("operator-authority.spki"),1024);
            checkPackage(apk);
            boolean clean=EvidencePack.unused(getFilesDir());
            device.put("apk_sha256",apk).put("package",getPackageName()).put("version_code",4).put("signer_sha256",ProbeConfig.SIGNER)
                .put("matches_profile",matches(device)).put("unused_ledger",clean).put("grant_inbox_available",exchange.inbox!=null);
            challenge=exchange.challenge();
            exchange.replayExports();
            File prior=exchange.preflight();if(prior!=null)preflightHash=Exchange.digest(new FileInputStream(prior));
            if(!clean){
                // Recover attributable bindings only as claims inside the prior bytes. No effect is admitted.
                Journal.Evidence e=journal.inspect("session");
                if(e.original!=null)try{
                    JSONObject old=new JSONObject(new String(e.original,StandardCharsets.UTF_8));
                    if(apk.equals(old.optString("apk_sha256"))){session=old.optString("session");grant=old.optString("grant");}
                }catch(JSONException ignored){}
                snapshot("recovery");show("Held","Prior activity preserved. Evidence is available to the PC.",false);return;
            }
            if(!matches(device)||exchange.inbox==null){snapshot("failure");show("Held","Device or USB evidence exchange is unavailable.",false);return;}
            if(prior==null)preflightHash=snapshot("preflight");
            poll();
        }catch(Exception e){
            try{if(exchange!=null&&journal!=null&&device!=null)snapshot("failure");}catch(Exception ignored){}
            show("Held","Preflight could not be verified: "+e.getMessage(),false);
        }
    }
    private Grant currentGrant()throws Exception{
        byte[] bytes=exchange.grant();if(bytes==null)return null;
        Grant g=Grant.verify(bytes,issuer,apk,ProbeConfig.SCOPE,challenge,keyHash,preflightHash,System.currentTimeMillis()/1000);
        Grant.verifyWitness(Exchange.bounded(new File(exchange.inbox,"ready.jproof"),1024),issuer,g.hash);return g;
    }
    private void poll(){
        if(active||processClaim.get()||worker.isShutdown())return;
        try{
            Grant g=currentGrant();
            if(g==null){readyGrant=null;show("Waiting","The PC is preparing approval for this tablet.",false);}
            else if(!EvidencePack.unused(getFilesDir()))show("Held","Prior activity already used this pilot.",false);
            else {readyGrant=g;show("Ready","Press Start once. The PC collects the results.",true);}
         }catch(NoSuchFileException e){readyGrant=null;show("Waiting","The PC is finishing grant verification.",false);}
        catch(Exception e){
            readyGrant=null;
            if(!approvalFailureReported){approvalFailureReported=true;try{
                device.put("approval_check","INVALID_OR_UNREADABLE");snapshot("failure");
            }catch(Exception ignored){}}
            show("Held","Approval could not be verified.",false);
        }
        ui.postDelayed(()->{if(!isDestroyed()&&!isFinishing()&&!worker.isShutdown()&&!active&&!processClaim.get())worker.execute(this::poll);},1500);
    }
    private void request(){
        Grant selected=readyGrant;
        if(selected==null||!exclusive()||!processClaim.compareAndSet(false,true)){
            status.setText("Held · start requires the ready pilot in full screen.");return;
        }
        approved=selected;grant=approved.id;session=UUID.randomUUID().toString();active=true;start=now();setPhase("prepare");
        pilot.claim(true,true);visibility("admission");begin.setEnabled(false);stop.setEnabled(true);
        status.setText("Running · the PC collects the evidence.");worker.execute(this::execute);
    }
    private void verifyAtStart()throws Exception{
        checkPackage(apk);
        if(!matches(deviceFacts())||!EvidencePack.unused(getFilesDir())||!challenge.equals(exchange.challenge()))
            throw new IOException("profile, ledger or challenge changed");
        if(!Exchange.digest(new FileInputStream(exchange.preflight())).equals(preflightHash))throw new IOException("preflight changed");
        Grant current=currentGrant();
        if(current==null||approved==null||!approved.hash.equals(current.hash)||!grant.equals(current.id))
            throw new IOException("withdrawn, changed or expired approval");
        gate();
    }
    private void setPhase(String value){synchronized(metricsLock){
        scope=new SampleScope(value,now(),scope.generation,scope.job,scope.ordinal);
    }}
    private void changeScope(String phase,long gen,String job,int ordinal){synchronized(metricsLock){
        scope=new SampleScope(phase,now(),gen,job,ordinal);
    }}
    private boolean withinDeadline(SampleScope s,long instant){
        String reason=s.exceeded(start,instant);
        if(!reason.isEmpty()){signal(reason);return false;}
        return pilot.allowed();
    }
    private boolean sample(){synchronized(metricsLock){return collectSample();}}
    private boolean collectSample(){
        if(!active)return false;
        final SampleScope observed=scope;long t=now();
        if(!withinDeadline(observed,t)||observations.size()>=720){
            uncollectedSamples++;if(observations.size()>=720)signal("SAMPLE_BOUND");return false;
        }
        sampleStarts++;if(lastSample>0)maxGap=Math.max(maxGap,t-lastSample);lastSample=t;
        JSONObject row=new JSONObject();
        try{
            row.put("phase",observed.phase).put("generation",observed.generation).put("job",observed.job)
                .put("ordinal",observed.ordinal).put("phase_start_ns",observed.since).put("sample_start_ns",t)
                .put("utc_ms",System.currentTimeMillis());
            ActivityManager.MemoryInfo m=new ActivityManager.MemoryInfo();((ActivityManager)getSystemService(ACTIVITY_SERVICE)).getMemoryInfo(m);
            long p=Debug.getPss(),free=new StatFs(getFilesDir().getPath()).getAvailableBytes();
            int thermal=((PowerManager)getSystemService(POWER_SERVICE)).getCurrentThermalStatus();
            boolean valid=p>0&&thermal>=0&&free>=0&&m.availMem>=0;
            row.put("pss_kib",p).put("avail_ram_bytes",m.availMem).put("low_memory",m.lowMemory).put("thermal",thermal)
                .put("free_bytes",free).put("coverage",valid?"VALID":"INVALID");
            if(valid){
                validSamples++;maxPss=Math.max(maxPss,p);maxThermal=Math.max(maxThermal,thermal);
                minRam=Math.min(minRam,m.availMem);minSpace=Math.min(minSpace,free);
            }else invalidSamples++;
            if(p<=0||p>=512L*1024||thermal<0||thermal>PowerManager.THERMAL_STATUS_LIGHT||m.lowMemory||m.availMem<512L*1024*1024||free<128L*1024*1024)signal("RESOURCE_GATE");
        }catch(Exception e){
            unavailableSamples++;signal("SAMPLE_UNAVAILABLE");
            try{row.put("coverage","UNAVAILABLE").put("error",e.getClass().getSimpleName());}catch(JSONException ignored){}
        }
        long end=now();
        try{row.put("sample_end_ns",end).put("sample_ns",end-t);observations.add(row);}
        catch(JSONException e){signal("SAMPLE_RECORD_FAILED");}
        return withinDeadline(observed,now());
    }
    private void gate(){if(!sample())throw new IllegalStateException("held "+pilot.reason());}
    private JSONObject record(String kind)throws Exception{
        SampleScope current=scope;
        return new JSONObject().put("schema","jarvis.npu-harness/2").put("kind",kind).put("plan",PLAN).put("grant",grant)
            .put("grant_sha256",approved.hash).put("approval_sha256",approved.authority).put("approved_plan_sha256",approved.plan)
            .put("challenge",challenge).put("preflight_sha256",preflightHash).put("device_key_sha256",keyHash)
            .put("session",session).put("job",current.job).put("generation",current.generation).put("ordinal",current.ordinal).put("apk_sha256",apk)
            .put("utc_ms",System.currentTimeMillis()).put("elapsed_ns",now()).put("runtime","LiteRT 2.4.1")
            .put("model_sha256",ProbeConfig.MODEL_SHA256).put("fixture_sha256",ProbeConfig.TENSOR_SHA256).put("device",device);
    }
    private String write(String key,JSONObject value)throws Exception{return journal.write(key,value.toString().getBytes(StandardCharsets.UTF_8));}
    private String slot(){SampleScope current=scope;return "g"+current.generation+"-j"+current.ordinal;}
    @SuppressWarnings("unused") private boolean runGate(long gen,int index){
        try{
            setPhase("run-preparation");gate();
            if(gen!=scope.generation||index!=scope.ordinal||!pilot.eligibleGeneration(gen))return false;
            write(slot()+"-admit",record("pre_effect_marker").put("invocation_observed",false));
            synchronized(metricsLock){
                if(!collectSample()||!pilot.admitTimedRun(scope,start,now(),gen,index))return false;
                setPhase("run");return true;
            }
        }catch(Exception e){signal("RUN_ADMISSION_FAILED");return false;}
    }
    @SuppressWarnings("unused") private boolean returnedGate(long gen,int index){
        try{
            boolean within=sample();setPhase("read");
            write(slot()+"-return",record("successful_synchronous_return"));
            return within&&gen==scope.generation&&index==scope.ordinal&&withinDeadline(scope,now())&&pilot.eligibleGeneration(gen);
        }catch(Exception e){signal("RETURN_MARKER_FAILED");return false;}
    }
    private File model()throws Exception{
        File file=new File(getFilesDir(),"fixed.tflite");
        try(InputStream in=getAssets().open("selfie_multiclass.tflite");FileOutputStream out=new FileOutputStream(file)){
            long count=0;byte[] buf=new byte[65536];int n;while((n=in.read(buf))!=-1){count+=n;if(count>ProbeConfig.MODEL_BYTES)throw new IOException("model size");out.write(buf,0,n);}
            out.getFD().sync();if(count!=ProbeConfig.MODEL_BYTES)throw new IOException("model size");
        }
        if(!shaFile(file).equals(ProbeConfig.MODEL_SHA256))throw new IOException("model identity");return file;
    }
    private void execute(){
        boolean admitted=false;String error="";ScheduledFuture<?> sampling=null;
        try{
            verifyAtStart();
            write("session",record("one_use_session_admission"));admitted=true;
            snapshot("partial");
            sampling=sampler.scheduleAtFixedRate(()->{if(active)sample();},1,1,TimeUnit.SECONDS);
            gate();File model=model();byte[] input=readBounded(getAssets().open("fixture.f32"),256*256*3*4);
            if(!Journal.digest(input).equals(ProbeConfig.TENSOR_SHA256))throw new IOException("input identity");
            JSONArray libs=new JSONArray();
            for(String[] binding:ProbeConfig.NATIVE_HASHES){
                String hash=shaFile(new File(getApplicationInfo().nativeLibraryDir,binding[0]));
                if(!hash.equals(binding[1]))throw new IOException("library identity");
                libs.put(new JSONObject().put("name",binding[0]).put("sha256",hash));
            }
            identity=record("fixed_provenance").put("libraries",libs).put("signature", "fixed model, signature index 0");
            write("identity",identity);gate();System.loadLibrary("jarvis_npu_probe");
            float[] reference=null;
            for(int g=1;g<=2;g++){
                boolean npu=g==2;changeScope("initialize",g,"",0);pilot.startBackend(g);gate();
                write("g"+g+"-create",record("backend_creation_admitted").put("backend",npu?"NPU":"CPU"));
                long init=now();JSONObject proof=null;
                try{
                    gate();proof=new JSONObject(initialize(g,model.getPath(),getApplicationInfo().nativeLibraryDir,npu));
                    long duration=now()-init;
                    boolean ready="READY".equals(proof.optString("status"));
                    if(npu)ready=ready&&proof.optBoolean("strict_coverage")&&proof.optInt("effective_flags")==4;
                    write("g"+g+"-init",record("backend_initialization").put("duration_ns",duration).put("native",proof)
                        .put("cache_state","UNOBSERVED").put("instance",session+"/g"+g));
                    gate();pilot.ready(g,ready);setPhase("ready");
                    for(int job=1;job<=(npu?2:1);job++){
                        changeScope("job",g,UUID.randomUUID().toString(),job);gate();
                        String key=slot();String jobDigest=write(key+"-job",record("job_admission").put("identity_sha256",Journal.digest(journal.read("identity"))));
                        pilot.job(g,job,true);
                        float[] out=new float[256*256*6];Arrays.fill(out,Float.NaN);
                        JSONObject run=new JSONObject(invoke(g,job,input,out));
                        boolean valid="OUTPUT_READ".equals(run.optString("status"))&&run.optBoolean("returned")&&run.optBoolean("unlocked")&&finite(out);
                        JSONObject cmp=valid&&npu?compare(reference,out):null;
                        JSONObject result=record("output_observation").put("admission_sha256",jobDigest).put("native",run)
                            .put("numerical_criteria","relative L2 <= 0.01, or max abs <= 1e-5 for CPU RMS <= 1e-6; argmax agreement >= 0.99")
                            .put("backend_generation",session+"/g"+g).put("initialization",job==1?"first_use":"retained")
                            .put("native_provenance_sha256",Journal.digest(journal.read("g"+g+"-init")))
                            .put("comparison",cmp==null?JSONObject.NULL:cmp);
                        if(valid)result.put("output_sha256",hashFloats(out));
                        String observed=write(key+"-output",result);
                        pilot.output(g,valid&&(cmp==null||cmp.getBoolean("passed")),"UNKNOWN".equals(run.optString("status")));
                        gate();pilot.seal(g);
                        try{write(key+"-accepted",record("job_sealed").put("output_record_sha256",observed));pilot.committed(g,true);}
                        catch(Exception e){pilot.committed(g,false);throw e;}
                        snapshot("partial");
                        if(!npu)reference=out;
                    }
                }finally{
                    setPhase("release");
                    String prefix="g"+g+"-release";
                    boolean marked=false, callReturned=false;
                    lastRelease=record("release_observation").put("instance",session+"/g"+g)
                        .put("return_observed",false).put("receipt_confirmed_in_writer",false)
                        .put("physical_deallocation","UNKNOWN").put("process_exit","UNKNOWN");
                    try{write(prefix+"-start",record("cleanup_planned"));marked=true;}
                    catch(Exception e){signal("RELEASE_MARKER_UNCONFIRMED");}
                    long releaseStart=now();
                    try{
                        String response=release(g);callReturned=true;
                        lastRelease.put("duration_ns",now()-releaseStart).put("return_observed",true);
                        JSONObject released=new JSONObject(response);
                        boolean known="RELEASE_CALLS_RETURNED".equals(released.optString("status"));
                        lastRelease.put("result",released).put("start_record_confirmed_in_writer",marked);
                        String hash=write(prefix,new JSONObject(lastRelease.toString()).put("kind","native_release")
                            .put("receipt_confirmed_in_writer",JSONObject.NULL));
                        lastRelease.put("receipt_sha256",hash).put("receipt_confirmed_in_writer",true);
                        pilot.released(g,known);
                    }catch(Throwable e){
                        lastRelease.put("return_observed",callReturned).put("reason",e.getClass().getSimpleName());
                        signal("RELEASE_EVIDENCE_UNCONFIRMED");pilot.released(g,false);throw e;
                    }
                }
            }
        }catch(Throwable e){error=e.getClass().getSimpleName()+": "+e.getMessage();signal("PILOT_INCOMPLETE");}
        finally{
            if(sampling!=null)sampling.cancel(false);
            String summary;
            try{
                synchronized(metricsLock){
                    boolean knownSample=collectSample();
                    boolean accepted=pilot.finishTimed(knownSample,scope,start,now());
                    active=false;
                    JSONArray events;
                    synchronized(this){events=new JSONArray(lifecycle);}
                    JSONObject r=record("session_end").put("verdict",accepted?"PILOT_OUTPUTS_COMMITTED":"WITHHELD")
                        .put("stop_reason",pilot.reason()).put("error",error).put("jobs_committed",pilot.committedCount())
                        .put("resource_samples",new JSONArray(observations)).put("sample_count",observations.size())
                        .put("valid_samples",validSamples).put("invalid_samples",invalidSamples).put("unavailable_samples",unavailableSamples)
                        .put("not_collected_at_gate",uncollectedSamples).put("coverage_scope","sample attempts; gaps between attempts unobserved")
                        .put("sample_start_intervals",Math.max(0,sampleStarts-1)).put("max_gap_ns",sampleStarts<2?JSONObject.NULL:maxGap)
                        .put("last_release_observation",lastRelease==null?JSONObject.NULL:lastRelease)
                        .put("max_pss_kib",validSamples==0?JSONObject.NULL:maxPss).put("max_thermal",validSamples==0?JSONObject.NULL:maxThermal)
                        .put("min_available_ram_bytes",validSamples==0?JSONObject.NULL:minRam).put("min_free_bytes",validSamples==0?JSONObject.NULL:minSpace)
                        .put("lifecycle",events).put("process_exit","UNKNOWN").put("physical_silicon","UNOBSERVED")
                        .put("energy","UNMEASURED").put("auto_retry",false);
                    if(!admitted)throw new IOException("durable admission absent");
                    write("final",r);summary=r.getString("verdict")+" • "+pilot.committedCount()+" job receipts";active=false;
                }
            }catch(Exception e){active=false;summary="Final receipt unconfirmed; no replay.";}
            try{snapshot(pilot.complete()&&summary.startsWith("PILOT_OUTPUTS_COMMITTED")?"terminal":"failure");}
            catch(Exception e){summary="Incomplete · evidence publication unconfirmed. The private records are preserved.";}
            String result=summary.startsWith("PILOT_OUTPUTS_COMMITTED")?"Finished · evidence exported for PC verification.":
                (summary.startsWith("Incomplete")?summary:"Incomplete · available evidence exported for PC verification.");
            runOnUiThread(()->{if(!isDestroyed()){status.setText(result);stop.setEnabled(false);begin.setEnabled(false);}});
        }
    }
    private JSONObject deviceFacts() throws Exception{
        ActivityManager.MemoryInfo m=new ActivityManager.MemoryInfo();
        ((ActivityManager)getSystemService(ACTIVITY_SERVICE)).getMemoryInfo(m);
        JSONObject f=new JSONObject();
        f.put("model",Build.MODEL);f.put("android_release",Build.VERSION.RELEASE);f.put("api",Build.VERSION.SDK_INT);
        f.put("build_display",Build.DISPLAY);f.put("build_id",Build.ID);f.put("incremental",Build.VERSION.INCREMENTAL);
        f.put("security_patch",Build.VERSION.SECURITY_PATCH);f.put("soc_manufacturer",Build.SOC_MANUFACTURER);
        f.put("soc_model",Build.SOC_MODEL);f.put("supported_abis",new JSONArray(Arrays.asList(Build.SUPPORTED_ABIS)));
        f.put("process_64bit",android.os.Process.is64Bit());f.put("page_size",Os.sysconf(OsConstants._SC_PAGESIZE));
        f.put("physical_memory_bytes",m.totalMem);f.put("available_memory_bytes",m.availMem);f.put("low_memory",m.lowMemory);
        f.put("thermal_status",((PowerManager)getSystemService(POWER_SERVICE)).getCurrentThermalStatus());
        f.put("source","Public Android Build, Process, Os and ActivityManager APIs, this process only");
        f.put("observation_utc_ms",System.currentTimeMillis());return f;
    }
    private boolean matches(JSONObject f){
        JSONArray abis=f.optJSONArray("supported_abis");
        boolean exactArm64=abis!=null&&abis.length()==1&&"arm64-v8a".equals(abis.optString(0));
        return DeviceEnvelope.matches(f.optString("model"),f.optString("android_release"),f.optInt("api",-1),
            f.optString("build_id"),f.optString("incremental"),f.optString("build_display"),
            f.optString("security_patch"),f.optString("soc_manufacturer"),f.optString("soc_model"),
            exactArm64,f.optBoolean("process_64bit"),f.optLong("page_size",-1));
    }
    private static boolean finite(float[] a){for(float x:a)if(!Float.isFinite(x))return false;return true;}
    private static JSONObject compare(float[] a,float[] b)throws Exception{
        double sum=0,base=0,max=0;int agrees=0;
        for(int i=0;i<a.length;i++){
            double d=(double)a[i]-b[i];sum+=d*d;base+=(double)a[i]*a[i];max=Math.max(max,Math.abs(d));
        }
        for(int i=0;i<a.length;i+=6){
            int ca=0,cb=0;for(int c=1;c<6;c++){if(a[i+c]>a[i+ca])ca=c;if(b[i+c]>b[i+cb])cb=c;}
            if(ca==cb)agrees++;
        }
        double rms=Math.sqrt(base/a.length),rel=Math.sqrt(sum)/Math.max(Math.sqrt(base),Math.sqrt(a.length)*1e-6);
        double agreement=agrees/(double)(a.length/6);
        boolean pass=(rms<=1e-6?max<=1e-5:rel<=0.01)&&agreement>=0.99;
        return new JSONObject().put("cpu_rms",rms).put("relative_l2",rel).put("max_abs",max)
            .put("argmax_agreement",agreement).put("passed",pass);
    }
    private static String hashFloats(float[] values)throws Exception{
        MessageDigest md=MessageDigest.getInstance("SHA-256");
        ByteBuffer b=ByteBuffer.allocate(4096).order(ByteOrder.LITTLE_ENDIAN);
        for(float v:values){if(b.remaining()<4){md.update(b.array(),0,b.position());b.clear();}b.putInt(Float.floatToRawIntBits(v));}
        md.update(b.array(),0,b.position());return hex(md.digest());
    }
    private static byte[] readBounded(InputStream in,int max)throws Exception{
        try(InputStream r=in;ByteArrayOutputStream o=new ByteArrayOutputStream()){
            byte[] a=new byte[65536];int n,total=0;while((n=r.read(a))!=-1){total+=n;if(total>max)throw new IOException("Read limit");o.write(a,0,n);}return o.toByteArray();
        }
    }
    private static String shaFile(File f)throws Exception{
        MessageDigest d=MessageDigest.getInstance("SHA-256");try(InputStream s=new FileInputStream(f)){byte[] b=new byte[65536];int n;while((n=s.read(b))!=-1)d.update(b,0,n);}return hex(d.digest());
    }
    private static String hex(byte[] bytes){
        StringBuilder b=new StringBuilder();for(byte x:bytes)b.append(String.format(Locale.ROOT,"%02x",x&255));return b.toString();
    }
}
