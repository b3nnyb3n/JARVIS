package local.jarvis.npuharness;

import java.io.*;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.Arrays;

/** Immutable per-session admissions and two-part commits in app-private storage. A partial file consumes its ID. */
final class Journal {
    private final File root;
    private final String binding;
    static final int LIMIT = 1024 * 1024;
    interface DirectorySync { void sync(File dir) throws Exception; }
    private final DirectorySync directorySync;
    private final java.util.Map<String,String> confirmed = new java.util.HashMap<>();
    static final class Evidence {
        final String publication;
        final byte[] original;
        Evidence(String publication, byte[] original) { this.publication=publication; this.original=original; }
    }
    Journal(File root, String binding, DirectorySync directorySync) {
        this.root = root; this.binding = binding; this.directorySync = directorySync;
    }
    private Path path(String key, String suffix) throws IOException {
        if (!key.matches("[a-z0-9-]{1,64}")) throw new IOException("bad record key");
        return new File(root, key + suffix).toPath();
    }
    static String digest(byte[] data) throws Exception {
        StringBuilder s=new StringBuilder();
        for(byte b:MessageDigest.getInstance("SHA-256").digest(data)) s.append(String.format(java.util.Locale.ROOT,"%02x",b&255));
        return s.toString();
    }
    boolean exists(String key) throws IOException {
        return Files.exists(path(key,".json")) || Files.exists(path(key,".commit"));
    }
    private void unique(Path p, byte[] bytes) throws Exception {
        if (bytes.length == 0 || bytes.length > LIMIT) throw new IOException("record bound");
        try(FileChannel ch=FileChannel.open(p,StandardOpenOption.CREATE_NEW,StandardOpenOption.WRITE)) {
            ByteBuffer b=ByteBuffer.wrap(bytes);
            while(b.hasRemaining()) ch.write(b);
            ch.force(true);
        }
        if(!Arrays.equals(bytes,bounded(p))) throw new IOException("record readback");
        directorySync.sync(root);
    }
    private byte[] bounded(Path p) throws IOException {
        long n=Files.size(p);
        if(n<=0 || n>LIMIT)throw new IOException("invalid record length");
        try(DataInputStream in=new DataInputStream(Files.newInputStream(p))){
            byte[] b=new byte[(int)n];in.readFully(b);if(in.read()!=-1)throw new IOException("changed record");return b;
        }
    }
    private byte[] seal(String key,byte[] raw)throws Exception {
        return (binding+"\n"+key+"\n"+digest(raw)).getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }
    String write(String key,byte[] raw)throws Exception {
        if(exists(key)) throw new IOException("record identity consumed");
        unique(path(key,".json"),raw);
        unique(path(key,".commit"),seal(key,raw));
        if(!Arrays.equals(raw,checkedPair(key)))throw new IOException("commit readback");
        String hash=digest(raw);
        confirmed.put(key,hash);
        return hash;
    }
    private byte[] checkedPair(String key)throws Exception {
        byte[] raw=bounded(path(key,".json"));
        if(!Arrays.equals(bounded(path(key,".commit")),seal(key,raw)))throw new IOException("commit mismatch");
        return raw;
    }
    byte[] read(String key)throws Exception {
        byte[] raw=checkedPair(key);
        if(!digest(raw).equals(confirmed.get(key)))throw new IOException("live publication unconfirmed");
        return raw;
    }
    Evidence inspect(String key)throws Exception {
        byte[] original;
        try { original=bounded(path(key,".json")); }
        catch(IOException e){return new Evidence("UNCONFIRMED_MISSING_OR_UNREADABLE_DATA",null);}
        try {
            byte[] checked=checkedPair(key);
            if(!Arrays.equals(original,checked))return new Evidence("UNCONFIRMED_CHANGED_RECORD",original);
            String status=digest(checked).equals(confirmed.get(key)) ?
                "CONFIRMED_IN_THIS_WRITER" : "RECOVERED_MATCHING_BYTES_LIVE_PUBLICATION_UNCONFIRMED";
            return new Evidence(status,original);
        } catch(IOException e){return new Evidence("UNCONFIRMED_PARTIAL_OR_MISMATCH",original);}
    }
}
