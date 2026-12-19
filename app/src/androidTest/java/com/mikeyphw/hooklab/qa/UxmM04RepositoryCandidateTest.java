package com.mikeyphw.hooklab.qa;

import android.app.Instrumentation;
import android.content.Context;
import android.os.SystemClock;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import androidx.lifecycle.Lifecycle;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import com.mikeyphw.hooklab.HookLabApp;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.packs.PackManagerActivity;
import com.mikeyphw.hooklab.packs.RepositoryActivity;
import com.mikeyphw.hooklab.packs.distribution.GithubRepository;
import com.mikeyphw.hooklab.runtime.distribution.DistributionIndex;
import com.mikeyphw.hooklab.runtime.pack.HookPack;
import com.mikeyphw.hooklab.runtime.pack.PackStore;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.hamcrest.Matcher;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.action.ViewActions.*;
import static androidx.test.espresso.assertion.ViewAssertions.*;
import static androidx.test.espresso.matcher.ViewMatchers.*;
import static org.hamcrest.Matchers.*;
import static org.junit.Assert.*;

/** Actual predecessor Activities, on a fresh offline API36 hosted emulator only.
 * Never send a credential, publish, select a runtime, or restart a target. */
@RunWith(AndroidJUnit4.class)
@androidx.test.filters.SdkSuppress(minSdkVersion=36,maxSdkVersion=36)
public final class UxmM04RepositoryCandidateTest {
    private static final Instrumentation INS=InstrumentationRegistry.getInstrumentation();
    private static final Context APP=INS.getTargetContext();
    private final JSONObject samples=new JSONObject();
    private final JSONArray sessionRemovalPhases=new JSONArray(),sessionRemovalInternal=new JSONArray();
    private String phase="SETUP";
    private interface Action { void run() throws Exception; }
    private static Matcher<View> button(int id){return allOf(isAssignableFrom(Button.class),withText(id));}
    private static void tap(int id){onView(button(id)).perform(scrollTo(),click());}
    private static void tagged(String tag){onView(withTagValue(is((Object)tag))).perform(scrollTo(),click());}
    private static void dialogEdit(int id,String value){onView(withHint(id)).perform(replaceText(value),closeSoftKeyboard());}
    private static Matcher<View> prompt(int id){return withText(containsString(APP.getString(id)));}
    private static void dialog(int id){
        Matcher<View> control=button(id);
        if(id==android.R.string.cancel)control=allOf(control,withId(android.R.id.button2));
        else if(id==android.R.string.ok)control=allOf(control,withId(android.R.id.button1));
        TransitionActions.clickReady(control,androidx.test.espresso.matcher.RootMatchers.isDialog(),null,TransitionReadiness.Operation.M04_DIALOG);
    }
    private static void edit(int id,String value){onView(withHint(id)).perform(scrollTo(),replaceText(value),closeSoftKeyboard());}
    private static void absent(Matcher<View> target){onView(target).check(doesNotExist());}
    private static void waitReady(Matcher<View> target,boolean scroll) throws Exception {
        long end=SystemClock.elapsedRealtime()+15000;
        do{
            INS.waitForIdleSync();
            try{
                if(scroll)onView(target).perform(scrollTo());
                onView(target).check(matches(allOf(isDisplayed(),isEnabled())));return;
            }catch(androidx.test.espresso.NoMatchingViewException|androidx.test.espresso.PerformException|AssertionError e){SystemClock.sleep(100);}
        }while(SystemClock.elapsedRealtime()<end);
        throw new AssertionError("M04 control not ready");
    }
    // Observe the focused, hardware-rendered destination before registering its frame.
    // Do not repeat the measured action or accept a detached/background window.
    private static void focusedFrame(java.util.concurrent.Callable<View> resolve) throws Exception {
        long end=SystemClock.elapsedRealtime()+30000;
        View previous=null;
        CountDownLatch latch=new CountDownLatch(1);
        View committedRoot=null;
        do {
            INS.waitForIdleSync();
            View root=resolve.call();
            final View last=previous;
            final boolean[] observed={false},registered={false};
            INS.runOnMainSync(()->{
                if(root==null||!root.isAttachedToWindow()||!root.hasWindowFocus()||!root.isHardwareAccelerated()
                        ||root.getWidth()<=0||root.getHeight()<=0||!root.getViewTreeObserver().isAlive())return;
                observed[0]=true;
                if(root!=last)return;
                root.getViewTreeObserver().registerFrameCommitCallback(latch::countDown);
                root.invalidate();root.postInvalidateOnAnimation();registered[0]=true;
            });
            if(registered[0]){committedRoot=root;break;}
            previous=observed[0]?root:null;
            SystemClock.sleep(observed[0]?16:100);
        }while(SystemClock.elapsedRealtime()<end);
        assertNotNull("M04 focused hardware destination did not settle",committedRoot);
        assertTrue("M04 native frame not committed",latch.await(10,TimeUnit.SECONDS));
        INS.waitForIdleSync();
        View root=committedRoot;
        INS.runOnMainSync(()->assertTrue("M04 committed destination lost focus",root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated()));
    }
    // Used only by the derived predecessor fullViewportWitness, never production or visual admission.
    static void viewportFrame(ActivityScenario<com.mikeyphw.hooklab.ui.MainActivity> scenario) throws Exception {
        focusedFrame(()->{
            AtomicReference<View> ref=new AtomicReference<>();
            scenario.onActivity(a->ref.set(a.getWindow().getDecorView()));
            return ref.get();
        });
    }
    private static void committed(Matcher<View> target,boolean scroll) throws Exception {
        // Resolve the exact destination and register its frame in the same main-thread
        // observation. Avoid a separate scroll/idle/check sequence for visible controls.
        long end=SystemClock.elapsedRealtime()+30000;
        View previous=null,committedRoot=null;
        CountDownLatch latch=new CountDownLatch(1);
        do{
            AtomicReference<View> found=new AtomicReference<>();
            AtomicReference<View> registered=new AtomicReference<>();
            final View last=previous;
            try{
                onView(target).check((v,e)->{
                    if(e!=null)throw e;
                    View root=v.getRootView();
                    if(!v.isAttachedToWindow()||!v.isShown()||!v.isEnabled()||!root.hasWindowFocus()||!root.isHardwareAccelerated()||root.getWidth()<=0||root.getHeight()<=0||!root.getViewTreeObserver().isAlive())return;
                    if(!isDisplayed().matches(v)||(scroll&&!isDisplayingAtLeast(90).matches(v))){
                        if(scroll)v.requestRectangleOnScreen(new android.graphics.Rect(0,0,v.getWidth(),v.getHeight()),true);
                        return;
                    }
                    found.set(v);
                    if(v!=last)return;
                    root.getViewTreeObserver().registerFrameCommitCallback(latch::countDown);
                    root.invalidate();root.postInvalidateOnAnimation();registered.set(root);
                });
            }catch(androidx.test.espresso.NoMatchingViewException|androidx.test.espresso.NoActivityResumedException ignored){/* destination pending */}
            if(registered.get()!=null){committedRoot=registered.get();break;}
            previous=found.get();SystemClock.sleep(previous==null?50:16);
        }while(SystemClock.elapsedRealtime()<end);
        assertNotNull("M04 focused hardware destination did not settle",committedRoot);
        assertTrue("M04 native frame not committed",latch.await(10,TimeUnit.SECONDS));
        INS.waitForIdleSync();View root=committedRoot;
        INS.runOnMainSync(()->assertTrue("M04 committed destination lost focus",root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated()));
    }
    // Espresso click requires 90% visibility. isDisplayed() alone permits a
    // clipped tab while the horizontal strip is still settling after render.
    // Wait outside the measured action; never replay that action after failure.
    private static void waitAboutTab(Matcher<View> target) throws Exception {
        long end=SystemClock.elapsedRealtime()+15000;
        View previous=null;
        android.graphics.Rect previousBounds=null;
        do{
            INS.waitForIdleSync();
            try{
                onView(target).perform(scrollTo());
                AtomicReference<View> found=new AtomicReference<>();
                AtomicReference<android.graphics.Rect> geometry=new AtomicReference<>();
                onView(target).check((v,e)->{
                    if(e!=null)throw e;
                    android.graphics.Rect r=new android.graphics.Rect();
                    if(v.isAttachedToWindow()&&v.hasWindowFocus()&&v.isEnabled()
                            &&v.getWidth()>0&&v.getHeight()>0&&isDisplayingAtLeast(90).matches(v)
                            &&v.getGlobalVisibleRect(r)){
                        found.set(v);geometry.set(r);
                    }
                });
                View current=found.get();android.graphics.Rect bounds=geometry.get();
                if(current!=null&&current==previous&&bounds.equals(previousBounds))return;
                previous=current;previousBounds=bounds;
            }catch(androidx.test.espresso.NoMatchingViewException|androidx.test.espresso.PerformException|AssertionError e){
                previous=null;previousBounds=null;
            }
            SystemClock.sleep(100);
        }while(SystemClock.elapsedRealtime()<end);
        throw new AssertionError("M04 About tab not stably clickable");
    }
    private void measure(String name,Action action,Matcher<View> ready,boolean scroll) throws Exception {
        phase="MEASURE_"+name.toUpperCase(java.util.Locale.ROOT).replace('-','_');
        long start=SystemClock.elapsedRealtimeNanos();action.run();committed(ready,scroll);
        long duration=SystemClock.elapsedRealtimeNanos()-start;assertTrue(duration>0);
        append(name,duration);
    }
    private static Object read(RepositoryActivity a,String name){
        try{var f=RepositoryActivity.class.getDeclaredField(name);f.setAccessible(true);return f.get(a);}
        catch(ReflectiveOperationException e){throw new AssertionError("M04 predecessor witness drift",e);}
    }
    private static char[] credential(ActivityScenario<RepositoryActivity> scenario){
        AtomicReference<char[]> result=new AtomicReference<>();scenario.onActivity(a->result.set((char[])read(a,"credential")));return result.get();
    }
    private static void cleared(char[] value){assertNotNull(value);for(char c:value)assertEquals(0,(int)c);}
    private static byte[] input(Path dir,String name,int max)throws Exception{
        Path p=dir.resolve(name);assertTrue(Files.isRegularFile(p,java.nio.file.LinkOption.NOFOLLOW_LINKS));assertTrue(Files.size(p)>0&&Files.size(p)<=max);return Files.readAllBytes(p);
    }
    private static Path writeCache(Path cache,byte[] key,byte[] bytes)throws Exception{
        assertTrue(!Files.exists(cache));Files.createDirectory(cache);
        String name=HookPack.digest((DistributionIndex.OFFICIAL+"\n"+HookPack.signerFingerprint(key)).getBytes(StandardCharsets.US_ASCII))+".index";
        Path path=cache.resolve(name);try(var out=Files.newOutputStream(path,java.nio.file.StandardOpenOption.CREATE_NEW)){out.write("1\n\n".getBytes(StandardCharsets.US_ASCII));out.write(bytes);}return path;
    }
    private static void unchanged(PackStore store,String digest)throws Exception{
        assertEquals(digest,store.state().reviewDigest());assertFalse(store.state().modes().containsValue("pack"));
        assertNull(((HookLabApp)APP.getApplicationContext()).currentService());
    }
    private void review(String operation,int control,int prompt,PackStore store,String before)throws Exception{
        measure(operation,()->tap(control),prompt(prompt),false);dialog(android.R.string.cancel);
        absent(prompt(prompt));unchanged(store,before);
    }
    private void repository(PackStore store,String before,String fingerprint)throws Exception{
        String cached=APP.getString(R.string.mod04_offline,DistributionIndex.OFFICIAL,1L,fingerprint);
        String row=APP.getString(R.string.mod04_module,"chatgpt","1.2.0","-");
        String absentRow=APP.getString(R.string.mod04_module,"obtainx","-","-");
        long start=SystemClock.elapsedRealtimeNanos();phase="MEASURE_REPOSITORY_OPEN";
        try(ActivityScenario<RepositoryActivity> scenario=ActivityScenario.launch(RepositoryActivity.class)){
            committed(withText(cached),true);committed(withText(row),true);
            append("repository-open",SystemClock.elapsedRealtimeNanos()-start);
            scenario.onActivity(a->assertTrue((a.getWindow().getAttributes().flags&android.view.WindowManager.LayoutParams.FLAG_SECURE)!=0));
            measure("search-filter",()->edit(R.string.mod04_search,"chatgpt"),withText(row),true);absent(withText(absentRow));
            measure("search-clear",()->edit(R.string.mod04_search,""),withText(absentRow),true);
            tagged("uxm04:updates");committed(withText(R.string.uxm04_no_updates),true);absent(withText(row));tagged("uxm04:all");committed(withText(row),true);
            // New dialog navigation is included in the measured set/remove journeys.
            measure("session-set",()->{tagged("uxm04:session");scenario.onActivity(a->{EditText token=(EditText)read(a,"token");assertFalse(token.isSaveEnabled());assertEquals(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS,token.getImportantForAutofill());var d=(androidx.appcompat.app.AlertDialog)read(a,"reviewDialog");assertTrue((d.getWindow().getAttributes().flags&android.view.WindowManager.LayoutParams.FLAG_SECURE)!=0);});dialogEdit(R.string.mod04_token,"github_pat_"+"a".repeat(30));dialog(R.string.mod04_token_set);},withText(R.string.mod04_token_set_done),true);
            char[] value=credential(scenario);assertNotNull(value);
            phase="MEASURE_SESSION_REMOVE";
            long removalStart=SystemClock.elapsedRealtimeNanos();
            TransitionActions.scrollClickReady(withTagValue(is((Object)"uxm04:session")),null,null,TransitionReadiness.Operation.M04_DIALOG);long opened=SystemClock.elapsedRealtimeNanos();
            onView(withHint(R.string.mod04_token)).check(matches(withText("")));long checked=SystemClock.elapsedRealtimeNanos();
            dialog(R.string.mod04_token_remove);long dispatched=SystemClock.elapsedRealtimeNanos();
            committed(withText(R.string.mod04_token_removed),true);long ended=SystemClock.elapsedRealtimeNanos();
            append("session-remove",ended-removalStart);
            sessionRemovalPhases.put(new JSONArray().put(opened-removalStart).put(checked-opened).put(dispatched-checked).put(ended-dispatched));
            // Snapshot numeric app-side observations after stopping the full journey.
            // A delayed frame callback is reported absent, never fabricated or retried.
            scenario.onActivity(a->{
                long[] trace=(long[])read(a,"sessionTiming");assertNotNull(trace);assertEquals(7,trace.length);
                JSONArray internal=new JSONArray();for(long stamp:trace)internal.put(stamp>=removalStart&&stamp<=ended?stamp-removalStart:JSONObject.NULL);
                sessionRemovalInternal.put(internal);
            });
            cleared(value);assertNull(credential(scenario));
            tagged("uxm04:session");dialogEdit(R.string.mod04_token,"github_pat_"+"c".repeat(30));dialog(android.R.string.cancel);assertNull(credential(scenario));
            tagged("uxm04:session");dialogEdit(R.string.mod04_token,"github_pat_"+"b".repeat(30));dialog(R.string.mod04_token_set);waitReady(withText(R.string.mod04_token_set_done),true);
            char[] stop=credential(scenario);assertNotNull(stop);scenario.moveToState(Lifecycle.State.CREATED);cleared(stop);
            scenario.moveToState(Lifecycle.State.RESUMED);committed(withText(cached),true);assertNull(credential(scenario));tagged("uxm04:session");onView(withHint(R.string.mod04_token)).check(matches(withText("")));dialog(android.R.string.cancel);
            measure("source-review",()->{tagged("uxm04:source");dialog(R.string.mod04_select_repository);},withText(APP.getString(R.string.mod04_repo_review,DistributionIndex.OFFICIAL)),false);
            dialog(android.R.string.cancel);unchanged(store,before);
            measure("offline-refresh",()->tap(R.string.mod04_refresh),withText(APP.getString(R.string.mod04_refused,"NETWORK_UNAVAILABLE")),true);committed(withText(row),true);
            measure("testing-channel",()->tap(R.string.mod04_testing),withText(R.string.mod04_testing_caution),true);absent(withText(row));
            measure("stable-cache",()->tap(R.string.mod04_stable),withText(cached),true);committed(withText(row),true);
            measure("pin-review",()->tap(R.string.mod04_pin),withText("chatgpt"),false);dialog(android.R.string.cancel);unchanged(store,before);
            tap(R.string.mod04_pin);
            measure("pin-confirm",()->dialog(android.R.string.ok),withText(APP.getString(R.string.mod04_module,"chatgpt","1.2.0","1.2.0")),true);
            assertEquals("1.2.0",store.state().pins().get("chatgpt"));tap(R.string.mod04_unpin);
            measure("unpin-confirm",()->dialog(android.R.string.ok),withText(row),true);unchanged(store,before);
            // Catalog review is read-only, outside the recorded performance samples.
            phase="SEP08_SIGNED_CATALOG_REVIEW";
            tap(R.string.uxm04_version_history);
            onView(withText(allOf(containsString(fingerprint),containsString("com.openai.chatgpt"),
                    containsString(APP.getString(R.string.sep08_scope)))))
                    .inRoot(androidx.test.espresso.matcher.RootMatchers.isDialog()).check(matches(isDisplayed()));
            dialog(android.R.string.ok);unchanged(store,before);

        }
    }
    private void workspace(PackStore store,String before,String old,String next,String fingerprint)throws Exception{
        try(ActivityScenario<PackManagerActivity> s=ActivityScenario.launch(PackManagerActivity.moduleIntent(APP,"chatgpt"))){
            Matcher<View> about=withTagValue(is((Object)"uxm02:tab:3"));waitAboutTab(about);
            String current=APP.getString(R.string.mod03_selected_version,"1.2.0")+" · personal";
            String previous=APP.getString(R.string.mod03_selected_version,"1.1.0")+" · personal";
            measure("about-open",()->onView(about).perform(scrollTo(),click()),currentArchive(current),true);
            phase="VERSION_HISTORY_REVIEW";tap(R.string.uxm04_version_history);onView(withText(allOf(containsString(next),containsString(old)))).inRoot(androidx.test.espresso.matcher.RootMatchers.isDialog()).check(matches(isDisplayed()));phase="VERSION_HISTORY_CANCEL";dialog(android.R.string.cancel);unchanged(store,before);
            measure("rollback-review",()->{tap(R.string.uxm04_version_history);dialog(R.string.pack_rollback);},prompt(R.string.pack_rollback_prompt),false);dialog(android.R.string.cancel);unchanged(store,before);
            tap(R.string.uxm04_version_history);dialog(R.string.pack_rollback);measure("rollback-confirm",()->dialog(android.R.string.ok),currentArchive(previous),true);
            assertEquals(old,store.catalog().current.get("chatgpt").archiveSha256);
            tap(R.string.uxm04_version_history);dialog(R.string.pack_rollback);measure("rollback-restore",()->dialog(android.R.string.ok),currentArchive(current),true);
            assertEquals(next,store.catalog().current.get("chatgpt").archiveSha256);unchanged(store,before);
            measure("publisher-revoke-review",()->{tap(R.string.uxm04_publisher_signature);onView(withText(containsString(fingerprint))).check(matches(isDisplayed()));dialog(R.string.pack_revoke);},prompt(R.string.pack_revoke_prompt),false);dialog(android.R.string.cancel);unchanged(store,before);
            // ChatGPT has two independent hook selectors. Measure a named first selector,
            // without invoking the remote action or assuming a framework binding.
            // Scroll each candidate into view via the explicit action bound to its button.
            // Use a deterministic first matching instance within the vertical workspace.
            Matcher<View> first=new org.hamcrest.TypeSafeMatcher<View>(){
                @Override public void describeTo(org.hamcrest.Description d){d.appendText("first signed runtime selection control");}
                @Override protected boolean matchesSafely(View v){if(!button(R.string.pack_select).matches(v))return false;
                    View root=v.getRootView();return firstSelection(root)==v;}
            };
            measure("selection-review",()->onView(first).perform(scrollTo(),click()),prompt(R.string.pack_select_prompt),false);
            dialog(android.R.string.cancel);unchanged(store,before);
            review("publication-review",R.string.pack_publish,R.string.pack_publish_prompt,store,before);
            review("safe-mode-review",R.string.pack_safe,R.string.pack_safe_prompt,store,before);
            s.onActivity(a->assertFalse(a.isFinishing()));
        }
    }
    private static Matcher<View> currentArchive(String text){
        return new org.hamcrest.TypeSafeMatcher<View>(){
            @Override public void describeTo(org.hamcrest.Description d){d.appendText("selected archive following current heading");}
            @Override protected boolean matchesSafely(View v){
                if(!withText(text).matches(v)||!(v.getParent() instanceof android.view.ViewGroup))return false;
                var parent=(android.view.ViewGroup)v.getParent();int i=parent.indexOfChild(v);
                return i>0&&withText(R.string.uxm04_selected).matches(parent.getChildAt(i-1));
            }
        };
    }
    private void cacheNegative(Path path,PackStore store,String before)throws Exception{
        byte[] signed=Files.readAllBytes(path);
        try{
            Files.delete(path);phase="MEASURE_MISSING_CACHE";long start=SystemClock.elapsedRealtimeNanos();
            try(ActivityScenario<RepositoryActivity> scenario=ActivityScenario.launch(RepositoryActivity.class)){
                committed(withText(R.string.mod04_no_index),true);append("missing-cache",SystemClock.elapsedRealtimeNanos()-start);
            }
            Files.write(path,"1\n\n{}".getBytes(StandardCharsets.US_ASCII),java.nio.file.StandardOpenOption.CREATE_NEW);
            phase="MEASURE_INVALID_CACHE";start=SystemClock.elapsedRealtimeNanos();
            try(ActivityScenario<RepositoryActivity> scenario=ActivityScenario.launch(RepositoryActivity.class)){
                committed(withText(APP.getString(R.string.mod04_refused,"VERIFICATION_REFUSED")),true);append("invalid-cache",SystemClock.elapsedRealtimeNanos()-start);
            }
        }finally{Files.write(path,signed,java.nio.file.StandardOpenOption.CREATE,java.nio.file.StandardOpenOption.TRUNCATE_EXISTING);}
        assertArrayEquals(signed,Files.readAllBytes(path));unchanged(store,before);
    }
    private void append(String name,long duration)throws Exception{
        assertTrue(duration>0);JSONArray row=samples.optJSONArray(name);if(row==null){row=new JSONArray();samples.put(name,row);}row.put(duration);
    }
    private static View firstSelection(View v){
        if(button(R.string.pack_select).matches(v))return v;
        if(v instanceof android.view.ViewGroup){var g=(android.view.ViewGroup)v;for(int i=0;i<g.getChildCount();i++){View found=firstSelection(g.getChildAt(i));if(found!=null)return found;}}
        return null;
    }
    @Test public void candidateRepositoryPerformance()throws Exception{
        try{
            UxmPlatformCalibrationTest.guard();Path files=APP.getFilesDir().toPath(),dir=files.resolve("uxm-catalog-fixture");
            PackStore store=new PackStore(files.resolve("hookpacks"));assertNull("fresh hosted store required",store.state().key());
            var appearance=APP.getSharedPreferences("appearance",Context.MODE_PRIVATE);var choices=APP.getSharedPreferences("distribution_choices",Context.MODE_PRIVATE);
            Map<String,?> appearanceBefore=appearance.getAll(),choicesBefore=choices.getAll();assertFalse(choices.getBoolean("foreground_notice",false));
            byte[] key=input(dir,"publisher.der",2048),old=input(dir,"installed.hookpack",HookPack.MAX_ARCHIVE),next=input(dir,"candidate.hookpack",HookPack.MAX_ARCHIVE),encoded=input(dir,"index.json",65536);
            String fp=HookPack.signerFingerprint(key);HookPack.Verified a=HookPack.verify(old,key),b=HookPack.verify(next,key);assertEquals("1.1.0",a.version);assertEquals("1.2.0",b.version);
            var index=DistributionIndex.verify(encoded,key,DistributionIndex.OFFICIAL);assertEquals(1,index.entries.size());assertEquals(b.archiveSha256,index.entries.get(0).sha256);assertEquals(b.archiveSha256,index.entries.get(0).verifyPack(next,key).archiveSha256);
            store.trust(key,fp,"personal");store.installBatch(Map.of(a.archiveSha256,old),store.state().reviewDigest());store.installBatch(Map.of(b.archiveSha256,next),store.state().reviewDigest());
            Path cache=files.resolve("repository-cache");Path cachePath=writeCache(cache,key,encoded);var entry=new GithubRepository.Cache(cache).read(DistributionIndex.OFFICIAL,key);assertNotNull(entry);assertFalse(entry.online);
            String before=store.state().reviewDigest();unchanged(store,before);
            for(int i=0;i<7;i++){repository(store,before,fp);workspace(store,before,a.archiveSha256,b.archiveSha256,fp);cacheNegative(cachePath,store,before);unchanged(store,before);}
            assertEquals(appearanceBefore,appearance.getAll());assertEquals(choicesBefore,choices.getAll());
            UxmPlatformCalibrationTest.json("m04-candidate-repository-performance.json",new JSONObject().put("source",APP.getString(R.string.hooklab_build_source)).put("unit","nanoseconds").put("real_activity",true).put("scope","candidate-m04-offline-disposable").put("before_state_sha256",before).put("after_state_sha256",store.state().reviewDigest()).put("appearance_unchanged",true).put("distribution_choices_unchanged",true).put("credential_cleared_on_stop",true).put("framework_disconnected",true).put("fixture_sha256",new JSONObject().put("publisher.der",HookPack.digest(key)).put("installed.hookpack",HookPack.digest(old)).put("candidate.hookpack",HookPack.digest(next)).put("index.json",HookPack.digest(encoded))).put("samples",samples).put("session_remove_phases",sessionRemovalPhases).put("session_remove_internal",sessionRemovalInternal));
        }catch(Exception|AssertionError|LinkageError e){QaFailureEvidence.record(APP,"candidateRepositoryPerformance",phase,e);throw new AssertionError("CALIBRATION_PHASE_"+phase,e);}
    }
}
