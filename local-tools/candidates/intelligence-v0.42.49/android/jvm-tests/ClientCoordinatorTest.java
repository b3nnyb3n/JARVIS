package local.jarvis.nativeapp;

public final class ClientCoordinatorTest {
    private static final String P="a".repeat(32), Q="b".repeat(32), R="1".repeat(64), S="2".repeat(64);
    private static int checks;
    private static class MemoryJournal implements ClientCoordinator.Journal {
        ClientCoordinator.Pending value; boolean fail;
        public ClientCoordinator.Pending load(){return value;}
        public void save(ClientCoordinator.Pending p){if(fail)throw new IllegalStateException("disk failure");value=p;}
    }
    private static void check(boolean b){checks++;if(!b)throw new AssertionError("check "+checks);}
    private static void denied(Runnable r){try{r.run();throw new AssertionError("should deny");}catch(IllegalStateException expected){checks++;}}
    private static void deniedBegin(ClientCoordinator c,String value){denied(()->c.begin(value));}
    private static void sync(ClientCoordinator c){var r=c.read();check(c.snapshot(r,r.id,P,R));}
    private static void closureRecovery() {
        MemoryJournal j=new MemoryJournal();ClientCoordinator c=new ClientCoordinator(j);
        c.connect("person","phone","old-session",P);sync(c);var issued=c.begin(S);
        var original=c.pending();c.uncertain(issued);check(j.value==original);
        // Process restart and a fresh authenticated session retain the old journal.
        c=new ClientCoordinator(j);c.connect("person","phone","new-session",P);
        check(c.canReconcile());var close=c.read();c.uncertain(close);check(c.pending()==original);
        var lookup=c.read();
        check(!c.resolveClosure(lookup,"wrong",P,original));
        check(!c.resolveClosure(lookup,lookup.id,Q,original));
        var changed=new ClientCoordinator.Pending(original.id,P,"person","phone","old-session",R,R);
        check(!c.resolveClosure(lookup,lookup.id,P,changed));
        changed=new ClientCoordinator.Pending(original.id,P,"person","phone","new-session",R,S);
        check(!c.resolveClosure(lookup,lookup.id,P,changed));
        check(c.pending()==original && !c.ready());
        c.connect("person","tablet","new-session",P);check(!c.canReconcile());var foreign=c.read();
        check(!c.resolveClosure(foreign,foreign.id,P,original));
        c.connect("person","phone","new-session",Q);check(!c.canReconcile());
        c.connect("person","phone","new-session",P);var verified=c.read();
        j.fail=true;final var same=c;denied(()->same.resolveClosure(verified,verified.id,P,original));
        check(c.pending()==original && j.value==original);j.fail=false;
        check(c.resolveClosure(verified,verified.id,P,original));
        check(c.pending()==null && j.value==null && !c.ready());deniedBegin(c,R);
        check(!c.snapshot(verified,verified.id,P,R));sync(c);check(c.ready());
        var newAction=c.begin(R);check(!newAction.id.equals(original.id));
    }
    private static void closedEnvelopeCannotUseReturnedReceiptOrLookupId() {
        MemoryJournal j=new MemoryJournal();ClientCoordinator c=new ClientCoordinator(j);
        c.connect("person","phone","session",P);sync(c);var originalTicket=c.begin(S);var original=c.pending();
        check(!c.closedReply(originalTicket,original.id,P,original.id,"returned",original));
        check(c.pending()==original && j.value==original);
        var read=c.read();
        check(!c.closedReply(read,read.id,P,original.id,"closed_without_admission",original));
        check(!c.closedReply(read,read.id,P,read.id,"closed_without_admission",original));
        check(!c.closedReply(read,read.id,P,original.id,"returned",null));
        check(c.pending()==original && j.value==original && !c.ready());
        // Lost/denied control reply leaves the original untouched.
        c.uncertain(read);check(c.pending()==original);check(!c.ready());
        c=new ClientCoordinator(j);c.connect("person","phone","renewed-session",P);var query=c.read();
        check(c.resolveClosure(query,query.id,P,original));sync(c);
        var next=c.begin(S);var nextPending=c.pending();
        check(c.closedReply(next,next.id,P,next.id,"closed_without_admission",nextPending));
        check(c.pending()==null && j.value==null && !c.ready());
    }
    public static void main(String[] args) {
        closureRecovery();
        closedEnvelopeCannotUseReturnedReceiptOrLookupId();
        MemoryJournal j=new MemoryJournal();ClientCoordinator c=new ClientCoordinator(j);
        deniedBegin(c,R);c.connect("person","phone","session1",P);deniedBegin(c,R);sync(c);
        j.fail=true;deniedBegin(c,R);check(c.pending()==null);j.fail=false;
        var m=c.begin(R);check(j.value.id.equals(m.id));deniedBegin(c,S);
        check(!c.returned(m,"wrong",P,R));check(!c.returned(m,m.id,Q,R));
        c.disconnect();check(!c.returned(m,m.id,P,R));check(c.pending()!=null);
        c=new ClientCoordinator(j);check("UNKNOWN_DELIVERY".equals(c.state()));
        c.connect("person","phone","session2",P);sync(c);check(!c.ready());
        var query=c.read();check(!c.resolve(query,query.id,P,m.id,"unresolved"));check(j.value!=null);
        check(c.resolve(query,query.id,P,m.id,"returned"));check(!c.ready());sync(c);check(c.ready());
        var old=c.read();var fresh=c.read();check(c.snapshot(fresh,fresh.id,P,S));check(!c.snapshot(old,old.id,P,R));
        var next=c.begin(S);c.uncertain(next);check(!c.returned(next,next.id,P,S));
        c.connect("person","tablet","session3",P);var other=c.read();check(!c.resolve(other,other.id,P,next.id,"returned"));
        c.connect("person","phone","session4",Q);var scope=c.read();check(!c.resolve(scope,scope.id,Q,next.id,"returned"));
        c.connect("person","phone","session5",P);var retryRead=c.read();check(c.resolve(retryRead,retryRead.id,P,next.id,"returned"));sync(c);
        var last=c.begin(R);check(c.returned(last,last.id,P,S));check(j.value==null);check(c.ready());
        var retained=c.begin(S);j.fail=true;
        final ClientCoordinator same=c;
        denied(()->same.returned(retained,retained.id,P,R));check(c.pending()!=null);j.fail=false;
        j.value=new ClientCoordinator.Pending("bad",P,"person","phone","session",R,S);
        denied(()->new ClientCoordinator(j));
        System.out.println("{\"status\":\"passed\",\"assertions\":"+checks+",\"android_runtime\":false,\"transport_effects\":0}");
    }
}
