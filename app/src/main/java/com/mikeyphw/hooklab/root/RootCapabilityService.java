package com.mikeyphw.hooklab.root;

import android.content.Intent;
import android.os.Binder;
import android.os.IBinder;
import android.os.Parcel;
import android.os.RemoteException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import com.topjohnwu.superuser.ipc.RootService;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;

/** Private companion-UID root broker. Only the installed, byte-verified recovery helper is callable. */
public final class RootCapabilityService extends RootService {
    private static final String MODULE="/data/adb/modules/hooklab-root01";
    private static final int MAX_ASSET=65536;
    private static boolean rootDirectory(String path)throws Exception{
        StructStat s=Os.lstat(path);
        return OsConstants.S_ISDIR(s.st_mode)&&s.st_uid==0&&(s.st_mode&0022)==0;
    }
    private static byte[] bytes(InputStream source,int maximum)throws Exception{
        try(InputStream in=source;ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] buffer=new byte[1024];int read;
            while((read=in.read(buffer))!=-1){if(out.size()+read>maximum)throw new IllegalArgumentException("bounded data refused");out.write(buffer,0,read);}
            return out.toByteArray();
        }
    }
    private boolean verifiedHelper()throws Exception{
        for(String path:List.of("/data/adb","/data/adb/modules",MODULE))if(!rootDirectory(path))return false;
        for(String name:List.of("lease.sh","service.sh","uninstall.sh")){
            File file=new File(MODULE,name);StructStat st=Os.lstat(file.getPath());
            if(!OsConstants.S_ISREG(st.st_mode)||st.st_uid!=0||(st.st_mode&0777)!=0700||st.st_size>MAX_ASSET)return false;
            byte[] installed=bytes(new FileInputStream(file),MAX_ASSET);
            byte[] bundled=bytes(getAssets().open("root01/"+name),MAX_ASSET);
            if(!MessageDigest.isEqual(installed,bundled))return false;
        }
        return true;
    }
    private String execute(RootCapabilityProtocol.Operation operation,int seconds){
        if(Os.getuid()!=0)return "NOT_ROOT";
        if(!new File(MODULE).isDirectory())return "HELPER_UNAVAILABLE";
        try{if(!verifiedHelper())return "HELPER_UNVERIFIED";}catch(Exception error){return "HELPER_UNVERIFIED";}
        Process process=null;
        try{
            List<String> argv=new ArrayList<>(Arrays.asList("/system/bin/sh",MODULE+"/lease.sh",operation.verb));
            if(operation==RootCapabilityProtocol.Operation.ACQUIRE)argv.add(Integer.toString(seconds));
            ProcessBuilder builder=new ProcessBuilder(argv).redirectErrorStream(true);
            builder.environment().clear();builder.environment().put("PATH","/system/bin");
            process=builder.start();process.getOutputStream().close();
            final Process child=process;
            FutureTask<byte[]> reader=new FutureTask<>(()->bytes(child.getInputStream(),128));
            Thread drain=new Thread(reader,"hooklab-root-capability-result");drain.setDaemon(true);drain.start();
            if(!process.waitFor(38,TimeUnit.SECONDS)){process.destroyForcibly();return "ROOT_OPERATION_UNCERTAIN";}
            String code=new String(reader.get(2,TimeUnit.SECONDS),StandardCharsets.US_ASCII).trim();
            String checked=RootCapabilityProtocol.result(code);
            if(process.exitValue()!=0&&(checked.equals("LEASE_ACTIVE")||checked.equals("RESTORED")||checked.equals("IDLE")||checked.equals("MANUAL_ON")))return "ROOT_OPERATION_UNCERTAIN";
            return checked;
        }catch(InterruptedException interrupted){Thread.currentThread().interrupt();return "ROOT_OPERATION_UNCERTAIN";}
        catch(Exception error){return "ROOT_OPERATION_UNCERTAIN";}
        finally{if(process!=null){process.destroyForcibly();try{process.getInputStream().close();}catch(Exception ignored){}}}
    }
    @Override public IBinder onBind(Intent intent){
        final int allowedUid=getApplicationInfo().uid;
        return new Binder(){
            @Override protected boolean onTransact(int code,Parcel data,Parcel reply,int flags)throws RemoteException{
                if(code==INTERFACE_TRANSACTION){if(reply!=null)reply.writeString(RootCapabilityProtocol.DESCRIPTOR);return reply!=null;}
                if(reply==null||(flags&IBinder.FLAG_ONEWAY)!=0)return false;
                data.enforceInterface(RootCapabilityProtocol.DESCRIPTOR);
                if(!RootCapabilityProtocol.owner(allowedUid,Binder.getCallingUid()))throw new SecurityException("Root capability caller refused");
                final RootCapabilityProtocol.Operation operation;
                try{operation=RootCapabilityProtocol.Operation.decode(code);}catch(IllegalArgumentException refused){return false;}
                if(data.dataAvail()!=4)throw new SecurityException("Invalid root capability payload");
                int seconds=data.readInt();
                if(data.dataAvail()!=0||!RootCapabilityProtocol.valid(operation,seconds))throw new SecurityException("Invalid root capability request");
                String result=execute(operation,seconds);
                reply.writeNoException();reply.writeString(RootCapabilityProtocol.result(result));return true;
            }
        };
    }
}
