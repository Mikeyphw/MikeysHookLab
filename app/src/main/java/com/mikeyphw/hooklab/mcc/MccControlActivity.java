package com.mikeyphw.hooklab.mcc;

import android.os.Bundle;
import android.view.View;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import androidx.appcompat.app.AppCompatDelegate;
import com.mikeyphw.hooklab.R;
import com.google.android.material.color.MaterialColors;
import com.mikeyphw.hooklab.ui.FlatUi;
import com.mikeyphw.hooklab.ui.RemainingSurfaceUi;
import com.google.android.material.dialog.MaterialAlertDialogBuilder;
import com.mikeyphw.hooklab.ui.UiLayoutPolicy;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.appcompat.app.AppCompatActivity;
import com.google.android.material.button.MaterialButton;
import com.google.android.material.appbar.MaterialToolbar;

/** Visible, manual control. Opening this Activity never executes root or redirects MCC. */
public final class MccControlActivity extends AppCompatActivity {
    private MaterialButton inspect;
    private MaterialButton setNine;
    private MaterialButton rootInspect;
    private TextView status;
    private boolean running;
    private boolean started;

    private int dp(int n) { return (int)(n*getResources().getDisplayMetrics().density+.5f); }

    @Override public void onCreate(Bundle state) {
        SharedPreferences appearance = getSharedPreferences("appearance", MODE_PRIVATE);
        int night = appearance.getInt("night", AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM);
        if (night == 100) {
            setTheme(R.style.Theme_HookLab_Amoled);
            night = AppCompatDelegate.MODE_NIGHT_YES;
        }
        getDelegate().setLocalNightMode(night);
        super.onCreate(state);
        RemainingSurfaceUi.palette(this,appearance);
        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(FlatUi.canvas(this));
        MaterialToolbar bar=new MaterialToolbar(this);
        FlatUi.toolbar(bar);
        bar.setTitle(R.string.r03_manual_control);
        bar.setNavigationIcon(R.drawable.ic_nav_back);
        bar.setNavigationContentDescription(R.string.ui_back);
        bar.setNavigationOnClickListener(v -> getOnBackPressedDispatcher().onBackPressed());
        root.addView(bar,new LinearLayout.LayoutParams(-1,-2));
        LinearLayout content=RemainingSurfaceUi.content(this,root,UiLayoutPolicy.MAX_CONTENT_WIDTH_DP);
        TextView title=new TextView(this);
        title.setText(R.string.ui07_mcc_heading);
        title.setTextSize(26);
        title.setTypeface(title.getTypeface(), Typeface.BOLD);
        title.setTextColor(MaterialColors.getColor(title, com.google.android.material.R.attr.colorOnSurface));
        title.setAccessibilityHeading(true);
        content.addView(title);
        TextView description=new TextView(this);
        description.setPadding(0,dp(12),0,dp(18));
        description.setText(R.string.ui07_mcc_description);
        description.setTextColor(MaterialColors.getColor(description,
            com.google.android.material.R.attr.colorOnSurfaceVariant));
        content.addView(description);
        LinearLayout actions=RemainingSurfaceUi.panel(content);
        inspect=new MaterialButton(this);
        inspect.setText(R.string.ui07_mcc_inspect);
        FlatUi.button(inspect);
        actions.addView(inspect,new LinearLayout.LayoutParams(-1,-2));
        rootInspect=new MaterialButton(this);
        rootInspect.setText(R.string.root_platform_inspect);
        FlatUi.button(rootInspect);
        actions.addView(rootInspect,new LinearLayout.LayoutParams(-1,-2));
        setNine=new MaterialButton(this);
        setNine.setId(R.id.hooklab_mcc_write);
        setNine.setText(R.string.ui07_mcc_write);
        FlatUi.button(setNine);
        actions.addView(setNine,new LinearLayout.LayoutParams(-1,-2));
        status=new TextView(this);
        status.setPadding(0,dp(16),0,0);
        status.setText(R.string.ui07_mcc_idle);
        status.setTextColor(MaterialColors.getColor(status,
            com.google.android.material.R.attr.colorOnSurface));
        status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        com.google.android.material.card.MaterialCardView statePanel=new com.google.android.material.card.MaterialCardView(this);
        FlatUi.section(statePanel);LinearLayout stateContent=new LinearLayout(this);stateContent.setOrientation(LinearLayout.VERTICAL);stateContent.setPadding(dp(16),dp(16),dp(16),dp(16));
        TextView stateHeading=new TextView(this);stateHeading.setText(R.string.r03_manual_state);stateHeading.setTextSize(17);FlatUi.sectionHeading(stateHeading);stateContent.addView(stateHeading);
        stateContent.addView(status,new LinearLayout.LayoutParams(-1,-2));statePanel.addView(stateContent);content.addView(statePanel,new LinearLayout.LayoutParams(-1,-2));
        setContentView(root);
        RemainingSurfaceUi.insets(this,root);
        inspect.setOnClickListener(v -> operation(true));
        rootInspect.setOnClickListener(v -> RemainingSurfaceUi.review(new MaterialAlertDialogBuilder(this)
            .setTitle(R.string.root_platform_inspect)
            .setMessage(R.string.root_platform_confirmation)
            .setNegativeButton(android.R.string.cancel,null)
            .setPositiveButton(R.string.root_platform_start,(dialog,which) -> inspectRootPlatform())
            .create()));
        setNine.setOnClickListener(v -> RemainingSurfaceUi.review(new MaterialAlertDialogBuilder(this)
            .setTitle(R.string.ui07_mcc_confirm_title)
            .setMessage(R.string.ui07_mcc_confirm_body)
            .setNegativeButton(android.R.string.cancel,null)
            .setPositiveButton("Set to 9",(dialog,which) -> operation(false))
            .create()));
    }

    /** Never initiate a root worker from Activity lifecycle methods. */
    private void operation(boolean readOnly) {
        // Capture only Application context, not this Activity across rotation.
        final android.content.Context appContext=getApplicationContext();
        MccManualOperation.Task work=readOnly
            ? () -> MccRefillWorker.inspect(appContext)
            : () -> MccRefillWorker.setNine(appContext);
        MccManualOperation.shared().start(readOnly,work);
    }
    private void inspectRootPlatform() {
        final android.content.Context appContext=getApplicationContext();
        MccManualOperation.shared().start(true,() -> com.mikeyphw.hooklab.root.RootPlatform.inspect(appContext));
    }
    private final MccManualOperation.Listener operationObserver = snapshot ->
        runOnUiThread(() -> {
            if(!started||isFinishing()||isDestroyed()||inspect==null||rootInspect==null||setNine==null||status==null)return;
            boolean active=snapshot.stage==MccManualOperation.Stage.RUNNING;
            running=active;
            inspect.setEnabled(!active);rootInspect.setEnabled(!active);setNine.setEnabled(!active);
            if(active){
                status.setText(snapshot.inspectionOnly?R.string.ui07_mcc_inspecting:R.string.ui07_mcc_requesting);
            }else if(snapshot.stage==MccManualOperation.Stage.COMPLETE){
                status.setText(getString(R.string.ui07_mcc_result,snapshot.code));
            }else status.setText(R.string.ui07_mcc_idle);
        });
    @Override protected void onStart(){
        super.onStart();
        started=true;
        MccManualOperation.shared().addListener(operationObserver);
    }
    @Override protected void onStop(){
        started=false;
        MccManualOperation.shared().removeListener(operationObserver);
        super.onStop();
    }
}
