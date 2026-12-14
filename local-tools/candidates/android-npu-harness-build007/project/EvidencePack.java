package local.jarvis.npuharness;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;

final class EvidencePack {
    static final String FORMAT="JARVIS-NPU-EVIDENCE/3";
    static final int MAX=28*1024*1024;
    static final List<String> KEYS;
    static{
        List<String> keys=new ArrayList<>(Arrays.asList("session","identity"));
        for(int g=1;g<=2;g++){
            for(String suffix:new String[]{"create","init","release-start","release"})keys.add("g"+g+"-"+suffix);
            for(int j=1;j<=g;j++)for(String suffix:new String[]{"job","admit","return","output","accepted"})
                keys.add("g"+g+"-j"+j+"-"+suffix);
        }
        keys.add("final");KEYS=Collections.unmodifiableList(keys);
    }
    static final class Entry{
        final String key,status;final byte[] data;
        Entry(String key,String status,byte[] data){this.key=key;this.status=status;this.data=data;}
    }
    // Only fixed ASCII identifiers, digests and base64 go into the signed JSON header.
    static String quote(String s)throws IOException{
        if(!s.matches("[a-zA-Z0-9/+=_.:-]{0,1024}"))throw new IOException("unsupported header value");
        return "\""+s+"\"";
    }
    static void write(File out,Map<String,String> meta,PublicKey pub,PrivateKey priv,List<Entry> entries)throws Exception{
        List<String> names=new ArrayList<>();names.add("device");names.addAll(KEYS);
        if(entries.size()!=names.size())throw new IOException("incomplete index");
        StringBuilder j=new StringBuilder("{\"format\":"+quote(FORMAT));
        for(Map.Entry<String,String> m:meta.entrySet())j.append(",").append(quote(m.getKey())).append(":").append(quote(m.getValue()));
        j.append(",\"public_key\":").append(quote(Base64.getEncoder().encodeToString(pub.getEncoded()))).append(",\"records\":[");
        int total=0;
        for(int i=0;i<entries.size();i++){
            Entry e=entries.get(i);int n=e.data==null?0:e.data.length;
            if(!names.get(i).equals(e.key)||n>Journal.LIMIT)throw new IOException("record outside bounds");
            total+=n;if(total>MAX-65536)throw new IOException("evidence budget");
            if(i!=0)j.append(",");
            j.append("{\"key\":").append(quote(e.key)).append(",\"publication\":").append(quote(e.status))
                .append(",\"bytes\":").append(n).append(",\"sha256\":").append(e.data==null?"null":quote(Journal.digest(e.data))).append("}");
        }
        byte[] header=j.append("]}").toString().getBytes(StandardCharsets.UTF_8);
        if(header.length>32768)throw new IOException("index bound");
        Signature sig=Signature.getInstance("SHA256withECDSA");sig.initSign(priv);sig.update(header);byte[] signed=sig.sign();
        if(!out.createNewFile())throw new IOException("snapshot identity already exists");
        try(FileOutputStream file=new FileOutputStream(out);DataOutputStream stream=new DataOutputStream(file)){
            stream.writeInt(header.length);stream.write(header);stream.writeInt(signed.length);stream.write(signed);
            for(Entry e:entries)if(e.data!=null)stream.write(e.data);
            stream.flush();file.getFD().sync();
        }
    }
    static List<Entry> collect(File root,Journal ledger,byte[] device)throws Exception{
        List<Entry> entries=new ArrayList<>();entries.add(new Entry("device","OBSERVED",device));
        Set<String> files=new HashSet<>(Arrays.asList(Objects.requireNonNull(root.list(),"private ledger unavailable")));
        for(String k:KEYS){
            boolean raw=files.contains(k+".json"),seal=files.contains(k+".commit");
            if(!raw){entries.add(new Entry(k,seal?"ORPHAN_COMMIT":"ABSENT",null));continue;}
            Journal.Evidence seen=ledger.inspect(k);
            entries.add(new Entry(k,seal?seen.publication:"PARTIAL_DATA_ONLY",seen.original));
        }
        return entries;
    }
    static boolean unused(File root)throws IOException{
        String[] items=root.list();if(items==null)throw new IOException("cannot inspect private ledger");
        for(String n:items)if(!n.equals("operator-v3"))return false;
        return true;
    }
}

