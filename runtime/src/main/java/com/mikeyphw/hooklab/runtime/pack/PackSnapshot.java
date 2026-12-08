package com.mikeyphw.hooklab.runtime.pack;

import com.mikeyphw.hooklab.sdk.HookSdk;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import java.util.Collections;
import java.util.Map;
import java.util.TreeMap;

/** One bounded, immutable, framework-owned generation; no credentials or host writes. */
public final class PackSnapshot {
    public static final String GROUP="hooklab.packs.v1", STATE="snapshot", GENERATION="generation", SAFE="safe_mode";
    public static final String BUILTIN="builtin", DISABLED="disabled";
    private static final String HEADER="HOOKLAB-PACK-SNAPSHOT-V1";
    public final String generation, text, channel;
    private final byte[] key;
    private final Map<String,String> choices;
    private PackSnapshot(byte[] key,String channel,Map<String,String> choices) throws GeneralSecurityException {
        this.key=key==null?null:key.clone();
        if(key==null&&!"-".equals(channel)||key!=null&&!"personal".equals(channel)&&!"test".equals(channel))throw new IllegalArgumentException("snapshot trust channel");this.channel=channel;
        if(this.key!=null)HookPack.signerFingerprint(this.key);
        if(!choices.keySet().equals(PackPolicy.hooks().keySet()))throw new IllegalArgumentException("pack snapshot roster");
        TreeMap<String,String> checked=new TreeMap<>();
        Map<String,String> moduleDigests=new TreeMap<>();
        for(Map.Entry<String,String> e:choices.entrySet()){
            String v=e.getValue();if(BUILTIN.equals(v)&&!PackPolicy.builtinFallback(e.getKey()))throw new IllegalArgumentException("pack-only hook cannot use builtin fallback");if(!BUILTIN.equals(v)&&!DISABLED.equals(v)){
                PackPolicy.requireHash(v);if(this.key==null)throw new IllegalArgumentException("untrusted active pack");
                String module=PackPolicy.hook(e.getKey()).moduleId, old=moduleDigests.put(module,v);
                if(old!=null&&!old.equals(v))throw new IllegalArgumentException("mixed module generations");
            }checked.put(e.getKey(),v);
        }
        this.choices=Collections.unmodifiableMap(checked);
        StringBuilder b=new StringBuilder(HEADER).append('\n').append(PackPolicy.generation()).append('\n').append(key==null?"-":Base64.getEncoder().encodeToString(this.key)).append('\n').append(channel).append('\n');
        for(Map.Entry<String,String> e:checked.entrySet())b.append(e.getKey()).append(' ').append(e.getValue()).append('\n');
        text=b.toString();generation=HookPack.digest(text.getBytes(StandardCharsets.US_ASCII));
    }
    public static PackSnapshot create(byte[] key,String channel,Map<String,String> choices) throws GeneralSecurityException {return new PackSnapshot(key,channel,choices);}
    public static PackSnapshot legacy() throws GeneralSecurityException {
        Map<String,String> all=new TreeMap<>();for(String id:PackPolicy.hooks().keySet())all.put(id,PackPolicy.defaultChoice(id));return create(null,"-",all);
    }
    public static PackSnapshot parse(String text,String generation) throws GeneralSecurityException {
        PackPolicy.requireHash(generation);if(text==null||text.length()>8192)throw new IllegalArgumentException("pack snapshot size");
        String[] lines=text.split("\n",-1);if(lines.length!=PackPolicy.hooks().size()+5||!HEADER.equals(lines[0])||!PackPolicy.generation().equals(lines[1]))throw new IllegalArgumentException("pack snapshot header");
        byte[] key="-".equals(lines[2])?null:Base64.getDecoder().decode(lines[2]);Map<String,String> choices=new TreeMap<>();
        for(int i=4;i<lines.length-1;i++){
            String[] row=lines[i].split(" ",-1);if(row.length!=2||choices.put(row[0],row[1])!=null)throw new IllegalArgumentException("duplicate snapshot row");
        }
        PackSnapshot result=create(key,lines[3],choices);if(!result.text.equals(text)||!result.generation.equals(generation))throw new IllegalArgumentException("snapshot identity");return result;
    }
    /** Validate retired generations for manager retention only; never return an executable snapshot. */
    static java.util.Set<String> retentionDigests(String text,String generation) throws GeneralSecurityException {
        PackPolicy.requireHash(generation);
        if(text==null||text.length()>8192)throw new IllegalArgumentException("pack snapshot size");
        String[] lines=text.split("\n",-1);
        java.util.Set<String> roster=lines.length>1?PackPolicy.retiredRoster(lines[1]):null;
        if(roster!=null){
            if(lines.length!=roster.size()+5||!HEADER.equals(lines[0])||!lines[lines.length-1].isEmpty()||!HookPack.digest(text.getBytes(StandardCharsets.US_ASCII)).equals(generation))throw new IllegalArgumentException("retired snapshot identity");
            byte[] key="-".equals(lines[2])?null:Base64.getDecoder().decode(lines[2]);
            if(key==null&&!"-".equals(lines[3])||key!=null&&(!Base64.getEncoder().encodeToString(key).equals(lines[2])||!"personal".equals(lines[3])&&!"test".equals(lines[3])))throw new IllegalArgumentException("retired snapshot trust");
            if(key!=null)HookPack.signerFingerprint(key);
            java.util.Set<String> ids=new java.util.TreeSet<>(),hashes=new java.util.TreeSet<>();Map<String,String> selected=new TreeMap<>();String prior="";
            for(int i=4;i<lines.length-1;i++){
                String[] row=lines[i].split(" ",-1);
                if(row.length!=2||prior.compareTo(row[0])>=0||!roster.contains(row[0])||!ids.add(row[0]))throw new IllegalArgumentException("retired snapshot row");prior=row[0];
                if(!BUILTIN.equals(row[1])&&!DISABLED.equals(row[1])){PackPolicy.requireHash(row[1]);if(key==null)throw new IllegalArgumentException("untrusted retired snapshot");hashes.add(row[1]);HookSdk.HookDescriptor h=PackPolicy.hooks().get(row[0]);if(h!=null){String old=selected.put(h.moduleId,row[1]);if(old!=null&&!old.equals(row[1]))throw new IllegalArgumentException("retired mixed module generations");}}
            }
            if(!roster.equals(ids))throw new IllegalArgumentException("retired snapshot roster");return hashes;
        }
        PackSnapshot live=parse(text,generation);java.util.Set<String> hashes=new java.util.TreeSet<>();
        for(String value:live.choices.values())if(!BUILTIN.equals(value)&&!DISABLED.equals(value))hashes.add(value);
        return hashes;
    }
    static boolean retiredGeneration(Map<String,?> values)throws GeneralSecurityException {
        if(values==null||Boolean.TRUE.equals(values.get(SAFE))||values.containsKey(SAFE)&&!(values.get(SAFE) instanceof Boolean))return false;
        Object state=values.get(STATE),generation=values.get(GENERATION);
        if(!(state instanceof String)||!(generation instanceof String))return false;
        if(((String)state).length()>8192)throw new IllegalArgumentException("pack snapshot size");
        String[] lines=((String)state).split("\n",-1);if(lines.length<2||!HEADER.equals(lines[0])||PackPolicy.retiredRoster(lines[1])==null)return false;
        retentionDigests((String)state,(String)generation);return true;
    }
    /** Missing both keys denotes the previous APK-only architecture. Partial state never does. */
    public static PackSnapshot read(Map<String,?> values) throws GeneralSecurityException {
        if(values==null)throw new IllegalArgumentException("snapshot unavailable");
        Object safe=values.get(SAFE);if(safe!=null&&!(safe instanceof Boolean))throw new IllegalArgumentException("safe mode type");
        if(Boolean.TRUE.equals(safe))throw new IllegalArgumentException("pack safe mode");
        if(!values.containsKey(STATE)&&!values.containsKey(GENERATION)&&!values.containsKey(SAFE))return legacy();
        Object state=values.get(STATE), generation=values.get(GENERATION);
        if(!(state instanceof String)||!(generation instanceof String))throw new IllegalArgumentException("partial snapshot");
        return parse((String)state,(String)generation);
    }
    public byte[] key(){return key==null?null:key.clone();}
    public String choice(String id){String v=choices.get(id);if(v==null)throw new IllegalArgumentException("unknown pack hook");return v;}
    public Map<String,String> choices(){return choices;}
    public boolean allows(String id,String digest,String pkg,String process,long version,boolean scoped,boolean optIn,boolean safe) {
        HookSdk.HookDescriptor h=PackPolicy.hook(id);
        return digest!=null&&digest.matches("[0-9a-f]{64}")&&digest.equals(choice(id))&&h.eligible(pkg,process,version,scoped,optIn,safe)&&key!=null;
    }
}
