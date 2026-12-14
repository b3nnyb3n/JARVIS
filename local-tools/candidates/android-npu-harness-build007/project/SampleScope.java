package local.jarvis.npuharness;

/** Immutable attribution for one phase, using the same monotonic clock as the device gates. */
final class SampleScope {
    static final long SECOND=1_000_000_000L;
    final String phase, job;
    final long generation, since;
    final int ordinal;
    SampleScope(String phase,long since,long generation,String job,int ordinal){
        this.phase=phase; this.since=since; this.generation=generation; this.job=job; this.ordinal=ordinal;
    }
    String exceeded(long start,long instant){
        if(instant<start || instant<since)return "CLOCK_ORDER";
        if(instant-start>=600*SECOND)return "SESSION_DEADLINE";
        long elapsed=instant-since;
        if("initialize".equals(phase)&&elapsed>=120*SECOND)return "INIT_DEADLINE";
        if(("run".equals(phase)||"run-preparation".equals(phase))&&elapsed>=30*SECOND)return "RUN_DEADLINE";
        return "";
    }
}
