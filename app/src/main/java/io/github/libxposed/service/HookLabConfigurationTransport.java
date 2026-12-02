package io.github.libxposed.service;

import android.os.Bundle;
import android.os.RemoteException;
import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import com.mikeyphw.hooklab.sdk.ModuleConfig;
import java.io.IOException;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/** Narrow adapter for service/interface 102.0.0 (3318940876192e29cf6ab07637e899e22a87ebf0).
 * The public preference facade caches getAll() and optimistically updates before
 * commit. Use the same bound service's pinned AIDL read/update calls, without
 * acquiring a different binder, reflecting on private fields or touching other groups.
 * This is a wire-contract dependency, not an assertion of cross-client CAS support. */
public final class HookLabConfigurationTransport {
    private HookLabConfigurationTransport(){}
    private static final Set<String> KEYS=Set.of(ModuleConfig.CURRENT,ModuleConfig.GENERATION,ModuleConfig.PREVIOUS);
    private static void group(String group)throws IOException{
        if(!ModuleConfig.GROUP.equals(group)&&!ChatGptConfig.GROUP.equals(group))throw new IOException("configuration group refused");
    }
    @SuppressWarnings("deprecation")
    public static Map<String,String> read(XposedService service,String group)throws IOException{
        group(group);
        try{
            Bundle reply=service.asInterface().requestRemotePreferences(group);
            if(reply==null)throw new IOException("missing remote configuration response");
            Object raw=reply.getSerializable("map");
            if(raw==null)return Map.of(); // Same initial-empty semantics as pinned RemotePreferences.newInstance.
            if(!(raw instanceof Map))throw new IOException("invalid remote configuration map");
            Map<?,?> map=(Map<?,?>)raw;if(!KEYS.containsAll(map.keySet()))throw new IOException("unexpected configuration field");Map<String,String> result=new HashMap<>();
            for(String key:KEYS){if(!map.containsKey(key))continue;Object value=map.get(key);if(!(value instanceof String))throw new IOException("invalid remote configuration field");result.put(key,(String)value);}
            return Map.copyOf(result);
        }catch(RemoteException|RuntimeException|LinkageError failure){throw new IOException("remote configuration observation refused",failure);}
    }
    public static void write(XposedService service,String group,Map<String,String> values)throws IOException{
        group(group);if(!values.keySet().equals(KEYS)||values.values().stream().anyMatch(java.util.Objects::isNull))throw new IOException("configuration diff refused");
        Bundle diff=new Bundle();diff.putBoolean("clear",false);diff.putSerializable("delete",new HashSet<String>());diff.putSerializable("put",new HashMap<>(values));
        try{service.asInterface().updateRemotePreferences(group,diff);}
        catch(RemoteException|RuntimeException|LinkageError failure){throw new IOException("remote configuration write unconfirmed",failure);}
    }
}
