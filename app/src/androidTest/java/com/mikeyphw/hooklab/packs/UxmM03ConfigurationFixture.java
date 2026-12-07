package com.mikeyphw.hooklab.packs;

import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import androidx.test.core.app.ActivityScenario;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.qa.TransitionActions;
import com.mikeyphw.hooklab.qa.TransitionReadiness;
import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import com.mikeyphw.hooklab.sdk.ModuleConfig;
import java.util.concurrent.atomic.AtomicReference;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;
import static org.junit.Assert.*;

/** Production configuration journeys on the isolated API36 emulator, never a physical framework. */
public final class UxmM03ConfigurationFixture {
    private UxmM03ConfigurationFixture(){}
    /** Isolated test transport, using the pinned libxposed service 102 public Binder contract.
     * No root, framework installation, hook activation, real remote storage or release code. */
    private static final class M03Binder extends android.os.Binder {
        private static final String DESCRIPTOR="io.github.libxposed.service.IXposedService";
        private final java.util.Map<String,java.util.HashMap<String,Object>> groups=new java.util.HashMap<>();
        private final String module,group;
        private int writes,attempts;private boolean ignoreWrite;
        M03Binder(String module){
            this.module=module;if(!ChatGptConfig.MODULE.equals(module))throw new IllegalArgumentException("configuration module");group=ChatGptConfig.GROUP;
            attachInterface(null,DESCRIPTOR); // deliberately force the real generated client proxy
            java.util.HashMap<String,Object> safe=new java.util.HashMap<>();safe.put("safe_mode",true);groups.put("hooklab.packs.v1",safe);
        }
        synchronized void remote(com.mikeyphw.hooklab.sdk.ModuleConfig.ProfileDocument<?,?> doc){groups.put(group,M03FixtureState.imported(doc));}
        synchronized int writes(){return writes;}
        synchronized int attempts(){return attempts;}
        synchronized void ignoreWrite(){ignoreWrite=true;}
        synchronized java.util.Map<String,?> state(){return new java.util.HashMap<>(groups.getOrDefault(group,new java.util.HashMap<>()));}
        synchronized String saved(){return (String)state().get(com.mikeyphw.hooklab.sdk.ModuleConfig.CURRENT);}
        synchronized boolean matches(com.mikeyphw.hooklab.sdk.ModuleConfig.ProfileDocument<?,?> expected){
            return expected.canonical().equals(saved())&&expected.digest().equals(state().get("generation"));
        }
        @Override protected synchronized boolean onTransact(int code,android.os.Parcel data,android.os.Parcel reply,int flags)throws android.os.RemoteException{
            if(code==INTERFACE_TRANSACTION){reply.writeString(DESCRIPTOR);return true;}
            data.enforceInterface(DESCRIPTOR);
            // Explicit method ordinals from IXposedService.aidl at upstream 3318940876192e29cf6ab07637e899e22a87ebf0.
            switch(code-FIRST_CALL_TRANSACTION){
                case 1:data.enforceNoDataAvail();reply.writeNoException();reply.writeInt(102);return true;
                case 2:data.enforceNoDataAvail();reply.writeNoException();reply.writeString("Isolated M03 timing fixture");return true;
                case 3:data.enforceNoDataAvail();reply.writeNoException();reply.writeString("0-fixture");return true;
                case 4:data.enforceNoDataAvail();reply.writeNoException();reply.writeLong(0L);return true;
                case 5:data.enforceNoDataAvail();reply.writeNoException();reply.writeLong(2L);return true;
                case 10:data.enforceNoDataAvail();reply.writeNoException();reply.writeStringList(java.util.Collections.emptyList());return true;
                case 20:{String requested=data.readString();data.enforceNoDataAvail();assertNotNull(requested);
                    android.os.Bundle result=new android.os.Bundle();result.putSerializable("map",new java.util.HashMap<>(groups.getOrDefault(requested,new java.util.HashMap<>())));reply.writeNoException();reply.writeTypedObject(result,0);return true;}
                case 21:{String requested=data.readString();android.os.Bundle diff=data.readTypedObject(android.os.Bundle.CREATOR);data.enforceNoDataAvail();assertNotNull(diff);assertFalse(diff.getBoolean("clear"));
                    Object deleted=diff.getSerializable("delete"),put=diff.getSerializable("put");assertTrue(deleted instanceof java.util.Set&&((java.util.Set<?>)deleted).isEmpty());assertTrue(put instanceof java.util.Map);
                    java.util.Map<?,?> values=(java.util.Map<?,?>)put;
                    // WorkspaceHookControls publishes the actual built-in registry generation on connection.
                    // Accept only that exact metadata diff; never count it as a config write or permit other groups.
                    if(com.mikeyphw.hooklab.runtime.BuiltinRegistry.RegistryGeneration.GROUP.equals(requested)){
                        groups.put(requested,M03FixtureState.registryUpdate(com.mikeyphw.hooklab.runtime.BuiltinRegistry.current().generation,values));reply.writeNoException();return true;
                    }
                    assertEquals(group,requested);assertEquals(java.util.Set.of("current","generation","previous"),values.keySet());
                    java.util.HashMap<String,Object> next=new java.util.HashMap<>();for(var e:values.entrySet()){assertTrue(e.getKey() instanceof String&&e.getValue() instanceof String);next.put((String)e.getKey(),e.getValue());}
                    var current=com.mikeyphw.hooklab.sdk.ModuleConfig.parseForModule(module,((String)next.get("current")).getBytes(java.nio.charset.StandardCharsets.UTF_8));
                    assertEquals(current.digest(),next.get("generation"));assertNotNull(next.get("previous"));attempts++;if(!ignoreWrite){groups.put(group,next);writes++;}reply.writeNoException();return true;}
                default:throw new AssertionError("Unexpected synthetic service operation "+code);
            }
        }
    }
    private static void m03Frame(ActivityScenario<PackManagerActivity> scenario)throws Exception{
        var ins=androidx.test.platform.app.InstrumentationRegistry.getInstrumentation();ins.waitForIdleSync();
        java.util.concurrent.CountDownLatch done=new java.util.concurrent.CountDownLatch(1);
        scenario.onActivity(a->{View root=a.getWindow().getDecorView();assertTrue(root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated());assertTrue(root.getViewTreeObserver().isAlive());root.getViewTreeObserver().registerFrameCommitCallback(done::countDown);root.invalidate();root.postInvalidateOnAnimation();});
        assertTrue("Candidate editor frame missing",done.await(10,java.util.concurrent.TimeUnit.SECONDS));ins.waitForIdleSync();
    }
    private static org.hamcrest.Matcher<View> m03Button(int label){return org.hamcrest.Matchers.allOf(androidx.test.espresso.matcher.ViewMatchers.isAssignableFrom(Button.class),androidx.test.espresso.matcher.ViewMatchers.withText(label));}
    private static org.hamcrest.Matcher<View> m03Spinner(int label){return org.hamcrest.Matchers.allOf(androidx.test.espresso.matcher.ViewMatchers.isAssignableFrom(android.widget.Spinner.class),androidx.test.espresso.matcher.ViewMatchers.withContentDescription(label));}
    private static void m03Tap(int label){TransitionActions.scrollClickReady(m03Button(label),null,null,TransitionReadiness.Operation.M03_CONTROL);}
    private static void m03Choose(int label,String option){
        TransitionActions.scrollClickReady(m03Spinner(label),null,null,TransitionReadiness.Operation.M03_CONTROL);
        TransitionActions.popupChoice(option);
    }
    private static void m03Selected(int label,String expected){androidx.test.espresso.Espresso.onView(m03Spinner(label)).check((v,err)->{if(err!=null)throw err;assertEquals(expected,((android.widget.Spinner)v).getSelectedItem());});}
    private static void m03Dialog(int button){m03Dialog(button,0,com.mikeyphw.hooklab.qa.TransitionReadiness.Operation.M03_DIALOG);}
    private static void m03Dialog(int button,int title,com.mikeyphw.hooklab.qa.TransitionReadiness.Operation operation){
        var match=m03Button(button);
        org.hamcrest.Matcher<View> expected=title==0?null:androidx.test.espresso.matcher.ViewMatchers.hasDescendant(androidx.test.espresso.matcher.ViewMatchers.withText(title));
        com.mikeyphw.hooklab.qa.TransitionActions.clickReady(match,androidx.test.espresso.matcher.RootMatchers.isDialog(),expected,operation);
    }
    private static void latestReview(boolean adopt){
        m03Dialog(R.string.uxm03_reload_latest,R.string.uxm03_conflict,com.mikeyphw.hooklab.qa.TransitionReadiness.Operation.M03_CONFLICT_RELOAD);
        m03Dialog(R.string.uxm03_use_latest,R.string.uxm03_latest,com.mikeyphw.hooklab.qa.TransitionReadiness.Operation.M03_LATEST_USE);
        m03Dialog(adopt?android.R.string.ok:android.R.string.cancel,R.string.uxm03_use_latest,adopt?com.mikeyphw.hooklab.qa.TransitionReadiness.Operation.M03_USE_CONFIRM:com.mikeyphw.hooklab.qa.TransitionReadiness.Operation.M03_USE_CANCEL);
    }
    private static long m03Sample(java.util.Map<String,org.json.JSONArray> samples,String key,long start){long elapsed=android.os.SystemClock.elapsedRealtimeNanos()-start;assertTrue(elapsed>0);samples.computeIfAbsent(key,k->new org.json.JSONArray()).put(elapsed);return elapsed;}
    private static View m03Find(View view,int label,boolean spinner){
        if(spinner&&view instanceof android.widget.Spinner&&view.getResources().getText(label).toString().contentEquals(view.getContentDescription()==null?"":view.getContentDescription()))return view;
        if(!spinner&&view instanceof Button&&view.getResources().getText(label).toString().contentEquals(((Button)view).getText()))return view;
        if(view instanceof ViewGroup){ViewGroup parent=(ViewGroup)view;for(int i=0;i<parent.getChildCount();i++){View found=m03Find(parent.getChildAt(i),label,spinner);if(found!=null)return found;}}
        return null;
    }
    private static View m03Ready(ActivityScenario<PackManagerActivity> scenario,int label,boolean spinner,View previous)throws Exception{
        var ins=androidx.test.platform.app.InstrumentationRegistry.getInstrumentation();View stable=null;
        for(int i=0;i<100;i++){
            ins.waitForIdleSync();AtomicReference<View> observed=new AtomicReference<>();scenario.onActivity(a->{View root=a.getWindow().getDecorView();View v=m03Find(root,label,spinner);if(root.hasWindowFocus()&&v!=null&&v.isAttachedToWindow()&&v.isShown()&&v.isEnabled()&&v!=previous)observed.set(v);});
            View ready=observed.get();if(ready!=null&&ready==stable){m03Frame(scenario);return ready;}stable=ready;android.os.SystemClock.sleep(100);
        }throw new AssertionError("Candidate configuration control not ready: "+label);
    }

    private static android.content.Context context(){return androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().getTargetContext();}
    private static ConfigurationDraftStore store(){return new ConfigurationDraftStore(context().getFilesDir().toPath().resolve("configuration-drafts"));}
    private static ModuleConfig.ProfileDocument<?,?> base(String module){return ChatGptConfig.defaults();}
    private static ModuleConfig.ProfileDocument<?,?> edit(String module){return ChatGptConfig.defaults().put("quiet",new ChatGptConfig.Options(false,false,1200)).choose("quiet");}
    private static ModuleConfig.ProfileDocument<?,?> remote(String module){return ChatGptConfig.defaults().put("default",new ChatGptConfig.Options(true,true,2000));}
    private static final class Connection implements AutoCloseable {
        final M03Binder fixture; final com.mikeyphw.hooklab.HookLabApp app;final io.github.libxposed.service.XposedService service;
        Connection(String module){var ctx=context();app=(com.mikeyphw.hooklab.HookLabApp)ctx.getApplicationContext();assertEquals(36,android.os.Build.VERSION.SDK_INT);assertTrue(android.os.Build.HARDWARE.contains("ranchu")||android.os.Build.HARDWARE.contains("goldfish"));assertTrue((app.getApplicationInfo().flags&android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)!=0);assertNull(app.currentService());fixture=new M03Binder(module);android.os.Bundle args=new android.os.Bundle();args.putBinder("binder",fixture);assertNotNull(ctx.getContentResolver().call(android.net.Uri.parse("content://"+ctx.getPackageName()+".XposedService"),"SendBinder",null,args));service=app.currentService();assertNotNull(service);assertEquals("Isolated M03 timing fixture",service.getFrameworkName());}
        public void close(){if(app.currentService()==service)app.onServiceDied(service);assertNull(app.currentService());}
    }
    private static void tap(int label){m03Tap(label);}
    private static void dialogControl(String name){TransitionActions.scrollClickReady(org.hamcrest.Matchers.allOf(androidx.test.espresso.matcher.ViewMatchers.isAssignableFrom(Button.class),androidx.test.espresso.matcher.ViewMatchers.withText(name),androidx.test.espresso.matcher.ViewMatchers.withEffectiveVisibility(androidx.test.espresso.matcher.ViewMatchers.Visibility.VISIBLE)),androidx.test.espresso.matcher.RootMatchers.isDialog(),null,TransitionReadiness.Operation.M03_CONTROL);}
    private static void manage(){m03Tap(R.string.uxm03_manage_profiles);}
    private static void create(ActivityScenario<PackManagerActivity> s)throws Exception{manage();androidx.test.espresso.Espresso.onView(androidx.test.espresso.matcher.ViewMatchers.withHint(R.string.mod03_profile_hint)).inRoot(androidx.test.espresso.matcher.RootMatchers.isDialog()).perform(androidx.test.espresso.action.ViewActions.scrollTo(),androidx.test.espresso.action.ViewActions.replaceText("quiet"),androidx.test.espresso.action.ViewActions.closeSoftKeyboard());dialogControl(context().getString(R.string.mod03_new_profile));m03Frame(s);m03Selected(R.string.mod03_edit_profile,"quiet");}
    private static void activate(ActivityScenario<PackManagerActivity> s)throws Exception{manage();dialogControl(context().getString(R.string.uxm03_activate_profile,"quiet"));m03Dialog(android.R.string.ok);m03Frame(s);}
    private static void override(ActivityScenario<PackManagerActivity> s,String module,String name)throws Exception{
        manage();int label=R.string.mod03_chatgpt_app_override;
        var dialog=androidx.test.espresso.matcher.RootMatchers.isDialog();
        var title=androidx.test.espresso.matcher.ViewMatchers.hasDescendant(androidx.test.espresso.matcher.ViewMatchers.withText(R.string.uxm03_manage_profiles));
        View spinner=TransitionActions.scrollClickReady(m03Spinner(label),dialog,title,TransitionReadiness.Operation.M03_CONTROL);
        TransitionActions.popupChoice(name);
        // The accepted override must not replace its management window/spinner.
        var chosen=new org.hamcrest.TypeSafeMatcher<View>(){
            @Override public void describeTo(org.hamcrest.Description d){d.appendText("same management spinner with accepted selection");}
            @Override protected boolean matchesSafely(View v){return v==spinner&&v instanceof android.widget.Spinner&&name.equals(((android.widget.Spinner)v).getSelectedItem());}
        };
        TransitionActions.clickReady(m03Button(android.R.string.ok),dialog,org.hamcrest.Matchers.allOf(title,androidx.test.espresso.matcher.ViewMatchers.hasDescendant(chosen)),TransitionReadiness.Operation.M03_DIALOG);
        m03Frame(s);
    }
    private static void remove(ActivityScenario<PackManagerActivity> s)throws Exception{manage();dialogControl(context().getString(R.string.uxm03_remove_named,"quiet"));m03Dialog(android.R.string.ok);m03Dialog(android.R.string.ok);m03Frame(s);m03Selected(R.string.mod03_edit_profile,"default");}
    private static void assertDraft(String module,ModuleConfig.ProfileDocument<?,?> expected)throws Exception{var d=store().read(module);assertNotNull(d);assertEquals(expected.canonical(),d.document.canonical());}
    private static void open(ActivityScenario<PackManagerActivity> s)throws Exception{m03Ready(s,R.string.uxm03_manage_profiles,false,null);}
    public static void measure(String module,Map<String,JSONArray> samples)throws Exception{
        assertNull(store().read(module));try(Connection c=new Connection(module);ActivityScenario<PackManagerActivity> s=ActivityScenario.launch(PackManagerActivity.moduleIntent(context(),module))){
            open(s);ModuleConfig.ProfileDocument<?,?> original=base(module),created=ChatGptConfig.defaults().put("quiet",ChatGptConfig.defaultsOptions());
            long management=android.os.SystemClock.elapsedRealtimeNanos(),start=management;create(s);assertDraft(module,created);m03Sample(samples,module+"-profile-create",start);
            start=android.os.SystemClock.elapsedRealtimeNanos();activate(s);assertDraft(module,created.choose("quiet"));m03Sample(samples,module+"-profile-activate",start);
            start=android.os.SystemClock.elapsedRealtimeNanos();override(s,module,"quiet");assertDraft(module,created.choose("quiet").override("quiet"));m03Sample(samples,module+"-override-set",start);
            start=android.os.SystemClock.elapsedRealtimeNanos();override(s,module,context().getString(R.string.mod03_inherit_profile));assertDraft(module,created.choose("quiet"));m03Sample(samples,module+"-override-inherit",start);
            start=android.os.SystemClock.elapsedRealtimeNanos();remove(s);assertDraft(module,original);m03Sample(samples,module+"-profile-remove",start);m03Sample(samples,module+"-profile-management",management);assertEquals(0,c.fixture.writes());
            create(s);activate(s);s.recreate();open(s);m03Selected(R.string.mod03_edit_profile,"quiet");assertDraft(module,created.choose("quiet"));tap(R.string.uxm03_review);m03Dialog(android.R.string.cancel);assertEquals(0,c.fixture.writes());assertDraft(module,created.choose("quiet"));
            View old=m03Ready(s,R.string.uxm03_manage_profiles,false,null);start=android.os.SystemClock.elapsedRealtimeNanos();tap(R.string.uxm03_review);androidx.test.espresso.Espresso.onView(androidx.test.espresso.matcher.ViewMatchers.withText(R.string.mod03_config_review)).inRoot(androidx.test.espresso.matcher.RootMatchers.isDialog()).check(androidx.test.espresso.assertion.ViewAssertions.matches(androidx.test.espresso.matcher.ViewMatchers.isDisplayed()));m03Sample(samples,module+"-review-dispatch",start);m03Dialog(R.string.uxm03_confirm_save);
            for(int i=0;i<100&&(!c.fixture.matches(created.choose("quiet"))||store().read(module)!=null);i++)android.os.SystemClock.sleep(100);
            assertTrue(c.fixture.matches(created.choose("quiet")));assertEquals(original.canonical(),c.fixture.state().get("previous"));assertEquals(1,c.fixture.writes());assertNull(store().read(module));m03Ready(s,R.string.uxm03_manage_profiles,false,old);m03Selected(R.string.mod03_edit_profile,"quiet");m03Sample(samples,module+"-configuration-review-and-save",start);
        }
    }
    public static void conflict(String module,Map<String,JSONArray> samples)throws Exception{
        for(boolean keep:new boolean[]{true,false}){
            assertNull(store().read(module));try(Connection c=new Connection(module)){
                ConfigurationSession session=new ConfigurationSession(store(),module);session.stage(null,new FrameworkPackRemote(c.app).configuration(module).observation(),edit(module),"quiet");c.fixture.remote(remote(module));
                try(ActivityScenario<PackManagerActivity> s=ActivityScenario.launch(PackManagerActivity.moduleIntent(context(),module))){
                    m03Ready(s,R.string.uxm03_reload_latest,false,null);long start=android.os.SystemClock.elapsedRealtimeNanos();tap(R.string.uxm03_reload_latest);m03Dialog(keep?R.string.uxm03_keep_draft:R.string.uxm03_reload_latest);
                    if(keep){m03Ready(s,R.string.uxm03_review,false,null);assertFalse(session.read().conflicts(remote(module),null));}else{androidx.test.espresso.Espresso.onView(androidx.test.espresso.matcher.ViewMatchers.withText(R.string.uxm03_latest)).inRoot(androidx.test.espresso.matcher.RootMatchers.isDialog()).check(androidx.test.espresso.assertion.ViewAssertions.matches(androidx.test.espresso.matcher.ViewMatchers.isDisplayed()));m03Dialog(android.R.string.ok);m03Ready(s,R.string.uxm03_reload_latest,false,null);assertTrue(session.read().conflicts(remote(module),null));}
                    assertDraft(module,edit(module));assertEquals(0,c.fixture.writes());m03Sample(samples,module+"-configuration-conflict-resolution-"+(keep?"keep":"reload"),start);tap(R.string.uxm03_discard);m03Dialog(android.R.string.ok);open(s);assertNull(session.read());
                }
            }
        }
    }
    private static void workspaceTab(int index,int label){
        var target=org.hamcrest.Matchers.allOf(m03Button(label),androidx.test.espresso.matcher.ViewMatchers.withTagValue(org.hamcrest.Matchers.is((Object)("uxm02:tab:"+index))));
        TransitionActions.scrollClickReady(target,null,null,TransitionReadiness.Operation.M03_TAB);
        String selected=context().getString(label)+" · "+context().getString(R.string.mod03_selected);
        androidx.test.espresso.Espresso.onView(org.hamcrest.Matchers.allOf(androidx.test.espresso.matcher.ViewMatchers.withTagValue(org.hamcrest.Matchers.is((Object)("uxm02:tab:"+index))),androidx.test.espresso.matcher.ViewMatchers.withText(selected))).check(androidx.test.espresso.assertion.ViewAssertions.matches(androidx.test.espresso.matcher.ViewMatchers.isSelected()));
        androidx.test.espresso.Espresso.onView(org.hamcrest.Matchers.allOf(androidx.test.espresso.matcher.ViewMatchers.withTagValue(org.hamcrest.Matchers.is((Object)("uxm02:heading:"+index))),androidx.test.espresso.matcher.ViewMatchers.withText(label))).check(androidx.test.espresso.assertion.ViewAssertions.matches(androidx.test.espresso.matcher.ViewMatchers.isDisplayed()));
    }
    /** Real workspace navigation, service loss, and typed reset/undo reviews. */
    public static void lifecycle(String module)throws Exception{
        assertNull(store().read(module));try(Connection c=new Connection(module)){
            ConfigurationSession session=new ConfigurationSession(store(),module);
            try(ActivityScenario<PackManagerActivity> s=ActivityScenario.launch(PackManagerActivity.moduleIntent(context(),module))){
                open(s);create(s);activate(s);var expected=session.read();assertNotNull(expected);assertTrue(expected.dirty());
                workspaceTab(0,R.string.mod03_overview);
                m03Frame(s);assertDraft(module,expected.document);
                workspaceTab(1,R.string.mod03_configure);
                open(s);m03Selected(R.string.mod03_edit_profile,"quiet");assertDraft(module,expected.document);
                c.app.onServiceDied(c.service);s.recreate();
                // Offline controls retain the typed draft but cannot write.
                androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().waitForIdleSync();
                assertDraft(module,expected.document);assertEquals(0,c.fixture.attempts());
                c.app.onServiceBind(c.service);open(s);m03Selected(R.string.mod03_edit_profile,"quiet");assertDraft(module,expected.document);
                tap(R.string.uxm03_review);m03Dialog(R.string.uxm03_confirm_save);open(s);
                assertNull(session.read());assertTrue(c.fixture.matches(expected.document));assertEquals(1,c.fixture.writes());
                m03Tap(R.string.mod03_config_reset);m03Dialog(android.R.string.cancel);assertDraft(module,base(module));assertEquals(1,c.fixture.writes());
                tap(R.string.uxm03_discard);m03Dialog(android.R.string.ok);open(s);assertNull(session.read());
                m03Tap(R.string.mod03_config_undo);m03Dialog(R.string.uxm03_confirm_save);open(s);
                assertTrue(c.fixture.matches(base(module)));assertNull(session.read());assertEquals(2,c.fixture.writes());
                // A rejected non-content SAF result cannot replace the current document or send a write.
                s.onActivity(a->a.onActivityResult(104,android.app.Activity.RESULT_OK,new android.content.Intent().setData(android.net.Uri.parse("file:///not-a-permitted-config.json"))));
                open(s);assertNull(session.read());assertEquals(2,c.fixture.writes());
            }
        }
    }
    /** Choosing the observed server frame is separate from viewing it and from writing it. */
    public static void useLatest(String module)throws Exception{
        assertNull(store().read(module));try(Connection c=new Connection(module)){
            ConfigurationSession session=new ConfigurationSession(store(),module);session.stage(null,new FrameworkPackRemote(c.app).configuration(module).observation(),edit(module),"quiet");c.fixture.remote(remote(module));
            try(ActivityScenario<PackManagerActivity> s=ActivityScenario.launch(PackManagerActivity.moduleIntent(context(),module))){
                m03Ready(s,R.string.uxm03_reload_latest,false,null);tap(R.string.uxm03_reload_latest);latestReview(false);
                m03Ready(s,R.string.uxm03_reload_latest,false,null);assertDraft(module,edit(module));assertEquals(0,c.fixture.writes());
                tap(R.string.uxm03_reload_latest);latestReview(true);open(s);
                assertNull(session.read());assertTrue(c.fixture.matches(remote(module)));assertEquals(0,c.fixture.attempts());
            }
        }
    }
    /** An ACK without server readback cannot clear or replay a local revision. */
    public static void failedReadback(String module)throws Exception{
        assertNull(store().read(module));try(Connection c=new Connection(module)){
            ConfigurationSession session=new ConfigurationSession(store(),module);session.stage(null,new FrameworkPackRemote(c.app).configuration(module).observation(),edit(module),"quiet");c.fixture.ignoreWrite();
            try(ActivityScenario<PackManagerActivity> s=ActivityScenario.launch(PackManagerActivity.moduleIntent(context(),module))){
                open(s);tap(R.string.uxm03_review);m03Dialog(R.string.uxm03_confirm_save);m03Ready(s,R.string.uxm03_reload_latest,false,null);
                assertTrue(session.read().pending());assertEquals(1,c.fixture.attempts());assertEquals(0,c.fixture.writes());assertDraft(module,edit(module));
                s.recreate();m03Ready(s,R.string.uxm03_reload_latest,false,null);assertEquals(1,c.fixture.attempts());assertTrue(session.read().pending());
                tap(R.string.uxm03_reload_latest);m03Dialog(R.string.uxm03_keep_draft);m03Ready(s,R.string.uxm03_review,false,null);assertFalse(session.read().pending());assertEquals(1,c.fixture.attempts());
                tap(R.string.uxm03_discard);m03Dialog(android.R.string.ok);open(s);assertNull(session.read());assertEquals(0,c.fixture.writes());
            }
        }
    }
    public static JSONObject stage(String module,String nonce)throws Exception{
        assertNull(store().read(module));try(Connection c=new Connection(module)){var session=new ConfigurationSession(store(),module);var d=session.stage(null,new FrameworkPackRemote(c.app).configuration(module).observation(),edit(module),"quiet");try(ActivityScenario<PackManagerActivity> s=ActivityScenario.launch(PackManagerActivity.moduleIntent(context(),module))){open(s);m03Selected(R.string.mod03_edit_profile,"quiet");assertDraft(module,edit(module));assertEquals(0,c.fixture.writes());return new JSONObject().put("module",module).put("nonce",nonce).put("document_sha256",d.document.digest()).put("editing",d.editing).put("pid",android.os.Process.myPid()).put("revision",d.revision);}}
    }
    public static JSONObject restore(String module,String nonce,int previousPid,String revision)throws Exception{
        assertNotEquals(previousPid,android.os.Process.myPid());try(Connection c=new Connection(module)){long start=android.os.SystemClock.elapsedRealtimeNanos();try(ActivityScenario<PackManagerActivity> s=ActivityScenario.launch(PackManagerActivity.moduleIntent(context(),module))){open(s);m03Selected(R.string.mod03_edit_profile,"quiet");var d=store().read(module);assertNotNull(d);assertEquals(revision,d.revision);assertDraft(module,edit(module));assertEquals(0,c.fixture.writes());long elapsed=android.os.SystemClock.elapsedRealtimeNanos()-start;tap(R.string.uxm03_discard);m03Dialog(android.R.string.ok);open(s);assertNull(store().read(module));return new JSONObject().put("module",module).put("nonce",nonce).put("document_sha256",d.document.digest()).put("editing",d.editing).put("previous_pid",previousPid).put("restored_pid",android.os.Process.myPid()).put("revision",d.revision).put("nanoseconds",elapsed);}}
    }
}
