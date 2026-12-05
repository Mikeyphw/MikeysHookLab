    /** Isolated test transport, using the pinned libxposed service 102 public Binder contract.
     * No root, framework installation, hook activation, real remote storage or release code. */
    private static final class M03Binder extends android.os.Binder {
        private static final String DESCRIPTOR="io.github.libxposed.service.IXposedService";
        private final java.util.Map<String,java.util.HashMap<String,Object>> groups=new java.util.HashMap<>();
        private final String module,group;
        private int writes;
        M03Binder(String module){
            this.module=module;group="chatgpt".equals(module)?ChatGptConfig.GROUP:com.mikeyphw.hooklab.sdk.ModuleConfig.GROUP;
            attachInterface(null,DESCRIPTOR); // deliberately force the real generated client proxy
            java.util.HashMap<String,Object> safe=new java.util.HashMap<>();safe.put("safe_mode",true);groups.put("hooklab.packs.v1",safe);
        }
        synchronized int writes(){return writes;}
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
                case 21:{String requested=data.readString();android.os.Bundle diff=data.readTypedObject(android.os.Bundle.CREATOR);data.enforceNoDataAvail();assertEquals(group,requested);assertNotNull(diff);assertFalse(diff.getBoolean("clear"));
                    Object deleted=diff.getSerializable("delete"),put=diff.getSerializable("put");assertTrue(deleted instanceof java.util.Set&&((java.util.Set<?>)deleted).isEmpty());assertTrue(put instanceof java.util.Map);
                    java.util.Map<?,?> values=(java.util.Map<?,?>)put;assertEquals(java.util.Set.of("current","generation","previous"),values.keySet());
                    java.util.HashMap<String,Object> next=new java.util.HashMap<>();for(var e:values.entrySet()){assertTrue(e.getKey() instanceof String&&e.getValue() instanceof String);next.put((String)e.getKey(),e.getValue());}
                    var current=com.mikeyphw.hooklab.sdk.ModuleConfig.parseForModule(module,((String)next.get("current")).getBytes(java.nio.charset.StandardCharsets.UTF_8));
                    assertEquals(current.digest(),next.get("generation"));assertNotNull(next.get("previous"));groups.put(group,next);writes++;reply.writeNoException();return true;}
                default:throw new AssertionError("Unexpected synthetic service operation "+code);
            }
        }
    }
    private static void m03Frame(ActivityScenario<PackManagerActivity> scenario)throws Exception{
        var ins=androidx.test.platform.app.InstrumentationRegistry.getInstrumentation();ins.waitForIdleSync();
        java.util.concurrent.CountDownLatch done=new java.util.concurrent.CountDownLatch(1);
        scenario.onActivity(a->{View root=a.getWindow().getDecorView();assertTrue(root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated());assertTrue(root.getViewTreeObserver().isAlive());root.getViewTreeObserver().registerFrameCommitCallback(done::countDown);root.invalidate();root.postInvalidateOnAnimation();});
        assertTrue("Legacy editor frame missing",done.await(10,java.util.concurrent.TimeUnit.SECONDS));ins.waitForIdleSync();
    }
    private static org.hamcrest.Matcher<View> m03Button(int label){return org.hamcrest.Matchers.allOf(androidx.test.espresso.matcher.ViewMatchers.isAssignableFrom(Button.class),androidx.test.espresso.matcher.ViewMatchers.withText(label));}
    private static org.hamcrest.Matcher<View> m03Spinner(int label){return org.hamcrest.Matchers.allOf(androidx.test.espresso.matcher.ViewMatchers.isAssignableFrom(android.widget.Spinner.class),androidx.test.espresso.matcher.ViewMatchers.withContentDescription(label));}
    private static void m03Tap(int label){androidx.test.espresso.Espresso.onView(m03Button(label)).perform(androidx.test.espresso.action.ViewActions.scrollTo(),androidx.test.espresso.action.ViewActions.click());}
    private static void m03Choose(int label,String option){
        androidx.test.espresso.Espresso.onView(m03Spinner(label)).perform(androidx.test.espresso.action.ViewActions.scrollTo(),androidx.test.espresso.action.ViewActions.click());
        androidx.test.espresso.Espresso.onData(org.hamcrest.Matchers.is((Object)option)).perform(androidx.test.espresso.action.ViewActions.click());
    }
    private static void m03Selected(int label,String expected){androidx.test.espresso.Espresso.onView(m03Spinner(label)).check((v,err)->{if(err!=null)throw err;assertEquals(expected,((android.widget.Spinner)v).getSelectedItem());});}
    private static void m03Dialog(int button){androidx.test.espresso.Espresso.onView(androidx.test.espresso.matcher.ViewMatchers.withText(button)).inRoot(androidx.test.espresso.matcher.RootMatchers.isDialog()).perform(androidx.test.espresso.action.ViewActions.click());}
    private static long m03Sample(java.util.Map<String,org.json.JSONArray> samples,String key,long start){long elapsed=android.os.SystemClock.elapsedRealtimeNanos()-start;assertTrue(elapsed>0);samples.computeIfAbsent(key,k->new org.json.JSONArray()).put(elapsed);return elapsed;}
    private static void m03Create(ActivityScenario<PackManagerActivity> scenario)throws Exception{
        m03Tap(R.string.mod03_new_profile);
        androidx.test.espresso.Espresso.onView(androidx.test.espresso.matcher.ViewMatchers.withHint(R.string.mod03_profile_hint)).inRoot(androidx.test.espresso.matcher.RootMatchers.isDialog()).perform(androidx.test.espresso.action.ViewActions.replaceText("quiet"),androidx.test.espresso.action.ViewActions.closeSoftKeyboard());
        m03Dialog(android.R.string.ok);m03Frame(scenario);m03Selected(R.string.mod03_edit_profile,"quiet");
    }
    private static View m03Find(View view,int label,boolean spinner){
        if(spinner&&view instanceof android.widget.Spinner&&view.getResources().getText(label).toString().contentEquals(view.getContentDescription()==null?"":view.getContentDescription()))return view;
        if(!spinner&&view instanceof Button&&view.getResources().getText(label).toString().contentEquals(((Button)view).getText()))return view;
        if(view instanceof ViewGroup){ViewGroup parent=(ViewGroup)view;for(int i=0;i<parent.getChildCount();i++){View found=m03Find(parent.getChildAt(i),label,spinner);if(found!=null)return found;}}
        return null;
    }
    private static View m03Ready(ActivityScenario<PackManagerActivity> scenario,int label,boolean spinner,View previous)throws Exception{
        var ins=androidx.test.platform.app.InstrumentationRegistry.getInstrumentation();View stable=null;
        for(int i=0;i<100;i++){
            ins.waitForIdleSync();AtomicReference<View> observed=new AtomicReference<>();scenario.onActivity(a->{View root=a.getWindow().getDecorView();View v=m03Find(root,label,spinner);if(root.hasWindowFocus()&&v!=null&&v.isAttachedToWindow()&&v.isEnabled()&&v!=previous)observed.set(v);});
            View ready=observed.get();if(ready!=null&&ready==stable){m03Frame(scenario);return ready;}stable=ready;android.os.SystemClock.sleep(100);
        }throw new AssertionError("Legacy configuration control not ready: "+label);
    }
    public static void m03Measure(String module,java.util.Map<String,org.json.JSONArray> samples)throws Exception{
        var context=androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().getTargetContext();
        var app=(com.mikeyphw.hooklab.HookLabApp)context.getApplicationContext();
        assertEquals(36,android.os.Build.VERSION.SDK_INT);assertTrue(android.os.Build.HARDWARE.contains("ranchu")||android.os.Build.HARDWARE.contains("goldfish"));assertTrue((app.getApplicationInfo().flags&android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)!=0);assertNull(app.currentService());
        M03Binder fixture=new M03Binder(module);android.os.Bundle args=new android.os.Bundle();args.putBinder("binder",fixture);
        var uri=android.net.Uri.parse("content://"+context.getPackageName()+".XposedService");
        io.github.libxposed.service.XposedService service=null;
        try{
            assertNotNull(context.getContentResolver().call(uri,"SendBinder",null,args));service=app.currentService();assertNotNull(service);assertEquals("Isolated M03 timing fixture",service.getFrameworkName());
            try(ActivityScenario<PackManagerActivity> scenario=ActivityScenario.launch(PackManagerActivity.moduleIntent(context,module))){
                m03Ready(scenario,R.string.mod03_configure,false,null);m03Tap(R.string.mod03_configure);m03Ready(scenario,R.string.mod03_save_profile,false,null);
                String inherit=context.getString(R.string.mod03_inherit_profile);int override="chatgpt".equals(module)?R.string.mod03_chatgpt_app_override:R.string.mod03_app_override;
                long management=android.os.SystemClock.elapsedRealtimeNanos();long start=management;
                m03Create(scenario);m03Sample(samples,module+"-profile-create",start);
                start=android.os.SystemClock.elapsedRealtimeNanos();m03Choose(R.string.mod03_active_profile,"quiet");m03Frame(scenario);m03Selected(R.string.mod03_active_profile,"quiet");m03Sample(samples,module+"-profile-activate",start);
                start=android.os.SystemClock.elapsedRealtimeNanos();m03Choose(override,"quiet");m03Frame(scenario);m03Selected(override,"quiet");m03Sample(samples,module+"-override-set",start);
                start=android.os.SystemClock.elapsedRealtimeNanos();m03Choose(override,inherit);m03Frame(scenario);m03Selected(override,inherit);m03Sample(samples,module+"-override-inherit",start);
                start=android.os.SystemClock.elapsedRealtimeNanos();m03Tap(R.string.mod03_remove_profile);m03Dialog(android.R.string.ok);m03Frame(scenario);m03Selected(R.string.mod03_edit_profile,"default");m03Selected(R.string.mod03_active_profile,"default");m03Sample(samples,module+"-profile-remove",start);m03Sample(samples,module+"-profile-management",management);
                assertEquals(0,fixture.writes());assertTrue(fixture.state().isEmpty());
                m03Create(scenario);m03Choose(R.string.mod03_active_profile,"quiet");m03Frame(scenario);
                // Real review dialog cancellation must not dispatch a write.
                m03Tap(R.string.mod03_save_profile);m03Dialog(android.R.string.cancel);m03Frame(scenario);assertEquals(0,fixture.writes());
                com.mikeyphw.hooklab.sdk.ModuleConfig.ProfileDocument<?,?> base,expected;
                if("chatgpt".equals(module)){var d=ChatGptConfig.defaults();base=d;expected=d.put("quiet",d.profiles().get("default")).choose("quiet");}
                else{var d=com.mikeyphw.hooklab.sdk.ModuleConfig.defaults();base=d;expected=d.put("quiet",d.profiles().get("default")).choose("quiet");}
                View original=m03Ready(scenario,R.string.mod03_active_profile,true,null);
                start=android.os.SystemClock.elapsedRealtimeNanos();m03Tap(R.string.mod03_save_profile);
                androidx.test.espresso.Espresso.onView(androidx.test.espresso.matcher.ViewMatchers.withText(R.string.mod03_config_review)).inRoot(androidx.test.espresso.matcher.RootMatchers.isDialog()).check(androidx.test.espresso.assertion.ViewAssertions.matches(androidx.test.espresso.matcher.ViewMatchers.isDisplayed()));
                m03Sample(samples,module+"-review-dispatch",start);m03Dialog(android.R.string.ok);
                for(int i=0;i<100&&!fixture.matches(expected);i++)android.os.SystemClock.sleep(100);
                assertTrue("Synthetic server readback mismatch",fixture.matches(expected));assertEquals(base.canonical(),fixture.state().get("previous"));assertEquals(1,fixture.writes());m03Ready(scenario,R.string.mod03_active_profile,true,original);m03Selected(R.string.mod03_active_profile,"quiet");m03Sample(samples,module+"-configuration-review-and-save",start);
            }
        }finally{if(service!=null&&app.currentService()==service)app.onServiceDied(service);assertNull(app.currentService());}
    }
    /** Neutral preimplementation reference, never a production route or native admission. */
    private static com.mikeyphw.hooklab.sdk.ModuleConfig.ProfileDocument<?,?> m03Default(String module){
        if("chatgpt".equals(module))return ChatGptConfig.defaults();if("wordmaster".equals(module))return com.mikeyphw.hooklab.sdk.ModuleConfig.defaults();throw new IllegalArgumentException("module");
    }
    private static com.mikeyphw.hooklab.sdk.ModuleConfig.ProfileDocument<?,?> m03Edited(String module){
        if("chatgpt".equals(module)){var b=ChatGptConfig.defaults();return b.put("quiet",new ChatGptConfig.Options(false,false,1200)).choose("quiet");}
        var b=com.mikeyphw.hooklab.sdk.ModuleConfig.defaults();return b.put("quiet",new com.mikeyphw.hooklab.sdk.ModuleConfig.Filter(true,80,"warm")).choose("quiet");
    }
    private static com.mikeyphw.hooklab.sdk.ModuleConfig.ProfileDocument<?,?> m03Remote(String module){
        if("chatgpt".equals(module)){var b=ChatGptConfig.defaults();return b.put("default",new ChatGptConfig.Options(true,true,2000));}
        var b=com.mikeyphw.hooklab.sdk.ModuleConfig.defaults();return b.put("default",new com.mikeyphw.hooklab.sdk.ModuleConfig.Filter(true,100,"neutral"));
    }
    private static android.util.AtomicFile m03ReferenceFile(android.content.Context ctx){
        return new android.util.AtomicFile(new java.io.File(ctx.getFilesDir(),"m03-neutral-reference-draft"));
    }
    private static void m03ReferenceWrite(android.content.Context ctx,String nonce,String module,com.mikeyphw.hooklab.sdk.ModuleConfig.ProfileDocument<?,?> doc,String profile,int pid)throws Exception{
        assertTrue(nonce.matches("[A-Za-z0-9_-]{1,96}"));assertEquals(module,doc.module());assertTrue(doc.profiles().containsKey(profile));
        org.json.JSONObject record=new org.json.JSONObject().put("schema","hooklab.m03.neutral-reference.v1").put("nonce",nonce).put("module",module).put("document",doc.canonical()).put("editing",profile).put("pid",pid);
        android.util.AtomicFile file=m03ReferenceFile(ctx);java.io.FileOutputStream out=file.startWrite();try{out.write(record.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));file.finishWrite(out);}catch(Exception|AssertionError failure){file.failWrite(out);throw failure;}
    }
    private static org.json.JSONObject m03ReferenceRead(android.content.Context ctx)throws Exception{
        android.util.AtomicFile file=m03ReferenceFile(ctx);byte[] raw=file.readFully();assertTrue(raw.length>0&&raw.length<=3*com.mikeyphw.hooklab.sdk.ModuleConfig.MAX_BYTES);return new org.json.JSONObject(new String(raw,java.nio.charset.StandardCharsets.UTF_8));
    }
    public static org.json.JSONObject m03ReferenceStage(String module,String nonce)throws Exception{
        var ctx=androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().getTargetContext();assertNull(((com.mikeyphw.hooklab.HookLabApp)ctx.getApplicationContext()).currentService());
        assertFalse(m03ReferenceFile(ctx).getBaseFile().exists());m03ReferenceWrite(ctx,nonce,module,m03Edited(module),"quiet",android.os.Process.myPid());
        return new org.json.JSONObject().put("module",module).put("nonce",nonce).put("pid",android.os.Process.myPid()).put("document_sha256",m03Edited(module).digest()).put("editing","quiet").put("reference_only",true);
    }
    public static org.json.JSONObject m03ReferenceRestore(String module,String nonce)throws Exception{
        var ctx=androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().getTargetContext();assertNull(((com.mikeyphw.hooklab.HookLabApp)ctx.getApplicationContext()).currentService());
        long start=android.os.SystemClock.elapsedRealtimeNanos();org.json.JSONObject record=m03ReferenceRead(ctx);assertEquals("hooklab.m03.neutral-reference.v1",record.getString("schema"));assertEquals(nonce,record.getString("nonce"));assertEquals(module,record.getString("module"));int before=record.getInt("pid"),after=android.os.Process.myPid();assertTrue(before>0&&after>0&&before!=after);
        var restored=com.mikeyphw.hooklab.sdk.ModuleConfig.parseForModule(module,record.getString("document").getBytes(java.nio.charset.StandardCharsets.UTF_8));assertEquals(m03Edited(module).canonical(),restored.canonical());assertEquals("quiet",record.getString("editing"));
        try(ActivityScenario<PackManagerActivity> scenario=ActivityScenario.launch(PackManagerActivity.moduleIntent(ctx,module))){
            m03Ready(scenario,R.string.mod03_configure,false,null);m03Tap(R.string.mod03_configure);
            AtomicReference<ProfileEditor<?,?>> editor=new AtomicReference<>();AtomicReference<android.widget.ScrollView> mounted=new AtomicReference<>();
            scenario.onActivity(a->{ProfileEditor<?,?> p="chatgpt".equals(module)?new ChatGptUiProvider(a,ChatGptConfig.defaults(),d->{throw new AssertionError("Reference must not save");}):new WordMasterUiProvider(a,com.mikeyphw.hooklab.sdk.ModuleConfig.defaults(),d->{throw new AssertionError("Reference must not save");});
                p.restore(restored,"quiet");android.widget.ScrollView scroll=new android.widget.ScrollView(a);scroll.setFillViewport(true);scroll.setBackgroundColor(com.mikeyphw.hooklab.ui.FlatUi.canvas(a));scroll.addView(p.create());((ViewGroup)a.findViewById(android.R.id.content)).addView(scroll,new ViewGroup.LayoutParams(-1,-1));p.resume();editor.set(p);mounted.set(scroll);});
            try{m03Ready(scenario,R.string.mod03_edit_profile,true,null);m03Selected(R.string.mod03_edit_profile,"quiet");scenario.onActivity(a->{assertEquals(restored.canonical(),editor.get().draft().canonical());assertEquals("quiet",editor.get().profile());});long elapsed=android.os.SystemClock.elapsedRealtimeNanos()-start;assertTrue(elapsed>0);
                return new org.json.JSONObject().put("module",module).put("nonce",nonce).put("previous_pid",before).put("restored_pid",after).put("document_sha256",restored.digest()).put("editing","quiet").put("nanoseconds",elapsed).put("reference_only",true);
            }finally{scenario.onActivity(a->{editor.get().pause();editor.get().destroy();((ViewGroup)mounted.get().getParent()).removeView(mounted.get());});}
        }finally{m03ReferenceFile(ctx).delete();assertFalse(m03ReferenceFile(ctx).getBaseFile().exists());assertNull(((com.mikeyphw.hooklab.HookLabApp)ctx.getApplicationContext()).currentService());}
    }
    public static void m03ReferenceConflict(String module,java.util.Map<String,org.json.JSONArray> samples)throws Exception{
        var ctx=androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().getTargetContext();assertNull(((com.mikeyphw.hooklab.HookLabApp)ctx.getApplicationContext()).currentService());
        var local=m03Edited(module);var current=m03Remote(module);var base=m03Default(module);assertFalse(base.canonical().equals(current.canonical()));assertFalse(local.canonical().equals(current.canonical()));
        for(boolean keep:new boolean[]{true,false})try(ActivityScenario<PackManagerActivity> scenario=ActivityScenario.launch(PackManagerActivity.moduleIntent(ctx,module))){
            m03Ready(scenario,R.string.mod03_configure,false,null);AtomicReference<android.widget.LinearLayout> overlay=new AtomicReference<>();AtomicReference<android.widget.TextView> result=new AtomicReference<>();AtomicReference<com.mikeyphw.hooklab.sdk.ModuleConfig.ProfileDocument<?,?>> selected=new AtomicReference<>();AtomicReference<com.mikeyphw.hooklab.sdk.ModuleConfig.ProfileDocument<?,?>> rebased=new AtomicReference<>();
            scenario.onActivity(a->{android.widget.LinearLayout panel=new android.widget.LinearLayout(a);panel.setOrientation(android.widget.LinearLayout.VERTICAL);panel.setPadding(32,32,32,32);panel.setBackgroundColor(com.mikeyphw.hooklab.ui.FlatUi.canvas(a));android.widget.TextView state=new android.widget.TextView(a);state.setText("Configuration changed elsewhere");panel.addView(state);com.google.android.material.button.MaterialButton button=new com.google.android.material.button.MaterialButton(a);button.setText("Review configuration conflict");button.setMinHeight(96);panel.addView(button);button.setOnClickListener(v->new com.google.android.material.dialog.MaterialAlertDialogBuilder(a).setTitle("Configuration changed elsewhere").setMessage("Your draft is retained. Review the latest saved values before resolving the conflict.").setNegativeButton("Keep draft",(d,w)->{selected.set(local);rebased.set(base);state.setText("Draft retained");}).setPositiveButton("Reload latest",(d,w)->{selected.set(local);rebased.set(current);state.setText("Latest values shown; draft retained");}).show());((ViewGroup)a.findViewById(android.R.id.content)).addView(panel,new ViewGroup.LayoutParams(-1,-1));overlay.set(panel);result.set(state);});
            try{m03Frame(scenario);long start=android.os.SystemClock.elapsedRealtimeNanos();androidx.test.espresso.Espresso.onView(androidx.test.espresso.matcher.ViewMatchers.withText("Review configuration conflict")).perform(androidx.test.espresso.action.ViewActions.click());androidx.test.espresso.Espresso.onView(androidx.test.espresso.matcher.ViewMatchers.withText(keep?"Keep draft":"Reload latest")).inRoot(androidx.test.espresso.matcher.RootMatchers.isDialog()).perform(androidx.test.espresso.action.ViewActions.click());m03Frame(scenario);scenario.onActivity(a->{assertEquals(local.canonical(),selected.get().canonical());assertEquals((keep?base:current).canonical(),rebased.get().canonical());assertEquals(keep?"Draft retained":"Latest values shown; draft retained",result.get().getText().toString());});m03Sample(samples,module+"-configuration-conflict-resolution-"+(keep?"keep":"reload"),start);}
            finally{scenario.onActivity(a->((ViewGroup)overlay.get().getParent()).removeView(overlay.get()));}
        }
    }
