package com.mikeyphw.hooklab.root;

import android.content.Context;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.appcompat.app.AppCompatActivity;
import androidx.appcompat.app.AppCompatDelegate;
import com.google.android.material.appbar.MaterialToolbar;
import com.google.android.material.button.MaterialButton;
import com.google.android.material.dialog.MaterialAlertDialogBuilder;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.ui.FlatUi;
import com.mikeyphw.hooklab.ui.RemainingSurfaceUi;
import com.mikeyphw.hooklab.ui.UiLayoutPolicy;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CopyOnWriteArraySet;

/** Visible root capability controls. Opening, rotating or restoring this page performs no root operation. */
public final class RootCapabilityActivity extends AppCompatActivity {
    private static final int[] DURATIONS={30,60,120,180,300};
    private static final CopyOnWriteArraySet<Runnable> OBSERVERS=new CopyOnWriteArraySet<>();
    private static boolean busy;
    private static String result="";
    private final List<MaterialButton> controls=new ArrayList<>();
    private TextView status;
    private boolean started;
    private final Runnable observer=()->runOnUiThread(this::render);
    private final ActivityResultLauncher<String> export=registerForActivityResult(new ActivityResultContracts.CreateDocument("application/zip"),this::exportModule);

    @Override protected void onCreate(Bundle saved){
        var appearance=getSharedPreferences("appearance",MODE_PRIVATE);
        int night=appearance.getInt("night",AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM);
        if(night==100){setTheme(R.style.Theme_HookLab_Amoled);night=AppCompatDelegate.MODE_NIGHT_YES;}
        getDelegate().setLocalNightMode(night);
        super.onCreate(saved);RemainingSurfaceUi.palette(this,appearance);
        LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setBackgroundColor(FlatUi.canvas(this));
        MaterialToolbar bar=new MaterialToolbar(this);FlatUi.toolbar(bar);bar.setTitle(R.string.root01_title);bar.setNavigationIcon(R.drawable.ic_nav_back);
        bar.setNavigationContentDescription(R.string.ui_back);bar.setNavigationOnClickListener(v->getOnBackPressedDispatcher().onBackPressed());root.addView(bar,new LinearLayout.LayoutParams(-1,-2));
        LinearLayout content=RemainingSurfaceUi.content(this,root,UiLayoutPolicy.MAX_CONTENT_WIDTH_DP);
        TextView detail=new TextView(this);detail.setText(R.string.root01_description);content.addView(detail);
        LinearLayout panel=RemainingSurfaceUi.panel(content);
        add(panel,R.string.root01_export,()->export.launch("HookLab-Location-Watchdog.zip"));
        add(panel,R.string.root01_status,()->confirm(RootCapabilityProtocol.Operation.STATUS,0,R.string.root01_status_confirm));
        add(panel,R.string.root01_acquire,this::chooseDuration);
        add(panel,R.string.root01_release,()->confirm(RootCapabilityProtocol.Operation.RELEASE,0,R.string.root01_release_confirm));
        add(panel,R.string.root01_recover,()->confirm(RootCapabilityProtocol.Operation.RECOVER,0,R.string.root01_recover_confirm));
        status=new TextView(this);status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);content.addView(status);
        TextView caution=new TextView(this);caution.setText(R.string.root01_limits);content.addView(caution);
        setContentView(root);RemainingSurfaceUi.insets(this,root);
    }
    private void add(LinearLayout panel,int label,Runnable action){
        MaterialButton button=new MaterialButton(this);button.setText(label);FlatUi.button(button);panel.addView(button,new LinearLayout.LayoutParams(-1,-2));controls.add(button);button.setOnClickListener(v->action.run());
    }
    private void chooseDuration(){
        String[] labels=new String[DURATIONS.length];for(int i=0;i<labels.length;i++)labels[i]=getString(R.string.root01_seconds,DURATIONS[i]);
        new MaterialAlertDialogBuilder(this).setTitle(R.string.root01_acquire).setItems(labels,(dialog,which)->confirm(RootCapabilityProtocol.Operation.ACQUIRE,DURATIONS[which],R.string.root01_acquire_confirm)).setNegativeButton(android.R.string.cancel,null).show();
    }
    private void confirm(RootCapabilityProtocol.Operation operation,int seconds,int message){
        CharSequence body=operation==RootCapabilityProtocol.Operation.ACQUIRE?getString(message,seconds):getString(message);
        RemainingSurfaceUi.review(new MaterialAlertDialogBuilder(this).setTitle(R.string.root01_title).setMessage(body)
            .setNegativeButton(android.R.string.cancel,null).setPositiveButton(R.string.root01_confirm,(dialog,which)->{
                Context context=getApplicationContext();start(()->RootCapabilityClient.request(context,operation,seconds));
            }).create());
    }
    @FunctionalInterface private interface Work {String run()throws Exception;}
    private static synchronized void start(Work work){
        if(busy)return;busy=true;result="";notifyObservers();
        new Thread(()->{String next;try{next=work.run();}catch(Exception failure){next="ROOT_OPERATION_UNCERTAIN";}
            synchronized(RootCapabilityActivity.class){result=next;busy=false;}notifyObservers();},"hooklab-root01-user-operation").start();
    }
    private static void notifyObservers(){for(Runnable listener:OBSERVERS)try{listener.run();}catch(RuntimeException ignored){/* A stale UI cannot prevent the user operation. */}}
    private void render(){
        if(!started||isFinishing()||isDestroyed()||status==null)return;
        final boolean active;final String code;synchronized(RootCapabilityActivity.class){active=busy;code=result;}
        for(MaterialButton button:controls)button.setEnabled(!active);
        status.setText(active?getString(R.string.root01_busy):code.isEmpty()?getString(R.string.root01_idle):getString(R.string.root01_result,code));
    }
    private void exportModule(Uri uri){
        if(uri==null)return;
        Context context=getApplicationContext();start(()->{
            OutputStream stream=context.getContentResolver().openOutputStream(uri,"wt");if(stream==null)return "EXPORT_FAILED";
            RootWatchdogArchive.write(stream,name->context.getAssets().open("root01/"+name));
            return "HELPER_EXPORTED";
        });
    }
    @Override protected void onStart(){super.onStart();started=true;OBSERVERS.add(observer);render();}
    @Override protected void onStop(){started=false;OBSERVERS.remove(observer);super.onStop();}
}
