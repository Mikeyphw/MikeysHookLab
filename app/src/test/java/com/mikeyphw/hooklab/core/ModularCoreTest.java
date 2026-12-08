package com.mikeyphw.hooklab.core;

import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry.RegistryGeneration;
import com.mikeyphw.hooklab.sdk.HookSdk.HookDescriptor;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.Test;
import static org.junit.Assert.*;

public final class ModularCoreTest {
    @Test public void realCatalogMatchesAllManifestMembers(){
        BuiltinRegistry registry=BuiltinRegistry.current();
        List<String> expected=new java.util.ArrayList<>(List.of("mcc.diamond.control", "neostore.obtainx.manual",
                "droidify.obtainx.manual", "chatgpt.codeblock.copy.probe", "chatgpt.codeblock.termux.handoff"));
        for(HookDescriptor hook:registry.hooks())if(com.mikeyphw.hooklab.runtime.pack.PackPolicy.hooks().containsKey(hook.id)&&!com.mikeyphw.hooklab.runtime.pack.PackPolicy.builtinFallback(hook.id))expected.add(hook.id);
        assertEquals(expected, registry.hooks().stream().map(h->h.id).toList());
        assertEquals(expected, TweakCatalog.entries().stream().map(e->e.spec.id).toList());
        for(TweakEngine.Entry<HookContext> e:TweakCatalog.entries()){
            HookDescriptor h=registry.hook(e.spec.id);
            assertNotNull(h);
            assertEquals(h.packageName,e.spec.packageName);
            assertEquals(h.minVersion,e.spec.minVersion);
            assertEquals(h.maxVersion,e.spec.maxVersion);
            assertEquals(h.title,e.title);
            assertEquals(h.description,e.description);
        }
        Map<String,List<String>> expectedGroups=new LinkedHashMap<>(Map.of(
                "group.obtainx",List.of("neostore.obtainx.manual","droidify.obtainx.manual"),
                "group.chatgpt_termux",List.of("chatgpt.codeblock.copy.probe","chatgpt.codeblock.termux.handoff"),
                "group.mcc",List.of("mcc.diamond.control")));
        for(var module:registry.modules())if(com.mikeyphw.hooklab.runtime.pack.PackPolicy.MODULES.contains(module.id)&&!com.mikeyphw.hooklab.sdk.PackDefinitions.current().definition(module.id).builtinFallback){
            assertNull(expectedGroups.put(module.groupId,registry.hooks().stream().filter(h->h.moduleId.equals(module.id)).map(h->h.id).toList()));
        }
        Map<String,List<String>> actualGroups=new LinkedHashMap<>();
        Set<String> assigned=new HashSet<>();
        for(HookGroupCatalog.Group group:HookGroupCatalog.groups(TweakCatalog.all())){
            List<String> members=group.members.stream().map(h->h.id).toList();
            assertNull("duplicate group: "+group.id, actualGroups.put(group.id,members));
            for(String id:members) assertTrue("duplicate hook: "+id,assigned.add(id));
        }
        assertEquals(expectedGroups,actualGroups);
        assertEquals(new HashSet<>(expected),assigned);
    }
    @Test public void staleAndUnavailableGenerationsRefused(){
        String generation=BuiltinRegistry.current().generation;
        assertFalse(RegistryGeneration.matches(generation,()->null));assertFalse(RegistryGeneration.matches(generation,()->"0".repeat(64)));assertFalse(RegistryGeneration.matches(generation,()->{throw new IllegalStateException();}));assertTrue(RegistryGeneration.matches(generation,()->generation));
    }
}
