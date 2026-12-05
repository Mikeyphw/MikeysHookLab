    @Test public void m03LegacyEditorPerformance()throws Exception{
        guard();Context ctx=app();PackStore store=new PackStore(new File(ctx.getFilesDir(),"hookpacks").toPath());
        String before=store.state().reviewDigest();Map<String,?> appearance=new LinkedHashMap<>(ctx.getSharedPreferences("appearance",Context.MODE_PRIVATE).getAll());
        Map<String,JSONArray> data=new LinkedHashMap<>();
        for(String module:new String[]{"chatgpt","wordmaster"})for(int i=0;i<3;i++)com.mikeyphw.hooklab.packs.ChatGptProfileFixture.m03Measure(module,data);
        assertEquals(appearance,ctx.getSharedPreferences("appearance",Context.MODE_PRIVATE).getAll());assertEquals(before,store.state().reviewDigest());guard();
        JSONObject samples=new JSONObject();for(var e:data.entrySet())samples.put(e.getKey(),e.getValue());
        json("m03-legacy-editor-performance.json",new JSONObject().put("source",ctx.getString(R.string.hooklab_build_source)).put("unit","nanoseconds").put("real_activity",true).put("scope","legacy-m03-synthetic-service").put("synthetic_framework_only",true).put("independent_fixture_server_readback",true).put("cancel_no_write",true).put("installed_state_unchanged",true).put("appearance_unchanged",true).put("before_state_sha256",before).put("after_state_sha256",store.state().reviewDigest()).put("samples",samples));
    }
    @Test public void m03ReferenceConflictPerformance()throws Exception{
        guard();Context ctx=app();PackStore store=new PackStore(new File(ctx.getFilesDir(),"hookpacks").toPath());String before=store.state().reviewDigest();Map<String,JSONArray> samples=new LinkedHashMap<>();
        for(String module:new String[]{"chatgpt","wordmaster"})for(int i=0;i<3;i++)com.mikeyphw.hooklab.packs.ChatGptProfileFixture.m03ReferenceConflict(module,samples);
        assertEquals(before,store.state().reviewDigest());guard();JSONObject rows=new JSONObject();for(var e:samples.entrySet())rows.put(e.getKey(),e.getValue());
        json("m03-reference-conflict.json",new JSONObject().put("source",ctx.getString(R.string.hooklab_build_source)).put("reference_only",true).put("unit","nanoseconds").put("before_state_sha256",before).put("after_state_sha256",store.state().reviewDigest()).put("samples",rows));
    }
    @Test public void m03ReferenceDraftStage()throws Exception{
        guard();Context ctx=app();PackStore store=new PackStore(new File(ctx.getFilesDir(),"hookpacks").toPath());String before=store.state().reviewDigest();var args=androidx.test.platform.app.InstrumentationRegistry.getArguments();JSONObject row=com.mikeyphw.hooklab.packs.ChatGptProfileFixture.m03ReferenceStage(args.getString("m03_module"),args.getString("m03_nonce"));assertEquals(before,store.state().reviewDigest());guard();json("m03-reference-stage.json",row.put("source",ctx.getString(R.string.hooklab_build_source)).put("before_state_sha256",before).put("after_state_sha256",store.state().reviewDigest()));
    }
    @Test public void m03ReferenceDraftRestore()throws Exception{
        guard();Context ctx=app();PackStore store=new PackStore(new File(ctx.getFilesDir(),"hookpacks").toPath());String before=store.state().reviewDigest();var args=androidx.test.platform.app.InstrumentationRegistry.getArguments();JSONObject row=com.mikeyphw.hooklab.packs.ChatGptProfileFixture.m03ReferenceRestore(args.getString("m03_module"),args.getString("m03_nonce"));assertEquals(before,store.state().reviewDigest());guard();json("m03-reference-restoration.json",row.put("source",ctx.getString(R.string.hooklab_build_source)).put("before_state_sha256",before).put("after_state_sha256",store.state().reviewDigest()));
    }
