package com.mikeyphw.hooklab.packs;

import com.mikeyphw.hooklab.sdk.ModuleConfig;
import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import java.util.*;

/** Typed review rows; UI localizes keys and values, never displays raw JSON by default. */
final class ConfigurationDiff {
    enum Field { PROFILE, ACTIVE, APP_OVERRIDE, SHOW_RUN, LAYOUT_DIAGNOSTICS, TAP_INTERVAL_MS, CUSTOM_FILTER, OPACITY, TONE }
    static final class Change {
        final String profile; final Field field; final Object before,after;
        Change(String profile,Field field,Object before,Object after){this.profile=profile;this.field=field;this.before=before;this.after=after;}
    }
    private static void add(List<Change> out,String p,Field f,Object a,Object b){if(!Objects.equals(a,b))out.add(new Change(p,f,a,b));}
    private static void options(List<Change> out,String p,Object a,Object b){
        if(a instanceof ChatGptConfig.Options||b instanceof ChatGptConfig.Options){
            ChatGptConfig.Options x=(ChatGptConfig.Options)a,y=(ChatGptConfig.Options)b;
            add(out,p,Field.SHOW_RUN,x==null?null:x.showRun,y==null?null:y.showRun);
            add(out,p,Field.LAYOUT_DIAGNOSTICS,x==null?null:x.layoutDiagnostics,y==null?null:y.layoutDiagnostics);
            add(out,p,Field.TAP_INTERVAL_MS,x==null?null:x.tapIntervalMs,y==null?null:y.tapIntervalMs);
        }else{
            ModuleConfig.Filter x=(ModuleConfig.Filter)a,y=(ModuleConfig.Filter)b;
            add(out,p,Field.CUSTOM_FILTER,x==null?null:x.custom,y==null?null:y.custom);
            add(out,p,Field.OPACITY,x==null?null:x.opacity,y==null?null:y.opacity);
            add(out,p,Field.TONE,x==null?null:x.tone,y==null?null:y.tone);
        }
    }
    static List<Change> between(ModuleConfig.ProfileDocument<?,?> base,ModuleConfig.ProfileDocument<?,?> update){
        Objects.requireNonNull(base);Objects.requireNonNull(update);
        if(!base.module().equals(update.module())||!(base instanceof ModuleConfig.Document&&update instanceof ModuleConfig.Document||base instanceof ChatGptConfig.Document&&update instanceof ChatGptConfig.Document))throw new IllegalArgumentException("configuration types differ");
        List<Change> result=new ArrayList<>();add(result,"",Field.ACTIVE,base.active(),update.active());add(result,"",Field.APP_OVERRIDE,base.appOverride(),update.appOverride());
        Set<String> names=new TreeSet<>(base.profiles().keySet());names.addAll(update.profiles().keySet());
        for(String p:names){Object a=base.profiles().get(p),b=update.profiles().get(p);add(result,p,Field.PROFILE,a!=null,b!=null);options(result,p,a,b);}
        return Collections.unmodifiableList(result);
    }
}
