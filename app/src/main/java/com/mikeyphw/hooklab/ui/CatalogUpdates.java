package com.mikeyphw.hooklab.ui;

import com.mikeyphw.hooklab.runtime.distribution.DistributionIndex;
import com.mikeyphw.hooklab.runtime.pack.PackStore;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

/** Read-only projection from a signature-verified index and verified pack catalog.
 * The caller must read the explicitly selected source through Cache.readReviewed.
 * A cached index is not permission to download, publish, or activate a pack. */
public final class CatalogUpdates {
    private CatalogUpdates() { }
    public static UnifiedCatalog.Update state(DistributionIndex index,long now,UnifiedCatalog.Module module,
            Map<String,Long> versions,String installed,String pin) {
        if(index==null||!index.fresh(now)||installed==null)
            return UnifiedCatalog.Update.UNKNOWN;
        for(String pkg:module.group.packages)if(!versions.containsKey(pkg))return UnifiedCatalog.Update.UNKNOWN;
        return index.newest(module.descriptor.id,versions,installed,pin)==null?UnifiedCatalog.Update.NONE:UnifiedCatalog.Update.AVAILABLE;
    }
    public static Map<String,UnifiedCatalog.Update> project(UnifiedCatalog catalog,PackStore.Catalog installed,
            DistributionIndex index,long now,Map<String,Long> versions) {
        Map<String,UnifiedCatalog.Update> result=new LinkedHashMap<>();
        for(UnifiedCatalog.Module m:catalog.modules()) {
            PackStore.PackMetadata pack=installed.current.get(m.descriptor.id);
            // Built-ins have no comparable signed pack version. A release is not
            // asserted to be an update until the installed version is known.
            result.put(m.descriptor.id,state(index,now,m,versions,pack==null?null:pack.version,installed.state.pins().get(m.descriptor.id)));
        }
        return Collections.unmodifiableMap(result);
    }
}
