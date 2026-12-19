package com.mikeyphw.hooklab.packs;

import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.text.InputType;
import android.text.Editable;
import android.text.TextWatcher;
import androidx.appcompat.app.AlertDialog;
import com.mikeyphw.hooklab.ui.WorkspaceUi;
import android.view.View;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import androidx.appcompat.app.AppCompatActivity;
import androidx.appcompat.app.AppCompatDelegate;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import com.google.android.material.appbar.MaterialToolbar;
import com.google.android.material.button.MaterialButton;
import com.google.android.material.dialog.MaterialAlertDialogBuilder;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.packs.distribution.GithubRepository;
import com.mikeyphw.hooklab.runtime.distribution.DistributionIndex;
import com.mikeyphw.hooklab.runtime.pack.HookPack;
import com.mikeyphw.hooklab.runtime.pack.PackPolicy;
import com.mikeyphw.hooklab.runtime.pack.PackStore;
import com.mikeyphw.hooklab.sdk.HookSdk;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import com.google.android.material.color.MaterialColors;
import com.mikeyphw.hooklab.ui.FlatUi;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Manager-only repository workspace. No automatic trust, install, publish, or host execution. */
public final class RepositoryActivity extends AppCompatActivity {
    private PackStore store;
    private GithubRepository.Cache cache;
    private SharedPreferences choices;
    private EditText repository, token, search, runId;
    private MaterialButton sourceAction,sessionAction,allFilter,updatesFilter;
    private AlertDialog reviewDialog;
    private LinearLayout testingControls;
    private boolean updatesOnly;
    private String listingWarning;
    private Map<String,Long> versions=Map.of();
    private TextView status;
    private LinearLayout rows;
    private final List<MaterialButton> buttons=new ArrayList<>();
    private char[] credential;
    // Debug-only timing metadata, never a credential or persisted log.
    private long[] sessionTiming;
    private static void markSession(long[] trace,int index){if(trace!=null)trace[index]=android.os.SystemClock.elapsedRealtimeNanos();}
    private GithubRepository activeClient;
    private final java.util.concurrent.ExecutorService worker=java.util.concurrent.Executors.newSingleThreadExecutor();
    private String selected=DistributionIndex.OFFICIAL;
    private GithubRepository.Cached index;
    private PackStore.Catalog catalog;
    private boolean visible,busy,testing;
    private volatile long epoch;
    private interface Work<T>{T run()throws Exception;}
    private interface Done<T>{void accept(T value);}
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private long now(){return System.currentTimeMillis()/1000;}
    @Override protected void onCreate(Bundle state){
        SharedPreferences appearance=getSharedPreferences("appearance",MODE_PRIVATE);int night=appearance.getInt("night",AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM);
        if(night==100){setTheme(R.style.Theme_HookLab_Amoled);night=AppCompatDelegate.MODE_NIGHT_YES;}getDelegate().setLocalNightMode(night);super.onCreate(state);
        if(android.os.Build.VERSION.SDK_INT>=31&&appearance.getInt("night",-1)!=100&&appearance.getBoolean("dynamicColors",true))try{com.google.android.material.color.DynamicColors.applyToActivityIfAvailable(this);}catch(RuntimeException ignored){}
        if(state!=null){try{selected=DistributionIndex.repository(state.getString("repository",DistributionIndex.OFFICIAL));}catch(IllegalArgumentException ignored){}updatesOnly=state.getBoolean("updatesOnly");}
        store=new PackStore(getFilesDir().toPath().resolve("hookpacks"));cache=new GithubRepository.Cache(getFilesDir().toPath().resolve("repository-cache"));choices=getSharedPreferences("distribution_choices",MODE_PRIVATE);
        if(state==null)try{selected=DistributionIndex.repository(choices.getString("reviewed_repository",DistributionIndex.OFFICIAL));}catch(IllegalArgumentException ignored){}
        // Same manager UID as reviewed custom UI; no claim of credential isolation.
        // The token is session-only, not placed in saved state, prefs, logs or intents.
        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
        LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setBackgroundColor(FlatUi.canvas(this));MaterialToolbar toolbar=new MaterialToolbar(this);FlatUi.toolbar(toolbar);toolbar.setTitle(R.string.mod04_title);toolbar.setNavigationIcon(R.drawable.ic_nav_back);toolbar.setNavigationContentDescription(R.string.ui_back);toolbar.setNavigationOnClickListener(v->finish());root.addView(toolbar,new LinearLayout.LayoutParams(-1,-2));
        ScrollView scroll=new ScrollView(this);LinearLayout body=new LinearLayout(this);body.setOrientation(LinearLayout.VERTICAL);int pad=dp(16);body.setPadding(pad,pad,pad,pad);scroll.addView(body);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);WindowCompat.setDecorFitsSystemWindows(getWindow(),false);ViewCompat.setOnApplyWindowInsetsListener(root,(view,insets)->{androidx.core.graphics.Insets safe=insets.getInsetsIgnoringVisibility(WindowInsetsCompat.Type.systemBars()|WindowInsetsCompat.Type.displayCutout());view.setPadding(safe.left,safe.top,safe.right,safe.bottom);return WindowInsetsCompat.CONSUMED;});ViewCompat.requestApplyInsets(root);
        text(body,getString(R.string.mod04_intro));
        heading(body,R.string.uxm04_source);
        sourceAction=button(body,selected,this::sourceDialog);sourceAction.setTag("uxm04:source");
        sessionAction=button(body,R.string.uxm04_session,this::sessionDialog);sessionAction.setTag("uxm04:session");
        button(body,R.string.mod04_refresh,()->{testing=false;showChannel();load(true);});
        heading(body,R.string.uxm04_catalog);
        search=edit(body,R.string.mod04_search,InputType.TYPE_CLASS_TEXT);search.setTag("uxm04:search");
        if(state!=null)search.setText(state.getString("query",""));
        LinearLayout filters=new LinearLayout(this);filters.setOrientation(LinearLayout.HORIZONTAL);body.addView(filters);
        allFilter=button(filters,R.string.uxm04_all,()->setFilter(false));updatesFilter=button(filters,R.string.uxm04_updates,()->setFilter(true));
        allFilter.setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));updatesFilter.setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
        allFilter.setTag("uxm04:all");updatesFilter.setTag("uxm04:updates");
        search.addTextChangedListener(new TextWatcher(){public void beforeTextChanged(CharSequence s,int start,int count,int after){}public void onTextChanged(CharSequence s,int start,int before,int count){if(!testing&&!busy&&catalog!=null)render();}public void afterTextChanged(Editable e){}});
        status=WorkspaceUi.label(this,"",13,true);status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);body.addView(status);
        rows=WorkspaceUi.column(this);body.addView(rows);
        heading(body,R.string.uxm04_channel);
        button(body,R.string.mod04_stable,()->{testing=false;showChannel();clearRows();load(false);});
        if(debug())button(body,R.string.mod04_testing,()->{testing=true;index=null;clearRows();showChannel();status.setText(R.string.mod04_testing_caution);});
        testingControls=WorkspaceUi.column(this);body.addView(testingControls);
        if(debug()){runId=edit(testingControls,R.string.mod04_run,InputType.TYPE_CLASS_NUMBER);button(testingControls,R.string.mod04_inspect_run,this::inspectTesting);}
        button(body,R.string.mod04_cache,()->{testing=false;showChannel();load(false);});
        button(body,R.string.mod04_notice,()->{boolean on=!choices.getBoolean("foreground_notice",false);choices.edit().putBoolean("foreground_notice",on).apply();status.setText(on?R.string.mod04_notice_on:R.string.mod04_notice_off);});
        showChannel();updateFilterButtons();

    }
    @Override protected void onStart(){super.onStart();visible=true;testing=false;showChannel();long previous=choices.getLong("last_notice",0);if(choices.getBoolean("foreground_notice",false)&&now()-previous>=3600){choices.edit().putLong("last_notice",now()).apply();load(true);}else load(false);}
    @Override protected void onStop(){synchronized(this){visible=false;epoch++;if(activeClient!=null){activeClient.close();activeClient=null;}clearToken();if(reviewDialog!=null){reviewDialog.dismiss();reviewDialog=null;}index=null;catalog=null;listingWarning=null;versions=Map.of();clearRows();busy(false);status.setText(R.string.mod04_working);}super.onStop();}
    @Override protected void onSaveInstanceState(Bundle state){state.putString("repository",selected);state.putString("query",search.getText().toString());state.putBoolean("updatesOnly",updatesOnly);super.onSaveInstanceState(state);}
    @Override protected void onDestroy(){worker.shutdownNow();super.onDestroy();}
    private boolean debug(){return (getApplicationInfo().flags&ApplicationInfo.FLAG_DEBUGGABLE)!=0;}
    private void clearToken(){if(activeClient!=null){activeClient.close();activeClient=null;}if(credential!=null)Arrays.fill(credential,'\0');credential=null;if(token!=null)token.setText("");updateSessionLabel();}
    private EditText edit(LinearLayout parent,int hint,int input){EditText e=new EditText(this);e.setSingleLine(true);e.setHint(hint);e.setInputType(input);e.setMinimumHeight(dp(48));e.setSaveEnabled(false);parent.addView(e);return e;}
    private void text(LinearLayout parent,CharSequence value){parent.addView(WorkspaceUi.label(this,value,14,false));}
    private void heading(LinearLayout parent,int label){TextView v=WorkspaceUi.label(this,getString(label),18,false);v.setPadding(0,dp(12),0,dp(6));FlatUi.sectionHeading(v);parent.addView(v);}
    private MaterialButton button(LinearLayout parent,int label,Runnable run){return button(parent,getString(label),run);}
    private MaterialButton button(LinearLayout parent,CharSequence label,Runnable run){MaterialButton b=new MaterialButton(this);FlatUi.button(b);b.setText(label);b.setMinimumWidth(dp(48));b.setMinimumHeight(dp(48));b.setEnabled(!busy);b.setOnClickListener(v->{if(visible&&!busy)run.run();});parent.addView(b,new LinearLayout.LayoutParams(-1,-2));buttons.add(b);return b;}
    private void busy(boolean b){busy=b;for(MaterialButton v:buttons)v.setEnabled(!b);if(repository!=null)repository.setEnabled(!b);if(token!=null)token.setEnabled(!b);if(search!=null)search.setEnabled(!b&&!testing);if(runId!=null)runId.setEnabled(!b);}
    private void showChannel(){if(testingControls!=null)testingControls.setVisibility(testing?View.VISIBLE:View.GONE);search.setEnabled(!testing&&!busy);allFilter.setVisibility(testing?View.GONE:View.VISIBLE);updatesFilter.setVisibility(testing?View.GONE:View.VISIBLE);}
    private void setFilter(boolean value){updatesOnly=value;updateFilterButtons();if(catalog!=null&&!testing)render();}
    private void updateFilterButtons(){styleFilter(allFilter,!updatesOnly);styleFilter(updatesFilter,updatesOnly);allFilter.setContentDescription(getString(updatesOnly?R.string.uxm04_all:R.string.uxm04_all_selected));updatesFilter.setContentDescription(getString(updatesOnly?R.string.uxm04_updates_selected:R.string.uxm04_updates));}
    private void styleFilter(MaterialButton b,boolean selected){b.setSelected(selected);int bg=MaterialColors.getColor(b,selected?androidx.appcompat.R.attr.colorPrimary:com.google.android.material.R.attr.colorSurfaceContainer);int ink=MaterialColors.getColor(b,selected?com.google.android.material.R.attr.colorOnPrimary:com.google.android.material.R.attr.colorOnSurface);b.setBackgroundTintList(android.content.res.ColorStateList.valueOf(bg));b.setTextColor(ink);}
    private void updateSessionLabel(){if(sessionAction!=null)sessionAction.setText(credential==null?R.string.uxm04_session:R.string.uxm04_session_active);}
    private void showReview(MaterialAlertDialogBuilder builder){if(reviewDialog!=null)reviewDialog.dismiss();AlertDialog d=builder.create();reviewDialog=d;d.setOnDismissListener(v->{if(reviewDialog==d)reviewDialog=null;});d.show();}
    private void sourceDialog(){LinearLayout form=WorkspaceUi.column(this);form.setPadding(dp(24),0,dp(24),0);repository=edit(form,R.string.mod04_repository,InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);repository.setText(selected);
        showReview(new MaterialAlertDialogBuilder(this).setTitle(R.string.uxm04_source).setView(form).setNegativeButton(android.R.string.cancel,null).setNeutralButton(R.string.mod04_official,(d,w)->reviewSource(DistributionIndex.MODULES)).setPositiveButton(R.string.mod04_select_repository,(d,w)->{try{reviewSource(DistributionIndex.repository(repository.getText().toString().trim()));}catch(RuntimeException e){status.setText(R.string.mod04_repo_invalid);}}));}
    private void reviewSource(String requested){showReview(new MaterialAlertDialogBuilder(this).setTitle(R.string.mod04_select_repository).setMessage(getString(R.string.mod04_repo_review,requested)).setNegativeButton(android.R.string.cancel,null).setPositiveButton(android.R.string.ok,(d,w)->{if(!visible||busy)return;clearToken();selected=requested;choices.edit().putString("reviewed_repository",selected).apply();sourceAction.setText(selected);testing=false;showChannel();index=null;catalog=null;versions=Map.of();clearRows();load(DistributionIndex.MODULES.equals(selected));}));}
    private void sessionDialog(){final long[] trace=debug()?new long[7]:null;sessionTiming=trace;markSession(trace,0);if(reviewDialog!=null)reviewDialog.dismiss();LinearLayout form=WorkspaceUi.column(this);form.setPadding(dp(24),0,dp(24),0);text(form,getString(R.string.uxm04_session_notice));token=edit(form,R.string.mod04_token,InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);token.setSaveEnabled(false);token.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        // The password field is created only inside a FLAG_SECURE dialog and is never restored.
        LinearLayout actions=WorkspaceUi.column(this);form.addView(actions);
        MaterialButton read=new MaterialButton(this);FlatUi.button(read);read.setText(R.string.mod04_test_access);read.setOnClickListener(v->{if(visible&&!busy){reviewDialog.dismiss();access(false);}});actions.addView(read);
        {MaterialButton test=new MaterialButton(this);FlatUi.button(test);test.setText(R.string.mod04_test_actions);test.setOnClickListener(v->{if(visible&&!busy){reviewDialog.dismiss();access(true);}});actions.addView(test);}
        AlertDialog d=new MaterialAlertDialogBuilder(this).setTitle(R.string.uxm04_session).setView(form).setNegativeButton(android.R.string.cancel,null).setNeutralButton(R.string.mod04_token_remove,(dialog,w)->{markSession(trace,4);clearToken();markSession(trace,5);status.setText(R.string.mod04_token_removed);}).setPositiveButton(R.string.mod04_token_set,(dialog,w)->setToken()).create();
        form.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);form.setFocusableInTouchMode(true);form.requestFocus();
        final EditText password=token;reviewDialog=d;d.setOnDismissListener(v->{password.setText("");if(token==password)token=null;if(reviewDialog==d)reviewDialog=null;markSession(trace,6);});if(d.getWindow()!=null){d.getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);d.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN|android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);}markSession(trace,1);d.show();markSession(trace,2);form.requestFocus();if(d.getWindow()!=null){d.getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
            if(trace!=null){View decor=d.getWindow().getDecorView();var observer=decor.getViewTreeObserver();if(observer.isAlive())observer.registerFrameCommitCallback(()->markSession(trace,3));}
        }}
    private <T>void work(Work<T> operation,Done<T> done){if(!visible||busy)return;busy(true);final long ticket=epoch;status.setText(R.string.mod04_working);worker.execute(()->{try{T result=operation.run();runOnUiThread(()->{if(visible&&epoch==ticket&&!isDestroyed()){busy(false);done.accept(result);}});}catch(Exception|LinkageError e){String reason=e instanceof GithubRepository.Refused?e.getMessage():"VERIFICATION_REFUSED";runOnUiThread(()->{if(visible&&epoch==ticket&&!isDestroyed()){busy(false);index=null;catalog=null;versions=Map.of();clearRows();status.setText(getString(R.string.mod04_refused,reason));}});}});}
    private void setToken(){if(token==null||!visible||busy)return;Editable input=token.getText();char[] value=new char[input.length()];input.getChars(0,input.length(),value,0);try(GithubRepository checked=new GithubRepository(selected,value)){if(value.length==0||!checked.repository().equals(selected))throw new IllegalArgumentException();clearToken();credential=value.clone();updateSessionLabel();status.setText(R.string.mod04_token_set_done);}catch(RuntimeException e){status.setText(R.string.mod04_token_invalid);}finally{Arrays.fill(value,'\0');input.clear();}}
    private GithubRepository client(){if(activeClient!=null)activeClient.close();activeClient=new GithubRepository(selected,credential);return activeClient;}
    private GithubRepository testingClient(){if(!DistributionIndex.MODULES.equals(selected))return client();if(activeClient!=null)activeClient.close();activeClient=new GithubRepository(DistributionIndex.OFFICIAL,null);return activeClient;}
    private void access(boolean actions){final GithubRepository api=client();work(()->{try(GithubRepository a=api){a.testAccess(actions);return true;}},ok->status.setText(R.string.mod04_access_ok));}
    private static final class Listing {final PackStore.Catalog catalog;final GithubRepository.Cached index;final String warning;final Map<String,Long> versions;Listing(PackStore.Catalog c,GithubRepository.Cached i,String w,Map<String,Long> v){catalog=c;index=i;warning=w;versions=v;}}
    private void load(boolean online){if(!visible||busy)return;final GithubRepository api=client();work(()->{try(GithubRepository a=api){PackStore.Catalog c=store.catalog();Map<String,Long> v=hostVersions();byte[] key=c.state.key();if(key==null||!"personal".equals(c.state.channel()))return new Listing(c,null,"PERSONAL_PUBLISHER_REQUIRED",v);try{if(!online)return new Listing(c,cache.readReviewed(a.repository(),key),null,v);try{return new Listing(c,a.refresh(cache,key,now()),null,v);}catch(GithubRepository.Refused e){return new Listing(c,cache.readReviewed(a.repository(),key),e.getMessage(),v);}}catch(Exception invalid){return new Listing(c,null,"VERIFICATION_REFUSED",v);}}},listing->{catalog=listing.catalog;index=listing.index;versions=listing.versions;listingWarning=listing.warning;render();});}
    private Map<String,Long> hostVersions(){Map<String,Long> versions=new TreeMap<>();for(HookSdk.HookDescriptor h:PackPolicy.hooks().values())try{versions.put(h.packageName,getPackageManager().getPackageInfo(h.packageName,0).getLongVersionCode());}catch(PackageManager.NameNotFoundException|SecurityException ignored){}return versions;}
    private void clearRows(){for(int i=buttons.size()-1;i>=0;i--)if(buttons.get(i).getParent()==rows)buttons.remove(i);rows.removeAllViews();}
    private void render(){clearRows();if(catalog==null||testing)return;String filter=search.getText().toString();List<DistributionIndex.Entry> updates=new ArrayList<>();int shown=0;
        if(listingWarning!=null)status.setText(getString(R.string.mod04_refused,listingWarning));else if(index==null)status.setText(R.string.mod04_no_index);else status.setText(getString(index.online&&index.index.fresh(now())?R.string.mod04_online:R.string.mod04_offline,index.index.repository,index.index.revision,index.index.signer));
        boolean fresh=index!=null&&index.index.fresh(now());if(index!=null&&!fresh)text(rows,getString(R.string.uxm04_stale));
        for(String module:new java.util.TreeSet<>(PackPolicy.MODULES)){PackStore.PackMetadata installed=catalog.current.get(module);String pin=catalog.state.pins().get(module);DistributionIndex.Entry candidate=!fresh?null:index.index.newest(module,versions,installed==null?null:installed.version,pin);if(candidate!=null&&(!updatesOnly||installed!=null))updates.add(candidate);
            HookSdk.ModuleDescriptor descriptor=BuiltinRegistry.current().modules().stream().filter(m->m.id.equals(module)).findFirst().orElseThrow();
            if(!RepositoryPresentation.matches(module+" "+descriptor.title+" "+descriptor.description,filter,updatesOnly,candidate!=null&&installed!=null))continue;shown++;
            TextView title=WorkspaceUi.label(this,descriptor.title,16,false);title.setTag("uxm04:module:"+module);rows.addView(title);
            text(rows,getString(R.string.mod04_module,module,installed==null?"-":installed.version,pin==null?"-":pin));
            if(candidate!=null)text(rows,getString(R.string.uxm04_available,candidate.version));
            if(installed!=null)button(rows,pin==null?R.string.mod04_pin:R.string.mod04_unpin,()->pin(module,pin==null));
            if(index!=null){List<DistributionIndex.Entry> entries=new ArrayList<>();for(DistributionIndex.Entry e:index.index.entries)if(e.module.equals(module))entries.add(e);
                if(installed!=null&&index.index.revoked.contains(installed.archiveSha256))text(rows,getString(R.string.sep08_installed_revoked));
                if(entries.stream().anyMatch(e->!index.index.revoked.contains(e.sha256)&&!e.hostReviewed()))text(rows,getString(R.string.sep08_host_update));
                if(!entries.isEmpty())button(rows,R.string.uxm04_version_history,()->versionHistory(module,entries));
                if(candidate!=null&&index.online&&index.index.fresh(now()))button(rows,getString(R.string.mod04_review_one,module+" "+candidate.version),()->prepare(List.of(candidate)));}}
        if(index!=null&&!updatesOnly){
            Map<String,List<DistributionIndex.Entry>> future=new TreeMap<>();
            for(DistributionIndex.Entry e:index.index.entries)if(!PackPolicy.MODULES.contains(e.module))future.computeIfAbsent(e.module,k->new ArrayList<>()).add(e);
            for(Map.Entry<String,List<DistributionIndex.Entry>> item:future.entrySet()){
                if(!RepositoryPresentation.matches(item.getKey(),filter,false,false))continue;
                shown++;text(rows,getString(R.string.sep08_unreviewed,item.getKey()));
                button(rows,R.string.uxm04_version_history,()->versionHistory(item.getKey(),item.getValue()));
            }
        }
        if(shown==0)text(rows,getString(updatesOnly?R.string.uxm04_no_updates:R.string.uxm04_no_results));
        if(!updates.isEmpty()&&index!=null&&index.online&&index.index.fresh(now()))button(rows,R.string.mod04_update_all,()->prepare(updates));
    }
    private String targetReview(DistributionIndex.Entry entry,Map<String,Long> installed){
        StringBuilder message=new StringBuilder(getString(entry.hostReviewed()?R.string.sep08_reviewed:R.string.sep08_host_update));
        for(DistributionIndex.Entry.Target t:entry.targets()){
            Long version=entry.hostReviewed()?installed.get(t.packageName):null;
            message.append('\n').append(getString(R.string.sep08_target,t.id,t.packageName,t.minVersion,t.maxVersion,
                    version==null?getString(R.string.sep08_unknown):Long.toString(version)));
        }
        return message.append('\n').append(getString(R.string.sep08_scope)).toString();
    }
    private String indexReview(DistributionIndex value){
        return getString(R.string.sep08_identity,value.repository,value.revision,value.signer,value.digest);
    }
    private void versionHistory(String module,List<DistributionIndex.Entry> entries){
        if(index==null)return;StringBuilder message=new StringBuilder(indexReview(index.index));
        for(DistributionIndex.Entry e:entries){
            message.append("\n\n").append(getString(R.string.mod04_details,e.version,e.sha256,e.source,e.tree,e.run,e.attempt,e.changelog,index.index.revoked.contains(e.sha256)?getString(R.string.mod04_revoked):getString(e.compatible(versions)?R.string.mod03_compatible:R.string.mod03_incompatible)));
            message.append('\n').append(targetReview(e,versions));
        }
        showReview(new MaterialAlertDialogBuilder(this).setTitle(getString(R.string.uxm04_version_history)+" · "+module).setMessage(message).setPositiveButton(android.R.string.ok,null));
    }
    private void pin(String module,boolean pin){final PackStore.Catalog current=catalog;final long ticket=epoch;showReview(new MaterialAlertDialogBuilder(this).setTitle(pin?R.string.mod04_pin:R.string.mod04_unpin).setMessage(module).setNegativeButton(android.R.string.cancel,null).setPositiveButton(android.R.string.ok,(d,w)->work(()->{synchronized(this){if(epoch!=ticket||!visible)throw new IllegalArgumentException("review ended");store.pin(module,pin,current.state.reviewDigest());}return true;},ok->load(false))));}
    private void prepare(List<DistributionIndex.Entry> candidates){
        if(index==null||catalog==null||!index.online)return;
        final GithubRepository.Cached reviewed=index;final PackStore.Catalog c=catalog;
        final GithubRepository api=client();
        work(()->{try(GithubRepository a=api){
            Map<String,Long> versions=hostVersions();byte[] key=c.state.key();
            GithubRepository.Cached latest=a.refresh(cache,key,now());
            if(!latest.index.digest.equals(reviewed.index.digest))throw new IllegalArgumentException("index changed");
            Map<String,byte[]> packs=new TreeMap<>();
            for(DistributionIndex.Entry e:candidates){
                if(!e.compatible(versions))throw new IllegalArgumentException("host version changed");
                DistributionIndex.Entry current=latest.index.entries.stream().filter(x->x.sha256.equals(e.sha256)).findFirst().orElseThrow();
                packs.put(e.sha256,a.stable(latest,current,key,now()));
            }
            return packs;
        }},packs->{
            StringBuilder message=new StringBuilder(getString(R.string.mod04_commit_caution)).append("\n\n").append(indexReview(reviewed.index));
            for(DistributionIndex.Entry e:candidates)message.append("\n\n").append(e.module).append(' ').append(e.version).append('\n').append(e.sha256).append('\n').append(targetReview(e,versions));
            final long ticket=epoch;
            showReview(new MaterialAlertDialogBuilder(this).setTitle(R.string.mod04_commit_title).setMessage(message.toString()).setNegativeButton(android.R.string.cancel,null).setPositiveButton(android.R.string.ok,(d,w)->{
                if(!selected.equals(reviewed.index.repository))return;
                final GithubRepository confirmed=client();
                work(()->{try(GithubRepository a=confirmed){
                    GithubRepository.Cached latest=a.refresh(cache,c.state.key(),now());
                    if(!latest.index.digest.equals(reviewed.index.digest))throw new IllegalArgumentException("index review changed");
                    synchronized(this){
                        if(epoch!=ticket||!visible)throw new IllegalArgumentException("review ended");
                        cache.commitReviewed(reviewed.index,c.state.key(),now(),()->{
                            Map<String,Long> installed=hostVersions();
                            for(DistributionIndex.Entry e:candidates)if(!e.compatible(installed))throw new IllegalArgumentException("host version changed");
                            store.installBatch(packs,c.state.reviewDigest());
                        });
                    }
                    return true;
                }},ok->{load(false);showReview(new MaterialAlertDialogBuilder(this).setMessage(R.string.mod04_installed).setPositiveButton(android.R.string.ok,null));});
            }));
        });
    }
    private interface Verify {void run()throws Exception;}
    private void reviewInstall(PackStore.Catalog c,Map<String,byte[]> packs,String message,Verify verify){final long ticket=epoch;showReview(new MaterialAlertDialogBuilder(this).setTitle(R.string.mod04_commit_title).setMessage(message).setNegativeButton(android.R.string.cancel,null).setPositiveButton(android.R.string.ok,(d,w)->work(()->{verify.run();synchronized(this){if(epoch!=ticket||!visible)throw new IllegalArgumentException("review ended");store.installBatch(packs,c.state.reviewDigest());}return true;},ok->{load(false);showReview(new MaterialAlertDialogBuilder(this).setMessage(R.string.mod04_installed).setPositiveButton(android.R.string.ok,null));})));}
    private boolean compatible(HookPack.Verified p){Map<String,Long> v=hostVersions();Map<?,?> manifest=DistributionIndex.parse(p.manifest());for(Object item:DistributionIndex.list(manifest,"hooks",32)){Map<?,?> h=DistributionIndex.object(item);Long installed=v.get(DistributionIndex.text(h,"package"));if(installed==null||installed<DistributionIndex.number(h,"min_version")||installed>DistributionIndex.number(h,"max_version"))return false;}return true;}
    private void inspectTesting(){if(!debug()||!testing)return;final long run;try{run=Long.parseLong(runId.getText().toString());if(run<1)throw new IllegalArgumentException();}catch(RuntimeException e){status.setText(R.string.mod04_run_invalid);return;}final GithubRepository api=testingClient();work(()->{try(GithubRepository a=api){PackStore.Catalog c=store.catalog();if(!"test".equals(c.state.channel())||c.state.key()==null)throw new IllegalArgumentException("explicit test publisher required");GithubRepository.TestCandidate candidate=a.testing(run,c.state.key());return new Object[]{c,candidate};}},result->{PackStore.Catalog c=(PackStore.Catalog)result[0];GithubRepository.TestCandidate candidate=(GithubRepository.TestCandidate)result[1];clearRows();status.setText(getString(R.string.mod04_test_identity,candidate.run,candidate.attempt,candidate.workflow,candidate.artifact,candidate.source,candidate.tree,candidate.digest));for(Map.Entry<String,byte[]> e:candidate.packs.entrySet())try{HookPack.Verified p=HookPack.verify(e.getValue(),c.state.key());if(!compatible(p))continue;button(rows,getString(R.string.mod04_review_one,p.moduleId+" "+p.version),()->reviewInstall(c,Map.of(p.archiveSha256,e.getValue()),getString(R.string.mod04_testing_caution)+"\n"+p.archiveSha256,()->{if(!compatible(p))throw new IllegalArgumentException("host version changed");}));}catch(Exception e1){status.setText(R.string.mod04_no_index);}});}
}
