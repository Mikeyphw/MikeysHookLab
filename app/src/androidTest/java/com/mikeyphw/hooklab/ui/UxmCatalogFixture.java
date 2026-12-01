package com.mikeyphw.hooklab.ui;

import android.content.Context;
import android.content.SharedPreferences;
import androidx.test.platform.app.InstrumentationRegistry;
import com.mikeyphw.hooklab.HookLabApp;
import com.mikeyphw.hooklab.core.*;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import java.util.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import static org.junit.Assert.*;

/** Actual registry IDs, synthetic readback through the production state store.
 * No release code, real service, host writes, package remapping or fake update approval. */
public final class UxmCatalogFixture implements AutoCloseable {
    private final HookLabApp app;
    private final String prefix="uxm.f07.fixture."+UUID.randomUUID();
    private final Map<String,SharedPreferences> groups=new HashMap<>();
    private final Map<String,Long> versions=new HashMap<>();
    private final Map<String,TweakCompatibility.State> expected=new HashMap<>();
    private final Set<String> scope=new HashSet<>();
    private final SharedPreferences appearance;
    private final UiEnvironment environment;
    private AutoCloseable registration;
    private java.nio.file.Path signedRoot;
    private SharedPreferences fresh(String suffix){return app.getSharedPreferences(prefix+suffix,Context.MODE_PRIVATE);}
    private UxmCatalogFixture(HookLabApp a){
        app=a;appearance=fresh(".appearance");
        assertTrue(appearance.edit().putInt("night",androidx.appcompat.app.AppCompatDelegate.MODE_NIGHT_YES).putBoolean("dynamicColors",false).commit());
        SharedPreferences flags=fresh(".flags"),safety=fresh(".safety"),registry=fresh(".registry");
        groups.put(TweakKeys.GROUP,flags);groups.put(TweakDiagnostics.GROUP,safety);groups.put(BuiltinRegistry.RegistryGeneration.GROUP,registry);
        assertTrue(registry.edit().putString(BuiltinRegistry.RegistryGeneration.KEY,BuiltinRegistry.current().generation).commit());
        SharedPreferences.Editor fe=flags.edit(),se=safety.edit();
        for(TweakEngine.Entry<HookContext> row:TweakCatalog.entries()){
            TweakSpec s=row.spec;boolean enabled=true,locked=false;Long version=s.minVersion;TweakCompatibility.State state;
            switch(s.id){
                case "chatgpt.codeblock.copy.probe": state=TweakCompatibility.State.ELIGIBLE;break;
                case "chatgpt.codeblock.termux.handoff":enabled=false;state=TweakCompatibility.State.DISABLED;break;
                case "wordmaster.night.filter":version=s.maxVersion+1;state=TweakCompatibility.State.VERSION_UNSUPPORTED;break;
                case "neostore.obtainx.manual":locked=true;state=TweakCompatibility.State.QUARANTINED;break;
                case "droidify.obtainx.manual":state=TweakCompatibility.State.OUT_OF_SCOPE;break;
                case "mcc.diamond.control":version=null;state=TweakCompatibility.State.VERSION_UNVERIFIED;break;
                default:throw new AssertionError("Unreviewed fixture identity "+s.id);
            }
            if(state!=TweakCompatibility.State.OUT_OF_SCOPE)scope.add(s.packageName);
            versions.put(s.id,version);expected.put(s.id,state);fe.putBoolean(TweakKeys.enabled(s.id),enabled);se.putBoolean(TweakDiagnostics.quarantineKey(s.id),locked);
        }
        assertEquals(6,expected.size());assertTrue(fe.commit());assertTrue(se.commit());
        UiEnvironment.Port port=new UiEnvironment.Port(){
            public int getApiVersion(){return 102;}
            public String getFrameworkName(){return "Isolated catalog readback fixture";}
            public String getFrameworkVersion(){return "0-fixture";}
            public Collection<String> getScope(){return Collections.unmodifiableSet(scope);}
            public SharedPreferences getRemotePreferences(String group){if(!groups.containsKey(group))throw new SecurityException("Unexpected fixture group");return groups.get(group);}
            public void requestScope(List<String> p,UiEnvironment.ScopeListener l){throw new SecurityException("Fixture does not authorize scope changes");}
            public void removeScope(List<String> p){throw new SecurityException("Fixture does not authorize scope changes");}
        };
        environment=new UiEnvironment(app){
            @Override Port currentService(){assertNull(app.currentService());return port;}
            @Override SharedPreferences appearance(){return appearance;}
            @Override Long installedVersion(TweakSpec s){assertTrue(versions.containsKey(s.id));return versions.get(s.id);}
            @Override java.nio.file.Path catalogRoot(){return signedRoot==null?super.catalogRoot():signedRoot;}
            @Override long catalogEpochSeconds(){return signedRoot==null?super.catalogEpochSeconds():1800000000L;}
            @Override Map<String,Long> catalogVersions(Collection<String> packages){
                if(signedRoot==null)return super.catalogVersions(packages);
                Map<String,Long> result=new HashMap<>();for(TweakSpec s:all())if(packages.contains(s.packageName)&&versions.get(s.id)!=null)result.put(s.packageName,versions.get(s.id));return Collections.unmodifiableMap(result);
            }
        };
    }
    public static UxmCatalogFixture open()throws Exception{
        HookLabApp app=(HookLabApp)InstrumentationRegistry.getInstrumentation().getTargetContext().getApplicationContext();
        UxmCatalogFixture f=new UxmCatalogFixture(app);
        try{f.registration=UiEnvironmentFactory.installInstrumentationFixture(f.environment);f.verifyReadback();return f;}
        catch(Exception|AssertionError e){f.close();throw e;}
    }
    public static UxmCatalogFixture openSigned()throws Exception{
        HookLabApp app=(HookLabApp)InstrumentationRegistry.getInstrumentation().getTargetContext().getApplicationContext();
        UxmCatalogFixture f=new UxmCatalogFixture(app);
        try{f.prepareSigned();f.registration=UiEnvironmentFactory.installInstrumentationFixture(f.environment);f.verifyReadback();return f;}
        catch(Exception|AssertionError e){f.close();throw e;}
    }
    private void prepareSigned()throws Exception{
        java.nio.file.Path input=app.getFilesDir().toPath().resolve("uxm-catalog-fixture");
        java.nio.file.Path root=java.nio.file.Files.createTempDirectory(app.getCacheDir().toPath(),"uxm-signed-catalog-");signedRoot=root;
        byte[] key=fixtureBytes(input,"publisher.der",2048),old=fixtureBytes(input,"installed.hookpack",com.mikeyphw.hooklab.runtime.pack.HookPack.MAX_ARCHIVE),next=fixtureBytes(input,"candidate.hookpack",com.mikeyphw.hooklab.runtime.pack.HookPack.MAX_ARCHIVE),encoded=fixtureBytes(input,"index.json",65536);
        var store=new com.mikeyphw.hooklab.runtime.pack.PackStore(root.resolve("hookpacks"));
        String fingerprint=com.mikeyphw.hooklab.runtime.pack.HookPack.signerFingerprint(key);
        var index=com.mikeyphw.hooklab.runtime.distribution.DistributionIndex.verify(encoded,key,com.mikeyphw.hooklab.runtime.distribution.DistributionIndex.OFFICIAL);
        assertTrue(index.fresh(1800000000L));assertEquals(1,index.entries.size());assertEquals("1.2.0",index.entries.get(0).verifyPack(next,key).version);
        store.trust(key,fingerprint,"personal");store.installBatch(Map.of(com.mikeyphw.hooklab.runtime.pack.HookPack.digest(old),old),store.state().reviewDigest());
        assertEquals("1.1.0",store.catalog().current.get("chatgpt").version);assertFalse(store.state().modes().containsValue("pack"));
        java.nio.file.Path cache=root.resolve("repository-cache");java.nio.file.Files.createDirectory(cache);
        String name=com.mikeyphw.hooklab.runtime.pack.HookPack.digest((com.mikeyphw.hooklab.runtime.distribution.DistributionIndex.OFFICIAL+"\n"+fingerprint).getBytes(java.nio.charset.StandardCharsets.US_ASCII))+".index";
        try(var output=java.nio.file.Files.newOutputStream(cache.resolve(name),java.nio.file.StandardOpenOption.CREATE_NEW)){output.write("1\n\n".getBytes(java.nio.charset.StandardCharsets.US_ASCII));output.write(encoded);}
        var cached=new com.mikeyphw.hooklab.packs.distribution.GithubRepository.Cache(cache).read(com.mikeyphw.hooklab.runtime.distribution.DistributionIndex.OFFICIAL,key);
        assertNotNull(cached);assertFalse(cached.online);
    }
    private static byte[] fixtureBytes(java.nio.file.Path root,String name,int max)throws Exception{
        java.nio.file.Path p=root.resolve(name);assertTrue(java.nio.file.Files.isRegularFile(p,java.nio.file.LinkOption.NOFOLLOW_LINKS));assertTrue(java.nio.file.Files.size(p)>0&&java.nio.file.Files.size(p)<=max);return java.nio.file.Files.readAllBytes(p);
    }
    private void verifyReadback()throws Exception{
        var ins=InstrumentationRegistry.getInstrumentation();CountDownLatch settled=new CountDownLatch(1);FrameworkSnapshot[] result={null};FrameworkStateStore store=new FrameworkStateStore(environment);
        ins.runOnMainSync(()->store.start(next->{if(next.connection!=FrameworkSnapshot.Connection.LOADING){result[0]=next;settled.countDown();}}));
        try{assertTrue("No production readback",settled.await(12,TimeUnit.SECONDS));assertNotNull(result[0]);assertTrue(result[0].ready());assertEquals(expected.keySet(),result[0].flags.keySet());for(TweakSpec s:environment.all())assertEquals(s.id,expected.get(s.id),result[0].eligibility(s));}
        finally{ins.runOnMainSync(store::close);}
    }
    @Override public void close()throws Exception{
        try{if(registration!=null){registration.close();registration=null;}}finally{for(String suffix:List.of(".appearance",".flags",".safety",".registry"))app.deleteSharedPreferences(prefix+suffix);}
        if(signedRoot!=null){
            var store=new com.mikeyphw.hooklab.runtime.pack.PackStore(signedRoot.resolve("hookpacks"));
            assertFalse(store.state().modes().containsValue("pack"));
            try(var files=java.nio.file.Files.walk(signedRoot)){for(java.nio.file.Path p:files.sorted(java.util.Comparator.reverseOrder()).toList())java.nio.file.Files.delete(p);}
            signedRoot=null;
        }
        assertNull(app.currentService());
    }
}
