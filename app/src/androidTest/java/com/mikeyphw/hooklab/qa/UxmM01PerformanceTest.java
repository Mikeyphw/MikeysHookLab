package com.mikeyphw.hooklab.qa;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import com.google.android.material.chip.Chip;
import com.mikeyphw.hooklab.HookLabApp;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.runtime.pack.PackStore;
import com.mikeyphw.hooklab.ui.MainActivity;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.io.File;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import static androidx.test.espresso.Espresso.closeSoftKeyboard;
import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.Espresso.pressBack;
import static androidx.test.espresso.action.ViewActions.click;
import static androidx.test.espresso.action.ViewActions.replaceText;
import static androidx.test.espresso.action.ViewActions.scrollTo;
import static androidx.test.espresso.matcher.RootMatchers.withDecorView;
import static androidx.test.espresso.matcher.ViewMatchers.withId;
import static androidx.test.espresso.matcher.ViewMatchers.withText;
import static androidx.test.espresso.matcher.ViewMatchers.isAssignableFrom;
import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.is;
import static org.junit.Assert.*;
import static com.mikeyphw.hooklab.qa.UxmPlatformCalibrationTest.*;

/** Read-only timings of the four-destination candidate; never a legacy baseline or admission. */
@RunWith(AndroidJUnit4.class)
@androidx.test.filters.SdkSuppress(minSdkVersion=36,maxSdkVersion=36)
public final class UxmM01PerformanceTest {
    private static final String CHATGPT="com.openai.chatgpt", NEO="com.machiav3lli.fdroid", EMPTY="hooklab-no-such-package-fixture";
    private static final String[] CATALOG_KEYS={"catalog.view","catalog.search","catalog.scroll","catalog.expanded.group","catalog.expanded.app","catalog.search.collapsed","uxm.catalog.apps.query","uxm.catalog.apps.scroll","uxm.catalog.apps.filter","uxm.catalog.modules.query","uxm.catalog.modules.scroll","uxm.catalog.modules.filter"};
    private String phase="M01_SETUP";
    private interface Action { void run() throws Exception; }
    private static Map<String,Object> snapshot(SharedPreferences p){
        Map<String,Object> copy=new LinkedHashMap<>();
        for(var e:p.getAll().entrySet()){
            Object v=e.getValue();
            if(v instanceof Set<?>){Set<String> values=new HashSet<>();for(Object x:(Set<?>)v){assertTrue(x instanceof String);values.add((String)x);}v=values;}
            copy.put(e.getKey(),v);
        }
        return copy;
    }
    private static void restore(SharedPreferences p,Map<String,Object> before){
        SharedPreferences.Editor edit=p.edit().clear();
        for(var e:before.entrySet()){
            String k=e.getKey();Object v=e.getValue();
            if(v instanceof String)edit.putString(k,(String)v);
            else if(v instanceof Boolean)edit.putBoolean(k,(Boolean)v);
            else if(v instanceof Integer)edit.putInt(k,(Integer)v);
            else if(v instanceof Long)edit.putLong(k,(Long)v);
            else if(v instanceof Float)edit.putFloat(k,(Float)v);
            else if(v instanceof Set<?>){Set<String> values=new HashSet<>();for(Object x:(Set<?>)v){assertTrue(x instanceof String);values.add((String)x);}edit.putStringSet(k,values);}
            else throw new AssertionError("Unsupported appearance preference type");
        }
        assertTrue("Appearance restoration commit failed",edit.commit());assertEquals(before,snapshot(p));
    }
    private static boolean contains(View view,int label,boolean selected){
        if(view instanceof TextView&&view.isShown()&&view.getContext().getString(label).contentEquals(((TextView)view).getText())
                &&(!selected||(view instanceof Chip&&((Chip)view).isChecked())))return true;
        if(view instanceof ViewGroup){ViewGroup g=(ViewGroup)view;for(int i=0;i<g.getChildCount();i++)if(contains(g.getChildAt(i),label,selected))return true;}
        return false;
    }
    private static boolean apps(View root,String query,boolean keyboard,boolean focus,boolean chat,boolean neo){
        return catalog(root,204,R.string.apps,query,keyboard,focus)
                &&(root.findViewWithTag("r02:open:"+CHATGPT)!=null)==chat
                &&(root.findViewWithTag("r02:open:"+NEO)!=null)==neo
                &&(!query.equals(EMPTY)||contains(root,R.string.uxm_no_apps,false));
    }
    /** Diagnose the same destination conditions without exposing query text or
     * the view hierarchy. Never repair focus, keyboard, route or results here. */
    private static java.util.EnumSet<TransitionReadiness.Condition> appsMissing(View root,String query,boolean keyboard,boolean focus,boolean chat,boolean neo){
        var missing=java.util.EnumSet.noneOf(TransitionReadiness.Condition.class);
        var nav=root.<com.google.android.material.navigation.NavigationBarView>findViewById(R.id.hooklab_primary_navigation);
        if(nav==null||nav.getSelectedItemId()!=204)missing.add(TransitionReadiness.Condition.SELECTED);
        var toolbar=find(root,com.google.android.material.appbar.MaterialToolbar.class);
        if(toolbar==null||!root.getContext().getString(R.string.apps).contentEquals(toolbar.getTitle()==null?"":toolbar.getTitle()))missing.add(TransitionReadiness.Condition.TITLE);
        android.widget.EditText field=root.findViewById(R.id.hooklab_catalog_search);
        if(field==null||!field.isAttachedToWindow()||!field.isShown()||!field.isEnabled()||field.getWidth()<=0||field.getHeight()<Math.round(48*root.getResources().getDisplayMetrics().density)||!query.contentEquals(field.getText()))missing.add(TransitionReadiness.Condition.SEARCH);
        if(focus&&(field==null||!field.hasFocus()))missing.add(TransitionReadiness.Condition.FOCUSED);
        if(focus&&(field==null||!field.getGlobalVisibleRect(new android.graphics.Rect())))missing.add(TransitionReadiness.Condition.VISIBLE);
        var insets=androidx.core.view.ViewCompat.getRootWindowInsets(root);
        if(insets==null||insets.isVisible(androidx.core.view.WindowInsetsCompat.Type.ime())!=keyboard)missing.add(TransitionReadiness.Condition.IME);
        if(nav==null||nav.isShown()!=(nav instanceof com.google.android.material.navigationrail.NavigationRailView||!keyboard))missing.add(TransitionReadiness.Condition.NAVIGATION);
        if((root.findViewWithTag("r02:open:"+CHATGPT)!=null)!=chat||(root.findViewWithTag("r02:open:"+NEO)!=null)!=neo||(query.equals(EMPTY)&&!contains(root,R.string.uxm_no_apps,false)))missing.add(TransitionReadiness.Condition.TARGET);
        return missing;
    }
    /** A scroll can complete before its next layout. Bind one real tap to two
     * consecutive identical live editor bounds, then let Espresso inject it.
     * No retry of a delivered tap, forced focus, or programmatic IME opening. */
    private static androidx.test.espresso.ViewAction stableSearchTap(View root){
        return new androidx.test.espresso.ViewAction(){
            public org.hamcrest.Matcher<View> getConstraints(){return allOf(isAssignableFrom(android.widget.EditText.class),androidx.test.espresso.matcher.ViewMatchers.isDisplayed(),androidx.test.espresso.matcher.ViewMatchers.isEnabled());}
            public String getDescription(){return "one stable Apps search tap";}
            public void perform(androidx.test.espresso.UiController ui,View view){
                android.graphics.Rect previous=null;
                long deadline=SystemClock.uptimeMillis()+10_000;
                while(SystemClock.uptimeMillis()<deadline){
                    android.graphics.Rect current=new android.graphics.Rect();
                    if(view.getRootView()==root&&root.hasWindowFocus()&&view.isAttachedToWindow()&&!view.isLayoutRequested()&&!view.hasFocus()&&view.getGlobalVisibleRect(current)&&current.width()==view.getWidth()&&current.height()==view.getHeight()&&current.width()>0&&current.height()>0){
                        if(current.equals(previous)){click().perform(ui,view);return;}
                        previous=new android.graphics.Rect(current);
                    }else previous=null;
                    ui.loopMainThreadForAtLeast(16);
                }
                throw new TransitionReadiness.Failure(TransitionReadiness.Operation.M01_DESTINATION,java.util.EnumSet.of(TransitionReadiness.Condition.VISIBLE,TransitionReadiness.Condition.STABLE));
            }
        };
    }
    /** Same real destination predicates and two stable observations as the
     * legacy witness. Poll the main thread directly instead of waiting for
     * unrelated global idleness and sleeping 200ms while IME animates. */
    private static View ready(ActivityScenario<MainActivity> s,Ready predicate){return ready(s,predicate,null);}
    private static View ready(ActivityScenario<MainActivity> s,Ready predicate,java.util.function.Function<View,java.util.EnumSet<TransitionReadiness.Condition>> diagnostic){
        android.os.Handler main=new android.os.Handler(android.os.Looper.getMainLooper());
        // The scenario owns exactly one real resumed MainActivity throughout
        // the campaign, including its replacement after recreate().
        var missing=new java.util.concurrent.atomic.AtomicReference<>(java.util.EnumSet.of(TransitionReadiness.Condition.ACTIVITY));
        try{return M01StableObservation.await(10_000,SystemClock::elapsedRealtime,SystemClock::sleep,deadline->{
            final View[] observed={null};
            java.util.concurrent.CountDownLatch done=new java.util.concurrent.CountDownLatch(1);
            java.util.concurrent.atomic.AtomicReference<Throwable> error=new java.util.concurrent.atomic.AtomicReference<>();
            Runnable observation=()->{
                try{
                    var resumed=androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry.getInstance()
                        .getActivitiesInStage(androidx.test.runner.lifecycle.Stage.RESUMED);
                    if(resumed.size()!=1){missing.set(java.util.EnumSet.of(TransitionReadiness.Condition.ACTIVITY));return;}
                    android.app.Activity activity=resumed.iterator().next();
                    if(!(activity instanceof MainActivity)||activity.isFinishing()||activity.isDestroyed()){missing.set(java.util.EnumSet.of(TransitionReadiness.Condition.ACTIVITY));return;}
                    View root=activity.getWindow().getDecorView();
                    var failed=java.util.EnumSet.noneOf(TransitionReadiness.Condition.class);
                    if(!root.isAttachedToWindow())failed.add(TransitionReadiness.Condition.ATTACHED);
                    if(!root.hasWindowFocus())failed.add(TransitionReadiness.Condition.FOCUSED);
                    if(!root.isHardwareAccelerated())failed.add(TransitionReadiness.Condition.HARDWARE);
                    if(root.getWidth()<=0||root.getHeight()<=0)failed.add(TransitionReadiness.Condition.SIZE);
                    if(!predicate.check(root)){
                        if(diagnostic!=null)failed.addAll(diagnostic.apply(root));
                        failed.add(TransitionReadiness.Condition.DESTINATION);
                    }
                    missing.set(failed.isEmpty()?java.util.EnumSet.of(TransitionReadiness.Condition.STABLE):failed);
                    if(failed.isEmpty())observed[0]=root;
                }catch(RuntimeException|AssertionError|LinkageError failure){error.set(failure);}
                finally{done.countDown();}
            };
            assertTrue("M01 readiness observation could not be scheduled",main.post(observation));
            try{
                long remaining=deadline-SystemClock.elapsedRealtime();
                if(remaining<=0||!done.await(remaining,java.util.concurrent.TimeUnit.MILLISECONDS)){
                    main.removeCallbacks(observation);throw new AssertionError("M01 main-thread observation timed out");
                }
            }catch(InterruptedException interrupted){
                main.removeCallbacks(observation);Thread.currentThread().interrupt();throw new AssertionError("M01 readiness interrupted",interrupted);
            }
            if(error.get()!=null)throw new AssertionError("M01 readiness observation failed",error.get());
            return observed[0];
        });}catch(M01StableObservation.Timeout timeout){throw new TransitionReadiness.Failure(TransitionReadiness.Operation.M01_DESTINATION,missing.get(),timeout);}
    }
    private static java.util.EnumSet<TransitionReadiness.Condition> initialDestination(View root,int menu,int title,boolean catalog){
        var failed=java.util.EnumSet.noneOf(TransitionReadiness.Condition.class);
        com.google.android.material.navigation.NavigationBarView nav=root.findViewById(R.id.hooklab_primary_navigation);
        if(nav==null||nav.getSelectedItemId()!=menu)failed.add(TransitionReadiness.Condition.SELECTED);
        var toolbar=find(root,com.google.android.material.appbar.MaterialToolbar.class);
        if(toolbar==null||!root.getContext().getString(title).contentEquals(toolbar.getTitle()==null?"":toolbar.getTitle()))failed.add(TransitionReadiness.Condition.TITLE);
        if(catalog){
            android.widget.EditText field=root.findViewById(R.id.hooklab_catalog_search);
            if(field==null||!field.isAttachedToWindow()||!field.isShown()||!field.isEnabled()||field.getWidth()<=0||field.getHeight()<Math.round(48*root.getResources().getDisplayMetrics().density)||field.getText().length()!=0)failed.add(TransitionReadiness.Condition.SEARCH);
            var insets=androidx.core.view.ViewCompat.getRootWindowInsets(root);
            if(insets==null||insets.isVisible(androidx.core.view.WindowInsetsCompat.Type.ime()))failed.add(TransitionReadiness.Condition.IME);
            if(nav==null||!nav.isShown())failed.add(TransitionReadiness.Condition.NAVIGATION);
        }
        return failed;
    }
    /** Use the owned, stable live navigation item and the same single
     * witnessed platform DOWN/UP transport qualified by adaptive journeys.
     * Espresso click can return before a route changes; no retry or repair. */
    private static void navM01(ActivityScenario<MainActivity> s,int destination){
        View root=ready(s,r->{
            var bar=r.<com.google.android.material.navigation.NavigationBarView>findViewById(R.id.hooklab_primary_navigation);
            View item=bar==null?null:bar.findViewById(destination);
            android.graphics.Rect bounds=new android.graphics.Rect();
            return bar!=null&&bar.getSelectedItemId()!=destination&&item!=null
                &&item.getRootView()==r&&item.isAttachedToWindow()&&item.isShown()
                &&item.isEnabled()&&item.isClickable()&&item.getGlobalVisibleRect(bounds);
        });
        final android.view.Window[] window={null};
        s.onActivity(a->{if(a.getWindow().getDecorView()==root)window[0]=a.getWindow();});
        assertNotNull("M01 navigation window changed",window[0]);
        try{
            onView(allOf(withId(R.id.hooklab_primary_navigation),androidx.test.espresso.matcher.ViewMatchers.isDisplayed()))
                .inRoot(withDecorView(is(root))).perform(PrimaryNavigationTap.forCalibration(window[0],root,destination));
        }catch(RuntimeException|AssertionError failure){
            throw new TransitionReadiness.Failure(TransitionReadiness.Operation.CALIBRATION_NAVIGATION,
                java.util.EnumSet.of(TransitionReadiness.Condition.DISPATCH),failure);
        }
    }
    private void timed(Map<String,JSONArray> rows,int i,String op,ActivityScenario<MainActivity> s,Action action,Ready predicate)throws Exception{
        timed(rows,i,op,s,action,predicate,null);
    }
    private void timed(Map<String,JSONArray> rows,int i,String op,ActivityScenario<MainActivity> s,Action action,Ready predicate,long[] searchMarks)throws Exception{
        String key="M01_"+i+"_"+op.replace('-','_').toUpperCase(Locale.ROOT);
        phase=key+"_ACTION";long start=SystemClock.elapsedRealtimeNanos();
        if(searchMarks!=null)searchMarks[0]=start;
        action.run();
        phase=key+"_READY";ready(s,predicate);
        if(searchMarks!=null)searchMarks[5]=SystemClock.elapsedRealtimeNanos();
        phase=key+"_FRAME";frame(s,predicate,TransitionReadiness.Operation.M01_DESTINATION);long end=SystemClock.elapsedRealtimeNanos(),elapsed=end-start;
        if(searchMarks!=null)searchMarks[6]=end;
        assertTrue(elapsed>0);rows.computeIfAbsent(op,k->new JSONArray()).put(elapsed);
    }
    @Test public void m01CandidatePerformance()throws Exception{
        phase="M01_SETUP";
        try{
            guard();PrimaryNavigationReadinessCheck.verify();Context ctx=app();SharedPreferences prefs=ctx.getSharedPreferences("appearance",Context.MODE_PRIVATE);
            Map<String,Object> beforePrefs=snapshot(prefs);PackStore store=new PackStore(new File(ctx.getFilesDir(),"hookpacks").toPath());
            String before=store.state().reviewDigest(),after=null;Map<String,JSONArray> rows=new LinkedHashMap<>();JSONArray searchPhases=new JSONArray();Throwable primary=null;
            try{
                for(int i=1;i<=8;i++){
                    phase="M01_SETUP";SharedPreferences.Editor edit=prefs.edit();for(String k:CATALOG_KEYS)edit.remove(k);assertTrue(edit.commit());
                    try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
                        phase="M01_"+i+"_HOME_READY";ready(s,r->route(r,201,R.string.app_name),r->initialDestination(r,201,R.string.app_name,false));
                        phase="M01_"+i+"_MODULES_ACTION";navM01(s,202);
                        phase="M01_"+i+"_MODULES_READY";ready(s,r->catalog(r,"",false,false),r->initialDestination(r,202,R.string.uxm_modules,true));
                        timed(rows,i,"apps-open",s,()->navM01(s,204),r->apps(r,"",false,false,true,true));
                        // First observed search is retained separately; seven later trials
                        // retain the complete user tap, keyboard, result and frame path.
                        long[] marks=new long[7];final int trial=i;
                        timed(rows,i,"apps-search",s,()->{
                            java.util.concurrent.atomic.AtomicBoolean fullyVisible=new java.util.concurrent.atomic.AtomicBoolean();
                            View root=ready(s,r->{
                                if(!apps(r,"",false,false,true,true))return false;
                                View field=r.findViewById(R.id.hooklab_catalog_search);
                                if(field.hasFocus())return false; // do not measure a pre-focused editor
                                android.graphics.Rect bounds=new android.graphics.Rect();
                                fullyVisible.set(field.getGlobalVisibleRect(bounds)&&bounds.width()==field.getWidth()&&bounds.height()==field.getHeight());
                                return true;
                            },r->appsMissing(r,"",false,false,true,true));marks[1]=SystemClock.elapsedRealtimeNanos();
                            // A real user taps a fully visible field directly; only an
                            // offscreen field needs the existing real scroll-and-tap path.
                            if(fullyVisible.get())onView(withId(R.id.hooklab_catalog_search)).inRoot(withDecorView(is(root))).perform(stableSearchTap(root));
                            else onView(withId(R.id.hooklab_catalog_search)).inRoot(withDecorView(is(root))).perform(scrollTo(),stableSearchTap(root));
                            marks[2]=SystemClock.elapsedRealtimeNanos();
                            phase="M01_"+trial+"_APPS_SEARCH_IME";
                            View editorRoot=ready(s,r->apps(r,"",true,true,true,true),r->appsMissing(r,"",true,true,true,true));marks[3]=SystemClock.elapsedRealtimeNanos();
                            onView(withId(R.id.hooklab_catalog_search)).inRoot(withDecorView(is(editorRoot))).perform(replaceText(CHATGPT));marks[4]=SystemClock.elapsedRealtimeNanos();
                        },r->apps(r,CHATGPT,true,true,true,false),marks);
                        JSONArray parts=new JSONArray();for(int step=1;step<marks.length;step++)parts.put(marks[step]-marks[step-1]);searchPhases.put(parts);
                        timed(rows,i,"apps-empty",s,()->onView(withId(R.id.hooklab_catalog_search)).perform(replaceText(EMPTY)),r->apps(r,EMPTY,true,true,false,false));
                        timed(rows,i,"apps-clear",s,()->{onView(withId(R.id.hooklab_catalog_search)).perform(replaceText(""));closeSoftKeyboard();},r->apps(r,"",false,true,true,true));
                        timed(rows,i,"apps-recreate",s,s::recreate,r->apps(r,"",false,true,true,true));
                        phase="M01_"+i+"_HOME_ACTION";navM01(s,201);phase="M01_"+i+"_HOME_READY";ready(s,r->route(r,201,R.string.app_name),r->initialDestination(r,201,R.string.app_name,false));
                        timed(rows,i,"settings-open",s,()->navM01(s,205),r->route(r,205,R.string.settings)&&r.findViewWithTag("r04:action:"+R.string.r03_theme)!=null);
                        timed(rows,i,"settings-back",s,()->androidx.test.espresso.Espresso.pressBack(),r->route(r,201,R.string.app_name));
                    }
                }
            }catch(Exception|AssertionError|LinkageError failure){primary=failure;throw failure;}
            finally{
                try{restore(prefs,beforePrefs);after=store.state().reviewDigest();assertEquals(before,after);assertNull(((HookLabApp)ctx.getApplicationContext()).currentService());}
                catch(Exception|AssertionError|LinkageError cleanup){if(primary==null)throw cleanup;primary.addSuppressed(cleanup);}
            }
            phase="M01_WRITE";JSONObject samples=new JSONObject();for(var e:rows.entrySet())samples.put(e.getKey(),e.getValue());
            json("m01-candidate-performance.json",new JSONObject().put("source",ctx.getString(R.string.hooklab_build_source)).put("unit","nanoseconds").put("real_activity",true).put("scope","candidate-m01-tasks").put("installed_state_unchanged",true).put("appearance_restored",true).put("before_state_sha256",before).put("after_state_sha256",after).put("samples",samples));
            json("m01-search-phases.json",new JSONObject().put("schema","hooklab.uxm.m01-search-phases.v2").put("source",ctx.getString(R.string.hooklab_build_source)).put("unit","nanoseconds").put("samples",searchPhases));
        }catch(Exception|AssertionError|LinkageError failure){QaFailureEvidence.record(app(),"m01CandidatePerformance",phase,failure);throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}
    }
}
