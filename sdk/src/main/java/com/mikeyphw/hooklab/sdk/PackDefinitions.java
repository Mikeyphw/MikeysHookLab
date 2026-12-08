package com.mikeyphw.hooklab.sdk;

import java.io.IOException;
import java.io.InputStream;
import java.util.Collections;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

/** Parent-owned, APK-bound policy. Imported pack bytes cannot add a definition.
 * This is reviewed admission metadata, not a sandbox for trusted executable code. */
public final class PackDefinitions {
    public static final String RESOURCE="/META-INF/hooklab/pack-catalog.json";
    private static final class Holder { static final PackDefinitions INSTANCE=load(); }
    public static PackDefinitions current(){return Holder.INSTANCE;}
    public final String generation;
    private final Map<String,Definition> definitions;
    private final Map<String,Set<String>> retired;
    private PackDefinitions(Map<String,Definition> definitions,Map<String,Set<String>> retired,String generation){this.definitions=Collections.unmodifiableMap(definitions);this.retired=Collections.unmodifiableMap(retired);this.generation=generation;}
    public Set<String> retiredRoster(String generation){return retired.get(generation);}
    public boolean knownRoster(Set<String> ids){return retired.containsValue(ids);}
    public Set<String> modules(){return definitions.keySet();}
    public Definition definition(String module){Definition result=definitions.get(module);if(result==null)throw new IllegalArgumentException("unreviewed pack module");return result;}
    public Set<String> configuredModules(){java.util.TreeSet<String> result=new java.util.TreeSet<>();for(Definition d:definitions.values())if(d.configuration!=null)result.add(d.module);return Collections.unmodifiableSet(result);}
    public static int compareVersions(String a,String b){
        String pattern="(0|[1-9][0-9]{0,8})\\.(0|[1-9][0-9]{0,8})\\.(0|[1-9][0-9]{0,8})";
        if(a==null||b==null||!a.matches(pattern)||!b.matches(pattern))throw new IllegalArgumentException("invalid pack version");
        String[] x=a.split("\\."),y=b.split("\\.");for(int i=0;i<3;i++){int c=Integer.compare(Integer.parseInt(x[i]),Integer.parseInt(y[i]));if(c!=0)return c;}return 0;
    }
    public static final class Definition {
        public final String module,source,testVersion,firstRelease,icon;
        public final boolean builtinFallback,hasUi,uiAllowed;
        public final Configuration configuration;
        private final Map<Long,String> settings;
        private Definition(String module,Object raw){
            this.module=module;ModuleConfig.require(raw instanceof Map<?,?>);Map<?,?> m=(Map<?,?>)raw;
            Set<String> required=Set.of("builtin_fallback","source","ui","ui_allowed","test_version","first_release","settings","configuration");
            Set<String> extended=new java.util.HashSet<>(required);extended.add("icon");
            ModuleConfig.require(m.keySet().equals(required)||m.keySet().equals(extended));
            icon=m.containsKey("icon")?ModuleConfig.string(m.get("icon")):"";
            ModuleConfig.require(!m.containsKey("icon")||icon.matches("ic_pack_[a-z][a-z0-9_]{0,47}"));
            builtinFallback=bool(m.get("builtin_fallback"));hasUi=bool(m.get("ui"));uiAllowed=bool(m.get("ui_allowed"));ModuleConfig.require(!hasUi||uiAllowed);source=ModuleConfig.string(m.get("source"));
            ModuleConfig.require((builtinFallback&&"migration".equals(source))||(!builtinFallback&&"direct".equals(source)));
            testVersion=ModuleConfig.string(m.get("test_version"));firstRelease=ModuleConfig.string(m.get("first_release"));ModuleConfig.require(compareVersions(firstRelease,testVersion)>=0);
            ModuleConfig.require(m.get("settings") instanceof Map<?,?>);Map<?,?> revisions=(Map<?,?>)m.get("settings");ModuleConfig.require(!revisions.isEmpty()&&revisions.size()<=16);
            TreeMap<Long,String> checked=new TreeMap<>();for(Map.Entry<?,?> e:revisions.entrySet()){
                String key=ModuleConfig.string(e.getKey());ModuleConfig.require(key.matches("[1-9][0-9]{0,8}"));long revision=Long.parseLong(key);String min=ModuleConfig.string(e.getValue());compareVersions(min,min);checked.put(revision,min);
            }
            settings=Collections.unmodifiableMap(checked);configuration=m.get("configuration")==null?null:new Configuration(module,m.get("configuration"));
            if(configuration==null)ModuleConfig.require(settings.keySet().equals(Set.of(1L)));
            else {ModuleConfig.require(settings.containsKey(configuration.schema)&&allowsSettings(configuration.schema,testVersion)&&allowsSettings(configuration.schema,firstRelease));
                // Legacy schema 1 has no typed settings. Other schema revisions require
                // explicitly reviewed migration code, not a pack-selected parser.
                ModuleConfig.require(settings.keySet().equals(Set.of(configuration.schema))||builtinFallback&&settings.keySet().equals(Set.of(1L,configuration.schema)));
            }
        }
        public boolean allowsSettings(long revision,String version){String minimum=settings.get(revision);return minimum!=null&&compareVersions(version,minimum)>=0;}
        public long currentSettings(){return configuration==null?1:configuration.schema;}
    }
    public static final class Configuration {
        public final String module,kind,hook,target,group;
        public final long schema;
        private final Map<String,Field> fields;
        private final Set<String> readers;
        private Configuration(String module,Object raw){
            this.module=module;ModuleConfig.require(raw instanceof Map<?,?>);Map<?,?> m=(Map<?,?>)raw;
            Set<String> required=Set.of("kind","hook","target","schema","fields");Set<String> extended=new java.util.HashSet<>(required);extended.add("readers");
            ModuleConfig.require(m.keySet().equals(required)||m.keySet().equals(extended));
            kind=ModuleConfig.string(m.get("kind"));hook=HookSdk.HookDescriptor.identifier(ModuleConfig.string(m.get("hook")));target=ModuleConfig.string(m.get("target"));
            java.util.TreeSet<String> allowed=new java.util.TreeSet<>();allowed.add(hook);
            if(m.containsKey("readers")){
                ModuleConfig.require("fields".equals(kind)&&m.get("readers") instanceof java.util.List<?>);
                java.util.List<?> list=(java.util.List<?>)m.get("readers");ModuleConfig.require(!list.isEmpty()&&list.size()<=31);
                for(Object id:list)ModuleConfig.require(allowed.add(HookSdk.HookDescriptor.identifier(ModuleConfig.string(id))));
            }
            readers=Collections.unmodifiableSet(allowed);
            ModuleConfig.require(target.matches("[A-Za-z][A-Za-z0-9_]*(\\.[A-Za-z][A-Za-z0-9_]*)+"));schema=integer(m.get("schema"));group="hooklab.config."+module+".v1";
            ModuleConfig.require(m.get("fields") instanceof Map<?,?>);Map<?,?> rawFields=(Map<?,?>)m.get("fields");TreeMap<String,Field> copy=new TreeMap<>();
            for(Map.Entry<?,?> row:rawFields.entrySet()){String key=ModuleConfig.name(ModuleConfig.string(row.getKey()));copy.put(key,new Field(key,row.getValue()));}
            fields=Collections.unmodifiableMap(copy);
            if("legacy_chatgpt".equals(kind))ModuleConfig.require(ChatGptConfig.MODULE.equals(module)&&ChatGptConfig.HOOK.equals(hook)&&ChatGptConfig.TARGET.equals(target)&&schema==2&&fields.isEmpty());
            else ModuleConfig.require("fields".equals(kind)&&schema>=3&&schema<=Integer.MAX_VALUE&&!fields.isEmpty()&&fields.size()<=32&&!ChatGptConfig.MODULE.equals(module));
        }
        public Map<String,Field> fields(){return fields;}
        public Set<String> readers(){return readers;}
        public boolean permits(String id,String pkg){return readers.contains(id)&&target.equals(pkg);}
        public boolean matches(String id,String pkg){return hook.equals(id)&&target.equals(pkg);}
    }
    /** Only booleans, bounded integer steps and bounded enumerations; no commands,
     * credentials, arbitrary strings or executable validation callbacks. */
    public static final class Field {
        public final String key,label,type;
        public final Object defaultValue;
        public final long min,max,step;
        public final java.util.List<String> choices;
        private Field(String key,Object raw){
            this.key=key;ModuleConfig.require(raw instanceof Map<?,?>);Map<?,?> m=(Map<?,?>)raw;type=ModuleConfig.string(m.get("type"));label=ModuleConfig.string(m.get("label"));ModuleConfig.require(!label.trim().isEmpty()&&label.length()<=120&&label.chars().allMatch(c->c>=32&&c!=127));
            switch(type){
                case "boolean":ModuleConfig.object(raw,"type","label","default");min=0;max=1;step=1;choices=java.util.List.of();break;
                case "integer":ModuleConfig.object(raw,"type","label","default","min","max","step");min=integer(m.get("min"));max=integer(m.get("max"));step=integer(m.get("step"));ModuleConfig.require(min>=-1000000&&max<=1000000&&min<max&&step>0&&(max-min)%step==0&&(max-min)/step<=1000);choices=java.util.List.of();break;
                case "enum":ModuleConfig.object(raw,"type","label","default","choices");ModuleConfig.require(m.get("choices") instanceof java.util.List<?>);java.util.ArrayList<String> list=new java.util.ArrayList<>();for(Object value:(java.util.List<?>)m.get("choices")){String token=ModuleConfig.name(ModuleConfig.string(value));ModuleConfig.require(!list.contains(token));list.add(token);}ModuleConfig.require(list.size()>=2&&list.size()<=32);choices=java.util.List.copyOf(list);min=0;max=0;step=0;break;
                default:throw new IllegalArgumentException("unreviewed field type");
            }
            defaultValue=check(m.get("default"));
        }
        public Object check(Object value){
            switch(type){case "boolean":return bool(value);case "integer":long number=integer(value);ModuleConfig.require(number>=min&&number<=max&&(number-min)%step==0);return number;case "enum":ModuleConfig.require(value instanceof String&&choices.contains(value));return value;default:throw new IllegalArgumentException("unreviewed field type");}
        }
    }
    private static boolean bool(Object value){ModuleConfig.require(value instanceof Boolean);return (Boolean)value;}
    private static long integer(Object value){ModuleConfig.require(value instanceof Long);return (Long)value;}
    public static PackDefinitions read(byte[] bytes){
        ModuleConfig.require(bytes!=null&&bytes.length>0&&bytes.length<=HookSdk.StrictJson.MAX_BYTES);byte[] copy=bytes.clone();Map<?,?> root=ModuleConfig.object(HookSdk.StrictJson.read(copy),"schema","packs","retired_generations");ModuleConfig.require("hooklab.reviewed.pack.catalog.v1".equals(root.get("schema"))&&root.get("packs") instanceof Map<?,?>);
        Map<?,?> entries=(Map<?,?>)root.get("packs");ModuleConfig.require(!entries.isEmpty()&&entries.size()<=32);TreeMap<String,Definition> result=new TreeMap<>();
        for(Map.Entry<?,?> row:entries.entrySet()){String module=ModuleConfig.string(row.getKey());ModuleConfig.require(module.matches("[a-z][a-z0-9_]{0,63}"));result.put(module,new Definition(module,row.getValue()));}
        ModuleConfig.require(root.get("retired_generations") instanceof Map<?,?>);Map<?,?> history=(Map<?,?>)root.get("retired_generations");ModuleConfig.require(history.size()<=64);Map<String,Set<String>> retired=new TreeMap<>();
        for(Map.Entry<?,?> row:history.entrySet()){String digest=ModuleConfig.string(row.getKey());ModuleConfig.require(digest.matches("[a-f0-9]{64}")&&row.getValue() instanceof java.util.List<?>);java.util.List<?> items=(java.util.List<?>)row.getValue();ModuleConfig.require(!items.isEmpty()&&items.size()<=64);java.util.TreeSet<String> ids=new java.util.TreeSet<>();for(Object item:items)ModuleConfig.require(ids.add(HookSdk.HookDescriptor.identifier(ModuleConfig.string(item))));retired.put(digest,Collections.unmodifiableSet(ids));}
        return new PackDefinitions(result,retired,ModuleConfig.sha(new String(copy,java.nio.charset.StandardCharsets.UTF_8)));
    }
    private static PackDefinitions load(){try(InputStream in=PackDefinitions.class.getResourceAsStream(RESOURCE)){if(in==null)throw new IllegalStateException("reviewed pack catalog unavailable");java.io.ByteArrayOutputStream out=new java.io.ByteArrayOutputStream();byte[] buffer=new byte[4096];int n;while((n=in.read(buffer))!=-1){if(n>HookSdk.StrictJson.MAX_BYTES-out.size())throw new IllegalArgumentException("catalog size");out.write(buffer,0,n);}return read(out.toByteArray());}catch(IOException e){throw new IllegalStateException("reviewed pack catalog unavailable",e);}}
}
