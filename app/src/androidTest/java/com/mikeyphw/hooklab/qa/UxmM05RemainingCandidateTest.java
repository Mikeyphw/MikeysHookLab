package com.mikeyphw.hooklab.qa;

import android.app.Instrumentation;
import android.content.Context;
import android.os.SystemClock;
import android.view.View;
import android.widget.Button;
import androidx.test.core.app.ActivityScenario;
import androidx.test.espresso.ViewInteraction;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import com.mikeyphw.hooklab.HookLabApp;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.mcc.MccManualOperation;
import com.mikeyphw.hooklab.runtime.pack.HookPack;
import com.mikeyphw.hooklab.runtime.pack.PackStore;
import com.mikeyphw.hooklab.ui.MainActivity;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.TreeMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.hamcrest.Matcher;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.Espresso.pressBack;
import static androidx.test.espresso.action.ViewActions.*;
import static androidx.test.espresso.matcher.RootMatchers.isDialog;
import static androidx.test.espresso.matcher.ViewMatchers.*;
import static org.hamcrest.Matchers.*;
import static org.junit.Assert.*;

/** Exact production candidate; disposable offline emulator, no framework/root/Termux write. */
@RunWith(AndroidJUnit4.class)
@androidx.test.filters.SdkSuppress(minSdkVersion=36,maxSdkVersion=36)
public final class UxmM05RemainingCandidateTest {
    private static final Instrumentation INS=InstrumentationRegistry.getInstrumentation();
    private static final Context APP=INS.getTargetContext();
    private static final String FIXTURE="2026-11-23T21:42:08Z HookLabVerbose event=NEO_HOOK_INSTALLED\n"
        +"2026-11-23T21:41:32Z WARN HookLabVerbose event=DROID_TOOLBAR_MISSING\n"
        +"2026-11-23T21:40:15Z token=FIXTURE_SECRET_NOT_DISPLAYABLE\n";
    private final JSONObject samples=new JSONObject();
    private String phase="SETUP";
    private interface Action {void run() throws Exception;}
    private static Matcher<View> tag(int id){return withTagValue(is((Object)("r04:action:"+id)));}
    private static Matcher<View> button(int id){return allOf(isAssignableFrom(Button.class),withText(id));}
    private static void tap(int id){onView(withText(id)).perform(scrollTo(),click());}
    private static void tagged(int id){onView(tag(id)).perform(scrollTo(),click());}
    private static void cancel(){onView(withText(android.R.string.cancel)).inRoot(isDialog()).perform(click());}
    private static ViewInteraction interaction(Matcher<View> target,boolean dialog){
        ViewInteraction result=onView(allOf(target,isDisplayed()));return dialog?result.inRoot(isDialog()):result;
    }
    private static void frame(Matcher<View> target,boolean dialog) throws Exception {
        long deadline=SystemClock.elapsedRealtime()+30000;
        View previous=null,committed=null;
        CountDownLatch latch=new CountDownLatch(1);
        do {
            INS.waitForIdleSync();AtomicReference<View> candidate=new AtomicReference<>();
            try{interaction(target,dialog).check((v,e)->{if(e!=null)throw e;candidate.set(v.getRootView());});}
            catch(androidx.test.espresso.NoMatchingViewException|androidx.test.espresso.NoActivityResumedException e){SystemClock.sleep(100);previous=null;continue;}
            View root=candidate.get(),last=previous;
            final boolean[] flags={false,false};
            INS.runOnMainSync(()->{
                if(root==null||!root.isAttachedToWindow()||!root.hasWindowFocus()||!root.isHardwareAccelerated()||root.getWidth()<=0||root.getHeight()<=0||!root.getViewTreeObserver().isAlive())return;
                flags[0]=true;if(root!=last)return;
                root.getViewTreeObserver().registerFrameCommitCallback(latch::countDown);root.invalidate();root.postInvalidateOnAnimation();flags[1]=true;
            });
            if(flags[1]){committed=root;break;}
            previous=flags[0]?root:null;SystemClock.sleep(flags[0]?16:100);
        }while(SystemClock.elapsedRealtime()<deadline);
        assertNotNull("M05 focused destination not ready",committed);
        assertTrue("M05 frame not committed",latch.await(10,TimeUnit.SECONDS));
        View root=committed;INS.waitForIdleSync();
        INS.runOnMainSync(()->assertTrue(root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated()));
    }
    private void measure(String key,Action action,Matcher<View> ready,boolean dialog)throws Exception{
        phase="MEASURE_"+key.toUpperCase(java.util.Locale.ROOT).replace('-','_');
        long start=SystemClock.elapsedRealtimeNanos();action.run();frame(ready,dialog);
        long duration=SystemClock.elapsedRealtimeNanos()-start;assertTrue(duration>0);
        JSONArray values=samples.optJSONArray(key);if(values==null){values=new JSONArray();samples.put(key,values);}values.put(duration);
    }
    private static JSONObject protectedState(HookLabApp app,PackStore store)throws Exception{
        JSONObject state=new JSONObject();
        for(String name:new String[]{"appearance","distribution_choices","termux_bridge","termux_replay","hooklab.dx02.capture"})
            state.put(name,new JSONObject(new TreeMap<>(APP.getSharedPreferences(name,Context.MODE_PRIVATE).getAll())));
        JSONArray events=new JSONArray();for(var event:app.diagnostics().filtered(null))events.put(event.id());
        state.put("events",events).put("dropped",app.diagnostics().dropped()).put("pack",store.state().reviewDigest());
        var mcc=MccManualOperation.shared().snapshot();state.put("mcc",mcc.stage.name()).put("mcc_generation",mcc.generation);
        assertNull(app.currentService());assertNull(app.capture());assertFalse(app.captureImportRunning());
        assertEquals(MccManualOperation.Stage.IDLE,mcc.stage);assertEquals(0L,mcc.generation);
        return state;
    }
    private static String digest(JSONObject state)throws GeneralSecurityException{return HookPack.digest(state.toString().getBytes(StandardCharsets.UTF_8));}
    private static JSONObject initializedState(JSONObject original)throws Exception{
        // The campaign starts with isolated empty appearance preferences. MainActivity's one-time
        // migration adds exactly these default Modules keys. No other change is authorized.
        JSONObject expected=new JSONObject(original.toString());
        assertEquals(0,original.getJSONObject("appearance").length());
        TreeMap<String,Object> migration=new TreeMap<>();migration.put("uxm.catalog.modules.query","");
        migration.put("uxm.catalog.modules.scroll",0);migration.put("uxm.catalog.v1",true);
        expected.put("appearance",new JSONObject(migration));return expected;
    }
    private static void unchanged(JSONObject expected,JSONObject actual)throws Exception{
        assertEquals(expected.length(),actual.length());
        for(java.util.Iterator<String> keys=expected.keys();keys.hasNext();){String key=keys.next();
            assertTrue("protected state changed: "+key,actual.has(key)&&expected.get(key).toString().equals(actual.get(key).toString()));}
        assertEquals(digest(expected),digest(actual));
    }
    private void diagnostics(ActivityScenario<MainActivity> s,HookLabApp app)throws Exception{
        UxmPlatformCalibrationTest.nav(s,201);
        measure("timeline-open",()->tagged(R.string.ui06_open_diagnostics),withId(R.id.hooklab_diagnostics_import),false);
        measure("import-review",()->onView(withId(R.id.hooklab_diagnostics_import)).perform(scrollTo(),click()),withText(R.string.dx01_choose_source),true);
        onView(withId(R.id.hooklab_import_cancel)).inRoot(isDialog()).perform(scrollTo(),click());frame(withId(R.id.hooklab_diagnostics_import),false);
        AtomicReference<View> filter=new AtomicReference<>(),event=new AtomicReference<>();
        onView(withTagValue(is((Object)"uxm05:filter"))).check((v,e)->{if(e!=null)throw e;filter.set(v);});
        String eventId=app.diagnostics().filtered(null).stream().filter(e->e.code.equals("NEO_HOOK_INSTALLED")).findFirst().orElseThrow().id();
        Matcher<View> eventTag=withTagValue(is((Object)("uxm05:event:"+eventId)));
        onView(eventTag).check((v,e)->{if(e!=null)throw e;event.set(v);});
        measure("filter-open",()->onView(withText(APP.getString(R.string.r01_filter_count,0))).perform(scrollTo(),click()),withText(R.string.r01_filters),true);
        measure("filter-edit",()->onView(withHint(R.string.dx01_filter_search)).inRoot(isDialog()).perform(scrollTo(),replaceText("NEO_HOOK_INSTALLED"),closeSoftKeyboard()),withHint(R.string.dx01_filter_search),true);
        measure("filter-apply",()->onView(button(R.string.r01_apply)).inRoot(isDialog()).perform(scrollTo(),click()),withText(APP.getString(R.string.r01_filter_count,1)),false);
        onView(withTagValue(is((Object)"uxm05:filter"))).check((v,e)->{if(e!=null)throw e;assertSame(filter.get(),v);assertTrue(v.getHeight()>=48*APP.getResources().getDisplayMetrics().density);});
        onView(eventTag).check((v,e)->{if(e!=null)throw e;assertSame(event.get(),v);});
        onView(withText("DROID_TOOLBAR_MISSING")).check(androidx.test.espresso.assertion.ViewAssertions.doesNotExist());
        measure("event-open",()->onView(withText("NEO_HOOK_INSTALLED")).perform(scrollTo(),click()),withText("NEO_HOOK_INSTALLED"),false);
        measure("event-copy-review",()->tap(R.string.dx01_copy_event),withText(R.string.r01_redaction_preview),true);cancel();
        measure("event-export-review",()->tap(R.string.dx01_export_redacted),withText(R.string.r01_redaction_preview),true);cancel();
        pressBack();frame(withText("NEO_HOOK_INSTALLED"),false);
        onView(withText(APP.getString(R.string.r01_filter_count,1))).perform(scrollTo(),click());
        measure("filter-clear",()->onView(button(R.string.r01_clear)).inRoot(isDialog()).perform(scrollTo(),click()),withText(APP.getString(R.string.r01_filter_count,0)),false);
        measure("health-open",()->tap(R.string.r01_health),withText(R.string.dx03_truth),false);
        measure("capture-open",()->tap(R.string.dx02_capture),withId(R.id.hooklab_capture_target),false);
        measure("capture-target-review",()->onView(withId(R.id.hooklab_capture_target)).perform(scrollTo(),click()),withText(R.string.dx02_choose_target),true);cancel();
        assertNull(app.capture());
        tap(R.string.r01_timeline);frame(withId(R.id.hooklab_diagnostics_import),false);pressBack();
    }
    private void settings(ActivityScenario<MainActivity> s)throws Exception{
        measure("settings-open",()->UxmPlatformCalibrationTest.nav(s,205),tag(R.string.r03_theme),false);
        measure("theme-review",()->tagged(R.string.r03_theme),withText(R.string.ui_amoled_theme),true);cancel();
        measure("scope-open",()->tagged(R.string.r03_scope),withText(R.string.ui07_scope_heading),false);pressBack();
        measure("about-open",()->tagged(R.string.about),withText(R.string.ui07_about_identity),false);pressBack();
        measure("help-open",()->tagged(R.string.ui07_open_help),withText(R.string.ui07_help_setup_title),false);
        measure("privacy-open",()->tagged(R.string.r03_privacy),withText(R.string.r03_collection),false);pressBack();
        measure("mcc-open",()->tagged(R.string.ui07_help_mcc_title),withText(R.string.ui07_mcc_inspect),false);
        measure("mcc-write-review",()->tap(R.string.ui07_mcc_write),withText(R.string.ui07_mcc_confirm_title),true);cancel();pressBack();pressBack();
        measure("termux-settings-open",()->tagged(R.string.termux_r05_settings_label),withText(R.string.termux_r05_settings_intro),false);pressBack();
        measure("recovery-open",()->tagged(R.string.pack_title),withText(R.string.pack_intro),false);
        measure("safe-mode-review",()->tap(R.string.pack_safe),withText(R.string.pack_safe_prompt),true);cancel();pressBack();
    }
    @Test public void candidateRemainingPerformance()throws Exception{
        try{
            UxmPlatformCalibrationTest.guard();HookLabApp app=(HookLabApp)APP.getApplicationContext();
            assertNull(app.currentService());assertEquals(0,app.diagnostics().size());
            byte[] fixture=FIXTURE.getBytes(StandardCharsets.UTF_8);
            assertEquals(3,app.diagnostics().importStream(new ByteArrayInputStream(fixture),"LSPOSED_MODULE").accepted);
            PackStore store=new PackStore(APP.getFilesDir().toPath().resolve("hookpacks"));assertNull(store.state().key());
            JSONObject original=protectedState(app,store),initialized=initializedState(original);
            String preinit=digest(original),before=digest(initialized);JSONArray trialStates=new JSONArray();
            for(int i=0;i<7;i++){
                try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
                    phase="STATE_STARTUP";INS.waitForIdleSync();unchanged(initialized,protectedState(app,store));
                    diagnostics(s,app);phase="STATE_AFTER_DIAGNOSTICS";unchanged(initialized,protectedState(app,store));
                    settings(s);phase="STATE_AFTER_SETTINGS";unchanged(initialized,protectedState(app,store));
                }
                phase="STATE_AFTER_CLOSE";INS.waitForIdleSync();JSONObject current=protectedState(app,store);unchanged(initialized,current);trialStates.put(digest(current));
            }
            // The outer acquisition transaction restores the original namespace. The test must
            // not erase evidence of a change; observe the initialized state through the last close.
            phase="STATE_FINAL";JSONObject finished=protectedState(app,store);unchanged(initialized,finished);String after=digest(finished);
            UxmPlatformCalibrationTest.json("m05-candidate-remaining-performance.json",new JSONObject()
                .put("source",APP.getString(R.string.hooklab_build_source)).put("unit","nanoseconds")
                .put("scope","candidate-m05-offline-disposable").put("fixture_sha256",HookPack.digest(fixture))
                .put("before_state_sha256",before).put("after_state_sha256",after)
                .put("preinit_state_sha256",preinit).put("trial_state_sha256",trialStates)
                .put("real_activity",true).put("framework_disconnected",true).put("privileged_actions_cancelled",true).put("samples",samples));
        }catch(Exception|AssertionError|LinkageError failure){QaFailureEvidence.record(APP,"candidateRemainingPerformance",phase,failure);throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}
    }
}
