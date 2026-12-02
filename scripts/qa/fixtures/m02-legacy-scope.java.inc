    private static void m02ScopeFrame(ActivityScenario<MainActivity> s,HookLabApp app,int expected)throws Exception{
        readyText(s,app,expected);var ins=InstrumentationRegistry.getInstrumentation();
        java.util.concurrent.CountDownLatch latch=new java.util.concurrent.CountDownLatch(1);
        s.onActivity(a->{View root=a.getWindow().getDecorView();assertTrue(root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated());assertTrue(root.getViewTreeObserver().isAlive());root.getViewTreeObserver().registerFrameCommitCallback(latch::countDown);root.invalidate();root.postInvalidateOnAnimation();});
        assertTrue("Scope frame commit missing",latch.await(10,java.util.concurrent.TimeUnit.SECONDS));ins.waitForIdleSync();
        readyText(s,app,expected);
    }
    /** Uses only the existing instrumentation fixture port, not a real LSPosed authorization. */
    public static void m02MeasureScope(Map<String,JSONArray> samples)throws Exception{
        HookLabApp app=(HookLabApp)InstrumentationRegistry.getInstrumentation().getTargetContext().getApplicationContext();assertNull(app.currentService());
        FakePort port=new FakePort(app,"m02-timing");FixtureEnvironment env=new FixtureEnvironment(app,port);
        Throwable primary=null;
        try(AutoCloseable lease=UiEnvironmentFactory.installInstrumentationFixture(env)){
            for(int i=1;i<=3;i++){
                Intent intent=new Intent(app,MainActivity.class).setAction("com.mikeyphw.hooklab.action.OPEN_HOOK").putExtra("hook_id",NEO).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                try(ActivityScenario<MainActivity> s=ActivityScenario.launch(intent)){
                    assertTrue(port.scope.isEmpty());assertNull(port.pending.get());int calls=port.scopeCalls.get();
                    m02ScopeFrame(s,app,R.string.scope_add);onView(withText(R.string.scope_add)).perform(scrollTo());
                    long start=android.os.SystemClock.elapsedRealtimeNanos();onView(withText(R.string.scope_add)).perform(click());awaitPending(port);
                    assertTrue(port.scope.isEmpty());port.answer(true);m02ScopeFrame(s,app,R.string.scope_remove);
                    assertEquals(Collections.singleton(PKG),port.scope);assertEquals(calls+1,port.scopeCalls.get());assertNull(port.pending.get());
                    samples.computeIfAbsent("app-scope-grant-confirm",k->new JSONArray()).put(android.os.SystemClock.elapsedRealtimeNanos()-start);
                    onView(withText(R.string.scope_remove)).perform(scrollTo());start=android.os.SystemClock.elapsedRealtimeNanos();
                    onView(withText(R.string.scope_remove)).perform(click());onView(withText(android.R.string.ok)).perform(click());m02ScopeFrame(s,app,R.string.scope_add);
                    assertTrue(port.scope.isEmpty());assertEquals(calls+2,port.scopeCalls.get());assertEquals(0,port.writes.get());assertNull(port.pending.get());
                    samples.computeIfAbsent("app-scope-remove-confirm",k->new JSONArray()).put(android.os.SystemClock.elapsedRealtimeNanos()-start);
                }
            }
        }catch(Exception|AssertionError|LinkageError failure){primary=failure;throw failure;}finally{
            try{assertNull(app.currentService());assertTrue(port.scope.isEmpty());assertNull(port.pending.get());assertEquals(0,port.writes.get());
            assertTrue(port.flags.edit().clear().commit());assertTrue(port.safety.edit().clear().commit());assertTrue(port.registry.edit().clear().commit());}
            catch(Exception|AssertionError|LinkageError cleanup){if(primary==null)throw cleanup;primary.addSuppressed(cleanup);}
        }
    }
