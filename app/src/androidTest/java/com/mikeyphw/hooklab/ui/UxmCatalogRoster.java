package com.mikeyphw.hooklab.ui;

import com.mikeyphw.hooklab.core.TweakCompatibility;
import com.mikeyphw.hooklab.core.TweakSpec;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import com.mikeyphw.hooklab.runtime.pack.PackPolicy;
import com.mikeyphw.hooklab.sdk.HookSdk.HookDescriptor;
import java.util.*;

/** Test-only roster policy. Reviewed external-only hooks are never opted in. */
final class UxmCatalogRoster {
    private UxmCatalogRoster() { }
    private static final Set<String> LEGACY=Set.of("chatgpt.codeblock.copy.probe",
            "chatgpt.codeblock.termux.handoff", "neostore.obtainx.manual",
            "droidify.obtainx.manual", "mcc.diamond.control");
    static final class Row {
        final TweakSpec spec;
        final boolean enabled,locked;
        final Long version;
        final TweakCompatibility.State state;
        Row(TweakSpec spec,boolean enabled,boolean locked,Long version,TweakCompatibility.State state){
            this.spec=spec;this.enabled=enabled;this.locked=locked;this.version=version;this.state=state;
        }
    }
    static List<Row> review(List<TweakSpec> specs){
        Set<String> expected=new HashSet<>(LEGACY);
        for(HookDescriptor hook:PackPolicy.hooks().values()){
            if(!PackPolicy.builtinFallback(hook.id)){
                if(!expected.add(hook.id))throw new AssertionError("External-only identity collides with legacy fixture");
            }
        }
        List<Row> rows=new ArrayList<>();
        for(TweakSpec s:specs){
            HookDescriptor hook=BuiltinRegistry.current().hook(s.id);
            if(!expected.remove(s.id)||hook==null||!hook.packageName.equals(s.packageName)
                    ||hook.minVersion!=s.minVersion||hook.maxVersion!=s.maxVersion)
                throw new AssertionError("Unreviewed or duplicate fixture identity");
            boolean enabled=true,locked=false;Long version=s.minVersion;TweakCompatibility.State state;
            switch(s.id){
                case "chatgpt.codeblock.copy.probe":state=TweakCompatibility.State.ELIGIBLE;break;
                case "chatgpt.codeblock.termux.handoff":enabled=false;state=TweakCompatibility.State.DISABLED;break;
                case "neostore.obtainx.manual":locked=true;state=TweakCompatibility.State.QUARANTINED;break;
                case "droidify.obtainx.manual":state=TweakCompatibility.State.OUT_OF_SCOPE;break;
                case "mcc.diamond.control":version=null;state=TweakCompatibility.State.VERSION_UNVERIFIED;break;
                default:
                    if(!PackPolicy.hooks().containsKey(s.id)||PackPolicy.builtinFallback(s.id))
                        throw new AssertionError("Unreviewed external fixture identity");
                    enabled=false;state=TweakCompatibility.State.DISABLED;
            }
            rows.add(new Row(s,enabled,locked,version,state));
        }
        if(!expected.isEmpty())throw new AssertionError("Missing reviewed fixture identity");
        return Collections.unmodifiableList(rows);
    }
}
