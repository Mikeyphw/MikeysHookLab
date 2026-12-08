package com.mikeyphw.hooklab.packs;

import com.mikeyphw.hooklab.sdk.ModuleConfig;
import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import com.mikeyphw.hooklab.sdk.FieldConfig;
import com.mikeyphw.hooklab.sdk.PackDefinitions;
import java.util.*;

/** Typed review rows; UI localizes keys and values, never displays raw JSON by default. */
final class ConfigurationDiff {
    enum Field { PROFILE, ACTIVE, APP_OVERRIDE, SHOW_RUN, LAYOUT_DIAGNOSTICS, TAP_INTERVAL_MS, OPTION }
    static final class Change {
        final String profile; final Field field; final Object before,after; final String optionLabel;
        Change(String profile,Field field,Object before,Object after){this(profile,field,before,after,null);}
        Change(String profile,Field field,Object before,Object after,String optionLabel){this.profile=profile;this.field=field;this.before=before;this.after=after;this.optionLabel=optionLabel;}
    }
    private static void add(List<Change> out,String p,Field f,Object a,Object b){if(!Objects.equals(a,b))out.add(new Change(p,f,a,b));}
    private static void options(List<Change> out,String p,Object a,Object b){
        if(a instanceof ChatGptConfig.Options||b instanceof ChatGptConfig.Options){
            ChatGptConfig.Options x=(ChatGptConfig.Options)a,y=(ChatGptConfig.Options)b;
            add(out,p,Field.SHOW_RUN,x==null?null:x.showRun,y==null?null:y.showRun);
            add(out,p,Field.LAYOUT_DIAGNOSTICS,x==null?null:x.layoutDiagnostics,y==null?null:y.layoutDiagnostics);
            add(out,p,Field.TAP_INTERVAL_MS,x==null?null:x.tapIntervalMs,y==null?null:y.tapIntervalMs);
        }
    }
    static List<Change> between(ModuleConfig.ProfileDocument<?,?> base,ModuleConfig.ProfileDocument<?,?> update){
        Objects.requireNonNull(base);Objects.requireNonNull(update);
        if(!base.module().equals(update.module())||!base.getClass().equals(update.getClass())||!(base instanceof ChatGptConfig.Document||base instanceof FieldConfig))throw new IllegalArgumentException("configuration types differ");
        List<Change> result=new ArrayList<>();add(result,"",Field.ACTIVE,base.active(),update.active());add(result,"",Field.APP_OVERRIDE,base.appOverride(),update.appOverride());
        Set<String> names=new TreeSet<>(base.profiles().keySet());names.addAll(update.profiles().keySet());
        for(String p:names){Object a=base.profiles().get(p),b=update.profiles().get(p);add(result,p,Field.PROFILE,a!=null,b!=null);if(base instanceof FieldConfig){
                FieldConfig fields=(FieldConfig)base;
                Map<String,Object> old=fields.profiles().get(p),next=((FieldConfig)update).profiles().get(p);
                for(PackDefinitions.Field f:fields.schema().fields().values()){Object left=old==null?null:old.get(f.key),right=next==null?null:next.get(f.key);if(!Objects.equals(left,right))result.add(new Change(p,Field.OPTION,left,right,f.label+" ("+f.key+")"));}
            }else options(result,p,a,b);}
        return Collections.unmodifiableList(result);
    }
}
