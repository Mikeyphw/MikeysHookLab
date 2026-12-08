package com.mikeyphw.hooklab.runtime.pack;

import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import com.mikeyphw.hooklab.sdk.HookSdk;
import com.mikeyphw.hooklab.sdk.PackDefinitions;
import java.util.Collections;
import java.util.Map;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.Set;

/** Admit only the parent-owned reviewed catalog, never self-declared host scope. */
public final class PackPolicy {
    private PackPolicy() { }
    public static final Set<String> MODULES = reviewedModules();
    private static Set<String> reviewedModules(){
        PackDefinitions catalog=PackDefinitions.current();Set<String> known=new TreeSet<>();
        for(HookSdk.ModuleDescriptor m:BuiltinRegistry.current().modules())known.add(m.id);
        if(!known.containsAll(catalog.modules()))throw new IllegalStateException("pack module not in reviewed target registry");
        for(String module:catalog.modules()){
            PackDefinitions.Configuration config=catalog.definition(module).configuration;
            if(config!=null)for(String id:config.readers()){
                HookSdk.HookDescriptor h=BuiltinRegistry.current().hook(id);
                if(h==null||!module.equals(h.moduleId)||!config.permits(h.id,h.packageName))throw new IllegalStateException("pack configuration target drift");
            }
        }
        return catalog.modules();
    }
    private static final String GENERATION=computeGeneration();
    public static String generation(){return GENERATION;}
    private static String computeGeneration(){try{return HookPack.digest((BuiltinRegistry.current().generation+"\n"+PackDefinitions.current().generation+"\n").getBytes(java.nio.charset.StandardCharsets.US_ASCII));}catch(java.security.GeneralSecurityException e){throw new IllegalStateException("pack generation digest unavailable",e);}}
    public static Set<String> retiredRoster(String generation){return PackDefinitions.current().retiredRoster(generation);}
    public static boolean knownRoster(Set<String> roster){return PackDefinitions.current().knownRoster(roster);}
    public static boolean builtinFallback(String id){return PackDefinitions.current().definition(hook(id).moduleId).builtinFallback;}
    public static String defaultChoice(String id){return builtinFallback(id)?PackSnapshot.BUILTIN:PackSnapshot.DISABLED;}
    public static boolean settingsAllowed(String module,long schema,String version){return module!=null&&MODULES.contains(module)&&PackDefinitions.current().definition(module).allowsSettings(schema,version);}
    public static boolean hasUi(String module){requireModule(module);return PackDefinitions.current().definition(module).hasUi;}
    private static final Map<String,HookSdk.HookDescriptor> HOOKS=reviewedHooks();
    public static Map<String,HookSdk.HookDescriptor> hooks(){return HOOKS;}
    private static Map<String,HookSdk.HookDescriptor> reviewedHooks() {
        Map<String,HookSdk.HookDescriptor> rows=new TreeMap<>();
        for(HookSdk.HookDescriptor h:BuiltinRegistry.current().hooks())if(MODULES.contains(h.moduleId))rows.put(h.id,h);
        if(rows.isEmpty()||rows.size()>32)throw new IllegalStateException("pack hook roster size");
        for(HookSdk.HookDescriptor h:rows.values())if(!PackDefinitions.current().definition(h.moduleId).builtinFallback){
            if(h.id.length()>96||!h.id.startsWith(h.moduleId+"."))throw new IllegalStateException("direct hook namespace");
            for(String other:rows.keySet())if(!other.equals(h.id)&&other.startsWith(h.id+"."))throw new IllegalStateException("overlapping direct hook namespace");
        }
        return Collections.unmodifiableMap(rows);
    }
    public static HookSdk.HookDescriptor hook(String id) {
        HookSdk.HookDescriptor h=hooks().get(id);if(h==null)throw new IllegalArgumentException("unreviewed pack hook");return h;
    }
    public static void requireModule(String module) {
        if(module==null||!MODULES.contains(module))throw new IllegalArgumentException("unreviewed pack module");
    }
    public static void requireHash(String sha) {
        if(sha==null||!sha.matches("[0-9a-f]{64}"))throw new IllegalArgumentException("invalid pack digest");
    }
    public static String remoteFile(String sha){requireHash(sha);return "hookpack-"+sha;}
    public static void verifyMigration(HookPack.Verified pack) {
        requireModule(pack.moduleId);
        if(!("com.mikeyphw.hooklab.modules."+pack.moduleId+".Entrypoint").equals(pack.entrypoint))throw new IllegalArgumentException("unreviewed pack entrypoint");
        Map<?,?> manifest=(Map<?,?>)HookSdk.StrictJson.read(pack.manifest());
        Map<String,HookSdk.HookDescriptor> expected=new TreeMap<>();
        for(HookSdk.HookDescriptor h:hooks().values())if(h.moduleId.equals(pack.moduleId))expected.put(h.id,h);
        for(Object item:(java.util.List<?>)manifest.get("hooks")){
            Map<?,?> row=(Map<?,?>)item;HookSdk.HookDescriptor h=expected.remove(row.get("id"));
            if(h==null||!h.packageName.equals(row.get("package"))||!Long.valueOf(h.minVersion).equals(row.get("min_version"))||!Long.valueOf(h.maxVersion).equals(row.get("max_version")))throw new IllegalArgumentException("pack target/catalog drift");
        }
        if(!expected.isEmpty())throw new IllegalArgumentException("pack hook roster incomplete");
        Map<?,?> provenance=(Map<?,?>)HookSdk.StrictJson.read(pack.provenance());
        long schema=(Long)provenance.get("settings_schema");
        if(!settingsAllowed(pack.moduleId,schema,pack.version))throw new IllegalArgumentException("unsupported pack settings migration");
        if(pack.hasUi()&&!PackDefinitions.current().definition(pack.moduleId).uiAllowed)throw new IllegalArgumentException("unreviewed pack UI capability");
    }
    /** This is explicit trust admission, NOT an isolation or sandbox guarantee. */
    public static void requireUiAdmission(HookPack.Verified pack,String confirmedDigest){
        verifyMigration(pack);requireHash(confirmedDigest);
        if(!pack.hasUi()||!"personal".equals(pack.channel)||!confirmedDigest.equals(pack.archiveSha256))throw new IllegalArgumentException("personal reviewed UI admission refused");
    }
    public static long settingsSchema(HookPack.Verified pack){
        return (Long)((Map<?,?>)HookSdk.StrictJson.read(pack.provenance())).get("settings_schema");
    }
    public static int compareVersions(String a,String b) {
        return PackDefinitions.compareVersions(a,b);
    }
}
