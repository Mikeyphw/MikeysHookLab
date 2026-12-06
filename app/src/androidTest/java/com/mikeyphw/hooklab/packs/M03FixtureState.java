package com.mikeyphw.hooklab.packs;

import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import com.mikeyphw.hooklab.sdk.ModuleConfig;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

/** Synthetic observed remote frame, not an optimistic client preference cache. */
final class M03FixtureState {
    private M03FixtureState() { }
    /** The normal manager handshake is distinct from a reviewed configuration write. */
    static HashMap<String,Object> registryUpdate(String expected,Map<?,?> values) {
        if(expected==null||!expected.matches("[0-9a-f]{64}")||!values.keySet().equals(Set.of("builtin.generation"))||!expected.equals(values.get("builtin.generation")))
            throw new IllegalArgumentException("unexpected registry generation diff");
        HashMap<String,Object> result=new HashMap<>();result.put("builtin.generation",expected);return result;
    }
    static HashMap<String,Object> imported(ModuleConfig.ProfileDocument<?,?> document) {
        if (!ChatGptConfig.MODULE.equals(document.module())) throw new IllegalArgumentException("configuration module");
        HashMap<String,Object> values=new HashMap<>();
        values.put(ModuleConfig.CURRENT,document.canonical());
        values.put(ModuleConfig.GENERATION,document.digest());
        // An imported independent frame has no observed previous revision.
        values.put(ModuleConfig.PREVIOUS,"");
        return values;
    }
}
