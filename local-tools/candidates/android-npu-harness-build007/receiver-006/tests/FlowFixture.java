package local.jarvis.npuharness;

import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.security.spec.*;
import java.util.*;

public final class FlowFixture {
    public static void main(String[] args)throws Exception{
        File folder=new File(args[1]);Properties p=new Properties();
        try(InputStream in=new FileInputStream(new File(folder,"fields"))){p.load(in);}
        if(args[0].equals("grant")){
            byte[] issuer=Files.readAllBytes(new File(folder,"issuer").toPath());
            Grant g=Grant.verify(Files.readAllBytes(new File(folder,"approval").toPath()),issuer,p.getProperty("apk"),p.getProperty("scope"),p.getProperty("challenge"),
                p.getProperty("device_key_sha256"),p.getProperty("preflight_sha256"),Long.parseLong(args[2]));
            Grant.verifyWitness(Files.readAllBytes(new File(folder,"witness").toPath()),issuer,g.hash);
            System.out.println(g.id);return;
        }
        File ledger=new File(folder,"ledger");
        if(!ledger.mkdir())throw new IOException("disposable ledger exists");
        if(!EvidencePack.unused(ledger))throw new AssertionError();
        Journal j=new Journal(ledger,p.getProperty("apk"),d->{});
        for(String k:EvidencePack.KEYS){
            File input=new File(folder,k+".input");if(input.exists())j.write(k,Files.readAllBytes(input.toPath()));
        }
        if(args[0].equals("orphan"))Files.write(new File(ledger,"session.commit").toPath(),new byte[]{1},StandardOpenOption.CREATE_NEW);
        boolean used=!EvidencePack.unused(ledger);
        if(used!=Boolean.parseBoolean(args[2]))throw new AssertionError("unused gate");
        if(args[0].equals("recovered"))j=new Journal(ledger,p.getProperty("apk"),d->{});
        KeyFactory k=KeyFactory.getInstance("EC");
        PublicKey pub=k.generatePublic(new X509EncodedKeySpec(Files.readAllBytes(new File(folder,"spki").toPath())));
        byte[] oneUse=new BufferedReader(new InputStreamReader(System.in)).readLine().getBytes("US-ASCII");
        PrivateKey priv=k.generatePrivate(new PKCS8EncodedKeySpec(Base64.getDecoder().decode(oneUse)));
        Map<String,String> fields=new TreeMap<>();for(String n:p.stringPropertyNames())fields.put(n,p.getProperty(n));
        EvidencePack.write(new File(folder,"snapshot.jnpu"),fields,pub,priv,EvidencePack.collect(ledger,j,Files.readAllBytes(new File(folder,"device.input").toPath())));
    }
}
