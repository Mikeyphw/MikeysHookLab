package com.mikeyphw.hooklab.packs;

import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import com.mikeyphw.hooklab.sdk.ModuleConfig;
import java.util.HashMap;

/** Synthetic observed remote frame, not an optimistic client preference cache. */
final class M03FixtureState {
    private M03FixtureState() { }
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
