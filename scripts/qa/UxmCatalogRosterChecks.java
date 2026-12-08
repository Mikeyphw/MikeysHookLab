package com.mikeyphw.hooklab.ui;

import com.mikeyphw.hooklab.core.TweakCompatibility;
import com.mikeyphw.hooklab.core.TweakSpec;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import com.mikeyphw.hooklab.runtime.pack.PackPolicy;
import java.util.*;

/** Runs the exact Android-test roster policy against real registry resources on a JVM. */
public final class UxmCatalogRosterChecks {
    private static int checks;
    private static void require(boolean ok){if(!ok)throw new AssertionError("catalog fixture regression");checks++;}
    private static void refuses(List<TweakSpec> specs){
        try {UxmCatalogRoster.review(specs);} catch(AssertionError expected){checks++;return;}
        throw new AssertionError("invalid fixture roster accepted");
    }
    public static void main(String[] args){
        List<TweakSpec> specs=new ArrayList<>();
        for(var hook:BuiltinRegistry.current().hooks())specs.add(new TweakSpec(hook.id,hook.packageName,hook.minVersion,hook.maxVersion));
        var rows=UxmCatalogRoster.review(specs);
        require(rows.size()==specs.size());
        Map<String,TweakCompatibility.State> legacy=Map.of(
            "chatgpt.codeblock.copy.probe",TweakCompatibility.State.ELIGIBLE,
            "chatgpt.codeblock.termux.handoff",TweakCompatibility.State.DISABLED,
            "neostore.obtainx.manual",TweakCompatibility.State.QUARANTINED,
            "droidify.obtainx.manual",TweakCompatibility.State.OUT_OF_SCOPE,
            "mcc.diamond.control",TweakCompatibility.State.VERSION_UNVERIFIED);
        Set<String> seen=new HashSet<>();boolean merlin=false;
        for(var row:rows){
            require(seen.add(row.spec.id));
            boolean inScope=row.state!=TweakCompatibility.State.OUT_OF_SCOPE;
            require(TweakCompatibility.assess(row.spec,true,inScope,row.enabled,row.locked,row.version)==row.state);
            if(legacy.containsKey(row.spec.id))require(row.state==legacy.get(row.spec.id));
            else {
                require(PackPolicy.hooks().containsKey(row.spec.id));
                require(!PackPolicy.builtinFallback(row.spec.id));
                require(!row.enabled&&!row.locked&&row.state==TweakCompatibility.State.DISABLED);
            }
            if(row.spec.id.equals("merlin.soundid.new_species")){
                require(row.spec.packageName.equals("com.labs.merlinbirdid.app"));
                require(row.spec.minVersion==4030276&&row.spec.maxVersion==4030276);
                require(!row.enabled);merlin=true;
            }
        }
        require(seen.containsAll(legacy.keySet()));require(merlin);
        for(int i=0;i<specs.size();i++){
            var row=specs.get(i);
            List<TweakSpec> changed=new ArrayList<>(specs);changed.remove(i);refuses(changed);
            changed=new ArrayList<>(specs);changed.add(row);refuses(changed);
            changed=new ArrayList<>(specs);changed.set(i,new TweakSpec(row.id,"org.example.unreviewed",row.minVersion,row.maxVersion));refuses(changed);
            changed=new ArrayList<>(specs);changed.set(i,new TweakSpec(row.id,row.packageName,row.minVersion+1,Math.max(row.minVersion+1,row.maxVersion)));refuses(changed);
        }
        List<TweakSpec> unknown=new ArrayList<>(specs);unknown.add(new TweakSpec("unreviewed.hook","org.example.host",1,1));refuses(unknown);
        System.out.println("UXM_CATALOG_ROSTER_PASS assertions="+checks);
    }
}
