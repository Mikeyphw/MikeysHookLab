package com.mikeyphw.hooklab.ui;

import com.mikeyphw.hooklab.core.TweakSpec;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import com.mikeyphw.hooklab.sdk.HookSdk;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class UnifiedCatalogChecks {
    private static int count;
    private static void check(boolean value,String label){if(!value)throw new AssertionError(label);count++;System.out.println("PASS "+label);}
    private static void refused(Runnable call,String label){try{call.run();throw new AssertionError(label);}catch(IllegalArgumentException|IllegalStateException expected){check(true,label);}}
    public static void main(String[] args){
        List<TweakSpec> hooks=new ArrayList<>();
        for(HookSdk.HookDescriptor h:BuiltinRegistry.current().hooks())hooks.add(new TweakSpec(h.id,h.packageName,h.minVersion,h.maxVersion));
        UnifiedCatalog catalog=new UnifiedCatalog(hooks);
        check(catalog.modules().size()==BuiltinRegistry.current().modules().size()&&catalog.modules().size()>=3,"exact reviewed module roster");
        check(catalog.apps().size()==hooks.stream().map(h->h.packageName).distinct().count()&&catalog.apps().size()>=4,"deduplicated reviewed app roster");
        check(catalog.module("chatgpt").hooks.size()==2&&catalog.module("mcc").hooks.size()==1,"full hook membership");
        check(catalog.groupAlias("group.chatgpt_termux").equals(catalog.target(UnifiedCatalog.Kind.MODULE,"chatgpt")),"multi hook alias resolves module");
        check(catalog.groupAlias("group.mcc").equals(catalog.target(UnifiedCatalog.Kind.MODULE,"mcc")),"single hook alias resolves module");
        check(catalog.target(UnifiedCatalog.Kind.APP,"com.openai.chatgpt").kind==UnifiedCatalog.Kind.APP,"multi hook app remains app");
        check(catalog.target(UnifiedCatalog.Kind.APP,"br.art.code.meucronogramacapilar").kind==UnifiedCatalog.Kind.APP,"single hook app remains app");
        check(catalog.target(UnifiedCatalog.Kind.HOOK,"chatgpt.codeblock.copy.probe").kind==UnifiedCatalog.Kind.HOOK,"explicit hook remains hook");
        check(catalog.owner("chatgpt.codeblock.copy.probe")==catalog.module("chatgpt"),"exact hook owner");
        check(catalog.ownersOfApp("com.openai.chatgpt").equals(List.of(catalog.module("chatgpt"))),"app module deduplicated");
        check(catalog.target(UnifiedCatalog.Kind.MODULE,"group.mcc")==null&&catalog.target(UnifiedCatalog.Kind.HOOK,"com.openai.chatgpt")==null&&catalog.target(UnifiedCatalog.Kind.APP,null)==null,"reject foreign route types");
        check(catalog.groupAlias("missing")==null&&catalog.owner("missing")==null&&catalog.descriptors("missing").isEmpty(),"unknown stable IDs fail closed");
        check(catalog.descriptors("chatgpt").size()==2,"workspace uses same descriptors");
        check(catalog.searchModules("MCC",x->x,m->m.descriptor.title).size()==1,"case insensitive module title");
        check(catalog.searchModules("chatgpt.codeblock.copy.probe",x->x,m->m.descriptor.title).get(0).hooks.size()==1,"hook query retains matching member");
        check(catalog.module("chatgpt").hooks.size()==2,"search does not reduce destination membership");
        check(catalog.searchModules("com.openai.chatgpt",x->x,m->m.descriptor.title).get(0).hooks.size()==2,"package search");
        check(catalog.searchModules("Manual diamond button",x->x,m->m.descriptor.title).size()==1,"hook title search");
        check(catalog.searchModules("Neo Store 1.3.3",x->x,m->m.descriptor.title).size()==1,"hook description search");
        check(catalog.searchModules("localized-name",x->x,m->m.descriptor.id.equals("chatgpt")?"localized-name":"other").size()==1,"localized module label search");
        check(catalog.searchApps("custom app",x->x.equals("com.openai.chatgpt")?"custom app":x).size()==1,"actual app label search");
        check(catalog.searchApps("",x->{throw new AssertionError("unneeded label lookup");}).size()==catalog.apps().size(),"empty Apps search performs zero label lookups");
        check(catalog.searchApps("com.openai.chatgpt",x->{if(x.equals("com.openai.chatgpt"))throw new AssertionError("redundant label lookup");return x;}).size()==1,"matched package bypasses its label lookup");
        check(catalog.searchApps("obtainx",x->x).size()==2,"shared module search in app catalog");
        check(catalog.searchApps("no-matching-app",x->x).isEmpty()&&catalog.searchModules("no-matching-module",x->x,m->m.descriptor.title).isEmpty(),"real empty results");
        var chat=catalog.module("chatgpt");var disconnected=UnifiedCatalog.state(chat,FrameworkSnapshot.disconnected(),UnifiedCatalog.Update.UNKNOWN);
        check(disconnected.unknown==2&&disconnected.enabled==0&&disconnected.disabled==0&&!disconnected.matches(UnifiedCatalog.Filter.ENABLED)&&!disconnected.matches(UnifiedCatalog.Filter.UPDATES),"unknown is not disabled or updated");
        Map<String,FrameworkSnapshot.Flag> flags=new HashMap<>();flags.put(chat.hooks.get(0).id,new FrameworkSnapshot.Flag(true,false,chat.hooks.get(0).minVersion));flags.put(chat.hooks.get(1).id,new FrameworkSnapshot.Flag(false,false,chat.hooks.get(1).minVersion));
        FrameworkSnapshot readback=FrameworkSnapshot.connected("test","1",102,Set.of("com.openai.chatgpt"),flags,false);
        var state=UnifiedCatalog.state(chat,readback,UnifiedCatalog.Update.NONE);
        check(state.enabled==1&&state.disabled==1&&state.unknown==0&&state.attention==0,"independent readback flags");
        check(state.matches(UnifiedCatalog.Filter.ENABLED)&&state.matches(UnifiedCatalog.Filter.INSTALLED)&&!state.matches(UnifiedCatalog.Filter.NEEDS_ATTENTION),"preference filter not execution claim");
        FrameworkSnapshot outside=FrameworkSnapshot.connected("test","1",102,Set.of(),flags,false);
        check(UnifiedCatalog.state(chat,outside,UnifiedCatalog.Update.UNKNOWN).attention==2,"scope problems independent from enabled flags");
        check(catalog.searchModules("",x->x,m->m.descriptor.title,UnifiedCatalog.Filter.UPDATES,readback,m->m==chat?UnifiedCatalog.Update.AVAILABLE:UnifiedCatalog.Update.UNKNOWN).size()==1,"updates only explicit available evidence");
        check(catalog.searchModules("missing",x->x,m->m.descriptor.title,UnifiedCatalog.Filter.ENABLED,readback,m->UnifiedCatalog.Update.UNKNOWN).isEmpty(),"search and filter intersect");
        ArrayList<TweakSpec> dup=new ArrayList<>(hooks);dup.add(hooks.get(0));refused(()->new UnifiedCatalog(dup),"duplicate hook refused");
        ArrayList<TweakSpec> foreign=new ArrayList<>(hooks);foreign.add(new TweakSpec("unknown.hook","com.example.unknown",1,1));refused(()->new UnifiedCatalog(foreign),"unreviewed hook refused");
        try{catalog.apps().clear();throw new AssertionError("mutable apps");}catch(UnsupportedOperationException expected){check(true,"immutable app map");}
        try{catalog.module("chatgpt").hooks.clear();throw new AssertionError("mutable membership");}catch(UnsupportedOperationException expected){check(true,"immutable membership");}
        check(CatalogNavigation.primary(0)&&CatalogNavigation.primary(1)&&CatalogNavigation.primary(15)&&CatalogNavigation.primary(3),"four stable primary routes");
        check(!CatalogNavigation.primary(2)&&CatalogNavigation.routeForItem(203)==-1,"retired navigation ID not reassigned");
        for(int route:new int[]{0,1,15,3})check(CatalogNavigation.routeForItem(CatalogNavigation.itemForRoute(route))==route,"round trip route "+route);
        check(CatalogNavigation.restoreRoute(1,true,false)==15&&CatalogNavigation.restoreRoute(1,true,true)==1,"legacy by-app migration only once");
        check(CatalogNavigation.restoreRoute(-1,false,true)==0&&CatalogNavigation.restoreRoute(99,false,true)==0,"unknown persisted route falls back home");
        var saved=new CatalogNavigation.State("a".repeat(300),300,-1,"x".repeat(300),false,true,UnifiedCatalog.Filter.ENABLED);
        check(saved.query.length()==256&&saved.cursor==256&&saved.scroll==0&&saved.focus==null&&!saved.keyboard,"bounded and coherent saved state");
        var appSaved=new CatalogNavigation.State("app",1,200,"app:row",true,true,UnifiedCatalog.Filter.INSTALLED);
        check(appSaved.query.equals("app")&&appSaved.keyboard&&appSaved.scroll==200&&saved.filter==UnifiedCatalog.Filter.ENABLED,"independent immutable route state");
        check(appSaved.selectionEnd==appSaved.cursor,"legacy cursor-only state collapses selection");
        var selection=new CatalogNavigation.State("literal",6,2,20,null,true,false,UnifiedCatalog.Filter.INSTALLED);
        check(selection.cursor==6&&selection.selectionEnd==2&&!selection.keyboard,"preserve selection direction while keyboard closed");
        var clipped=new CatalogNavigation.State("literal",-1,100,0,null,true,true,UnifiedCatalog.Filter.INSTALLED);
        check(clipped.cursor==0&&clipped.selectionEnd==7,"bound both selection endpoints");
        check(CatalogNavigation.filter("invalid")==UnifiedCatalog.Filter.INSTALLED&&CatalogNavigation.filter("UPDATES")==UnifiedCatalog.Filter.UPDATES,"persisted filter decoding");
        check(!CatalogNavigation.shouldDismissIme(false,false),"inactive hidden editor never issues an IME hide");
        check(CatalogNavigation.shouldDismissIme(true,false),"focused editor cancels pending input on navigation");
        check(CatalogNavigation.shouldDismissIme(false,true),"visible input cancelled after focus transition");
        check(CatalogNavigation.shouldDismissIme(true,true),"focused visible input closes on navigation");
        System.out.println("TOTAL="+count);
    }
}
