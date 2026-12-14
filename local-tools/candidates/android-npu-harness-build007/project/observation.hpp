#pragma once
#include <sstream>
#include <string>

// Captures only observed boundaries; -1 means the API never returned a value.
struct RunObservation {
    bool called=false, returned=false, readStarted=false, readFinished=false, copied=false;
    int inputLock=-1,inputUnlock=-1,outputLock=-1,outputUnlock=-1,runCode=-1;
    long long runNs=-1,readNs=-1,readStart=0;
    static std::string value(long long n){return n<0?"null":std::to_string(n);}
    static const char* flag(bool b){return b?"true":"false";}
    std::string fields(bool quarantine) const {
        std::ostringstream out;
        out<<",\"called\":"<<flag(called)<<",\"returned\":"<<flag(returned)
           <<",\"run_status_code\":"<<(returned?std::to_string(runCode):"null")
           <<",\"operation_completion\":\""<<(!called?"NOT_INVOKED":(returned&&runCode==0?"SYNCHRONOUS_SUCCESS":"UNKNOWN"))<<"\""
           <<",\"run_ns\":"<<value(runNs)<<",\"read_ns\":"<<value(readNs)
           <<",\"input_lock_code\":"<<value(inputLock)<<",\"input_unlock_code\":"<<value(inputUnlock)
           <<",\"output_lock_code\":"<<value(outputLock)<<",\"output_unlock_code\":"<<value(outputUnlock)
           <<",\"read_started\":"<<flag(readStarted)<<",\"read_finished\":"<<flag(readFinished)
           <<",\"finite_output_copied\":"<<flag(copied)<<",\"unlocked\":"<<flag(outputUnlock==0)
           <<",\"quarantined\":"<<flag(quarantine);
        return out.str();
    }
};
