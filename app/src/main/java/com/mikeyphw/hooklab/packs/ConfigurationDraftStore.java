package com.mikeyphw.hooklab.packs;

import com.mikeyphw.hooklab.sdk.ModuleConfig;
import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import java.io.*;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.Objects;
import java.util.UUID;

/** Private, durable editor state. Does not read or write framework preferences.
 * A reviewed save can retire only its exact revision and confirmed readback. */
final class ConfigurationDraftStore {
    private static final int LEGACY_MAGIC=0x484c4431, MAGIC=0x484c4432, MAX_RECORD=3*ModuleConfig.MAX_BYTES+512;
    private static final Object PROCESS_LOCK=new Object();
    private final Path directory;
    ConfigurationDraftStore(Path directory){this.directory=directory.toAbsolutePath().normalize();}
    static final class Draft {
        final String revision, editing, attempt, dispatchBinding;
        final ModuleConfig.ProfileDocument<?,?> base, previous, document;
        private Draft(String revision,ModuleConfig.ProfileDocument<?,?> base,ModuleConfig.ProfileDocument<?,?> previous,ModuleConfig.ProfileDocument<?,?> document,String editing,String attempt,String dispatchBinding){
            if(revision==null||!revision.matches("[a-f0-9]{32}"))throw new IllegalArgumentException("draft revision");
            this.revision=revision;this.base=checked(base);this.document=checked(document);this.previous=previous==null?null:checked(previous);
            if(!this.base.module().equals(this.document.module())||this.previous!=null&&!this.base.module().equals(this.previous.module())||!this.document.profiles().containsKey(editing))throw new IllegalArgumentException("draft binding");
            this.editing=editing;
            if((attempt==null)!=(dispatchBinding==null)||attempt!=null&&(!token(attempt)||!token(dispatchBinding)))throw new IllegalArgumentException("draft attempt binding");
            this.attempt=attempt;this.dispatchBinding=dispatchBinding;
        }
        boolean pending(){return attempt!=null;}
        boolean dirty(){return !same(base,document);}
        boolean conflicts(ModuleConfig.ProfileDocument<?,?> current,ModuleConfig.ProfileDocument<?,?> prior){return !same(base,current)||!same(previous,prior);}
    }
    /** Provenance must be supplied by a trusted framework adapter. The cached
     * preference view is never sufficient. A fresh direct server observation is only an
     * observation, not a compare-and-swap guarantee against other clients. */
    static final class Observation {
        final String binding;
        final boolean independent;
        final ModuleConfig.ProfileDocument<?,?> current,previous;
        Observation(String binding,boolean independent,ModuleConfig.ProfileDocument<?,?> current,ModuleConfig.ProfileDocument<?,?> previous){
            if(!token(binding))throw new IllegalArgumentException("observation binding");
            this.binding=binding;this.independent=independent;this.current=checked(current);this.previous=previous==null?null:checked(previous);
            if(this.previous!=null&&!this.current.module().equals(this.previous.module()))throw new IllegalArgumentException("observation module");
        }
    }
    static final class Conflict extends IOException {
        private static final long serialVersionUID=1L;
        Conflict(){super("draft revision changed");}
    }
    private static String module(String m){if(!ModuleConfig.MODULE.equals(m)&&!ChatGptConfig.MODULE.equals(m))throw new IllegalArgumentException("unknown module");return m;}
    private static ModuleConfig.ProfileDocument<?,?> checked(ModuleConfig.ProfileDocument<?,?> d){Objects.requireNonNull(d);String text=d.canonical();ModuleConfig.ProfileDocument<?,?> result=ModuleConfig.parseForModule(module(d.module()),text.getBytes(StandardCharsets.UTF_8));if(!result.canonical().equals(text))throw new IllegalArgumentException("noncanonical configuration");return result;}
    private static boolean same(ModuleConfig.ProfileDocument<?,?> a,ModuleConfig.ProfileDocument<?,?> b){return a==null?b==null:b!=null&&a.canonical().equals(b.canonical());}
    private static boolean token(String s){return s!=null&&s.matches("[a-f0-9]{32}");}
    private static String revision(){return UUID.randomUUID().toString().replace("-","");}
    private interface Work<T>{T run()throws IOException;}
    private <T>T locked(String m,Work<T> work)throws IOException{
        module(m);
        synchronized(PROCESS_LOCK){
            Files.createDirectories(directory);
            if(Files.isSymbolicLink(directory)||!Files.isDirectory(directory,LinkOption.NOFOLLOW_LINKS))throw new IOException("unsafe draft directory");
            Path lock=directory.resolve(m+".lock");
            try(FileChannel channel=FileChannel.open(lock,StandardOpenOption.CREATE,StandardOpenOption.WRITE,LinkOption.NOFOLLOW_LINKS); FileLock held=channel.lock()){
                if(!held.isValid())throw new IOException("draft lock unavailable");return work.run();
            }
        }
    }
    private Path path(String m){return directory.resolve(module(m)+".draft");}
    private static void put(DataOutputStream out,ModuleConfig.ProfileDocument<?,?> doc)throws IOException{
        if(doc==null){out.writeInt(0);return;}byte[] data=doc.canonical().getBytes(StandardCharsets.UTF_8);if(data.length==0||data.length>ModuleConfig.MAX_BYTES)throw new IOException("draft document size");out.writeInt(data.length);out.write(data);
    }
    private static ModuleConfig.ProfileDocument<?,?> get(DataInputStream in,String m,boolean optional)throws IOException{
        int n=in.readInt();if(n==0&&optional)return null;if(n<=0||n>ModuleConfig.MAX_BYTES)throw new IOException("draft document size");byte[] data=new byte[n];in.readFully(data);
        ModuleConfig.ProfileDocument<?,?> doc=ModuleConfig.parseForModule(m,data);if(!java.util.Arrays.equals(data,doc.canonical().getBytes(StandardCharsets.UTF_8)))throw new IOException("draft document encoding");return doc;
    }
    private Draft readLocked(String m)throws IOException{
        Path target=path(m);if(!Files.exists(target,LinkOption.NOFOLLOW_LINKS))return null;
        if(!Files.isRegularFile(target,LinkOption.NOFOLLOW_LINKS)||Files.size(target)>MAX_RECORD)throw new IOException("invalid draft file");
        try(DataInputStream in=new DataInputStream(new BufferedInputStream(Files.newInputStream(target,LinkOption.NOFOLLOW_LINKS)))){
            int magic=in.readInt();if(magic!=MAGIC&&magic!=LEGACY_MAGIC)throw new IOException("draft format");String token=in.readUTF(), editing=in.readUTF();
            ModuleConfig.ProfileDocument<?,?> base=get(in,m,false),prev=get(in,m,true),doc=get(in,m,false);
            String attempt=null,binding=null;if(magic==MAGIC&&in.readBoolean()){attempt=in.readUTF();binding=in.readUTF();}
            if(in.read()!=-1)throw new IOException("trailing draft data");return new Draft(token,base,prev,doc,editing,attempt,binding);
        }catch(IllegalArgumentException|ArithmeticException e){throw new IOException("invalid draft document",e);}
    }
    private void writeLocked(Draft value)throws IOException{
        Path target=path(value.base.module()),tmp=Files.createTempFile(directory,".draft-",".tmp");
        try{
            try(FileOutputStream file=new FileOutputStream(tmp.toFile());DataOutputStream out=new DataOutputStream(new BufferedOutputStream(file))){out.writeInt(MAGIC);out.writeUTF(value.revision);out.writeUTF(value.editing);put(out,value.base);put(out,value.previous);put(out,value.document);out.writeBoolean(value.pending());if(value.pending()){out.writeUTF(value.attempt);out.writeUTF(value.dispatchBinding);}out.flush();file.getFD().sync();}
            Files.move(tmp,target,StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
        }finally{Files.deleteIfExists(tmp);}
    }
    private static void expect(Draft actual,String expected)throws Conflict{if(!Objects.equals(actual==null?null:actual.revision,expected))throw new Conflict();}
    Draft read(String m)throws IOException{return locked(m,()->readLocked(m));}
    /** Save a local edit without changing the original conflict baseline. */
    Draft stage(String expected,ModuleConfig.ProfileDocument<?,?> base,ModuleConfig.ProfileDocument<?,?> previous,ModuleConfig.ProfileDocument<?,?> document,String editing)throws IOException{
        String m=module(base.module());return locked(m,()->{Draft old=readLocked(m);expect(old,expected);if(old!=null&&(old.pending()||old.conflicts(base,previous)))throw new Conflict();Draft next=new Draft(revision(),base,previous,document,editing,null,null);writeLocked(next);return next;});
    }
    /** A clean draft records selection only; preserve that selection when the
     * remote frame changes without retaining an obsolete configuration as an edit. */
    Draft refreshClean(String m,String expected,Observation observed)throws IOException{
        return locked(m,()->{Draft old=readLocked(m);expect(old,expected);if(old==null||old.pending()||old.dirty()||!observed.independent||!m.equals(observed.current.module()))throw new Conflict();
            String editing=observed.current.profiles().containsKey(old.editing)?old.editing:observed.current.active();Draft next=new Draft(revision(),observed.current,observed.previous,observed.current,editing,null,null);writeLocked(next);return next;});
    }
    /** Explicit user choice to retain local edits over a freshly observed frame; requires a new review. */
    Draft rebase(String m,String expected,ModuleConfig.ProfileDocument<?,?> current,ModuleConfig.ProfileDocument<?,?> prior)throws IOException{
        return locked(m,()->{Draft old=readLocked(m);expect(old,expected);if(old==null||old.pending()||!m.equals(current.module()))throw new Conflict();Draft next=new Draft(revision(),current,prior,old.document,old.editing,null,null);writeLocked(next);return next;});
    }
    /** Explicitly adopt the independently observed remote configuration. The caller
     * must display the exact latest values and confirm discarding the local draft.
     * No framework write is made, including when resolving an uncertain attempt. */
    void useObserved(String m,String expected,Observation observed)throws IOException{
        locked(m,()->{Draft old=readLocked(m);expect(old,expected);
            if(old==null||!observed.independent||!m.equals(observed.current.module())||old.pending()&&!independentAfter(old,observed))throw new Conflict();
            Files.delete(path(m));return null;});
    }
    /** Explicit discard; callers must display confirmation before invoking. */
    void discard(String m,String expected)throws IOException{locked(m,()->{Draft old=readLocked(m);expect(old,expected);if(old==null||old.pending())throw new Conflict();Files.delete(path(m));return null;});}
    /** Persist the attempt before allowing a transport dispatch. After a process
     * death the marker survives, and ordinary editing/review cannot replay it. */
    Draft beginSave(String m,String expected,Observation observed)throws IOException{
        return locked(m,()->{Draft old=readLocked(m);expect(old,expected);if(old==null||old.pending()||!old.dirty()||!observed.independent||!m.equals(observed.current.module())||old.conflicts(observed.current,observed.previous))throw new Conflict();
            Draft next=new Draft(revision(),old.base,old.previous,old.document,old.editing,revision(),observed.binding);writeLocked(next);return next;});
    }
    private static boolean independentAfter(Draft old,Observation observed){return old!=null&&old.pending()&&observed.independent&&!old.dispatchBinding.equals(observed.binding)&&old.document.module().equals(observed.current.module());}
    /** An ACK, exception, timeout, or reuse of the dispatch observation never
     * retires a draft. Verify exact current and prior from a new independent observation. */
    boolean confirmed(String m,String expected,Observation observed)throws IOException{
        return locked(m,()->{Draft old=readLocked(m);expect(old,expected);if(!independentAfter(old,observed)||!same(old.document,observed.current)||!same(old.base,observed.previous))return false;Files.delete(path(m));return true;});
    }
    /** Explicit review of a new independently observed frame after an uncertain
     * attempt. Keep the user's document, but require a new save review; never
     * infer that the old write was absent merely from an exception or cache. */
    Draft resolveUncertain(String m,String expected,Observation observed)throws IOException{
        return locked(m,()->{Draft old=readLocked(m);expect(old,expected);if(!independentAfter(old,observed)||same(old.document,observed.current)&&same(old.base,observed.previous))throw new Conflict();
            Draft next=new Draft(revision(),observed.current,observed.previous,old.document,old.editing,null,null);writeLocked(next);return next;});
    }
}
