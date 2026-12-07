package com.mikeyphw.hooklab.ui;

import android.content.Context;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import com.google.android.material.materialswitch.MaterialSwitch;
import com.mikeyphw.hooklab.HookLabApp;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.core.TweakSpec;
import java.util.ArrayList;
import java.util.List;
import java.util.HashSet;
import java.util.Set;

/** Activity-scoped view binding, using the same process-owned single-flight
 * framework store as the individual hook route. No separate mutation authority. */
public final class WorkspaceHookControls {
    private final HookLabApp app;
    private final UiEnvironment environment;
    private final FrameworkStateStore store;
    private final Runnable observer;
    private final List<Row> rows=new ArrayList<>();
    private final Set<String> unconfirmed=new HashSet<>();
    private final List<AppRow> apps=new ArrayList<>();
    private static final class AppRow {final String pkg;final TextView label;AppRow(String pkg,TextView label){this.pkg=pkg;this.label=label;}}
    private FrameworkSnapshot snapshot=FrameworkSnapshot.loading();
    private boolean started,closed;
    private static final class Row {
        final TweakSpec spec;final MaterialSwitch preference;final TextView detail;
        Row(TweakSpec spec,MaterialSwitch preference,TextView detail){this.spec=spec;this.preference=preference;this.detail=detail;}
    }
    public WorkspaceHookControls(HookLabApp app){
        this.app=app;environment=UiEnvironmentFactory.create(app);store=new FrameworkStateStore(environment);
        observer=store::refresh;
    }
    public void start(){if(closed||started)return;started=true;app.addObserver(observer);store.start(next->{snapshot=next;update();});}
    public void stop(){if(!started)return;started=false;app.removeObserver(observer);store.stop();snapshot=FrameworkSnapshot.loading();update();}
    public void close(){stop();closed=true;store.close();clearRows();unconfirmed.clear();}
    public void clearRows(){rows.clear();apps.clear();}
    public View createRow(Context context,TweakSpec spec,CharSequence title,Runnable open){
        LinearLayout container=new LinearLayout(context);container.setGravity(Gravity.CENTER_VERTICAL);container.setMinimumHeight(WorkspaceUi.dp(context,64));container.setTag("uxm02:hook:"+spec.id);
        TextView detail=WorkspaceUi.label(context,"",13,true);detail.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        LinearLayout target=WorkspaceUi.row(context,title,detail,open);target.setTag("uxm02:detail:"+spec.id);
        container.addView(target,new LinearLayout.LayoutParams(0,-2,1));
        MaterialSwitch sw=WorkspaceUi.preference(context,context.getString(R.string.uxm02_enable_named,title));sw.setTag("uxm02:preference:"+spec.id);
        container.addView(sw,new LinearLayout.LayoutParams(-2,-2));
        Row row=new Row(spec,sw,detail);rows.add(row);update(row);return container;
    }
    public View createAppRow(Context c,String pkg,CharSequence title,Runnable open){
        TextView detail=WorkspaceUi.label(c,"",13,true);AppRow row=new AppRow(pkg,detail);apps.add(row);update(row);
        return WorkspaceUi.row(c,title,detail,open);
    }
    private void update(AppRow row){
        Boolean scope=snapshot.ready()?snapshot.inScope(row.pkg):null;
        Context c=row.label.getContext();row.label.setText(row.pkg+" · "+c.getString(store.pendingScope(row.pkg)?R.string.ui_saving:scope==null?R.string.ui_scope_unknown:scope?R.string.ui_scope_approved:R.string.ui_scope_needed));
    }
    private void update(){for(Row row:rows)update(row);for(AppRow row:apps)update(row);}
    private void update(Row row){
        UiEnvironment.Port port=environment.currentService();
        WorkspaceHookState state=WorkspaceHookState.project(row.spec,snapshot,store.pendingPreference(row.spec.id),started&&store.ownsReadySnapshot(port));
        Context c=row.detail.getContext();String compatibility=c.getString(state.compatibility==WorkspaceHookState.Compatibility.UNKNOWN?R.string.mod03_unknown:state.compatibility==WorkspaceHookState.Compatibility.COMPATIBLE?R.string.mod03_compatible:R.string.mod03_incompatible);
        String scope=c.getString(state.scoped==null?R.string.ui_scope_unknown:state.scoped?R.string.ui_scope_approved:R.string.ui_scope_needed);
        String lock=c.getString(state.locked==null?R.string.ui05_safety_unknown:state.locked?R.string.ui_safety_locked:R.string.diagnostics_unlocked);
        row.detail.setText(WorkspaceUi.preferenceStatus(c,state)+" · "+compatibility+"\n"+scope+" · "+lock+(unconfirmed.contains(row.spec.id)?"\n"+c.getString(R.string.uxm02_write_unconfirmed):""));
        WorkspaceUi.bindPreference(row.preference,state,wanted->{
            if(!started||closed||!store.ownsReadySnapshot(port)||store.pendingPreference(row.spec.id)){update(row);return;}
            unconfirmed.remove(row.spec.id);
            store.writeTweak(port,row.spec.id,wanted,confirmed->{
                if(started&&!closed){if(!confirmed)unconfirmed.add(row.spec.id);Toast.makeText(c,confirmed?R.string.tweak_saved:R.string.tweak_failed,Toast.LENGTH_SHORT).show();store.refresh();}
            });update();
        });
    }
}
