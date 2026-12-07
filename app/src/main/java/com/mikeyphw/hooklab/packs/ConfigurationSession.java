package com.mikeyphw.hooklab.packs;

import com.mikeyphw.hooklab.sdk.ModuleConfig;
import java.io.IOException;
import java.util.Objects;

/** One module's durable editing and reviewed save. No Android views or cached
 * framework objects are authoritative. The caller provides a fresh server port. */
final class ConfigurationSession {
    interface Port {
        ConfigurationDraftStore.Observation observe() throws IOException;
        ConfigurationDraftStore.Observation apply(ConfigurationDraftStore.Observation expected,ModuleConfig.ProfileDocument<?,?> document) throws IOException;
    }
    private final ConfigurationDraftStore store;
    private final String module;
    ConfigurationSession(ConfigurationDraftStore store,String module){this.store=Objects.requireNonNull(store);this.module=Objects.requireNonNull(module);}
    ConfigurationDraftStore.Draft read() throws IOException{return store.read(module);}
    ConfigurationDraftStore.Draft stage(ConfigurationDraftStore.Draft old,ConfigurationDraftStore.Observation saved,ModuleConfig.ProfileDocument<?,?> document,String editing)throws IOException{
        if(!module.equals(document.module())||old!=null&&!module.equals(old.document.module()))throw new IllegalArgumentException("configuration module mismatch");
        if(old==null&&(saved==null||!saved.independent||!module.equals(saved.current.module())))throw new IOException("configuration baseline unavailable");
        return store.stage(old==null?null:old.revision,old==null?saved.current:old.base,old==null?saved.previous:old.previous,document,editing);
    }
    /** Refresh a clean selection or verify an interrupted save. Never change a
     * dirty conflicting draft, even if the latest remote state differs. */
    ConfigurationDraftStore.Draft refresh(ConfigurationDraftStore.Draft old,ConfigurationDraftStore.Observation saved)throws IOException{if(old==null||saved==null||!saved.independent)return old;
        if(old.pending())return store.confirmed(module,old.revision,saved)?null:old;
        if(!old.dirty()&&old.conflicts(saved.current,saved.previous))return store.refreshClean(module,old.revision,saved);
        return old;
    }
    ConfigurationDraftStore.Draft keep(ConfigurationDraftStore.Draft old,ConfigurationDraftStore.Observation saved)throws IOException{
        if(old==null||saved==null||!saved.independent||!module.equals(saved.current.module()))throw new IOException("fresh configuration required");
        return old.pending()?store.resolveUncertain(module,old.revision,saved):store.rebase(module,old.revision,saved.current,saved.previous);
    }
    void useObserved(ConfigurationDraftStore.Draft old,ConfigurationDraftStore.Observation saved)throws IOException{
        if(old==null||saved==null||!saved.independent||!module.equals(saved.current.module()))throw new IOException("fresh configuration required");
        store.useObserved(module,old.revision,saved);
    }
    void discard(ConfigurationDraftStore.Draft old)throws IOException{if(old==null)throw new IOException("draft unavailable");store.discard(module,old.revision);}
    /** The review is bound to the exact revision. Check fresh current + previous
     * before dispatch, record the attempt durably, then require an independent
     * observation. Exceptions deliberately leave the marker in place. */
    void save(String reviewedRevision,Port port)throws IOException{
        ConfigurationDraftStore.Observation before=port.observe();
        ConfigurationDraftStore.Draft attempt=store.beginSave(module,reviewedRevision,before);
        ConfigurationDraftStore.Observation after=port.apply(before,attempt.document);
        if(after==null||!store.confirmed(module,attempt.revision,after))throw new IOException("configuration save not confirmed");
    }
}
