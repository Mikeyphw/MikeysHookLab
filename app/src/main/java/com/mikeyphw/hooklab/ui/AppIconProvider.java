package com.mikeyphw.hooklab.ui;

import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.drawable.Drawable;
import androidx.appcompat.content.res.AppCompatResources;
import com.mikeyphw.hooklab.R;
import java.util.HashSet;
import java.util.Set;

/** Activity-owned loader; only positive package drawable states may survive recreation. */
final class AppIconProvider {
    enum Availability { AVAILABLE, NOT_INSTALLED, UNKNOWN }
    static final class Entry {
        final String label;
        final Drawable drawable;
        final Availability availability;
        Entry(String label,Drawable drawable,Availability availability){this.label=label;this.drawable=drawable;this.availability=availability;}
    }
    private static final int MAX=32;
    private final Context context;
    private final PackageManager manager;
    private final Set<String> visible;
    private static final class CachedIcon {
        final Drawable.ConstantState state;
        final String label;
        CachedIcon(Drawable.ConstantState state,String label){this.state=state;this.label=label;}
    }
    /** No Context, View, Entry or live Drawable survives Activity recreation. */
    static final class Retained {
        final IconStateCache<CachedIcon> cache=new IconStateCache<>(MAX);
        private Configuration configuration;
        private String themeKey;
        void prepare(Configuration now,String theme){
            if(configuration==null||!configuration.equals(now)||!java.util.Objects.equals(themeKey,theme)){
                cache.clear();configuration=new Configuration(now);themeKey=theme;
            }
        }
    }
    private final Retained retained;
    private final IconStateCache<CachedIcon> cache;
    private final String themeKey;
    AppIconProvider(Context context,Set<String> visible){this(context,visible,new Retained(),"");}
    AppIconProvider(Context context,Set<String> visible,Retained retained,String themeKey){
        this.context=context;this.manager=context.getPackageManager();this.visible=new HashSet<>(visible);
        this.retained=retained;this.cache=retained.cache;this.themeKey=themeKey;
        retained.prepare(context.getResources().getConfiguration(),themeKey);
    }
    void invalidate(String pkg){cache.invalidate(pkg);}
    void clear(){cache.clear();}
    private Entry fallback(String pkg,Availability state){return new Entry(pkg,AppCompatResources.getDrawable(context,R.drawable.ic_hooklab),state);}
    Entry load(String pkg){
        Configuration now=context.getResources().getConfiguration();
        retained.prepare(now,themeKey);
        if(!visible.contains(pkg))return fallback(pkg,Availability.UNKNOWN);
        try{
            PackageInfo info=manager.getPackageInfo(pkg,0);
            ApplicationInfo app=info.applicationInfo;
            if(app==null){cache.invalidate(pkg);return fallback(pkg,Availability.UNKNOWN);}
            long version=info.getLongVersionCode();
            CachedIcon cached=cache.get(pkg,version,info.lastUpdateTime);
            Drawable icon;
            String label;
            if(cached==null){
                icon=manager.getApplicationIcon(app);
                if(icon==null){cache.invalidate(pkg);return fallback(pkg,Availability.UNKNOWN);}
                CharSequence value=manager.getApplicationLabel(app);
                label=value==null||value.toString().trim().isEmpty()?pkg:value.toString();
                Drawable.ConstantState state=icon.getConstantState();
                if(state!=null){cache.put(pkg,version,info.lastUpdateTime,new CachedIcon(state,label));icon=state.newDrawable(context.getResources(),context.getTheme());}
            }else{
                Drawable.ConstantState state=cached.state;
                icon=state.newDrawable(context.getResources(),context.getTheme());label=cached.label;
            }
            return new Entry(label,icon.mutate(),Availability.AVAILABLE);
        }catch(PackageManager.NameNotFoundException failure){cache.invalidate(pkg);return fallback(pkg,Availability.NOT_INSTALLED);}
        catch(RuntimeException failure){cache.invalidate(pkg);return fallback(pkg,Availability.UNKNOWN);}
    }
}
