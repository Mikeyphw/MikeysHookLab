package com.mikeyphw.hooklab.ui;

import com.mikeyphw.hooklab.core.HookGroupCatalog;
import com.mikeyphw.hooklab.core.TweakCompatibility;
import com.mikeyphw.hooklab.core.TweakSpec;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import com.mikeyphw.hooklab.sdk.HookSdk;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Function;

/** Shared, immutable catalog identity and search projection. No framework or network IO.
 * A module, a package, and a hook are three separate route identities; selecting one
 * never chooses a different identity because of search results or hook cardinality. */
public final class UnifiedCatalog {
    public enum Filter { INSTALLED, ENABLED, NEEDS_ATTENTION, UPDATES }
    public enum Update { AVAILABLE, NONE, UNKNOWN }
    public enum Kind { MODULE, APP, HOOK }
    public static final class Target {
        public final Kind kind;
        public final String id;
        private Target(Kind kind, String id) { this.kind = kind; this.id = id; }
        @Override public boolean equals(Object other) {
            return other instanceof Target && kind == ((Target)other).kind && id.equals(((Target)other).id);
        }
        @Override public int hashCode() { return Objects.hash(kind, id); }
    }
    public static final class Module {
        public final HookSdk.ModuleDescriptor descriptor;
        public final HookGroupCatalog.Group group;
        public final List<TweakSpec> hooks;
        private Module(HookSdk.ModuleDescriptor descriptor, HookGroupCatalog.Group group) {
            this.descriptor = descriptor; this.group = group; this.hooks = group.members;
        }
    }
    public static final class Match {
        public final Module module;
        public final String packageName;
        public final List<TweakSpec> hooks;
        private Match(Module module, String packageName, List<TweakSpec> hooks) {
            this.module = module; this.packageName = packageName; this.hooks = List.copyOf(hooks);
        }
    }
    public static final class State {
        public final int hookCount, enabled, disabled, unknown, attention;
        public final Update update;
        private State(int count, int enabled, int disabled, int unknown, int attention, Update update) {
            hookCount = count; this.enabled = enabled; this.disabled = disabled;
            this.unknown = unknown; this.attention = attention; this.update = update;
        }
        public boolean matches(Filter filter) {
            switch (Objects.requireNonNull(filter)) {
                case INSTALLED: return hookCount > 0;
                case ENABLED: return enabled > 0;
                case NEEDS_ATTENTION: return attention > 0;
                case UPDATES: return update == Update.AVAILABLE;
                default: throw new AssertionError(filter);
            }
        }
    }
    private final Map<String, Module> modules;
    private final Map<String, Module> groups, hookOwners;
    private final Map<String, List<TweakSpec>> apps;
    private final Map<String, TweakSpec> hooks;
    private final BuiltinRegistry registry;

    public UnifiedCatalog(List<TweakSpec> registered) {
        registry = BuiltinRegistry.current();
        Map<String, Module> byModule = new LinkedHashMap<>(), byGroup = new LinkedHashMap<>(), byHook = new LinkedHashMap<>();
        Map<String, TweakSpec> hookIndex = new LinkedHashMap<>();
        Map<String, HookGroupCatalog.Group> groupIndex = new LinkedHashMap<>();
        for (HookGroupCatalog.Group g : HookGroupCatalog.groups(registered)) groupIndex.put(g.id, g);
        for (HookSdk.ModuleDescriptor descriptor : registry.modules()) {
            HookGroupCatalog.Group group = groupIndex.remove(descriptor.groupId);
            if (group == null) continue;
            Module module = new Module(descriptor, group);
            byModule.put(descriptor.id, module); byGroup.put(group.id, module);
            for (TweakSpec hook : module.hooks) {
                HookSdk.HookDescriptor actual = registry.hook(hook.id);
                if (actual == null || !actual.moduleId.equals(descriptor.id) || byHook.put(hook.id, module) != null)
                    throw new IllegalArgumentException("Invalid catalog hook assignment");
                hookIndex.put(hook.id, hook);
            }
        }
        if (!groupIndex.isEmpty() || hookIndex.size() != registered.size())
            throw new IllegalArgumentException("Incomplete catalog assignment");
        modules = Collections.unmodifiableMap(byModule); groups = Collections.unmodifiableMap(byGroup);
        hookOwners = Collections.unmodifiableMap(byHook); hooks = Collections.unmodifiableMap(hookIndex);
        apps = Collections.unmodifiableMap(new TreeMap<>(HookGroupCatalog.byPackage(registered)));
    }
    public List<Module> modules() { return List.copyOf(modules.values()); }
    public Map<String,List<TweakSpec>> apps() { return apps; }
    public Module module(String id) { return id == null ? null : modules.get(id); }
    public Module group(String id) { return id == null ? null : groups.get(id); }
    public Module owner(String hook) { return hook == null ? null : hookOwners.get(hook); }
    public TweakSpec hook(String id) { return id == null ? null : hooks.get(id); }
    public List<Module> ownersOfApp(String pkg) {
        if (pkg == null || !apps.containsKey(pkg)) return List.of();
        Set<Module> owners = new LinkedHashSet<>();
        for (TweakSpec hook : apps.get(pkg)) owners.add(hookOwners.get(hook.id));
        return List.copyOf(owners);
    }
    public Target target(Kind kind, String id) {
        if (kind == null || id == null) return null;
        boolean known;
        switch (kind) {
            case MODULE: known = modules.containsKey(id); break;
            case APP: known = apps.containsKey(id); break;
            case HOOK: known = hooks.containsKey(id); break;
            default: throw new AssertionError(kind);
        }
        return known ? new Target(kind,id) : null;
    }
    public Target groupAlias(String groupId) {
        Module module = group(groupId);
        return module == null ? null : target(Kind.MODULE, module.descriptor.id);
    }
    public List<HookSdk.HookDescriptor> descriptors(String moduleId) {
        Module module = module(moduleId);
        if (module == null) return List.of();
        List<HookSdk.HookDescriptor> result = new ArrayList<>();
        for (TweakSpec hook : module.hooks) result.add(registry.hook(hook.id));
        return List.copyOf(result);
    }
    public static State state(Module module, FrameworkSnapshot snapshot, Update update) {
        Objects.requireNonNull(module); Objects.requireNonNull(snapshot); Objects.requireNonNull(update);
        int enabled=0, disabled=0, unknown=0, attention=0;
        for (TweakSpec hook : module.hooks) {
            FrameworkSnapshot.Flag flag = snapshot.ready() ? snapshot.flag(hook.id) : null;
            if (flag == null || flag.enabled == null) unknown++;
            else if (flag.enabled) enabled++; else disabled++;
            switch (snapshot.eligibility(hook)) {
                case OUT_OF_SCOPE: case QUARANTINED: case VERSION_UNSUPPORTED: attention++; break;
                default: break;
            }
        }
        return new State(module.hooks.size(), enabled, disabled, unknown, attention, update);
    }
    /** Use actual app label and optional localized module label supplied by presenter.
     * The registered module, hook, package and group IDs are always searchable. */
    public List<Match> searchModules(String query, Function<String,String> appLabel,
                                    Function<Module,String> moduleLabel) {
        return searchModules(query, appLabel, moduleLabel, null, null, null);
    }
    public List<Match> searchModules(String query, Function<String,String> appLabel,
                                    Function<Module,String> moduleLabel, Filter filter,
                                    FrameworkSnapshot snapshot, Function<Module,Update> updates) {
        Objects.requireNonNull(appLabel); Objects.requireNonNull(moduleLabel);
        if (filter != null) { Objects.requireNonNull(snapshot); Objects.requireNonNull(updates); }
        List<Match> rows = new ArrayList<>();
        for (Module module : modules.values()) {
            if (filter != null && !state(module,snapshot,Objects.requireNonNull(updates.apply(module))).matches(filter)) continue;
            boolean moduleMatch = HookGroupCatalog.matches(query, moduleLabel.apply(module), module.descriptor.title,
                    module.descriptor.description, module.descriptor.id, module.group.id);
            List<TweakSpec> matching = new ArrayList<>();
            for (TweakSpec hook : module.hooks) {
                HookSdk.HookDescriptor d = registry.hook(hook.id);
                if (moduleMatch || HookGroupCatalog.matches(query, d.title, d.description, hook.id,
                        hook.packageName, appLabel.apply(hook.packageName))) matching.add(hook);
            }
            if (!matching.isEmpty()) rows.add(new Match(module, null, matching));
        }
        return List.copyOf(rows);
    }
    public List<Match> searchApps(String query, Function<String,String> appLabel) {
        Objects.requireNonNull(appLabel);
        List<Match> rows = new ArrayList<>();
        for (Map.Entry<String,List<TweakSpec>> e : apps.entrySet()) {
            String pkg = e.getKey(); boolean appMatch = HookGroupCatalog.matches(query,pkg)||HookGroupCatalog.matches(query,pkg,appLabel.apply(pkg));
            List<TweakSpec> matching = new ArrayList<>();
            for (TweakSpec hook : e.getValue()) {
                HookSdk.HookDescriptor d = registry.hook(hook.id);
                Module m = hookOwners.get(hook.id);
                if (appMatch || HookGroupCatalog.matches(query,d.title,d.description,hook.id,m.descriptor.title,
                        m.descriptor.description,m.descriptor.id,m.group.id)) matching.add(hook);
            }
            if (!matching.isEmpty()) rows.add(new Match(null,pkg,matching));
        }
        return List.copyOf(rows);
    }
}
