    // UX-M02 predecessor probe. Only instrumentation; no production route mutation.
    private static View m02Workspace(String module,int tab){
        var ins=InstrumentationRegistry.getInstrumentation();View previous=null;
        String label=app().getString(tab), selected=label+" · "+app().getString(R.string.mod03_selected);
        for(int i=0;i<75;i++){
            ins.waitForIdleSync();final View[] observed={null};ins.runOnMainSync(()->{
                for(android.app.Activity activity:androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(androidx.test.runner.lifecycle.Stage.RESUMED)){
                    if(!(activity instanceof PackManagerActivity)||!module.equals(activity.getIntent().getStringExtra("module_id")))continue;
                    View root=activity.getWindow().getDecorView();
                    if(root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated()&&workspaceControl(root,selected,true)&&workspaceControl(root,label,false))observed[0]=root;
                }
            });
            if(observed[0]!=null&&observed[0]==previous)return observed[0];previous=observed[0];SystemClock.sleep(observed[0]==null?200:16);
        }
        throw new AssertionError("Legacy workspace destination not ready");
    }
    private static void m02Frame(View root)throws Exception{
        CountDownLatch latch=new CountDownLatch(1);var ins=InstrumentationRegistry.getInstrumentation();
        ins.runOnMainSync(()->{assertTrue(root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated());assertTrue(root.getViewTreeObserver().isAlive());root.getViewTreeObserver().registerFrameCommitCallback(latch::countDown);root.invalidate();root.postInvalidateOnAnimation();});
        assertTrue("Legacy workspace frame missing",latch.await(10,TimeUnit.SECONDS));ins.waitForIdleSync();
    }
    @Test public void m02LegacyActionsPerformance()throws Exception{
        phase="M02_SETUP";
        try{
            guard();Context ctx=app();android.content.SharedPreferences prefs=ctx.getSharedPreferences("appearance",Context.MODE_PRIVATE);
            Map<String,?> original=new LinkedHashMap<>(prefs.getAll());PackStore store=new PackStore(new File(ctx.getFilesDir(),"hookpacks").toPath());
            String before=store.state().reviewDigest();Map<String,JSONArray> data=new LinkedHashMap<>();Throwable primary=null;
            try{
                for(int i=1;i<=3;i++){
                    phase="M02_CATALOG_SETUP";assertTrue(prefs.edit().remove("catalog.view").remove("catalog.search").remove("catalog.scroll").remove("catalog.expanded.group").remove("catalog.expanded.app").remove("catalog.search.collapsed").commit());
                    try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
                        ready(s,r->route(r,201,R.string.app_name));nav(s,202);ready(s,r->catalog(r,"",false,false));
                        var row=withTagValue(is((Object)"r02:open:group.obtainx"));onView(row).perform(scrollTo());frame(s);
                        phase="M02_CATALOG_TO_CONFIGURE";long start=SystemClock.elapsedRealtimeNanos();onView(row).perform(click());
                        ready(s,r->route(r,202,R.string.r02_group_details));
                        onView(androidx.test.espresso.matcher.ViewMatchers.withText(R.string.mod03_module_details)).perform(scrollTo(),click());
                        m02Workspace("obtainx",R.string.mod03_overview);workspaceTab(R.string.mod03_configure);m02Frame(m02Workspace("obtainx",R.string.mod03_configure));
                        data.computeIfAbsent("catalog-row-to-tweaks",k->new JSONArray()).put(SystemClock.elapsedRealtimeNanos()-start);
                        pressBack();ready(s,r->route(r,202,R.string.r02_group_details));
                        String title=com.mikeyphw.hooklab.core.TweakCatalog.entries().stream().filter(e->"neostore.obtainx.manual".equals(e.spec.id)).findFirst().orElseThrow().title;
                        var hook=androidx.test.espresso.matcher.ViewMatchers.withText(title);onView(hook).perform(scrollTo());frame(s);
                        timed(data,i,"hook-detail",s,()->onView(hook).perform(click()),r->route(r,202,R.string.r02_hook_configuration)&&workspaceControl(r,title,false));
                    }
                }
                phase="M02_SCOPE_FIXTURE";com.mikeyphw.hooklab.ui.FrameworkFixtureTest.m02MeasureScope(data);
            }catch(Exception|AssertionError|LinkageError failure){primary=failure;throw failure;}
            finally{
                try{var edit=prefs.edit().clear();for(var e:original.entrySet()){
                    String k=e.getKey();Object v=e.getValue();if(v instanceof String)edit.putString(k,(String)v);else if(v instanceof Boolean)edit.putBoolean(k,(Boolean)v);else if(v instanceof Integer)edit.putInt(k,(Integer)v);else if(v instanceof Long)edit.putLong(k,(Long)v);else if(v instanceof Float)edit.putFloat(k,(Float)v);else if(v instanceof java.util.Set){java.util.Set<String> set=new java.util.HashSet<>();for(Object item:(java.util.Set<?>)v){assertTrue(item instanceof String);set.add((String)item);}edit.putStringSet(k,set);}else throw new AssertionError("Unsupported appearance value");
                }assertTrue(edit.commit());assertEquals(original,prefs.getAll());assertEquals(before,store.state().reviewDigest());guard();}
                catch(Exception|AssertionError|LinkageError cleanup){if(primary==null)throw cleanup;primary.addSuppressed(cleanup);}
            }
            JSONObject samples=new JSONObject();for(var e:data.entrySet())samples.put(e.getKey(),e.getValue());
            json("m02-legacy-actions-performance.json",new JSONObject().put("source",ctx.getString(R.string.hooklab_build_source)).put("unit","nanoseconds").put("real_activity",true).put("scope","legacy-m02-actions").put("synthetic_framework_only",true).put("installed_state_unchanged",true).put("appearance_unchanged",true).put("before_state_sha256",before).put("after_state_sha256",store.state().reviewDigest()).put("samples",samples));
        }catch(Exception|AssertionError|LinkageError failure){throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}
    }
