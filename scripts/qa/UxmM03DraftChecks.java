package com.mikeyphw.hooklab.packs;

import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import com.mikeyphw.hooklab.sdk.ModuleConfig;
import java.io.IOException;
import java.nio.file.*;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

/** Real filesystem/JVM behavior, no Android or framework simulation. */
public final class UxmM03DraftChecks {
    private static int count;
    private static void require(boolean value){count++;if(!value)throw new AssertionError("check "+count);}
    private interface Action{void run()throws Exception;}
    private static void refuses(Class<? extends Exception> expected,Action action)throws Exception{try{action.run();throw new AssertionError("unexpected success");}catch(Exception e){require(expected.isInstance(e));}}
    private static ChatGptConfig.Document draft(){return ChatGptConfig.defaults().put("quiet",new ChatGptConfig.Options(false,true,1200)).choose("quiet").override("quiet");}
    private static ConfigurationDraftStore.Observation observation(int binding,boolean independent,ModuleConfig.ProfileDocument<?,?> current,ModuleConfig.ProfileDocument<?,?> prior){return new ConfigurationDraftStore.Observation(String.format(java.util.Locale.ROOT,"%032x",binding),independent,current,prior);}
    public static void main(String[] args)throws Exception{
        Path root=Path.of(args[1]);ConfigurationDraftStore store=new ConfigurationDraftStore(root);ChatGptConfig.Document base=ChatGptConfig.defaults(),edit=draft();
        switch(args[0]){
            case "write": {
                require(store.read("chatgpt")==null);ConfigurationDraftStore.Draft d=store.stage(null,base,null,edit,"quiet");require(d.dirty());require(!d.conflicts(base,null));
                ModuleConfig.Document word=ModuleConfig.defaults();store.stage(null,word,null,word.put("warm",new ModuleConfig.Filter(true,128,"warm")),"warm");
                require(store.read("wordmaster").dirty());require(store.read("chatgpt").document.digest().equals(edit.digest()));break;
            }
            case "verify": {
                ConfigurationDraftStore.Draft d=store.read("chatgpt");require(d.document.digest().equals(edit.digest()));require(d.editing.equals("quiet"));require(d.base.digest().equals(base.digest()));require(d.previous==null);require(d.dirty());
                require(store.read("wordmaster").editing.equals("warm"));
                refuses(ConfigurationDraftStore.Conflict.class,()->store.stage(null,base,null,base,"default"));
                refuses(ConfigurationDraftStore.Conflict.class,()->store.stage(d.revision,edit,null,base,"default"));
                refuses(IllegalArgumentException.class,()->store.stage(d.revision,base,null,ModuleConfig.defaults(),"default"));
                refuses(IllegalArgumentException.class,()->store.stage(d.revision,base,null,edit,"missing"));
                require(!store.confirmed("chatgpt",d.revision,observation(1,true,edit,null)));require(store.read("chatgpt").revision.equals(d.revision));
                require(!store.confirmed("chatgpt",d.revision,observation(1,false,edit,base)));
                ChatGptConfig.Document remote=base.put("default",new ChatGptConfig.Options(true,false,2000));
                require(d.conflicts(remote,null));require(d.conflicts(base,remote));
                ConfigurationDraftStore.Draft rebased=store.rebase("chatgpt",d.revision,remote,base);require(!rebased.conflicts(remote,base));require(rebased.document.digest().equals(edit.digest()));require(!rebased.revision.equals(d.revision));
                refuses(ConfigurationDraftStore.Conflict.class,()->store.discard("chatgpt",d.revision));
                refuses(ConfigurationDraftStore.Conflict.class,()->store.confirmed("chatgpt",d.revision,observation(1,true,edit,base)));
                refuses(ConfigurationDraftStore.Conflict.class,()->store.beginSave("chatgpt",rebased.revision,observation(1,false,remote,base)));
                ConfigurationDraftStore.Draft attempt=store.beginSave("chatgpt",rebased.revision,observation(1,true,remote,base));require(attempt.pending());require(!attempt.revision.equals(rebased.revision));
                require(!store.confirmed("chatgpt",attempt.revision,observation(1,true,edit,remote)));require(!store.confirmed("chatgpt",attempt.revision,observation(2,false,edit,remote)));
                require(!store.confirmed("chatgpt",attempt.revision,observation(2,true,edit,base)));
                refuses(ConfigurationDraftStore.Conflict.class,()->store.discard("chatgpt",attempt.revision));refuses(ConfigurationDraftStore.Conflict.class,()->store.beginSave("chatgpt",attempt.revision,observation(2,true,remote,base)));
                require(store.confirmed("chatgpt",attempt.revision,observation(2,true,edit,remote)));require(store.read("chatgpt")==null);
                ConfigurationDraftStore.Draft clean=store.stage(null,base,null,base,"default");require(!clean.dirty());require(!store.confirmed("chatgpt",clean.revision,observation(1,true,base,base)));store.discard("chatgpt",clean.revision);
                require(store.read("chatgpt")==null);require(store.read("wordmaster").dirty());
                List<ConfigurationDiff.Change> changes=ConfigurationDiff.between(base,edit);require(changes.size()==6);require(changes.stream().anyMatch(c->c.field==ConfigurationDiff.Field.APP_OVERRIDE&&c.before.equals("")&&c.after.equals("quiet")));require(changes.stream().anyMatch(c->c.field==ConfigurationDiff.Field.SHOW_RUN&&Boolean.FALSE.equals(c.after)));
                require(ConfigurationDiff.between(base,base).isEmpty());require(ConfigurationDiff.between(edit,base).stream().anyMatch(c->c.field==ConfigurationDiff.Field.PROFILE&&Boolean.FALSE.equals(c.after)));
                ModuleConfig.Document word=ModuleConfig.defaults();List<ConfigurationDiff.Change> wc=ConfigurationDiff.between(word,word.put("default",new ModuleConfig.Filter(true,40,"neutral")));require(wc.size()==3);require(wc.stream().anyMatch(c->c.field==ConfigurationDiff.Field.OPACITY&&c.after.equals(40)));
                refuses(IllegalArgumentException.class,()->ConfigurationDiff.between(base,word));
                refuses(IllegalArgumentException.class,()->store.read("../escape"));
                // Independent concurrent editors cannot silently overwrite each other.
                ExecutorService pool=Executors.newFixedThreadPool(2);AtomicInteger won=new AtomicInteger(),lost=new AtomicInteger();
                try{CountDownLatch start=new CountDownLatch(1);Callable<Void> work=()->{start.await();try{new ConfigurationDraftStore(root).stage(null,base,null,edit,"quiet");won.incrementAndGet();}catch(ConfigurationDraftStore.Conflict e){lost.incrementAndGet();}return null;};Future<Void> a=pool.submit(work),b=pool.submit(work);start.countDown();a.get(5,TimeUnit.SECONDS);b.get(5,TimeUnit.SECONDS);require(won.get()==1&&lost.get()==1);}finally{pool.shutdownNow();}
                ConfigurationDraftStore.Draft last=store.read("chatgpt");store.discard("chatgpt",last.revision);
                Path record=root.resolve("chatgpt.draft");Files.write(record,new byte[]{1,2,3});refuses(IOException.class,()->store.read("chatgpt"));refuses(IOException.class,()->store.stage(null,base,null,edit,"quiet"));require(Files.size(record)==3);Files.delete(record);
                Path victim=root.resolve("outside");Files.writeString(victim,"untouched");Files.createSymbolicLink(record,victim);refuses(IOException.class,()->store.read("chatgpt"));require(Files.readString(victim).equals("untouched"));Files.delete(record);
                require(store.read("wordmaster").dirty());
                ConfigurationDraftStore.Draft next=store.stage(null,base,null,edit,"quiet");require(store.beginSave("chatgpt",next.revision,observation(3,true,base,null)).pending());break;
            }
            case "reconcile": {
                ConfigurationDraftStore.Draft pending=store.read("chatgpt");require(pending.pending());require(pending.document.digest().equals(edit.digest()));
                require(!store.confirmed("chatgpt",pending.revision,observation(3,true,edit,base)));
                refuses(ConfigurationDraftStore.Conflict.class,()->store.stage(pending.revision,base,null,base,"default"));
                refuses(ConfigurationDraftStore.Conflict.class,()->store.rebase("chatgpt",pending.revision,base,null));
                refuses(ConfigurationDraftStore.Conflict.class,()->store.resolveUncertain("chatgpt",pending.revision,observation(4,false,base,null)));
                refuses(ConfigurationDraftStore.Conflict.class,()->store.resolveUncertain("chatgpt",pending.revision,observation(4,true,edit,base)));
                ConfigurationDraftStore.Draft reviewed=store.resolveUncertain("chatgpt",pending.revision,observation(4,true,base,null));require(!reviewed.pending()&&reviewed.dirty());require(reviewed.document.digest().equals(edit.digest()));
                ConfigurationDraftStore.Draft retried=store.beginSave("chatgpt",reviewed.revision,observation(4,true,base,null));require(!retried.attempt.equals(pending.attempt));require(store.confirmed("chatgpt",retried.revision,observation(5,true,edit,base)));require(store.read("chatgpt")==null);break;
            }
            case "session": {
                ConfigurationSession session=new ConfigurationSession(store,"chatgpt");
                final ConfigurationDraftStore.Observation before=observation(10,true,base,null);
                AtomicInteger writes=new AtomicInteger();
                ConfigurationDraftStore.Draft local=session.stage(null,before,edit,"quiet");
                ConfigurationSession.Port uncertain=new ConfigurationSession.Port(){
                    public ConfigurationDraftStore.Observation observe(){return before;}
                    public ConfigurationDraftStore.Observation apply(ConfigurationDraftStore.Observation observed,ModuleConfig.ProfileDocument<?,?> document)throws IOException{writes.incrementAndGet();throw new IOException("transport lost");}
                };
                refuses(IOException.class,()->session.save(local.revision,uncertain));
                ConfigurationDraftStore.Draft pending=session.read();require(pending.pending());require(writes.get()==1);
                refuses(ConfigurationDraftStore.Conflict.class,()->session.save(pending.revision,uncertain));require(writes.get()==1);
                require(session.refresh(pending,before).pending());
                require(session.refresh(pending,observation(11,true,edit,base))==null);require(session.read()==null);
                ConfigurationDraftStore.Draft clean=session.stage(null,before,base,"default");
                ConfigurationDraftStore.Draft refreshed=session.refresh(clean,observation(12,true,edit,base));require(!refreshed.dirty());require(refreshed.document.digest().equals(edit.digest()));
                session.discard(refreshed);
                ConfigurationDraftStore.Draft next=session.stage(null,before,edit,"quiet");
                ConfigurationSession.Port changed=new ConfigurationSession.Port(){
                    public ConfigurationDraftStore.Observation observe(){return observation(13,true,edit,base);}
                    public ConfigurationDraftStore.Observation apply(ConfigurationDraftStore.Observation observed,ModuleConfig.ProfileDocument<?,?> document){writes.incrementAndGet();throw new AssertionError("must not dispatch");}
                };
                refuses(ConfigurationDraftStore.Conflict.class,()->session.save(next.revision,changed));require(writes.get()==1);require(!session.read().pending());
                ConfigurationSession.Port success=new ConfigurationSession.Port(){
                    public ConfigurationDraftStore.Observation observe(){return before;}
                    public ConfigurationDraftStore.Observation apply(ConfigurationDraftStore.Observation observed,ModuleConfig.ProfileDocument<?,?> document){writes.incrementAndGet();return observation(14,true,document,base);}
                };
                session.save(next.revision,success);require(writes.get()==2);require(session.read()==null);require(store.read("wordmaster").dirty());
                ConfigurationDraftStore.Draft conflict=session.stage(null,before,edit,"quiet");
                refuses(IOException.class,()->session.useObserved(conflict,observation(15,false,base,null)));require(session.read().revision.equals(conflict.revision));
                ConfigurationDraftStore.Draft newer=session.stage(conflict,before,edit,"default");
                refuses(ConfigurationDraftStore.Conflict.class,()->session.useObserved(conflict,observation(16,true,base,null)));require(session.read().revision.equals(newer.revision));
                session.useObserved(newer,observation(17,true,base,null));require(session.read()==null);require(writes.get()==2);
                ConfigurationDraftStore.Draft unsure=session.stage(null,before,edit,"quiet");refuses(IOException.class,()->session.save(unsure.revision,uncertain));
                ConfigurationDraftStore.Draft retained=session.read();require(retained.pending());refuses(ConfigurationDraftStore.Conflict.class,()->session.useObserved(retained,before));require(session.read().pending());
                session.useObserved(retained,observation(18,true,base,null));require(session.read()==null);require(writes.get()==3);break;
            }
            default:throw new AssertionError("unknown phase");
        }
        System.out.println("UXM_M03_DRAFT_PASS phase="+args[0]+" checks="+count);
    }
}
