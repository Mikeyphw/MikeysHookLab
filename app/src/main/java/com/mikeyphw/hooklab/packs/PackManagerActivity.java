package com.mikeyphw.hooklab.packs;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.os.Build;
import android.widget.ImageView;
import android.widget.HorizontalScrollView;
import android.view.View;
import androidx.appcompat.app.AppCompatActivity;
import androidx.appcompat.app.AppCompatDelegate;
import com.google.android.material.appbar.MaterialToolbar;
import com.google.android.material.button.MaterialButton;
import com.google.android.material.dialog.MaterialAlertDialogBuilder;
import com.mikeyphw.hooklab.ui.FlatUi;
import com.mikeyphw.hooklab.ui.RemainingSurfaceUi;
import com.mikeyphw.hooklab.ui.WorkspaceUi;
import com.mikeyphw.hooklab.ui.WorkspaceHookControls;
import com.mikeyphw.hooklab.ui.MainActivity;
import com.mikeyphw.hooklab.ui.UnifiedCatalog;
import com.mikeyphw.hooklab.core.TweakCatalog;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import com.mikeyphw.hooklab.sdk.HookSdk;
import com.mikeyphw.hooklab.sdk.ModuleConfig;
import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import java.nio.charset.StandardCharsets;
import java.io.OutputStream;
import com.mikeyphw.hooklab.diagnostics.DiagnosticTimeline;
import com.mikeyphw.hooklab.core.TweakKeys;
import com.mikeyphw.hooklab.core.TweakDiagnostics;
import java.util.Set;
import java.util.Collections;
import java.util.HashSet;
import java.util.TreeMap;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import com.mikeyphw.hooklab.HookLabApp;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.runtime.pack.HookPack;
import com.mikeyphw.hooklab.runtime.pack.PackPolicy;
import com.mikeyphw.hooklab.runtime.pack.PackPublication;
import com.mikeyphw.hooklab.runtime.pack.PackSnapshot;
import com.mikeyphw.hooklab.runtime.pack.PackStore;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** Native module workspace; selection, scope and runtime execution are distinct. */
public final class PackManagerActivity extends AppCompatActivity {
    private static final int OPEN_PACK=101,OPEN_PERSONAL=102,OPEN_TEST=103,IMPORT_CONFIG=104,EXPORT_CONFIG=105;
    private HookLabApp app;
    private PackStore store;
    private LinearLayout controls;
    private TextView status;
    private final List<Button> buttons=new ArrayList<>();
    private boolean busy;
    private static final String ACTION_MODULE="com.mikeyphw.hooklab.action.MODULE_DETAILS";
    private static final String EXTRA_MODULE="module_id";
    private static final String EXTRA_TAB="module_tab";
    private static final String EXTRA_OVERRIDE="edit_app_profile";
    private String moduleId="";
    // Keep saved numeric tab identities compatible with existing Activities.
    private int tab=1;
    private LinearLayout hero,tabs;
    private HorizontalScrollView tabStrip;
    private ScrollView workspaceScroll;
    private WorkspaceHookControls hookControls;
    private MaterialToolbar toolbar;
    private Model latest;
    private ModuleConfig.ProfileDocument<?,?> exportDraft;
    private ProfileEditor<?,?> provider;
    private ConfigurationDraftStore drafts;
    private ConfigurationSession session;
    private ConfigurationDraftStore.Draft localDraft;
    private LinearLayout draftBar;
    private Button reviewButton,discardButton;
    private TextView draftStatus;
    private boolean draftError,openOverride;
    private String configurationNotice="";
    private final Runnable configurationObserver=this::onConfigurationChanged;
    private ModuleUiProvider importedProvider;private View importedView;private Button importedClose;private boolean importedResumed,activityResumed;
    private boolean visible;
    private androidx.appcompat.app.AlertDialog distributionDialog;
    private ModuleConfig.ProfileDocument<?,?> restoredDraft;
    private String restoredBase="",restoredProfile="";
    public static Intent moduleIntent(Context context,String module){return new Intent(context,PackManagerActivity.class).setAction(ACTION_MODULE).putExtra(EXTRA_MODULE,module).putExtra(EXTRA_TAB,1);}
    public static Intent workspaceIntent(Context context,String module){return moduleIntent(context,module);}
    public static Intent appsIntent(Context context,String module){return moduleIntent(context,module).putExtra(EXTRA_TAB,0);}
    public static Intent activityIntent(Context context,String module){return moduleIntent(context,module).putExtra(EXTRA_TAB,2);}
    public static Intent appProfileIntent(Context context,String module){return appsIntent(context,module).putExtra(EXTRA_OVERRIDE,true);}
    private static final class CatalogHolder {
        static final UnifiedCatalog INSTANCE=new UnifiedCatalog(TweakCatalog.all());
    }
    private static HookSdk.ModuleDescriptor descriptor(String id){UnifiedCatalog.Module module=CatalogHolder.INSTANCE.module(id);return module==null?null:module.descriptor;}
    private int dp(int value){return Math.round(value*getResources().getDisplayMetrics().density);}
    private final Runnable diagnosticObserver=()->{if(latest!=null&&tab==2&&!busy&&alive())render(latest);};
    private Uri pendingShare,pendingConfigurationImport,pendingConfigurationExport;
    private interface Operation<T>{T run()throws Exception;}
    private interface Result<T>{void accept(T value);}
    @Override public void onCreate(Bundle saved){
        SharedPreferences appearance=getSharedPreferences("appearance",MODE_PRIVATE);int night=appearance.getInt("night",AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM);
        boolean amoled=night==100;if(amoled){setTheme(R.style.Theme_HookLab_Amoled);night=AppCompatDelegate.MODE_NIGHT_YES;}
        getDelegate().setLocalNightMode(night);super.onCreate(saved);
        RemainingSurfaceUi.palette(this,appearance);
        app=(HookLabApp)getApplication();store=new PackStore(getFilesDir().toPath().resolve("hookpacks"));hookControls=new WorkspaceHookControls(app);drafts=new ConfigurationDraftStore(getFilesDir().toPath().resolve("configuration-drafts"));
        if(saved!=null){String imported=saved.getString("pendingConfigurationImport","");if(!imported.isEmpty())pendingConfigurationImport=Uri.parse(imported);String exported=saved.getString("pendingConfigurationExport","");if(!exported.isEmpty())pendingConfigurationExport=Uri.parse(exported);String id=saved.getString(EXTRA_MODULE,"");if(descriptor(id)!=null)moduleId=id;tab=Math.max(0,Math.min(3,saved.getInt("tab",1)));try{String draft=saved.getString("configDraft","");if(!draft.isEmpty()){restoredDraft=ModuleConfig.parseDocument(draft.getBytes(StandardCharsets.UTF_8));restoredBase=saved.getString("configBase","");restoredProfile=saved.getString("configProfile","");}String export=saved.getString("exportDraft","");if(!export.isEmpty())exportDraft=ModuleConfig.parseDocument(export.getBytes(StandardCharsets.UTF_8));}catch(RuntimeException ignored){restoredDraft=null;exportDraft=null;}}
        else if(ACTION_MODULE.equals(getIntent().getAction()))try{String id=getIntent().getStringExtra(EXTRA_MODULE);if(descriptor(id)!=null){moduleId=id;int requested=getIntent().getIntExtra(EXTRA_TAB,1);tab=requested>=0&&requested<=3?requested:1;}}catch(RuntimeException ignored){}
        if(typedModule(moduleId))session=new ConfigurationSession(drafts,moduleId);
        openOverride=saved==null&&getIntent().getBooleanExtra(EXTRA_OVERRIDE,false)&&session!=null;
        LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setBackgroundColor(FlatUi.canvas(this));
        toolbar=new MaterialToolbar(this);FlatUi.toolbar(toolbar);toolbar.setTitle(R.string.pack_title);root.addView(toolbar,new LinearLayout.LayoutParams(-1,-2));
        hero=WorkspaceUi.column(this);root.addView(hero,new LinearLayout.LayoutParams(-1,-2));
        tabStrip=new HorizontalScrollView(this);tabStrip.setHorizontalScrollBarEnabled(false);tabStrip.setFillViewport(true);tabs=new LinearLayout(this);tabs.setOrientation(LinearLayout.HORIZONTAL);tabStrip.addView(tabs,new android.widget.FrameLayout.LayoutParams(-2,-2));root.addView(tabStrip,new LinearLayout.LayoutParams(-1,-2));hero.setVisibility(View.GONE);tabStrip.setVisibility(View.GONE);
        ScrollView scroll=new ScrollView(this);workspaceScroll=scroll;scroll.setFillViewport(true);LinearLayout body=new LinearLayout(this);body.setOrientation(LinearLayout.VERTICAL);int pad=dp(moduleId.isEmpty()?com.mikeyphw.hooklab.ui.UiLayoutPolicy.contentInsetDp(getResources().getConfiguration().screenWidthDp):16);body.setPadding(pad,pad,pad,pad);scroll.addView(body);
        if(moduleId.isEmpty()){com.mikeyphw.hooklab.ui.AdaptiveContentFrame center=new com.mikeyphw.hooklab.ui.AdaptiveContentFrame(this,com.mikeyphw.hooklab.ui.UiLayoutPolicy.MAX_CONTENT_WIDTH_DP);center.addView(scroll,new android.widget.FrameLayout.LayoutParams(-1,-1));root.addView(center,new LinearLayout.LayoutParams(-1,0,1));}else root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        status=new TextView(this);status.setText(R.string.pack_reading);status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);body.addView(status);
        controls=new LinearLayout(this);controls.setOrientation(LinearLayout.VERTICAL);body.addView(controls);
        draftBar=WorkspaceUi.column(this);draftBar.setPadding(pad,dp(4),pad,dp(4));draftBar.setVisibility(View.GONE);draftStatus=WorkspaceUi.label(this,"",13,false);draftStatus.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);draftBar.addView(draftStatus);
        LinearLayout reviewActions=new LinearLayout(this);reviewActions.setOrientation(LinearLayout.HORIZONTAL);
        reviewButton=new MaterialButton(this);FlatUi.button((MaterialButton)reviewButton);reviewButton.setText(R.string.uxm03_review);reviewButton.setOnClickListener(v->reviewDraft());
        discardButton=new MaterialButton(this);FlatUi.button((MaterialButton)discardButton);discardButton.setText(R.string.uxm03_discard);discardButton.setOnClickListener(v->discardDraft());
        reviewActions.addView(discardButton,new LinearLayout.LayoutParams(0,-2,1));reviewActions.addView(reviewButton,new LinearLayout.LayoutParams(0,-2,1));draftBar.addView(reviewActions);root.addView(draftBar,new LinearLayout.LayoutParams(-1,-2));setContentView(root);
        if(moduleId.isEmpty())RemainingSurfaceUi.insets(this,root);else {WindowCompat.setDecorFitsSystemWindows(getWindow(),false);
        ViewCompat.setOnApplyWindowInsetsListener(root,(view,insets)->{Insets safe=insets.getInsetsIgnoringVisibility(WindowInsetsCompat.Type.systemBars()|WindowInsetsCompat.Type.displayCutout());view.setPadding(safe.left,safe.top,safe.right,safe.bottom);return WindowInsetsCompat.CONSUMED;});ViewCompat.requestApplyInsets(root);}
        // Exported share entry only stages a preview; no trust, install, publish, or activation on arrival.
        if(saved==null&&Intent.ACTION_SEND.equals(getIntent().getAction())){
            if("application/vnd.hooklab.pack".equals(getIntent().getType()))pendingShare=getIntent().getParcelableExtra(Intent.EXTRA_STREAM);
        }
        refresh();
    }
    @Override protected void onStart(){super.onStart();visible=true;hookControls.start();app.addDiagnosticObserver(diagnosticObserver);app.addObserver(configurationObserver);if(latest!=null&&!busy)refresh();}
    @Override protected void onStop(){visible=false;hookControls.stop();if(distributionDialog!=null){distributionDialog.dismiss();distributionDialog=null;}destroyImported();if(provider!=null)provider.pause();app.removeDiagnosticObserver(diagnosticObserver);app.removeObserver(configurationObserver);super.onStop();}
    @Override protected void onResume(){super.onResume();activityResumed=true;if(provider!=null&&latest!=null&&canEdit(latest))provider.resume();if(latest!=null){updateDraftBar();maybeOpenOverride(latest);maybeConfigurationDocument();}}
    @Override protected void onPause(){activityResumed=false;destroyImported();if(provider!=null)provider.pause();updateDraftBar();super.onPause();}
    @Override protected void onDestroy(){hookControls.close();destroyImported();destroyProvider();super.onDestroy();}
    @Override protected void onSaveInstanceState(Bundle out){out.putString(EXTRA_MODULE,moduleId);out.putInt("tab",tab);if(pendingConfigurationImport!=null)out.putString("pendingConfigurationImport",pendingConfigurationImport.toString());if(pendingConfigurationExport!=null)out.putString("pendingConfigurationExport",pendingConfigurationExport.toString());if(restoredDraft!=null){out.putString("configDraft",restoredDraft.canonical());out.putString("configBase",restoredBase);out.putString("configProfile",restoredProfile);}if(exportDraft!=null)out.putString("exportDraft",exportDraft.canonical());super.onSaveInstanceState(out);}
    private boolean debug(){return (getApplicationInfo().flags&ApplicationInfo.FLAG_DEBUGGABLE)!=0;}
    private boolean alive(){return !isFinishing()&&!isDestroyed();}
    private void onConfigurationChanged(){if(visible&&alive()&&!busy&&session!=null)refresh();}
    private void busy(boolean value){busy=value;for(Button b:buttons)b.setEnabled(!value);if(provider!=null){provider.busy(value);if(!value&&latest!=null&&!canEdit(latest))provider.pause();}if(value&&importedProvider!=null)destroyImported();updateDraftBar();}
    private <T>void execute(Operation<T> task,Result<T> done){
        if(busy||!alive())return;busy(true);
        app.frameworkTask(()->{try{T result=task.run();runOnUiThread(()->{if(alive()){busy(false);done.accept(result);}});}
            catch(Exception|LinkageError e){runOnUiThread(()->{if(alive()){busy(false);status.setText(getString(R.string.pack_refused,e.getClass().getSimpleName()));}});}});
    }
    private void action(int label,Runnable run){action(getString(label),run);}
    private void action(CharSequence label,Runnable run){MaterialButton b=new MaterialButton(this);FlatUi.button(b);b.setText(label);b.setOnClickListener(v->{if(!busy)run.run();});controls.addView(b,new LinearLayout.LayoutParams(-1,-2));buttons.add(b);}
    private void heading(CharSequence title){TextView row=new TextView(this);row.setText(title);row.setTextSize(20);row.setPadding(0,dp(16),0,dp(8));FlatUi.sectionHeading(row);controls.addView(row);}
    private void openHook(String id){startActivity(MainActivity.workspaceHookIntent(this,id));}
    private void text(String value){TextView row=new TextView(this);row.setText(value);controls.addView(row);}
    private void confirm(int title,int body,Runnable yes){new MaterialAlertDialogBuilder(this).setTitle(title).setMessage(body).setNegativeButton(android.R.string.cancel,null).setPositiveButton(android.R.string.ok,(d,w)->yes.run()).show();}
    private void open(int request){Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");startActivityForResult(intent,request);}
    @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(result!=RESULT_OK||data==null||data.getData()==null){if(request==EXPORT_CONFIG)exportDraft=null;return;}Uri uri=data.getData();if(request==IMPORT_CONFIG){pendingConfigurationImport=uri;maybeConfigurationDocument();return;}if(request==EXPORT_CONFIG){pendingConfigurationExport=uri;maybeConfigurationDocument();return;}if(request==OPEN_PACK)previewPack(uri);else if(request==OPEN_PERSONAL||request==OPEN_TEST&&debug())previewKey(uri,request==OPEN_TEST?"test":"personal");}
    private byte[] read(Uri uri,int max)throws IOException{
        if(uri==null||!"content".equals(uri.getScheme()))throw new IOException("only document content accepted");
        try(InputStream in=getContentResolver().openInputStream(uri)){if(in==null)throw new IOException("document unavailable");return HookPack.readBounded(in,max);}
    }
    private void previewKey(Uri uri,String channel){execute(()->read(uri,2048),key->{
        final String sha;try{sha=HookPack.signerFingerprint(key);}catch(Exception e){status.setText(R.string.pack_bad_key);return;}
        EditText input=new EditText(this);input.setSingleLine(true);input.setHint(R.string.pack_key_hint);
        new MaterialAlertDialogBuilder(this).setTitle(R.string.pack_trust_title).setMessage(getString(R.string.pack_trust_prompt,channel,sha)).setView(input).setNegativeButton(android.R.string.cancel,null).setPositiveButton(android.R.string.ok,(d,w)->{
            String confirmed=input.getText().toString().trim();execute(()->{store.trust(key,confirmed,channel);return null;},ignored->refresh());}).show();
    });}
    private static final class Preview {final byte[] bytes;final HookPack.Verified pack;Preview(byte[] bytes,HookPack.Verified pack){this.bytes=bytes;this.pack=pack;}}
    private void previewPack(Uri uri){execute(()->{byte[] bytes=read(uri,HookPack.MAX_ARCHIVE);return new Preview(bytes,store.inspect(new ByteArrayInputStream(bytes)));},preview->{
        HookPack.Verified p=preview.pack;if("test".equals(p.channel)&&!debug()){status.setText(R.string.pack_test_refused);return;}
        WorkspaceUi.preview(this,R.string.pack_import,getString(R.string.pack_preview,p.moduleId,p.version,p.channel,p.signer,p.archiveSha256)).setPositiveButton(android.R.string.ok,(d,w)->execute(()->{store.install(new ByteArrayInputStream(preview.bytes),p.archiveSha256);return null;},ignored->refresh())).show();
    });}
    private static final class Model {
        final PackStore.Catalog catalog;final PackStore.State local;final String remote,generation;
        final Set<String> scope;final Map<String,Boolean> enabled,locked;final Map<String,Long> versions;final Map<String,FrameworkPackRemote.Configuration> configurations;
        FrameworkPackRemote.Configuration configuration(String module){return configurations.get(module);}
        Model(PackStore.Catalog catalog,String remote,String generation,Set<String> scope,Map<String,Boolean> enabled,Map<String,Boolean> locked,Map<String,Long> versions,Map<String,FrameworkPackRemote.Configuration> configurations){this.configurations=Collections.unmodifiableMap(new TreeMap<>(configurations));this.catalog=catalog;this.local=catalog.state;this.remote=remote;this.generation=generation;this.scope=scope;this.enabled=enabled;this.locked=locked;this.versions=versions;}
    }
    private void refresh(){execute(()->{
        PackStore.Catalog catalog=store.catalog();String state=getString(R.string.pack_remote_unavailable);String generation="";Set<String> scope=null;Map<String,Boolean> enabled=Collections.emptyMap(),locked=Collections.emptyMap();Map<String,Long> versions=new TreeMap<>();Map<String,FrameworkPackRemote.Configuration> configurations=new TreeMap<>();
        for(HookSdk.HookDescriptor h:BuiltinRegistry.current().hooks())try{PackageInfo info=getPackageManager().getPackageInfo(h.packageName,0);versions.put(h.id,info.getLongVersionCode());}catch(PackageManager.NameNotFoundException|RuntimeException ignored){}
        try{FrameworkPackRemote r=new FrameworkPackRemote(app);Map<String,?> values=r.state();if(Boolean.TRUE.equals(values.get(PackSnapshot.SAFE)))state=getString(R.string.pack_safe_active);
            else if(PackPublication.reconcile(store,r)){state=getString(R.string.pack_remote_ready);generation=PackSnapshot.read(r.state()).generation;if(!generation.equals(catalog.state.snapshot().generation)){state=getString(R.string.pack_remote_pending);generation="";}}
            else state=getString(R.string.pack_remote_pending);
            scope=r.scope();enabled=r.flags(TweakKeys.GROUP,false);locked=r.flags(TweakDiagnostics.GROUP,true);
            for(String module:com.mikeyphw.hooklab.sdk.PackDefinitions.current().configuredModules())try{
                ConfigurationSession currentSession=new ConfigurationSession(drafts,module);ConfigurationDraftStore.Draft beforeDraft=null;
                try{beforeDraft=currentSession.read();}catch(IOException ignored){/* corrupt local draft is reported separately */}
                FrameworkPackRemote.Configuration observed=r.configuration(module);configurations.put(module,observed);
                if(beforeDraft!=null)try{currentSession.refresh(beforeDraft,observed.observation());}catch(IOException ignored){/* preserve revision on failure */}
            }catch(Exception|LinkageError refused){/* unavailable config does not hide other modules */}
        }catch(Exception|LinkageError ignored){/* local inspection remains available; unavailable flags are unknown */}
        return new Model(catalog,state,generation,scope,enabled,locked,versions,configurations);
    },model->{render(model);Uri share=pendingShare;pendingShare=null;if(share!=null)previewPack(share);});}
    private void publish(){Model reviewed=latest;if(reviewed==null)return;confirmDistribution(R.string.pack_publish,getString(R.string.pack_publish_prompt),()->execute(()->{
        if("test".equals(reviewed.local.channel())&&!debug())throw new IllegalStateException("test trust not allowed in release");return PackPublication.publishReviewed(store,new FrameworkPackRemote(app),reviewed.local.reviewDigest());
    },ignored->refresh()));}
    /** For destructive local selection changes, stop new migrated-hook loads before mutating the store. */
    private void stopAndChange(Model reviewed,Operation<Void> change){execute(()->{if(!store.state().reviewDigest().equals(reviewed.local.reviewDigest()))throw new IllegalArgumentException("stale review");FrameworkPackRemote remote=new FrameworkPackRemote(app);PackPublication.stop(remote);change.run();return null;},ignored->refresh());}
    private void showDistribution(MaterialAlertDialogBuilder builder){
        var previous=distributionDialog;var dialog=builder.create();distributionDialog=dialog;
        dialog.setOnDismissListener(d->{if(distributionDialog==dialog)distributionDialog=null;});
        // Show the replacement before retiring the old review. Avoid an unnecessary
        // activity-focus round trip during the publisher/rollback confirmation chain.
        try{RemainingSurfaceUi.review(dialog);}
        catch(RuntimeException|LinkageError failure){distributionDialog=previous;dialog.dismiss();throw failure;}
        if(previous!=null)previous.dismiss();
    }
    private void confirmDistribution(int title,CharSequence message,Runnable yes){showDistribution(new MaterialAlertDialogBuilder(this).setTitle(title).setView(RemainingSurfaceUi.reviewMessage(this,message)).setNegativeButton(android.R.string.cancel,null).setPositiveButton(android.R.string.ok,(d,w)->{if(visible&&alive()&&!busy)yes.run();}));}
    private String noArchive(String module){return getString(PackPolicy.MODULES.contains(module)&&!com.mikeyphw.hooklab.sdk.PackDefinitions.current().definition(module).builtinFallback?R.string.mod03_pack_only:R.string.mod03_builtin);}
    private String archiveDetails(PackStore.PackMetadata p){return getString(R.string.mod03_archive,p.version,p.channel,p.archiveSha256)+"\n"+getString(R.string.mod03_provenance,p.signer,p.sourceSha,p.sourceTree,p.runId,p.runAttempt,p.settingsSchema);}
    private void versionHistory(Model m,HookSdk.ModuleDescriptor module){PackStore.PackMetadata current=m.catalog.current.get(module.id),previous=m.catalog.previous.get(module.id);String message=getString(R.string.mod03_current_archive)+"\n"+(current==null?noArchive(module.id):archiveDetails(current))+"\n\n"+getString(R.string.mod03_previous_archive)+"\n"+(previous==null?getString(R.string.uxm04_no_previous):archiveDetails(previous));
        MaterialAlertDialogBuilder builder=new MaterialAlertDialogBuilder(this).setTitle(R.string.uxm04_version_history).setView(RemainingSurfaceUi.reviewMessage(this,message)).setNegativeButton(android.R.string.cancel,null);
        if(previous!=null&&current!=null)builder.setPositiveButton(R.string.pack_rollback,(d,w)->confirmDistribution(R.string.pack_rollback,getString(R.string.uxm04_rollback_review,current.version,previous.version)+"\n\n"+getString(R.string.pack_rollback_prompt)+"\n"+previous.archiveSha256,()->execute(()->{store.rollbackReviewed(module.id,m.local.reviewDigest());return null;},ignored->refresh())));
        showDistribution(builder);
    }
    private void publisherReview(Model m,HookSdk.ModuleDescriptor module){byte[] key=m.local.key();String message;String fingerprint=null;try{if(key!=null)fingerprint=HookPack.signerFingerprint(key);}catch(Exception failure){status.setText(R.string.pack_bad_key);return;}
        PackStore.PackMetadata current=m.catalog.current.get(module.id);message=fingerprint==null?getString(R.string.uxm04_no_publisher):getString(R.string.pack_publisher,m.local.channel(),fingerprint);if(current!=null)message+="\n\n"+archiveDetails(current);
        MaterialAlertDialogBuilder builder=new MaterialAlertDialogBuilder(this).setTitle(R.string.uxm04_publisher_signature).setView(RemainingSurfaceUi.reviewMessage(this,message)).setNegativeButton(android.R.string.cancel,null);
        if(fingerprint==null){builder.setPositiveButton(R.string.pack_trust_personal,(d,w)->open(OPEN_PERSONAL));if(debug())builder.setNeutralButton(R.string.pack_trust_test,(d,w)->open(OPEN_TEST));}
        else{String confirmed=fingerprint;builder.setPositiveButton(R.string.pack_import,(d,w)->open(OPEN_PACK)).setNeutralButton(R.string.pack_revoke,(d,w)->confirmDistribution(R.string.pack_revoke,getString(R.string.pack_revoke_prompt)+"\n"+confirmed,()->stopAndChange(m,()->{store.revokeReviewed(confirmed,m.local.reviewDigest());return null;})));}
        showDistribution(builder);
    }
    private void publisher(Model m){
        heading(getString(R.string.mod03_publisher));byte[] key=m.local.key();String fingerprint=null;
        if(key!=null){try{fingerprint=HookPack.signerFingerprint(key);}catch(Exception e){status.setText(R.string.pack_bad_key);return;}text(getString(R.string.pack_publisher,m.local.channel(),fingerprint));}
        if(key==null){action(R.string.pack_trust_personal,()->open(OPEN_PERSONAL));if(debug())action(R.string.pack_trust_test,()->open(OPEN_TEST));}
        else{String confirmed=fingerprint;action(R.string.pack_import,()->open(OPEN_PACK));action(R.string.pack_revoke,()->confirmDistribution(R.string.pack_revoke,getString(R.string.pack_revoke_prompt)+"\n"+confirmed,()->stopAndChange(m,()->{store.revokeReviewed(confirmed,m.local.reviewDigest());return null;})));}
    }
    private void metadata(PackStore.PackMetadata p){text(getString(R.string.mod03_archive,p.version,p.channel,p.archiveSha256));text(getString(R.string.mod03_provenance,p.signer,p.sourceSha,p.sourceTree,p.runId,p.runAttempt,p.settingsSchema));}
    private String hookState(Model m,HookSdk.HookDescriptor hook){
        Long version=m.versions.get(hook.id);String installed=version==null?getString(R.string.mod03_unknown):Long.toString(version);
        String compatibility=version==null?getString(R.string.mod03_unknown):getString(version>=hook.minVersion&&version<=hook.maxVersion?R.string.mod03_compatible:R.string.mod03_incompatible);
        String scope=m.scope==null?getString(R.string.mod03_unknown):getString(m.scope.contains(hook.packageName)?R.string.mod03_yes:R.string.mod03_no);
        Boolean on=m.enabled.get(hook.id),lock=m.locked.get(hook.id);String mode=m.local.modes().get(hook.id);
        return getString(R.string.mod03_hook_state,hook.packageName,installed,compatibility,scope,on==null?getString(R.string.mod03_unknown):getString(on?R.string.mod03_yes:R.string.mod03_no),lock==null?getString(R.string.mod03_unknown):getString(lock?R.string.mod03_yes:R.string.mod03_no),mode==null?noArchive(hook.moduleId):mode);
    }
    private void hooks(Model m,HookSdk.ModuleDescriptor module){
        heading(getString(R.string.ui05_group_hooks));
        UnifiedCatalog.Module entry=CatalogHolder.INSTANCE.module(module.id);
        if(entry!=null)for(HookSdk.HookDescriptor h:CatalogHolder.INSTANCE.descriptors(module.id)){
            for(com.mikeyphw.hooklab.core.TweakSpec spec:entry.hooks)if(h.id.equals(spec.id)){
                controls.addView(hookControls.createRow(this,spec,h.title,()->openHook(h.id)));break;
            }
        }
        controls.addView(WorkspaceUi.notice(this,getString(R.string.uxm02_execution_unknown)));
    }
    private void apps(Model m,HookSdk.ModuleDescriptor module){
        UnifiedCatalog.Module entry=CatalogHolder.INSTANCE.module(module.id);heading(getString(R.string.ui05_scope_targets));
        if(entry!=null)for(String pkg:entry.group.packages){
            String label=pkg;try{label=getPackageManager().getApplicationLabel(getPackageManager().getApplicationInfo(pkg,0)).toString();}catch(PackageManager.NameNotFoundException|RuntimeException ignored){}
            controls.addView(hookControls.createAppRow(this,pkg,label,()->startActivity(MainActivity.appIntent(this,pkg))));
        }
        if(session!=null){heading(getString(R.string.uxm03_app_profile));FrameworkPackRemote.Configuration frame=m.configuration(module.id);ModuleConfig.ProfileDocument<?,?> doc=localDraft!=null?localDraft.document:frame==null?null:frame.current;
            if(doc==null)text(getString(R.string.mod03_config_unavailable));else{
                text(getString(R.string.uxm03_profile_summary,doc.active(),doc.appOverride().isEmpty()?getString(R.string.mod03_inherit_profile):doc.appOverride()));
                if(canEdit(m))action(R.string.uxm03_edit_override,()->editOverride(m));
            }
        }
    }
    private void selectionControls(Model m,HookSdk.ModuleDescriptor module){
        for(HookSdk.HookDescriptor h:CatalogHolder.INSTANCE.descriptors(module.id))if(m.catalog.current.containsKey(module.id)&&PackPolicy.hooks().containsKey(h.id)){
            heading(h.title);text(hookState(m,h));
            action(R.string.pack_select,()->confirmDistribution(R.string.pack_select,getString(R.string.pack_select_prompt)+"\n"+h.title+"\n"+m.catalog.current.get(module.id).archiveSha256,()->execute(()->{FrameworkPackRemote r=new FrameworkPackRemote(app);store.selectReviewed(h.id,r.scope().contains(h.packageName),m.local.reviewDigest());return null;},ignored->refresh())));
            action(R.string.pack_disable,()->confirmDistribution(R.string.pack_disable,getString(R.string.pack_disable_prompt)+"\n"+h.title,()->stopAndChange(m,()->{store.disableReviewed(h.id,m.local.reviewDigest());return null;})));
        }
    }
    private void renderHeader(Model m,HookSdk.ModuleDescriptor module){
        hero.removeAllViews();hero.setVisibility(View.VISIBLE);tabStrip.setVisibility(View.VISIBLE);
        ImageView icon=new ImageView(this);icon.setImageResource(R.drawable.ic_hooklab);icon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        UnifiedCatalog.Module entry=CatalogHolder.INSTANCE.module(module.id);
        int reviewedIcon=com.mikeyphw.hooklab.ui.PackIconProvider.resource(this,module.id);
        if(reviewedIcon!=0)icon.setImageResource(reviewedIcon);
        else if(entry!=null&&entry.group.packages.size()==1)try{icon.setImageDrawable(getPackageManager().getApplicationIcon(entry.group.packages.iterator().next()));}catch(PackageManager.NameNotFoundException|RuntimeException ignored){}
        boolean compact=getResources().getConfiguration().screenHeightDp<420||getResources().getConfiguration().fontScale>=1.6f;LinearLayout summary=WorkspaceUi.column(this);
        PackStore.PackMetadata current=m.catalog.current.get(module.id);
        summary.addView(WorkspaceUi.label(this,current==null?noArchive(module.id):getString(R.string.mod03_selected_version,current.version)+" · "+current.channel,13,false));
        if(!compact)summary.addView(WorkspaceUi.label(this,m.remote,13,true));
        summary.addView(WorkspaceUi.label(this,getString(m.generation.isEmpty()?R.string.uxm02_publication_unknown:R.string.uxm02_published),13,true));
        hero.addView(WorkspaceUi.header(this,icon,summary,compact));
        int[] names={R.string.mod03_overview,R.string.mod03_configure,R.string.mod03_logs,R.string.mod03_versions};
        boolean initial=tabs.getChildCount()==0;
        for(int i:new int[]{1,0,2,3}){
            final int next=i;String tag="uxm02:tab:"+i;
            String label=getString(names[i])+(tab==i?" · "+getString(R.string.mod03_selected):"");
            MaterialButton b=tabs.findViewWithTag(tag);
            if(b==null){
                b=WorkspaceUi.tab(this,label,tab==i,()->{
                    Model currentModel=latest;
                    if(visible&&alive()&&!busy&&currentModel!=null&&tab!=next){tab=next;render(currentModel);workspaceScroll.scrollTo(0,0);}
                });
                b.setTag(tag);tabs.addView(b,new LinearLayout.LayoutParams(-2,-2));
            }else WorkspaceUi.bindTab(b,label,tab==i);
            b.setEnabled(!busy);buttons.add(b);
        }
        // A recreated Activity may start on an offscreen tab. Reveal it once,
        // synchronously at first layout, never enqueue scrolling on model refresh.
        if(initial){
            final int first=tab;
            tabStrip.addOnLayoutChangeListener(new View.OnLayoutChangeListener(){
                @Override public void onLayoutChange(View view,int l,int t,int rr,int b,int ol,int ot,int orr,int ob){
                    if(view.getWidth()<=0)return;
                    view.removeOnLayoutChangeListener(this);
                    if(tab==first&&alive()){
                        View selected=tabs.findViewWithTag("uxm02:tab:"+first);
                        if(selected!=null)selected.requestRectangleOnScreen(new android.graphics.Rect(0,0,selected.getWidth(),selected.getHeight()),true);
                    }
                }
            });
        }
    }
    private void logs(Model m,HookSdk.ModuleDescriptor module){
        DiagnosticTimeline.Filter filter=new DiagnosticTimeline.Filter();Set<String> ids=new HashSet<>();for(HookSdk.HookDescriptor h:CatalogHolder.INSTANCE.descriptors(module.id))ids.add(h.id);filter.groupHooks=ids;
        List<DiagnosticTimeline.Event> rows=app.diagnostics().filtered(filter);text(getString(R.string.mod03_logs_caution));int count=0;
        for(int i=rows.size()-1;i>=0&&count<30;i--){DiagnosticTimeline.Event e=rows.get(i);if(!module.id.equals(e.moduleId))continue;count++;
            heading(e.code);text(e.hookId+" · "+e.moduleVersion+"\n"+e.archiveSha256+"\n"+e.registryGeneration+"\n"+e.fileSha256+":"+e.lineNumber);
            PackStore.PackMetadata p=m.catalog.current.get(module.id);boolean match=p!=null&&p.archiveSha256.equals(e.archiveSha256)&&p.version.equals(e.moduleVersion)&&m.generation.equals(e.registryGeneration);
            text(getString(match?R.string.mod03_log_matches:R.string.mod03_log_stale));
        }if(count==0)text(getString(R.string.mod03_no_logs));
        action(R.string.diagnostics,()->startActivity(MainActivity.moduleDiagnosticsIntent(this,module.id)));
    }
    private void destroyProvider(){destroyImported();if(provider!=null){provider.pause();provider.destroy();provider=null;}}
    private void destroyImported(){
        ModuleUiProvider old=importedProvider;View view=importedView;boolean resumed=importedResumed;
        importedProvider=null;importedView=null;importedResumed=false;
        if(view!=null&&view.getParent()==controls)controls.removeView(view);
        if(importedClose!=null){controls.removeView(importedClose);buttons.remove(importedClose);importedClose=null;}
        if(old!=null){try{if(resumed)old.pause();}catch(RuntimeException|LinkageError|AssertionError ignored){}finally{try{old.destroy();}catch(RuntimeException|LinkageError|AssertionError ignored){}}}
    }
    private void customUi(Model m,HookSdk.ModuleDescriptor module){
        PackStore.PackMetadata pack=m.catalog.current.get(module.id);if(pack==null)return;
        String help=pack.uiResources.translation(module.id,"help",getResources().getConfiguration().getLocales().get(0),null);
        if(help!=null)text(help);
        if(!pack.hasUi)return;
        if(!"personal".equals(pack.channel)){text(getString(R.string.mod03_ui_test_refused));return;}
        if(session!=null&&(draftError||localDraft!=null&&(localDraft.dirty()||localDraft.pending()))){text(getString(R.string.uxm03_review_hint));return;}
        action(R.string.mod03_ui_open,()->new MaterialAlertDialogBuilder(this).setTitle(R.string.mod03_ui_trust_title)
            .setMessage(getString(R.string.mod03_ui_trust_prompt,pack.signer,pack.archiveSha256))
            .setNegativeButton(android.R.string.cancel,null).setPositiveButton(R.string.mod03_ui_consent,(d,w)->{
                final String id=module.id,sha=pack.archiveSha256;
                execute(()->store.uiArchive(id,sha),verified->{
                    if(!visible||!activityResumed||!alive()||tab!=1||!id.equals(moduleId)||latest!=m)return;
                    destroyImported();try{
                        final ModuleUiProvider custom=VerifiedPackLoader.loadUi(verified,sha);importedProvider=custom;
                        ModuleUiProvider.Host host=new ModuleUiProvider.Host(){
                            @Override public Context themedContext(){return PackManagerActivity.this;}
                            @Override public String moduleId(){return id;}
                            @Override public com.mikeyphw.hooklab.sdk.ModuleUiResources resources(){return verified.uiResources;}
                            @Override public ChatGptConfig.Document chatGptSettings(){if(!ChatGptConfig.MODULE.equals(id)||m.configuration(id)==null||!configurationSupported(m,id))throw new IllegalStateException("configuration unavailable");return (ChatGptConfig.Document)m.configuration(id).current;}
                            @Override public void reviewChatGptSettings(ChatGptConfig.Document draft){if(importedProvider!=custom||!visible||busy||latest!=m||!ChatGptConfig.MODULE.equals(id))throw new IllegalStateException("provider inactive");saveConfiguration(m,java.util.Objects.requireNonNull(draft));}
                            @Override public ModuleConfig.ProfileDocument<?,?> configuration(){if(importedProvider!=custom||!visible||latest!=m||m.configuration(id)==null||!configurationSupported(m,id))throw new IllegalStateException("configuration unavailable");return m.configuration(id).current;}
                            @Override public void reviewConfiguration(ModuleConfig.ProfileDocument<?,?> draft){if(importedProvider!=custom||!visible||busy||latest!=m||!configurationSupported(m,id)||draft==null||!id.equals(draft.module()))throw new IllegalStateException("provider inactive");saveConfiguration(m,draft);}
                            @Override public TextView heading(CharSequence label){TextView t=new TextView(PackManagerActivity.this);t.setText(label);t.setTextSize(20);FlatUi.sectionHeading(t);return t;}
                            @Override public Button button(CharSequence label,Runnable callback){MaterialButton b=new MaterialButton(PackManagerActivity.this);FlatUi.button(b);b.setText(label);b.setOnClickListener(v->{if(importedProvider==custom&&visible&&!busy&&latest==m)try{callback.run();}catch(RuntimeException|LinkageError|AssertionError failure){destroyImported();status.setText(R.string.mod03_ui_failed);}});return b;}
                        };
                        View view=custom.create(host);if(view==null||view.getParent()!=null)throw new IllegalStateException("invalid provider view");
                        importedView=view;controls.addView(view);importedResumed=true;custom.resume();
                        action(R.string.mod03_ui_close,this::destroyImported);importedClose=buttons.get(buttons.size()-1);
                    }catch(ReflectiveOperationException|RuntimeException|LinkageError|AssertionError failure){destroyImported();status.setText(R.string.mod03_ui_failed);}
                });
            }).show());
    }
    private static boolean typedModule(String module){return ModuleConfig.configured(module);}
    private boolean configurationSupported(Model m,String module){
        if(!typedModule(module))return false;
        com.mikeyphw.hooklab.sdk.PackDefinitions.Configuration config=ModuleConfig.definition(module);
        PackStore.PackMetadata pack=m.catalog.current.get(module);
        if(ChatGptConfig.MODULE.equals(module)&&PackSnapshot.BUILTIN.equals(m.local.modes().get(config.hook)))return true;
        return pack!=null&&pack.settingsSchema==config.schema&&config.readers().stream().anyMatch(id->"pack".equals(m.local.modes().get(id)));
    }
    private boolean conflicts(Model m){FrameworkPackRemote.Configuration frame=m.configuration(moduleId);return localDraft!=null&&frame!=null&&localDraft.conflicts(frame.current,frame.previous);}
    private boolean canEdit(Model m){return session!=null&&!draftError&&configurationSupported(m,moduleId)&&m.configuration(moduleId)!=null&&m.configuration(moduleId).service==app.currentService()&&!conflicts(m)&&(localDraft==null||!localDraft.pending());}
    private void loadDraft(Model m){
        boolean wasPending=localDraft!=null&&localDraft.pending();localDraft=null;draftError=false;if(session==null)return;
        try{
            localDraft=session.read();FrameworkPackRemote.Configuration frame=m.configuration(moduleId);if(wasPending&&localDraft==null&&frame!=null)configurationNotice=getString(R.string.uxm03_save_confirmed);
            // Recover older Bundle-based drafts only when their original baseline can be identified.
            if(localDraft==null&&restoredDraft!=null&&moduleId.equals(restoredDraft.module())&&frame!=null&&frame.current.digest().equals(restoredBase)&&restoredDraft.profiles().containsKey(restoredProfile)){
                localDraft=session.stage(null,frame.observation(),restoredDraft,restoredProfile);restoredDraft=null;
            }
        }catch(IOException|RuntimeException failure){draftError=true;}
    }
    private boolean stageEdit(Model m,ModuleConfig.ProfileDocument<?,?> document,String editing){
        if(!visible||!activityResumed||busy||latest!=m||!canEdit(m)||!moduleId.equals(document.module()))return false;
        try{localDraft=session.stage(localDraft,m.configuration(moduleId).observation(),document,editing);configurationNotice="";updateDraftBar();return true;}
        catch(IOException|RuntimeException failure){draftError=true;if(provider!=null)provider.pause();configurationNotice=getString(R.string.uxm03_draft_failed);status.setText(configurationNotice);updateDraftBar();return false;}
    }
    private void updateDraftBar(){
        if(draftBar==null)return;boolean dirty=localDraft!=null&&(localDraft.dirty()||localDraft.pending());
        boolean show=session!=null&&(dirty||draftError);if(!show&&!configurationNotice.isEmpty())status.setText(configurationNotice);draftBar.setVisibility(show?View.VISIBLE:View.GONE);
        if(!show)return;
        boolean pending=localDraft!=null&&localDraft.pending(),conflict=latest!=null&&conflicts(latest);
        String title=getString(draftError?R.string.uxm03_draft_failed:pending?R.string.uxm03_pending:conflict?R.string.uxm03_conflict:R.string.uxm03_unsaved);
        draftStatus.setText(dirty||draftError?title+(configurationNotice.isEmpty()?"":"\n"+configurationNotice):configurationNotice);
        boolean available=visible&&activityResumed&&!busy&&!draftError&&latest!=null;
        reviewButton.setText(pending||conflict?R.string.uxm03_reload_latest:R.string.uxm03_review);
        reviewButton.setVisibility(dirty?View.VISIBLE:View.GONE);discardButton.setVisibility(dirty&&!pending?View.VISIBLE:View.GONE);
        reviewButton.setEnabled(available&&dirty&&latest.configuration(moduleId)!=null&&latest.configuration(moduleId).service==app.currentService()&&configurationSupported(latest,moduleId));discardButton.setEnabled(available&&dirty&&!pending);
    }
    private String reviewValue(ConfigurationDiff.Field field,Object value){
        if(value==null)return getString(R.string.uxm03_value_absent);
        if(field==ConfigurationDiff.Field.PROFILE)return getString(Boolean.TRUE.equals(value)?R.string.uxm03_profile_present:R.string.uxm03_value_absent);
        if(value instanceof Boolean)return getString(Boolean.TRUE.equals(value)?R.string.uxm03_value_on:R.string.uxm03_value_off);
        if(field==ConfigurationDiff.Field.APP_OVERRIDE&&"".equals(value))return getString(R.string.mod03_inherit_profile);
        if(field==ConfigurationDiff.Field.TAP_INTERVAL_MS)return getString(R.string.uxm03_interval_value,((Number)value).intValue());
        return value.toString();
    }
    private int fieldLabel(ConfigurationDiff.Field field){switch(field){
        case PROFILE:return R.string.mod03_edit_profile;case ACTIVE:return R.string.mod03_active_profile;case APP_OVERRIDE:return R.string.uxm03_app_profile;
        case SHOW_RUN:return R.string.mod03_chatgpt_show_run;case LAYOUT_DIAGNOSTICS:return R.string.mod03_chatgpt_layout_diagnostics;case TAP_INTERVAL_MS:return R.string.mod03_chatgpt_interval;
        default:throw new IllegalArgumentException("unknown configuration field");}}
    private String reviewText(ModuleConfig.ProfileDocument<?,?> before,ModuleConfig.ProfileDocument<?,?> after){
        StringBuilder text=new StringBuilder();for(ConfigurationDiff.Change change:ConfigurationDiff.between(before,after)){
            if(text.length()>0)text.append("\n\n");String name=change.optionLabel==null?getString(fieldLabel(change.field)):change.optionLabel,old=reviewValue(change.field,change.before),value=reviewValue(change.field,change.after);
            text.append(change.profile.isEmpty()?getString(R.string.uxm03_diff_row,name,old,value):getString(R.string.uxm03_diff_profile_row,change.profile,name,old,value));
        }return text.length()==0?getString(R.string.uxm03_no_changes):text.toString();
    }
    private void reviewDraft(){
        if(!visible||!activityResumed||busy||latest==null||localDraft==null||draftError)return;
        final Model m=latest;final ConfigurationDraftStore.Draft reviewed=localDraft;final FrameworkPackRemote.Configuration observed=m.configuration(moduleId);
        if(observed==null||!configurationSupported(m,moduleId))return;
        if(reviewed.pending()||conflicts(m)){reviewConflict(m,reviewed,observed);return;}
        if(!reviewed.dirty())return;
        int message=ChatGptConfig.MODULE.equals(moduleId)?R.string.mod03_chatgpt_restart_config:R.string.mod03_restart;
        new MaterialAlertDialogBuilder(this).setTitle(R.string.mod03_config_review).setMessage(reviewText(reviewed.base,reviewed.document)+"\n\n"+getString(message)).setNegativeButton(android.R.string.cancel,null).setPositiveButton(R.string.uxm03_confirm_save,(d,w)->{
            if(!visible||!activityResumed||latest!=m||busy||localDraft==null||!reviewed.revision.equals(localDraft.revision))return;
            execute(()->{try{session.save(reviewed.revision,new FrameworkPackRemote(app).configurationPort(moduleId,observed));return true;}catch(IOException|RuntimeException|LinkageError failure){return false;}},ok->{configurationNotice=getString(ok?R.string.uxm03_save_confirmed:R.string.uxm03_save_failed);refresh();});
        }).show();
    }
    private void reviewConflict(Model m,ConfigurationDraftStore.Draft reviewed,FrameworkPackRemote.Configuration observed){
        RemainingSurfaceUi.review(new MaterialAlertDialogBuilder(this).setTitle(reviewed.pending()?R.string.uxm03_pending:R.string.uxm03_conflict).setView(RemainingSurfaceUi.reviewMessage(this,getString(reviewed.pending()?R.string.uxm03_pending_detail:R.string.uxm03_conflict_detail)+"\n\n"+reviewText(observed.current,reviewed.document)))
            .setNegativeButton(android.R.string.cancel,null).setNeutralButton(R.string.uxm03_reload_latest,(dialog,w)->{
                if(!visible||!activityResumed||latest!=m||busy)return;execute(()->new FrameworkPackRemote(app).configuration(moduleId),fresh->{
                    if(!visible||!activityResumed||latest!=m)return;
                    RemainingSurfaceUi.review(new MaterialAlertDialogBuilder(this).setTitle(R.string.uxm03_latest).setView(RemainingSurfaceUi.reviewMessage(this,reviewText(reviewed.document,fresh.current)+"\n\n"+getString(R.string.uxm03_draft_retained)))
                        .setPositiveButton(android.R.string.ok,(d,x)->refresh()).setNeutralButton(R.string.uxm03_use_latest,(d,x)->{
                            if(!visible||!activityResumed||busy||latest!=m||localDraft==null||!reviewed.revision.equals(localDraft.revision))return;
                            confirm(R.string.uxm03_use_latest,R.string.uxm03_use_latest_prompt,()->{
                                if(!visible||!activityResumed||busy||latest!=m||localDraft==null||!reviewed.revision.equals(localDraft.revision))return;
                                execute(()->{FrameworkPackRemote.Configuration current=new FrameworkPackRemote(app).configuration(moduleId);if(!current.same(fresh))throw new IOException("configuration changed during review");session.useObserved(reviewed,current.observation());return null;},ignored->{configurationNotice=getString(R.string.uxm03_latest_adopted);refresh();});
                            });
                        }).setOnCancelListener(d->refresh()).create());});
            }).setPositiveButton(R.string.uxm03_keep_draft,(dialog,w)->{
                if(!visible||!activityResumed||latest!=m||busy||localDraft==null||!reviewed.revision.equals(localDraft.revision))return;
                execute(()->{FrameworkPackRemote.Configuration fresh=new FrameworkPackRemote(app).configuration(moduleId);if(!fresh.same(observed))throw new IOException("configuration changed during review");return session.keep(reviewed,fresh.observation());},ignored->{configurationNotice=getString(R.string.uxm03_draft_retained);refresh();});
            }).create());
    }
    private void discardDraft(){
        if(!visible||!activityResumed||busy||localDraft==null||localDraft.pending())return;final ConfigurationDraftStore.Draft reviewed=localDraft;
        confirm(R.string.uxm03_discard,R.string.uxm03_discard_prompt,()->{
            if(!visible||!activityResumed||busy||localDraft==null||!reviewed.revision.equals(localDraft.revision))return;
            execute(()->{session.discard(reviewed);return null;},ignored->{configurationNotice="";refresh();});});
    }
    /** Existing custom UI ABI and SAF/reset/undo routes stage through the same durable session.
     * Explicitly review replacing an existing dirty draft; never overwrite silently. */
    private void saveConfiguration(Model m,ModuleConfig.ProfileDocument<?,?> document){
        if(!visible||latest!=m||busy||!canEdit(m)||!moduleId.equals(document.module()))return;
        final String revision=localDraft==null?null:localDraft.revision;
        Runnable stage=()->{if(latest!=m||!java.util.Objects.equals(revision,localDraft==null?null:localDraft.revision))return;
            if(stageEdit(m,document,document.active())){render(m);reviewDraft();}};
        if(localDraft!=null&&localDraft.dirty()&&!localDraft.document.canonical().equals(document.canonical()))confirm(R.string.uxm03_replace_draft,R.string.uxm03_replace_prompt,stage);else stage.run();
    }
    private void editOverride(Model m){
        if(!canEdit(m)||busy||latest!=m)return;
        ModuleConfig.ProfileDocument<?,?> doc=localDraft!=null?localDraft.document:m.configuration(moduleId).current;
        String editing=localDraft!=null?localDraft.editing:doc.active();List<String> names=new ArrayList<>(doc.profiles().keySet());List<String> labels=new ArrayList<>();labels.add(getString(R.string.mod03_inherit_profile));labels.addAll(names);
        final String revision=localDraft==null?null:localDraft.revision;final int[] selected={doc.appOverride().isEmpty()?0:names.indexOf(doc.appOverride())+1};
        new MaterialAlertDialogBuilder(this).setTitle(R.string.uxm03_app_profile).setSingleChoiceItems(labels.toArray(new String[0]),selected[0],(dialog,index)->selected[0]=index).setNegativeButton(android.R.string.cancel,null).setPositiveButton(android.R.string.ok,(dialog,w)->{
            if(latest!=m||!java.util.Objects.equals(revision,localDraft==null?null:localDraft.revision))return;String override=selected[0]==0?"":names.get(selected[0]-1);
            if(stageEdit(m,doc.override(override),editing))render(m);
        }).show();
    }
    private void configuration(Model m){
        FrameworkPackRemote.Configuration frame=m.configuration(moduleId);boolean editable=canEdit(m);
        if(draftError)text(getString(R.string.uxm03_draft_failed));
        if(frame==null)text(getString(R.string.mod03_config_unavailable));else if(!configurationSupported(m,moduleId))text(getString(R.string.mod03_config_unsupported));
        ModuleConfig.ProfileDocument<?,?> doc=localDraft!=null?localDraft.document:frame==null?null:frame.current;
        if(doc!=null&&!draftError){
            try{
                if(doc instanceof ChatGptConfig.Document)provider=new ChatGptUiProvider(this,(ChatGptConfig.Document)doc,draft->saveConfiguration(m,draft));
                else if(doc instanceof com.mikeyphw.hooklab.sdk.FieldConfig)provider=new FieldUiProvider(this,(com.mikeyphw.hooklab.sdk.FieldConfig)doc,draft->saveConfiguration(m,draft));
                else throw new IllegalStateException("unknown typed configuration");
                provider.durable((draft,editing)->stageEdit(m,draft,editing));if(localDraft!=null)provider.restore(doc,localDraft.editing);
                controls.addView(provider.create());if(activityResumed&&editable)provider.resume();else provider.pause();
                if(localDraft!=null&&(localDraft.dirty()||localDraft.pending()))text(getString(R.string.uxm03_draft_retained));
            }catch(RuntimeException|LinkageError failure){destroyProvider();text(getString(R.string.mod03_config_unavailable));}
        }
        if(restoredDraft!=null){text(getString(R.string.uxm03_legacy_draft));action(R.string.uxm03_export_draft,()->requestExport(restoredDraft));}
        if(doc!=null)action(R.string.mod03_config_export,()->requestExport(localDraft!=null?localDraft.document:doc));
        if(!editable)return;
        action(R.string.mod03_config_import,()->{Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/json");startActivityForResult(intent,IMPORT_CONFIG);});
        action(R.string.mod03_config_reset,()->saveConfiguration(m,ModuleConfig.defaults(moduleId)));
        if(frame.previous!=null)action(R.string.mod03_config_undo,()->saveConfiguration(m,frame.previous));
    }
    private void maybeOpenOverride(Model m){if(openOverride&&tab==0&&canEdit(m)&&visible&&activityResumed&&!busy){openOverride=false;controls.post(()->{if(latest==m&&visible&&activityResumed&&!busy)editOverride(m);});}}
    private void requestExport(ModuleConfig.ProfileDocument<?,?> doc){exportDraft=doc;Intent intent=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/json").putExtra(Intent.EXTRA_TITLE,"hooklab-"+doc.module()+"-profile.json");startActivityForResult(intent,EXPORT_CONFIG);}
    /** SAF results may arrive before RESUMED or while a service refresh is running. */
    private void maybeConfigurationDocument(){
        if(!visible||!activityResumed||busy||!alive())return;
        if(pendingConfigurationExport!=null){Uri uri=pendingConfigurationExport;pendingConfigurationExport=null;exportConfiguration(uri);return;}
        if(pendingConfigurationImport!=null&&latest!=null){
            if(!canEdit(latest)){status.setText(R.string.mod03_config_unavailable);return;}
            Uri uri=pendingConfigurationImport;pendingConfigurationImport=null;previewConfiguration(uri);
        }
    }
    private void previewConfiguration(Uri uri){Model m=latest;String id=moduleId;if(m==null||!canEdit(m))return;
        execute(()->ModuleConfig.parseForModule(id,read(uri,ModuleConfig.MAX_BYTES)),draft->{
            if(!activityResumed||!visible||latest!=m){pendingConfigurationImport=uri;return;}
            saveConfiguration(m,draft);
        });
    }
    private void exportConfiguration(Uri uri){ModuleConfig.ProfileDocument<?,?> doc=exportDraft;exportDraft=null;if(doc==null)return;
        execute(()->{if(!"content".equals(uri.getScheme()))throw new IOException("only document content accepted");try(OutputStream out=getContentResolver().openOutputStream(uri,"wt")){if(out==null)throw new IOException("document unavailable");out.write(doc.canonical().getBytes(StandardCharsets.UTF_8));out.flush();}return null;},ignored->status.setText(R.string.mod03_config_exported));
    }
    private void render(Model m){
        destroyProvider();latest=m;loadDraft(m);hookControls.clearRows();controls.removeAllViews();buttons.clear();status.setText(m.remote);
        HookSdk.ModuleDescriptor module=descriptor(moduleId);
        if(module==null){hero.setVisibility(View.GONE);tabStrip.setVisibility(View.GONE);status.setVisibility(View.VISIBLE);toolbar.setNavigationIcon((android.graphics.drawable.Drawable)null);toolbar.setTitle(R.string.pack_title);heading(getString(R.string.mod03_installed));text(getString(R.string.pack_intro));
            action(R.string.mod03_all_modules,()->{startActivity(MainActivity.modulesIntent(this));finish();});publisher(m);
        }else{
            toolbar.setTitle(module.title);toolbar.setNavigationIcon(R.drawable.ic_nav_back);toolbar.setNavigationContentDescription(R.string.ui_back);toolbar.setNavigationOnClickListener(v->finish());renderHeader(m,module);
            // The sticky hero contains publication status; retain the live status view for operation errors.
            int[] names={R.string.mod03_overview,R.string.mod03_configure,R.string.mod03_logs,R.string.mod03_versions};
            heading(getString(names[tab]));controls.getChildAt(controls.getChildCount()-1).setTag("uxm02:heading:"+tab);PackStore.PackMetadata current=m.catalog.current.get(module.id),previous=m.catalog.previous.get(module.id);
            switch(tab){case 0:apps(m,module);break;
                case 1:hooks(m,module);if(typedModule(module.id)){text(getString(ChatGptConfig.MODULE.equals(module.id)?R.string.mod03_config_caution:R.string.mod03_restart));configuration(m);}else text(getString(R.string.uxm02_no_configuration));customUi(m,module);controls.addView(WorkspaceUi.notice(this,getString(R.string.mod03_restart)));break;
                case 2:logs(m,module);break;
                case 3:text(module.description);heading(getString(R.string.uxm04_selected));text(current==null?noArchive(module.id):getString(R.string.mod03_selected_version,current.version)+" · "+current.channel);
                    action(R.string.uxm04_version_history,()->versionHistory(m,module));action(R.string.uxm04_publisher_signature,()->publisherReview(m,module));
                    heading(getString(R.string.uxm04_recovery));
                    if(current!=null){String pin=m.local.pins().get(module.id);action(pin==null?R.string.mod04_pin:R.string.mod04_unpin,()->confirmDistribution(pin==null?R.string.mod04_pin:R.string.mod04_unpin,getString(R.string.mod04_module,module.id,current.version,pin==null?"-":pin),()->execute(()->{store.pin(module.id,pin==null,m.local.reviewDigest());return null;},ignored->refresh())));action(R.string.pack_remove,()->confirmDistribution(R.string.pack_remove,getString(R.string.pack_remove_prompt)+"\n"+current.archiveSha256,()->stopAndChange(m,()->{store.removeReviewed(module.id,m.local.reviewDigest());return null;})));}
                    selectionControls(m,module);controls.addView(WorkspaceUi.notice(this,getString(R.string.mod03_restart)));
                    LinearLayout technical=WorkspaceUi.column(this);technical.addView(WorkspaceUi.label(this,module.id,13,true));for(HookSdk.HookDescriptor h:CatalogHolder.INSTANCE.descriptors(module.id))technical.addView(WorkspaceUi.label(this,h.id,13,true));technical.setVisibility(View.GONE);action(R.string.uxm02_technical,()->technical.setVisibility(technical.getVisibility()==View.VISIBLE?View.GONE:View.VISIBLE));controls.addView(technical);break;
                default:throw new IllegalStateException("module tab");
            }
        }
        action(R.string.pack_refresh,this::refresh);if(module!=null)action(R.string.mod03_all_modules,()->{startActivity(MainActivity.modulesIntent(this));finish();});
        action(R.string.pack_publish,this::publish);
        action(R.string.mod04_title,()->startActivity(new Intent(this,RepositoryActivity.class)));
        action(R.string.pack_safe,()->confirmDistribution(R.string.pack_safe,getString(R.string.pack_safe_prompt),()->execute(()->{PackPublication.stop(new FrameworkPackRemote(app));return null;},ignored->refresh())));
        updateDraftBar();maybeOpenOverride(m);maybeConfigurationDocument();
    }
}
