package com.mikeyphw.hooklab.root;

import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Parcel;
import com.topjohnwu.superuser.Shell;
import com.topjohnwu.superuser.ipc.RootService;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.atomic.AtomicBoolean;

/** Companion-only, user-initiated transport. Never executed by a target-app hook. */
final class RootCapabilityClient {
    private static final Executor WORKER=task->{Thread t=new Thread(task,"hooklab-root-capability-phase");t.setDaemon(true);t.start();};
    private static final RootStartupPhase.Observer QUIET=(phase,state,elapsed)->{};
    private RootCapabilityClient(){}
    static String request(Context context,RootCapabilityProtocol.Operation op,int seconds){
        if(!RootCapabilityProtocol.valid(op,seconds)||Looper.myLooper()==Looper.getMainLooper())return "INVALID_REQUEST";
        if(!RootPlatform.claimCapability())return RootPlatform.startupUncertain()?"ROOT_RESTART_REQUIRED":"BUSY";
        Handler main=new Handler(Looper.getMainLooper());Connection connection=new Connection(main);
        Executor ui=task->{if(!main.post(task))throw new RejectedExecutionException();};
        try{
            Shell shell=RootStartupPhase.run("AUTH","ROOT_DENIED","ROOT_DENIED",35000,WORKER,Shell::getShell,QUIET,false,true);
            if(shell==null||!shell.isRoot())return "ROOT_DENIED";
            Intent intent=new Intent(context.getApplicationContext(),RootCapabilityService.class);
            Shell.Task task=RootStartupPhase.run("BIND","ROOT_STARTUP_FAILED","ROOT_STARTUP_FAILED",5000,ui,()->connection.prepare(intent,ui),QUIET,true,false);
            if(task!=null){
                AtomicBoolean died=new AtomicBoolean();
                Shell.Task observed=new Shell.Task(){
                    @Override public void run(java.io.OutputStream in,java.io.InputStream out,java.io.InputStream err)throws java.io.IOException{task.run(in,out,err);}
                    @Override public void shellDied(){died.set(true);task.shellDied();}
                };
                RootStartupPhase.run("LAUNCH","ROOT_STARTUP_FAILED","ROOT_STARTUP_FAILED",10000,WORKER,()->{if(!shell.isRoot())throw new IllegalStateException();shell.execTask(observed);if(died.get())throw new java.io.IOException();return null;},QUIET,true,true);
            }
            IBinder binder=RootStartupPhase.run("READY","ROOT_STARTUP_FAILED","ROOT_STARTUP_FAILED",20000,WORKER,()->{connection.ready.await();return connection.binder;},QUIET,true,true);
            if(binder==null){RootPlatform.markUncertain();return "ROOT_STARTUP_FAILED";}
            return RootStartupPhase.run("IPC","ROOT_OPERATION_UNCERTAIN","ROOT_IPC_FAILED",45000,WORKER,()->call(binder,op,seconds),QUIET,true,true);
        }catch(RootStartupPhase.Failure error){if(error.uncertain)RootPlatform.markUncertain();return RootCapabilityProtocol.result(error.code);}
        catch(InterruptedException error){RootPlatform.markUncertain();Thread.currentThread().interrupt();return "ROOT_OPERATION_UNCERTAIN";}
        catch(RuntimeException error){RootPlatform.markUncertain();return "ROOT_STARTUP_FAILED";}
        finally{connection.close();RootPlatform.releaseCapability();}
    }
    private static String call(IBinder binder,RootCapabilityProtocol.Operation op,int seconds)throws Exception{
        AtomicBoolean dead=new AtomicBoolean();IBinder.DeathRecipient death=()->dead.set(true);
        Parcel data=Parcel.obtain(),reply=Parcel.obtain();boolean linked=false;
        try{
            binder.linkToDeath(death,0);linked=true;
            if(dead.get()||!binder.isBinderAlive())return "ROOT_IPC_FAILED";
            data.writeInterfaceToken(RootCapabilityProtocol.DESCRIPTOR);data.writeInt(seconds);
            if(!binder.transact(op.code,data,reply,0))return "ROOT_IPC_FAILED";
            reply.readException();String result=reply.readString();
            if(dead.get()||reply.dataAvail()!=0)return "ROOT_OPERATION_UNCERTAIN";
            return RootCapabilityProtocol.result(result);
        }finally{data.recycle();reply.recycle();if(linked)try{binder.unlinkToDeath(death,0);}catch(RuntimeException ignored){}}
    }
    private static final class Connection implements ServiceConnection{
        final Handler main;final CountDownLatch ready=new CountDownLatch(1);final AtomicBoolean closed=new AtomicBoolean();
        volatile IBinder binder;boolean attempted;
        Connection(Handler main){this.main=main;}
        Shell.Task prepare(Intent intent,Executor ui){if(closed.get())throw new IllegalStateException();attempted=true;return RootService.bindOrTask(intent,ui,this);}
        void close(){closed.set(true);main.post(this::unbind);}
        private void unbind(){if(attempted){try{RootService.unbind(this);}catch(RuntimeException ignored){}}}
        @Override public void onServiceConnected(ComponentName name,IBinder service){if(closed.get()){unbind();return;}binder=service;ready.countDown();}
        @Override public void onServiceDisconnected(ComponentName name){binder=null;ready.countDown();}
        @Override public void onBindingDied(ComponentName name){onServiceDisconnected(name);}
        @Override public void onNullBinding(ComponentName name){onServiceDisconnected(name);}
    }
}
