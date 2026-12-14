package local.jarvis.npuharness;

/** Decision ordering shared by the Android worker, UI callbacks and deterministic host checks. */
final class Pilot {
    enum State { IDLE, CLAIMED, INITIALIZING, READY, JOB, RUN, OUTPUT, SEALED, RELEASED, CLOSED }
    private State state = State.IDLE;
    private long generation;
    private int job, committed;
    private boolean activeFocus, uncertain;
    private String stop = "";
    synchronized void focus(boolean ok) {
        activeFocus = ok;
        if (!ok && state != State.IDLE) hold("FOCUS_OR_LIFECYCLE_LOST");
    }
    synchronized void hold(String reason) {
        if (state != State.CLOSED && stop.isEmpty()) stop = reason;
    }
    synchronized boolean allowed() { return activeFocus && stop.isEmpty() && !uncertain; }
    synchronized String reason() { return stop; }
    synchronized void claim(boolean newDurableGrant, boolean profileMatches) {
        if (state != State.IDLE || !newDurableGrant || !profileMatches || !allowed()) fail("grant");
        state = State.CLAIMED;
    }
    synchronized void startBackend(long gen) {
        if (state != State.CLAIMED || gen != generation + 1 || gen > 2 || !allowed()) fail("backend");
        generation = gen; job = 0; state = State.INITIALIZING;
    }
    synchronized void ready(long gen, boolean proven) {
        check(gen, State.INITIALIZING);
        if (!proven) { hold("INITIALIZATION_REJECTED"); fail("provenance"); }
        state = State.READY;
    }
    synchronized void job(long gen, int next, boolean durable) {
        check(gen, State.READY);
        if (!durable || next != job + 1 || next > (gen == 1 ? 1 : 2)) fail("job identity");
        job = next; state = State.JOB;
    }
    synchronized boolean admitRun(long gen, int index, boolean durable) {
        if (!durable || !allowed() || gen != generation || index != job || state != State.JOB) return false;
        state = State.RUN; return true;
    }
    synchronized boolean admitTimedRun(SampleScope scope,long start,long instant,long gen,int index) {
        String exceeded=scope.exceeded(start,instant);
        if(!exceeded.isEmpty()){hold(exceeded);return false;}
        if(!"run-preparation".equals(scope.phase)||scope.generation!=gen||scope.ordinal!=index)return false;
        return admitRun(gen,index,true);
    }
    synchronized boolean finishTimed(boolean sampleValid,SampleScope scope,long start,long instant) {
        String exceeded=scope.exceeded(start,instant);
        if(!exceeded.isEmpty())hold(exceeded);
        return finish(sampleValid&&exceeded.isEmpty());
    }
    synchronized void output(long gen, boolean valid, boolean unknown) {
        if (unknown) { quarantine("UNKNOWN_NATIVE_COMPLETION"); fail("native"); }
        check(gen, State.RUN);
        if (!valid) { hold("OUTPUT_WITHHELD"); fail("output"); }
        state = State.OUTPUT;
    }
    synchronized void seal(long gen) { check(gen, State.OUTPUT); state = State.SEALED; }
    synchronized void committed(long gen, boolean durable) {
        if (gen != generation || state != State.SEALED) fail("receipt generation");
        if (!durable) { hold("RECEIPT_UNCONFIRMED"); fail("receipt"); }
        committed++; state = State.READY;
    }
    synchronized void released(long gen, boolean known) {
        if (!known) { quarantine("RELEASE_UNKNOWN"); return; }
        if (gen != generation) fail("release generation");
        if (state == State.CLAIMED || state == State.RELEASED || state == State.CLOSED) return;
        if (state == State.READY && allowed() && job == (gen == 1 ? 1 : 2)) {
            state = gen == 2 ? State.RELEASED : State.CLAIMED;
        } else { hold("SESSION_ENDED"); state = State.CLOSED; }
    }
    synchronized void quarantine(String why) { uncertain = true; hold(why); }
    synchronized boolean finish(boolean finalGate) {
        boolean accepted = finalGate && allowed() && state == State.RELEASED && committed == 3;
        if (!accepted && stop.isEmpty()) stop = "FINAL_GATE_WITHHELD";
        state = State.CLOSED;
        return accepted;
    }
    synchronized boolean complete() { return state == State.CLOSED && committed == 3 && stop.isEmpty() && !uncertain; }
    synchronized int committedCount() { return committed; }
    synchronized boolean eligibleGeneration(long gen) { return gen == generation && allowed(); }
    private void check(long gen, State expected) {
        if (gen != generation || state != expected || !allowed()) fail("held or stale " + expected);
    }
    private static void fail(String why) { throw new IllegalStateException(why); }
}
