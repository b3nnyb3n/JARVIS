package local.jarvis.npuharness;

import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import android.system.*;
import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;

final class Exchange {
    static final String DIR="Download/JARVIS-NPU-Harness/", GRANT="approval.jgrant";
    final Context app;final File spool,inbox; final KeyPair evidence;
    Exchange(Context context)throws Exception {
        app=context.getApplicationContext();spool=PrivateChallenge.directory(app.getFilesDir());
        inbox=grantDirectory(context);
        String alias="jarvis-npu-v3-evidence";KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);
        if(!ks.containsAlias(alias))throw new IOException("existing tablet evidence key missing");
        evidence=new KeyPair(ks.getCertificate(alias).getPublicKey(),(PrivateKey)ks.getKey(alias,null));
    }
    private static File grantDirectory(Context context){
        try{
            File[] fs=context.getExternalMediaDirs();
            if(fs.length==0||fs[0]==null||!Environment.MEDIA_MOUNTED.equals(Environment.getExternalStorageState(fs[0])))return null;
            File folder=new File(fs[0],"jarvis-grant-v3");
            return folder.getCanonicalFile().equals(folder.getAbsoluteFile())&&(folder.isDirectory()||folder.mkdir())?folder:null;
        }catch(Exception e){return null;}
    }
    static void syncDir(File dir)throws Exception{
        FileDescriptor fd=Os.open(dir.getPath(),OsConstants.O_RDONLY,0);try{Os.fsync(fd);}finally{Os.close(fd);}
    }
    static byte[] bounded(File f,int cap)throws IOException{
        if(!f.getCanonicalFile().equals(f.getAbsoluteFile()))throw new IOException("indirect input");
        try(InputStream in=Files.newInputStream(f.toPath(),LinkOption.NOFOLLOW_LINKS);ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] b=new byte[1024];int n;while((n=in.read(b))!=-1){if(out.size()+n>cap)throw new IOException("input exceeds bound");out.write(b,0,n);}return out.toByteArray();}
    }
    String challenge()throws IOException {
        return PrivateChallenge.read(app.getFilesDir());
    }
    byte[] grant()throws IOException{
        if(inbox==null)throw new IOException("USB grant inbox unavailable");
        String[] files=inbox.list();if(files==null)throw new IOException("USB inbox unreadable");
        for(String n:files)if(!n.equals(GRANT)&&!n.equals("ready.jproof"))throw new IOException("conflicting grant inbox");
        if(files.length==0)return null;
        return bounded(new File(inbox,GRANT),4096);
    }
    static String digest(InputStream input)throws Exception{
        try(InputStream in=input){
            if(in==null)throw new IOException("missing stream");
            MessageDigest d=MessageDigest.getInstance("SHA-256");byte[] b=new byte[32768];int n,total=0;
            while((n=in.read(b))!=-1){total+=n;if(total>EvidencePack.MAX)throw new IOException("snapshot bound");d.update(b,0,n);}
            StringBuilder s=new StringBuilder();for(byte v:d.digest())s.append(String.format(Locale.ROOT,"%02x",v&255));return s.toString();
        }
    }
    String save(String phase,Map<String,String> meta,List<EvidencePack.Entry> records)throws Exception{
        String[] files=spool.list();if(files==null||files.length>=80)throw new IOException("private snapshot limit");
        String id=UUID.randomUUID().toString();meta.put("phase",phase);meta.put("snapshot",id);
        File tmp=new File(spool,id+".tmp"),dst=new File(spool,"jarvis-npu3-"+id+"-"+phase+".jnpu");
        EvidencePack.write(tmp,meta,evidence.getPublic(),evidence.getPrivate(),records);
        if(!tmp.renameTo(dst))throw new IOException("private snapshot rename");syncDir(spool);
        return publish(dst);
    }
    File preflight()throws IOException{
        File[] fs=spool.listFiles((d,n)->n.endsWith("-preflight.jnpu"));
        if(fs==null||fs.length>1)throw new IOException("ambiguous preflight");return fs.length==0?null:fs[0];
    }
    void replayExports()throws Exception{
        File[] fs=spool.listFiles((d,n)->n.endsWith(".jnpu"));if(fs==null||fs.length>64)throw new IOException("snapshot list");
        for(File f:fs)publish(f);
    }
    private String publish(File f)throws Exception {
        String name=f.getName();
        if(!name.matches("jarvis-npu3-[0-9a-f-]{36}-(preflight|partial|terminal|recovery|failure)\\.jnpu"))throw new IOException("snapshot name");
        ContentResolver cr=app.getContentResolver();Uri rows=MediaStore.Downloads.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY);
        String hash=digest(new FileInputStream(f));Uri row=null;
        String[] cols={"_id","owner_package_name","is_pending","_display_name","relative_path"};
        try(Cursor c=cr.query(rows,cols,"relative_path=? AND _display_name=?",new String[]{DIR,name},null)){
            if(c==null||c.getCount()>1)throw new IOException("ambiguous Downloads row");
            if(c.moveToFirst()){
                if(!app.getPackageName().equals(c.getString(1))||c.getInt(2)!=0)throw new IOException("existing publication unconfirmed");
                row=ContentUris.withAppendedId(rows,c.getLong(0));
                if(!digest(cr.openInputStream(row)).equals(hash))throw new IOException("published bytes changed");
                return hash;
            }
        }
        ContentValues v=new ContentValues();v.put("_display_name",name);v.put("mime_type","application/octet-stream");
        v.put("relative_path",DIR);v.put("is_pending",1);row=cr.insert(rows,v);
        if(row==null)throw new IOException("Downloads insertion failed");
        ParcelFileDescriptor descriptor=cr.openFileDescriptor(row,"w");if(descriptor==null)throw new IOException("missing Downloads descriptor");
        try(FileOutputStream out=new ParcelFileDescriptor.AutoCloseOutputStream(descriptor);FileInputStream in=new FileInputStream(f)){
            byte[] b=new byte[32768];int n;while((n=in.read(b))!=-1)out.write(b,0,n);out.flush();out.getFD().sync();
        }
        if(!digest(cr.openInputStream(row)).equals(hash))throw new IOException("pending export mismatch");
        v.clear();v.put("is_pending",0);if(cr.update(row,v,null,null)!=1)throw new IOException("publication unconfirmed");
        try(Cursor c=cr.query(row,cols,null,null,null)){
            if(c==null||!c.moveToFirst()||!app.getPackageName().equals(c.getString(1))||c.getInt(2)!=0||
                !name.equals(c.getString(3))||!DIR.equals(c.getString(4)))throw new IOException("published location unconfirmed");
        }
        if(!digest(cr.openInputStream(row)).equals(hash))throw new IOException("published export mismatch");
        return hash;
    }
}

