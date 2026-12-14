// Standalone qualification bridge. All runtime calls require an explicit Java admission.
#include <jni.h>
#include "observation.hpp"
#include <thread>
#include <mutex>
#include <link.h>
#include <time.h>
#include <cmath>
#include <cstring>
#include <cstdio>
#include <string>
#include <vector>
#include <sstream>
#include <algorithm>
#include "litert/c/litert_compiled_model.h"
#include "litert/c/litert_environment.h"
#include "litert/c/litert_model.h"
#include "litert/c/litert_options.h"
#include "litert/c/litert_tensor_buffer.h"
#include "litert/c/litert_tensor_buffer_requirements.h"
#include "litert/vendors/c/litert_dispatch.h"

namespace {
constexpr size_t IN_COUNT=256*256*3, OUT_COUNT=256*256*6;
std::string quote(const std::string& s) {
  std::string o="\"";
  for(unsigned char c:s.substr(0,1024)) {
    if(c=='"'||c=='\\'){o+='\\';o+=c;}
    else if(c>=32 && c<127)o+=c;
    else {char a[8];snprintf(a,sizeof(a),"\\u%04x",(unsigned)c);o+=a;}
  }
  return o+"\"";
}
long long now_ns(){timespec t{}; clock_gettime(CLOCK_BOOTTIME,&t);return (long long)t.tv_sec*1000000000LL+t.tv_nsec;}
struct Handles {
  LiteRtEnvironment env=nullptr; LiteRtModel model=nullptr; LiteRtOptions opt=nullptr;
  LiteRtCompiledModel cm=nullptr; LiteRtTensorBuffer input=nullptr,output=nullptr;
  bool keep=false;
  ~Handles(){
    // A failed synchronous invocation may have uncertain driver completion; keep all
    // in-flight resources owned by this one-shot process until operator termination.
    if(keep)return;
    if(output)LiteRtDestroyTensorBuffer(output);
    if(input)LiteRtDestroyTensorBuffer(input);
    if(cm)LiteRtDestroyCompiledModel(cm);
    if(opt)LiteRtDestroyOptions(opt);
    if(model)LiteRtDestroyModel(model);
    if(env)LiteRtDestroyEnvironment(env);
  }
};
struct Utf {
  JNIEnv* j; jstring str;const char* v;
  Utf(JNIEnv* env,jstring s):j(env),str(s),v(s?env->GetStringUTFChars(s,nullptr):nullptr){}
  ~Utf(){if(v)j->ReleaseStringUTFChars(str,v);}
};
bool dims(const LiteRtLayout& l,int channels) {
  return l.rank==4 && l.dimensions[0]==1 && l.dimensions[1]==256 &&
      l.dimensions[2]==256 && l.dimensions[3]==channels;
}
bool type_ok(const LiteRtRankedTensorType& t,int channels) {
  return t.element_type==kLiteRtElementTypeFloat32 && dims(t.layout,channels);
}
std::string basename(const std::string& s) {
  auto i=s.find_last_of('/'); return i==std::string::npos?s:s.substr(i+1);
}
struct Loaded {std::vector<std::string> dispatch,adapter;};
bool firmware(const std::string& p) {
  for(auto root:{"/vendor/","/odm/","/system/","/system_ext/","/product/","/apex/"})
    if(p.rfind(root,0)==0)return true;
  return false;
}
int visit(struct dl_phdr_info* info,size_t,void* data) {
  if(!info->dlpi_name)return 0;
  auto& out=*static_cast<Loaded*>(data);
  std::string p=info->dlpi_name,n=basename(p);
  if(n.rfind("libLiteRtDispatch_",0)==0)out.dispatch.push_back(p);
  if(n=="libneuronusdk_adapter.mtk.so"||n=="libneuronusdk_adapter.9.mtk.so"||
     n=="libneuronusdk_adapter.8.mtk.so"||n=="libneuronusdk_adapter.10.mtk.so"||
     n=="libneuron_adapter_mgvi.so"||n=="libneuronusdk_adapter.so"||n=="libneuron_adapter.so")
     out.adapter.push_back(p);
  return 0;
}
std::string array(const std::vector<std::string>& v) {
  std::string s="[";
  for(size_t i=0;i<v.size()&&i<16;i++){if(i)s+=",";s+=quote(v[i]);}
  return s+"]";
}
struct Failure {std::string status,where;int code;};
void check(LiteRtStatus s,const char* where) {
  if(s!=kLiteRtStatusOk)throw Failure{"RUNTIME_ERROR",where,(int)s};
}
void require(bool p,const char* status,const char* where) {
  if(!p)throw Failure{status,where,-1};
}
}


namespace {
struct Engine {
  std::string directory, modelPath;
  bool npu=false, ready=false, reusable=false;
  int jobs=0;
  Handles handles; // Destroy native handles before the backing strings.
};
std::mutex serial;
std::thread::id owner;
Engine* engine=nullptr;
jlong generation=0;
bool quarantined=false;
jstring message(JNIEnv* j,const std::string& status,const std::string& detail) {
  return j->NewStringUTF(("{\"status\":"+quote(status)+",\"detail\":"+quote(detail)+"}").c_str());
}
bool owns(jlong gen) {
  return owner==std::this_thread::get_id() && engine && generation==gen && !quarantined;
}
}
extern "C" JNIEXPORT jstring JNICALL
Java_local_jarvis_npuharness_MainActivity_initialize(JNIEnv* j,jobject,jlong gen,jstring path,jstring libraryDir,jboolean npu) {
  std::lock_guard<std::mutex> lock(serial);
  if(engine || quarantined || gen<=generation || (generation>0 && owner!=std::this_thread::get_id()))
    return message(j,"HELD","owner or generation");
  generation=gen;owner=std::this_thread::get_id();
  int requested=npu?kLiteRtHwAcceleratorNpu:kLiteRtHwAcceleratorCpu,effective=-1,total=-1,npu_nodes=0,other_nodes=0,partitions=0;
  bool non_cpu=false,strict=false;
  std::string signature,vendor,build,metrics="[]";
  Loaded loaded;
  try {
    Utf model(j,path),dir(j,libraryDir);
    require(model.v && dir.v,"HELD","paths");
    engine=new Engine();
    engine->modelPath=model.v;engine->directory=dir.v;engine->npu=npu;
    Handles& h=engine->handles;
      LiteRtEnvOption opts[3]{};
      opts[0].tag=kLiteRtEnvOptionTagAutoRegisterAccelerators;
      opts[0].value.type=kLiteRtAnyTypeInt;opts[0].value.int_value=requested;
      opts[1].tag=kLiteRtEnvOptionTagCompilerPluginLibraryDir;
      opts[1].value.type=kLiteRtAnyTypeString;opts[1].value.str_value=engine->directory.c_str();
      opts[2].tag=kLiteRtEnvOptionTagDispatchLibraryDir;
      opts[2].value.type=kLiteRtAnyTypeString;opts[2].value.str_value=engine->directory.c_str();
      check(LiteRtCreateEnvironment(npu?3:1,opts,&h.env),"create_environment");
      check(LiteRtCreateModelFromFile(h.env,engine->modelPath.c_str(),&h.model),"create_model");
      LiteRtParamIndex count=0,ni=0,no=0;
      check(LiteRtGetNumModelSignatures(h.model,&count),"signature_count");
      require(count==1,"SHAPE_OR_TYPE_ERROR","signature_count");
      LiteRtSignature sig=nullptr;
      check(LiteRtGetModelSignature(h.model,0,&sig),"signature");
      const char* key=nullptr;
      check(LiteRtGetSignatureKey(sig,&key),"signature_key");
      signature=key?key:"";
      check(LiteRtGetNumSignatureInputs(sig,&ni),"input_count");
      check(LiteRtGetNumSignatureOutputs(sig,&no),"output_count");
      require(ni==1&&no==1,"SHAPE_OR_TYPE_ERROR","tensor_count");
      LiteRtTensor it=nullptr,ot=nullptr; LiteRtRankedTensorType in{},out{};
      check(LiteRtGetSignatureInputTensorByIndex(sig,0,&it),"input_tensor");
      check(LiteRtGetSignatureOutputTensorByIndex(sig,0,&ot),"output_tensor");
      check(LiteRtGetRankedTensorType(it,&in),"input_type");
      check(LiteRtGetRankedTensorType(ot,&out),"output_type");
      require(type_ok(in,3)&&type_ok(out,6),"SHAPE_OR_TYPE_ERROR","model_tensor_type");
      check(LiteRtCreateOptions(&h.opt),"create_options");
      check(LiteRtSetOptionsHardwareAccelerators(h.opt,(LiteRtHwAcceleratorSet)requested),"set_flags");
      LiteRtHwAcceleratorSet flags{};
      check(LiteRtGetOptionsHardwareAccelerators(h.opt,&flags),"read_flags");
      effective=(int)flags;
      require(effective==requested,"FALLBACK_POLICY_NOT_STRICT","flags");
      check(LiteRtCreateCompiledModel(h.env,h.model,h.opt,&h.cm),"compile");
      LiteRtLayout il{},ol{};
      check(LiteRtGetCompiledModelInputTensorLayout(h.cm,0,0,&il),"compiled_input_layout");
      check(LiteRtGetCompiledModelOutputTensorLayouts(h.cm,0,1,&ol,true),"compiled_output_layout");
      require(dims(il,3)&&dims(ol,6),"SHAPE_OR_TYPE_ERROR","compiled_layout");
      in.layout=il;out.layout=ol;
      if(npu) {
        LiteRtDelegationMetricsConst dm=nullptr; LiteRtParamIndex n=0;
        check(LiteRtCompiledModelIsNonCpuFullyAccelerated(h.cm,&non_cpu),"non_cpu_coverage");
        check(LiteRtCompiledModelGetDelegationMetrics(h.cm,&dm),"delegation_metrics");
        require(dm!=nullptr,"ACCELERATION_UNPROVEN","metrics_null");
        check(LiteRtGetDelegationMetricsTotalNodeCount(dm,&total),"total_nodes");
        check(LiteRtGetNumDelegationMetricsAccelerators(dm,&n),"accelerator_count");
        require(n>0&&n<=16&&total>0,"ACCELERATION_UNPROVEN","metrics_bounds");
        std::ostringstream a;a<<"[";
        for(LiteRtParamIndex i=0;i<n;i++) {
          LiteRtAcceleratorDelegationMetricsConst m=nullptr; const char* name=nullptr;
          LiteRtHwAcceleratorSet hardware{};int nodes=0,parts=0;
          check(LiteRtGetDelegationMetricsAccelerator(dm,i,&m),"accelerator");
          check(LiteRtGetAcceleratorDelegationMetricsName(m,&name),"accelerator_name");
          check(LiteRtGetAcceleratorDelegationMetricsHardwareType(m,&hardware),"accelerator_hardware");
          check(LiteRtGetAcceleratorDelegationMetricsDelegatedNodeCount(m,&nodes),"delegated_nodes");
          check(LiteRtGetAcceleratorDelegationMetricsPartitionCount(m,&parts),"partitions");
          require(nodes>=0&&nodes<=total&&parts>=0&&parts<=total,"ACCELERATION_UNPROVEN","metrics_counts");
          if(i)a<<",";
          a<<"{\"name\":"<<quote(name?name:"")<<",\"hardware\":"<<(int)hardware<<",\"nodes\":"<<nodes<<",\"partitions\":"<<parts<<"}";
          if(hardware==kLiteRtHwAcceleratorNpu){npu_nodes+=nodes;partitions+=parts;}
          else other_nodes+=nodes;
        }
        a<<"]";metrics=a.str();
        strict=non_cpu&&total==npu_nodes&&npu_nodes>0&&partitions>0&&other_nodes==0;
        require(strict,"PARTIAL_DELEGATION","strict_npu_coverage");
        const char* v=nullptr,*b=nullptr;
        check(LiteRtDispatchGetVendorId(&v),"dispatch_vendor");
        check(LiteRtDispatchGetBuildId(&b),"dispatch_build");
        vendor=v?v:"";build=b?b:"";
        int d1=-1,d2=-1,d3=-1,n1=-1,n2=-1,n3=-1,used=0;
        int parsed=std::sscanf(build.c_str(),"MediaTek Dispatch API version %d.%d.%d, NeuronAdaptor API version %d.%d.%d%n",
            &d1,&d2,&d3,&n1,&n2,&n3,&used);
        require(build=="MediaTek Dispatch API version 0.1.0, NeuronAdaptor API version 8.2.31"&&vendor=="MediaTek"&&parsed==6&&used==(int)build.size()&&
                d1>=0&&d2>=0&&d3>=0&&n1>0&&n2>=0&&n3>=0,
                "ACCELERATION_UNPROVEN","vendor_identity");
        dl_iterate_phdr(visit,&loaded);
        std::string expected=std::string(engine->directory.c_str())+"/libLiteRtDispatch_MediaTek.so";
        require(loaded.dispatch.size()==1&&loaded.dispatch[0]==expected,
                "ACCELERATION_UNPROVEN","selected_dispatch_path");
        std::sort(loaded.adapter.begin(),loaded.adapter.end());
        loaded.adapter.erase(std::unique(loaded.adapter.begin(),loaded.adapter.end()),loaded.adapter.end());
        require(loaded.adapter.size()==1&&loaded.adapter[0]=="/system_ext/lib64/libneuronusdk_adapter.mtk.so"&&firmware(loaded.adapter[0]),
                "ADAPTER_UNAVAILABLE","unique_firmware_adapter_path");
      }
      LiteRtTensorBufferRequirements ir=nullptr,orr=nullptr;
      check(LiteRtGetCompiledModelInputBufferRequirements(h.cm,0,0,&ir),"input_requirements");
      check(LiteRtGetCompiledModelOutputBufferRequirements(h.cm,0,0,&orr),"output_requirements");
      check(LiteRtCreateManagedTensorBufferFromRequirements(h.env,&in,ir,&h.input),"input_buffer");
      check(LiteRtCreateManagedTensorBufferFromRequirements(h.env,&out,orr,&h.output),"output_buffer");
      size_t is=0,os=0;
      check(LiteRtGetTensorBufferPackedSize(h.input,&is),"input_packed_size");
      check(LiteRtGetTensorBufferPackedSize(h.output,&os),"output_packed_size");
      require(is==IN_COUNT*4&&os==OUT_COUNT*4,"SHAPE_OR_TYPE_ERROR","packed_size");

    std::ostringstream result;
    result<<"{\"status\":\"READY\",\"requested_flags\":"<<requested<<",\"effective_flags\":"<<effective
      <<",\"graph_nodes\":"<<total<<",\"npu_nodes\":"<<npu_nodes<<",\"other_nodes\":"<<other_nodes
      <<",\"partitions\":"<<partitions<<",\"strict_coverage\":"<<(strict?"true":"false")
      <<",\"signature\":"<<quote(signature)<<",\"metrics\":"<<metrics<<",\"vendor\":"<<quote(vendor)
      <<",\"dispatch_build\":"<<quote(build)<<",\"dispatch\":"<<array(loaded.dispatch)<<",\"adapter\":"<<array(loaded.adapter)<<"}";
    engine->ready=true;
    return j->NewStringUTF(result.str().c_str());
  } catch(const Failure& f) {
    bool hadEngine=engine!=nullptr;
    delete engine;engine=nullptr;
    std::ostringstream failure;
    failure<<"{\"status\":"<<quote(f.status)<<",\"detail\":"<<quote(f.where)<<",\"code\":"<<f.code
           <<",\"requested_flags\":"<<requested<<",\"effective_flags\":"<<RunObservation::value(effective)
           <<",\"partial_instance_cleanup_returned\":"<<RunObservation::flag(hadEngine)
           <<",\"quarantined\":false,\"physical_release\":\"UNKNOWN\"}";
    return j->NewStringUTF(failure.str().c_str());
  } catch(...) {quarantined=true;return j->NewStringUTF("{\"status\":\"UNKNOWN\",\"detail\":\"initialization exception\",\"code\":null,\"quarantined\":true,\"physical_release\":\"UNKNOWN\"}");}
}
extern "C" JNIEXPORT jstring JNICALL
Java_local_jarvis_npuharness_MainActivity_invoke(JNIEnv* j,jobject self,jlong gen,jint job,jbyteArray bytes,jfloatArray floats) {
  std::lock_guard<std::mutex> lock(serial);
  RunObservation trace;
  if(!owns(gen)||!engine->ready||job!=engine->jobs+1||job>(engine->npu?2:1))
    return j->NewStringUTF(("{\"status\":\"HELD\",\"detail\":\"generation or job sequence\""+trace.fields(quarantined)+"}").c_str());
  Handles& h=engine->handles;
  try {
    require(bytes&&floats&&j->GetArrayLength(bytes)==IN_COUNT*4&&j->GetArrayLength(floats)==OUT_COUNT,"HELD","shape");
    jclass cls=j->GetObjectClass(self);
    jmethodID gate=j->GetMethodID(cls,"runGate","(JI)Z");
    require(gate&&!j->ExceptionCheck(),"HELD","gate lookup");
    bool event=false;
    check(LiteRtHasTensorBufferEvent(h.output,&event),"output_event");
    require(!event || engine->reusable,"UNKNOWN","unexpected event");
    if(event)check(LiteRtClearTensorBufferEvent(h.output),"clear_completed_event");
    engine->reusable=false;engine->jobs=job;
    void* ptr=nullptr;
    h.keep=true;
    auto locked=LiteRtLockTensorBuffer(h.input,&ptr,kLiteRtTensorBufferLockModeWrite);trace.inputLock=(int)locked;
    check(locked,"lock_input");
    if(ptr)j->GetByteArrayRegion(bytes,0,IN_COUNT*4,(jbyte*)ptr);
    auto unlocked=LiteRtUnlockTensorBuffer(h.input);trace.inputUnlock=(int)unlocked;check(unlocked,"unlock_input");
    h.keep=false;require(ptr&&!j->ExceptionCheck(),"HELD","input_copy");
    require(j->CallBooleanMethod(self,gate,gen,job)&&!j->ExceptionCheck(),"HELD","before_run");
    long long t=now_ns();trace.called=true;h.keep=true;
    LiteRtStatus rc=LiteRtRunCompiledModel(h.cm,0,1,&h.input,1,&h.output);
    trace.runNs=now_ns()-t;trace.returned=true;trace.runCode=(int)rc;check(rc,"run");
    jmethodID observed=j->GetMethodID(cls,"returnedGate","(JI)Z");
    require(observed && !j->ExceptionCheck() && j->CallBooleanMethod(self,observed,gen,job)
        && !j->ExceptionCheck(),"RESULT_WITHHELD","after_run");
    trace.readStart=now_ns();trace.readStarted=true;
    LiteRtRankedTensorType type{};
    check(LiteRtGetTensorBufferTensorType(h.output,&type),"result_type");
    require(type_ok(type,6),"INVALID_OUTPUT","result_shape");
    ptr=nullptr;
    locked=LiteRtLockTensorBuffer(h.output,&ptr,kLiteRtTensorBufferLockModeRead);trace.outputLock=(int)locked;check(locked,"lock_output");
    bool valid=ptr!=nullptr;
    if(valid){
      auto* out=static_cast<float*>(ptr);
      for(size_t i=0;i<OUT_COUNT;++i)if(!std::isfinite(out[i])){valid=false;break;}
      if(valid){j->SetFloatArrayRegion(floats,0,OUT_COUNT,out);trace.copied=!j->ExceptionCheck();}
    }
    unlocked=LiteRtUnlockTensorBuffer(h.output);trace.outputUnlock=(int)unlocked;check(unlocked,"unlock_output");
    h.keep=false;
    require(valid&&!j->ExceptionCheck(),"INVALID_OUTPUT","read_output");
    trace.readNs=now_ns()-trace.readStart;trace.readFinished=true;engine->reusable=true;
    std::ostringstream r;r<<"{\"status\":\"OUTPUT_READ\",\"prior_event_cleared\":"
      <<(event?"true":"false")<<trace.fields(false)<<"}";
    return j->NewStringUTF(r.str().c_str());
  } catch(const Failure& f){
    if(j->ExceptionCheck())j->ExceptionClear();
    quarantined=h.keep || f.status=="UNKNOWN" || f.where=="clear_completed_event" || f.where=="output_event";
    engine->ready=false;
    if(trace.readStarted && trace.readNs<0)trace.readNs=now_ns()-trace.readStart;
    std::ostringstream r;r<<"{\"status\":"<<quote(quarantined?"UNKNOWN":f.status)<<",\"detail\":"<<quote(f.where)
      <<",\"code\":"<<f.code<<trace.fields(quarantined)<<"}";
    return j->NewStringUTF(r.str().c_str());
  } catch(...){
    quarantined=true;if(trace.readStarted && trace.readNs<0)trace.readNs=now_ns()-trace.readStart;
    return j->NewStringUTF(("{\"status\":\"UNKNOWN\",\"detail\":\"invocation exception\",\"code\":null"+trace.fields(true)+"}").c_str());
  }
}
extern "C" JNIEXPORT jstring JNICALL
Java_local_jarvis_npuharness_MainActivity_release(JNIEnv* j,jobject,jlong gen) {
  std::lock_guard<std::mutex> lock(serial);
  if(owner!=std::this_thread::get_id()||generation!=gen)return message(j,"HELD","owner or generation");
  if(quarantined || (engine&&engine->handles.keep))return message(j,"UNKNOWN","resources quarantined");
  if(!engine)return message(j,"RELEASE_ALREADY_COMPLETE","no active instance");
  delete engine;engine=nullptr;
  return message(j,"RELEASE_CALLS_RETURNED","physical release and process exit unobserved");
}
