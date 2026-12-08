package com.mikeyphw.hooklab.sdk;

import java.util.Collections;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

/** Data-only profile document using parent-reviewed field definitions. */
public final class FieldConfig implements ModuleConfig.ProfileDocument<FieldConfig,Map<String,Object>> {
    private final PackDefinitions.Configuration schema;
    private final ModuleConfig.Profiles<Map<String,Object>> data;
    private FieldConfig(PackDefinitions.Configuration schema,ModuleConfig.Profiles<Map<String,Object>> data){this.schema=Objects.requireNonNull(schema);this.data=data;ModuleConfig.require(canonical().getBytes(java.nio.charset.StandardCharsets.UTF_8).length<=ModuleConfig.MAX_BYTES);}
    private static Map<String,Object> values(PackDefinitions.Configuration schema,Object raw){
        ModuleConfig.require(raw instanceof Map<?,?>);Map<?,?> m=(Map<?,?>)raw;ModuleConfig.require(m.keySet().equals(schema.fields().keySet()));Map<String,Object> out=new TreeMap<>();
        for(PackDefinitions.Field field:schema.fields().values())out.put(field.key,field.check(m.get(field.key)));return Collections.unmodifiableMap(out);
    }
    private static String json(Map<String,Object> values){StringBuilder b=new StringBuilder("{");boolean first=true;for(Map.Entry<String,Object> row:values.entrySet()){if(!first)b.append(',');first=false;b.append('"').append(row.getKey()).append("\":");Object v=row.getValue();if(v instanceof String)b.append('"').append(v).append('"');else b.append(v);}return b.append('}').toString();}
    static FieldConfig defaults(PackDefinitions.Configuration schema){Map<String,Object> v=new TreeMap<>();for(PackDefinitions.Field field:schema.fields().values())v.put(field.key,field.defaultValue);return new FieldConfig(schema,new ModuleConfig.Profiles<>(Collections.singletonMap("default",values(schema,v)),"default",""));}
    static FieldConfig parse(PackDefinitions.Configuration schema,byte[] bytes){return new FieldConfig(schema,ModuleConfig.parseProfiles(bytes,documentSchema(schema),schema.module,schema.hook,schema.target,raw->values(schema,raw)));}
    private static String documentSchema(PackDefinitions.Configuration schema){return "hooklab.module.configuration.fields.v"+schema.schema;}
    @Override public String module(){return schema.module;}
    public PackDefinitions.Configuration schema(){return schema;}
    @Override public Map<String,Map<String,Object>> profiles(){return data.values;}
    @Override public String active(){return data.active;}
    @Override public String appOverride(){return data.override;}
    public Map<String,Object> effective(String module,String hook,String target){ModuleConfig.require(schema.module.equals(module)&&schema.permits(hook,target));return data.effective();}
    @Override public FieldConfig put(String profile,Map<String,Object> value){return new FieldConfig(schema,data.put(profile,values(schema,value)));}
    @Override public FieldConfig choose(String profile){return new FieldConfig(schema,data.choose(profile));}
    @Override public FieldConfig override(String profile){return new FieldConfig(schema,data.override(profile));}
    @Override public FieldConfig remove(String profile){return new FieldConfig(schema,data.remove(profile));}
    @Override public String canonical(){return data.canonical(documentSchema(schema),schema.module,schema.hook,schema.target,FieldConfig::json);}
    @Override public String digest(){return ModuleConfig.sha(canonical());}
}
