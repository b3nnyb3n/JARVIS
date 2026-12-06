package local.jarvis.nativeapp;

import java.util.Objects;
import java.util.UUID;

/** Transient presentation coordination plus one durable delivery pointer.
 * No task, conversation, approval or intelligence store lives on the client.
 * The journal MUST commit before transport submission. Reconnect only reads.
 */
public final class ClientCoordinator {
    public interface Journal { Pending load(); void save(Pending value); }
    public static final class Pending {
        public final String id, project, principal, device, session, revision, digest;
        public Pending(String id, String project, String principal, String device,
                       String session, String revision, String digest) {
            this.id=id; this.project=project; this.principal=principal; this.device=device;
            this.session=session; this.revision=revision; this.digest=digest;
        }
    }
    public static final class Ticket {
        public final String id, project;
        public final long generation;
        public final boolean mutation;
        private Ticket(String id, String project, long generation, boolean mutation) {
            this.id=id; this.project=project; this.generation=generation; this.mutation=mutation;
        }
    }
    private final Journal journal;
    private Pending pending;
    private String principal, device, session, project, revision;
    private long generation;
    private boolean connected;
    private String state;

    public ClientCoordinator(Journal journal) {
        this.journal=Objects.requireNonNull(journal); pending=journal.load();
        if(pending!=null) require(hex(pending.id,32)&&hex(pending.project,32)&&hex(pending.revision,64)
            &&hex(pending.digest,64)&&nonempty(pending.principal)&&nonempty(pending.device)&&nonempty(pending.session),"Corrupt delivery pointer; inspect without deleting");
        state=pending==null ? "HELD" : "UNKNOWN_DELIVERY";
    }
    public synchronized void connect(String principal, String device, String session, String project) {
        require(nonempty(principal)&&nonempty(device)&&nonempty(session)&&hex(project,32),"Identity/project required");
        this.principal=principal;this.device=device;this.session=session;this.project=project;
        connected=true;revision=null;generation++;
        state=pending==null ? "RESYNC_REQUIRED" : "UNKNOWN_DELIVERY";
    }
    public synchronized void disconnect() {
        connected=false;revision=null;generation++;
        state=pending==null ? "HELD" : "UNKNOWN_DELIVERY";
    }
    public synchronized Ticket read() {
        require(connected,"Connection held");
        // Every new request invalidates older responses, including a stale snapshot.
        return new Ticket(id(),project,++generation,false);
    }
    public synchronized boolean snapshot(Ticket t, String responseId, String responseProject, String revision) {
        if (!matches(t,responseId,responseProject) || t.mutation || !hex(revision,64)) return false;
        this.revision=revision;state=pending==null ? "READY" : "UNKNOWN_DELIVERY";return true;
    }
    public synchronized Ticket begin(String inputDigest) {
        require(connected && revision!=null && pending==null && hex(inputDigest,64),"Resync or delivery review required");
        Pending p=new Pending(id(),project,principal,device,session,revision,inputDigest);
        journal.save(p); // Failure prevents dispatch. Do not move this after transport.
        pending=p;state="AWAITING_RECEIPT";
        return new Ticket(p.id,p.project,++generation,true);
    }
    public synchronized boolean returned(Ticket t, String responseId, String responseProject, String revision) {
        if (!matches(t,responseId,responseProject)||!t.mutation||pending==null||!pending.id.equals(t.id)||!hex(revision,64)) return false;
        journal.save(null);pending=null;this.revision=revision;state="READY";return true;
    }
    public synchronized void uncertain(Ticket t) {
        if (t!=null && t.generation==generation) {
            revision=null;generation++;state=pending==null?"RESYNC_REQUIRED":"UNKNOWN_DELIVERY";
        }
    }
    public synchronized boolean refused(Ticket t, String responseId, String responseProject,
            String commandDigest, String sentDigest, String principal, String device, String session, String admission) {
        if (!matches(t,responseId,responseProject)||!t.mutation||pending==null||!pending.id.equals(t.id)
            ||!"not_admitted".equals(admission)||!hex(commandDigest,64)||!commandDigest.equals(sentDigest)
            ||!pending.principal.equals(principal)||!pending.device.equals(device)||!pending.session.equals(session)) return false;
        journal.save(null);pending=null;revision=null;generation++;state="RESYNC_REQUIRED";return true;
    }
    public synchronized boolean resolve(Ticket t, String responseId, String responseProject, String commandId, String receiptState) {
        if (!matches(t,responseId,responseProject)||t.mutation||pending==null||!pending.id.equals(commandId)
            ||!pending.project.equals(project)||!pending.principal.equals(principal)||!pending.device.equals(device)) return false;
        // An unresolved receipt must be inspected, never silently converted to success.
        if (!"returned".equals(receiptState)) {state="UNKNOWN_DELIVERY";return false;}
        journal.save(null);pending=null;revision=null;state="RESYNC_REQUIRED";return true;
    }
    public synchronized Pending pending() {return pending;}
    public synchronized boolean canReconcile() {
        return connected && pending!=null && pending.project.equals(project)
            && pending.principal.equals(principal) && pending.device.equals(device);
    }
    public synchronized boolean resolveClosure(Ticket t, String responseId, String responseProject, Pending original) {
        if (!matches(t,responseId,responseProject) || !canReconcile() || original==null
            || !pending.id.equals(original.id) || !pending.project.equals(original.project)
            || !pending.principal.equals(original.principal) || !pending.device.equals(original.device)
            || !pending.session.equals(original.session) || !pending.revision.equals(original.revision)
            || !pending.digest.equals(original.digest)) return false;
        // Exact durable block proof only; a fresh snapshot precedes any NEW action.
        journal.save(null);pending=null;revision=null;generation++;state="RESYNC_REQUIRED";return true;
    }
    public synchronized boolean closedReply(Ticket t, String responseId, String responseProject,
            String commandId, String receiptState, Pending original) {
        // A direct CLOSED envelope identifies the blocked original, never a lookup.
        if (!"closed_without_admission".equals(receiptState) || !Objects.equals(responseId,commandId)) return false;
        return original!=null && Objects.equals(commandId,original.id)
            && resolveClosure(t,responseId,responseProject,original);
    }
    public synchronized String state() {return state;}
    public synchronized String revision() {return revision;}
    public synchronized boolean ready() {return connected && pending==null && revision!=null;}
    public synchronized boolean current(Ticket ticket) {return ticket!=null&&connected&&ticket.generation==generation;}
    private boolean matches(Ticket t,String id,String project) {
        return t!=null&&connected&&generation==t.generation&&this.project.equals(project)&&t.project.equals(project)&&t.id.equals(id);
    }
    private static String id() {return UUID.randomUUID().toString().replace("-","");}
    private static boolean hex(String s,int size) {return s!=null && s.matches("[0-9a-f]{"+size+"}");}
    private static boolean nonempty(String s) {return s!=null&&!s.isEmpty()&&s.length()<=100;}
    private static void require(boolean ok,String why) {if(!ok)throw new IllegalStateException(why);}
}
