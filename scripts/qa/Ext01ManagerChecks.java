package com.mikeyphw.hooklab.packs;

import com.mikeyphw.hooklab.sdk.FieldConfig;
import com.mikeyphw.hooklab.sdk.ModuleConfig;
import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import java.nio.file.Path;
import java.io.IOException;
import java.util.Map;

/** Actual manager draft/review/session logic against the independently reviewed third module. */
public final class Ext01ManagerChecks {
    private static final String MODULE="fieldtest";
    private static int checks;
    private static void check(boolean ok){if(!ok)throw new AssertionError("check "+checks);checks++;}
    private static ConfigurationDraftStore.Observation frame(int id,ModuleConfig.ProfileDocument<?,?> now,ModuleConfig.ProfileDocument<?,?> previous){return new ConfigurationDraftStore.Observation(String.format(java.util.Locale.ROOT,"%032x",id),true,now,previous);}
    public static void main(String[] args)throws Exception {
        ConfigurationDraftStore store=new ConfigurationDraftStore(Path.of(args[0]));
        ConfigurationSession session=new ConfigurationSession(store,MODULE);
        FieldConfig base=(FieldConfig)ModuleConfig.defaults(MODULE),edit=base.put("quiet",Map.of("enabled",false,"interval",40L,"mode","quiet")).choose("quiet").override("quiet");
        check(session.read()==null);
        ConfigurationDraftStore.Draft draft=session.stage(null,frame(1,base,null),edit,"quiet");
        check(draft.dirty());check(session.read().document.digest().equals(edit.digest()));check(store.read("chatgpt")==null);
        check(ConfigurationDiff.between(base,edit).stream().anyMatch(c->c.field==ConfigurationDiff.Field.OPTION&&"Interval (interval)".equals(c.optionLabel)&&Long.valueOf(40).equals(c.after)));
        try{session.stage(draft,frame(1,base,null),ChatGptConfig.defaults(),"default");throw new AssertionError("foreign draft accepted");}catch(IllegalArgumentException expected){checks++;}
        final ConfigurationSession.Port failed=new ConfigurationSession.Port(){
            public ConfigurationDraftStore.Observation observe(){return frame(2,base,null);}
            public ConfigurationDraftStore.Observation apply(ConfigurationDraftStore.Observation expected,ModuleConfig.ProfileDocument<?,?> document)throws IOException{throw new IOException("interrupted");}
        };
        try{session.save(draft.revision,failed);throw new AssertionError("unconfirmed save accepted");}catch(IOException expected){checks++;}
        ConfigurationDraftStore.Draft pending=session.read();check(pending.pending());
        ConfigurationDraftStore.Draft reviewed=session.keep(pending,frame(3,base,null));check(!reviewed.pending()&&reviewed.dirty());
        session.save(reviewed.revision,new ConfigurationSession.Port(){
            public ConfigurationDraftStore.Observation observe(){return frame(4,base,null);}
            public ConfigurationDraftStore.Observation apply(ConfigurationDraftStore.Observation expected,ModuleConfig.ProfileDocument<?,?> document){check(document.digest().equals(edit.digest()));return frame(5,document,base);}
        });
        check(session.read()==null);check(store.read("chatgpt")==null);
        System.out.println("EXT01_MANAGER_PASS checks="+checks);
    }
}
