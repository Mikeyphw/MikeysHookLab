package com.mikeyphw.hooklab.sdk;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Collections;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.Set;

/** Reviewed typed configuration. No arbitrary keys, code, credentials or activation state. */
public final class ModuleConfig {
    public static final String CURRENT="current", GENERATION="generation", PREVIOUS="previous";
    private static final String SCHEMA="hooklab.module.configuration.v1";
    public static final int MAX_BYTES=16384, MAX_PROFILES=8;
    private ModuleConfig(){}
    static void require(boolean condition){if(!condition)throw new IllegalArgumentException("invalid module configuration");}
    static String name(String value){require(value!=null&&value.matches("[a-z][a-z0-9_-]{0,31}"));return value;}
    static Map<?,?> object(Object value,String... fields){require(value instanceof Map<?,?>);Map<?,?> result=(Map<?,?>)value;require(result.keySet().equals(Set.of(fields)));return result;}
    static String string(Object value){require(value instanceof String);return (String)value;}
    /** Shared typed editor surface for supported module schemas. */
    public interface ProfileDocument<D extends ProfileDocument<D,V>,V> {
        String module(); Map<String,V> profiles(); String active(); String appOverride();
        D put(String profile,V values); D choose(String profile); D override(String profile); D remove(String profile);
        String canonical(); String digest();
    }
    /** Shared profile constraints and immutable edit operations for reviewed schemas. */
    static final class Profiles<V> {
        final Map<String,V> values; final String active,override;
        Profiles(Map<String,V> profiles,String active,String override){
            require(profiles!=null&&profiles.size()>0&&profiles.size()<=MAX_PROFILES);TreeMap<String,V> copy=new TreeMap<>();
            for(Map.Entry<String,V> row:profiles.entrySet())copy.put(name(row.getKey()),Objects.requireNonNull(row.getValue()));
            require(copy.containsKey("default")&&copy.containsKey(name(active))&&override!=null&&(override.isEmpty()||copy.containsKey(name(override))));
            values=Collections.unmodifiableMap(copy);this.active=active;this.override=override;
        }
        V effective(){return values.get(override.isEmpty()?active:override);}
        Profiles<V> put(String profile,V value){Map<String,V> copy=new TreeMap<>(values);copy.put(name(profile),value);return new Profiles<>(copy,active,override);}
        Profiles<V> choose(String profile){return new Profiles<>(values,profile,override);}
        Profiles<V> override(String profile){return new Profiles<>(values,active,profile);}
        Profiles<V> remove(String profile){require(!"default".equals(profile)&&values.containsKey(profile));Map<String,V> copy=new TreeMap<>(values);copy.remove(profile);return new Profiles<>(copy,active.equals(profile)?"default":active,override.equals(profile)?"":override);}
        String canonical(String module,String hook,String target,java.util.function.Function<V,String> encode){return canonical(SCHEMA,module,hook,target,encode);}
        String canonical(String schema,String module,String hook,String target,java.util.function.Function<V,String> encode){
            StringBuilder result=new StringBuilder("{\"schema\":\"").append(schema).append("\",\"module\":\"").append(module).append("\",\"hook\":\"").append(hook).append("\",\"active\":\"").append(active).append("\",\"overrides\":{");
            if(!override.isEmpty())result.append('"').append(target).append("\":\"").append(override).append('"');result.append("},\"profiles\":{");boolean first=true;for(Map.Entry<String,V> row:values.entrySet()){if(!first)result.append(',');first=false;result.append('"').append(row.getKey()).append("\":").append(encode.apply(row.getValue()));}return result.append("}}").toString();
        }
    }
    static <V> Profiles<V> parseProfiles(byte[] data,String module,String hook,String target,java.util.function.Function<Object,V> decode){
        return parseProfiles(data,SCHEMA,module,hook,target,decode);
    }
    static <V> Profiles<V> parseProfiles(byte[] data,String schema,String module,String hook,String target,java.util.function.Function<Object,V> decode){
        require(data!=null&&data.length>0&&data.length<=MAX_BYTES);Map<?,?> root=object(HookSdk.StrictJson.read(data),"schema","module","hook","active","overrides","profiles");
        require(schema.equals(root.get("schema"))&&module.equals(root.get("module"))&&hook.equals(root.get("hook"))&&root.get("profiles") instanceof Map<?,?>&&root.get("overrides") instanceof Map<?,?>);
        Map<?,?> profiles=(Map<?,?>)root.get("profiles"),overrides=(Map<?,?>)root.get("overrides");require(overrides.isEmpty()||overrides.keySet().equals(Set.of(target)));require(profiles.size()<=MAX_PROFILES);
        Map<String,V> values=new TreeMap<>();for(Map.Entry<?,?> row:profiles.entrySet())values.put(name(string(row.getKey())),decode.apply(row.getValue()));
        return new Profiles<>(values,string(root.get("active")),overrides.isEmpty()?"":string(overrides.get(target)));
    }
    public static boolean configured(String module){return module!=null&&PackDefinitions.current().configuredModules().contains(module);}
    public static PackDefinitions.Configuration definition(String module){PackDefinitions.Configuration definition=PackDefinitions.current().definition(module).configuration;if(definition==null)throw new IllegalArgumentException("unknown configuration module");return definition;}
    public static String group(String module){return definition(module).group;}
    public static boolean knownGroup(String group){for(String module:PackDefinitions.current().configuredModules())if(group(module).equals(group))return true;return false;}
    public static ProfileDocument<?,?> defaults(String module){PackDefinitions.Configuration schema=definition(module);return "legacy_chatgpt".equals(schema.kind)?ChatGptConfig.defaults():FieldConfig.defaults(schema);}
    public static ProfileDocument<?,?> parseForModule(String module,byte[] data){
        PackDefinitions.Configuration schema=definition(module);return "legacy_chatgpt".equals(schema.kind)?ChatGptConfig.parse(data):FieldConfig.parse(schema,data);
    }
    public static final class Frame {
        public final ProfileDocument<?,?> current,previous;
        private Frame(ProfileDocument<?,?> current,ProfileDocument<?,?> previous){this.current=current;this.previous=previous;}
    }
    private static ProfileDocument<?,?> canonicalDocument(String module,Object value){String text=string(value);ProfileDocument<?,?> document=parseForModule(module,text.getBytes(StandardCharsets.UTF_8));require(document.canonical().equals(text));return document;}
    public static Frame read(String module,Map<String,?> state){
        definition(module);require(state!=null);if(state.isEmpty())return new Frame(defaults(module),null);
        require(state.keySet().equals(Set.of(CURRENT,GENERATION,PREVIOUS)));ProfileDocument<?,?> current=canonicalDocument(module,state.get(CURRENT));require(current.digest().equals(state.get(GENERATION)));
        String previous=string(state.get(PREVIOUS));return new Frame(current,previous.isEmpty()?null:canonicalDocument(module,previous));
    }
    /** Immutable scoped scalar settings; no preference-store handle is exposed. */
    public static Map<String,Object> effective(ProfileDocument<?,?> document,String module,String hook,String target){
        require(document!=null&&module.equals(document.module())&&definition(module).permits(hook,target));
        if(document instanceof FieldConfig)return ((FieldConfig)document).effective(module,hook,target);
        if(document instanceof ChatGptConfig.Document){ChatGptConfig.Options o=((ChatGptConfig.Document)document).effective(module,hook,target);return Map.of("show_run",o.showRun,"layout_diagnostics",o.layoutDiagnostics,"tap_interval_ms",(long)o.tapIntervalMs);}
        throw new IllegalArgumentException("configuration type refused");
    }
    public static ProfileDocument<?,?> parseDocument(byte[] data){
        require(data!=null&&data.length>0&&data.length<=MAX_BYTES);Map<?,?> root=object(HookSdk.StrictJson.read(data),"schema","module","hook","active","overrides","profiles");return parseForModule(string(root.get("module")),data);
    }
    static String sha(String value){try{byte[] raw=MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8));StringBuilder b=new StringBuilder(64);for(byte v:raw)b.append(String.format(java.util.Locale.ROOT,"%02x",v&255));return b.toString();}catch(NoSuchAlgorithmException impossible){throw new IllegalStateException(impossible);}}
}
