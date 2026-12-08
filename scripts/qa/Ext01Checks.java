import com.mikeyphw.hooklab.sdk.*;
import com.mikeyphw.hooklab.runtime.pack.*;
import java.nio.file.*;
import java.util.*;
import java.io.*;

/** Third-module fixture: actual parent policy, signed store, configuration and callback transaction. */
public final class Ext01Checks {
    static final String MODULE="fieldtest", ID="fieldtest.display.control", READER="fieldtest.display.secondary", PKG="com.example.fieldtest";
    static int count;
    interface Step {void run()throws Throwable;}
    static void check(boolean b){if(!b)throw new AssertionError("check "+count);count++;}
    static void reject(Step s)throws Throwable{try{s.run();}catch(IllegalArgumentException|IllegalStateException|IOException|java.security.GeneralSecurityException expected){count++;return;}throw new AssertionError("accepted invalid input "+count);}
    static final class Remote implements PackPublication.Remote {
        final Map<String,Object> state=new HashMap<>();final Map<String,byte[]> files=new HashMap<>();final Set<String> scopes=new HashSet<>();
        public Map<String,?> state(){return new HashMap<>(state);}public Set<String> scope(){return Set.copyOf(scopes);}
        public void write(String name,byte[] bytes){files.put(name,bytes.clone());}public byte[] read(String name)throws IOException{if(!files.containsKey(name))throw new IOException("missing");return files.get(name).clone();}
        public void commit(PackSnapshot s){state.put(PackSnapshot.STATE,s.text);state.put(PackSnapshot.GENERATION,s.generation);state.put(PackSnapshot.SAFE,false);}public void safeMode(){state.put(PackSnapshot.SAFE,true);}
    }
    public static void main(String[] args)throws Throwable {
        byte[] key=Files.readAllBytes(Path.of(args[0])),archive=Files.readAllBytes(Path.of(args[1])),bad=Files.readAllBytes(Path.of(args[2]));String sha=HookPack.digest(archive);
        check(PackPolicy.MODULES.containsAll(Set.of("chatgpt","obtainx",MODULE)));check(!PackPolicy.builtinFallback(ID));check(PackDefinitions.current().definition(MODULE).icon.equals("ic_pack_fieldtest"));check(PackDefinitions.current().definition("chatgpt").icon.isEmpty());check(PackSnapshot.legacy().choice(ID).equals("disabled"));
        reject(()->PackPolicy.requireModule("unknown"));reject(()->PackPolicy.hook("fieldtest.unreviewed"));check(PackPolicy.settingsAllowed(MODULE,3,"1.0.0"));check(!PackPolicy.settingsAllowed(MODULE,1,"1.0.0"));
        FieldConfig original=(FieldConfig)ModuleConfig.defaults(MODULE);check(original.profiles().get("default").equals(Map.of("enabled",true,"interval",20L,"mode","normal")));
        FieldConfig changed=original.put("quiet",Map.of("enabled",false,"interval",40L,"mode","quiet")).choose("quiet");check(ModuleConfig.parseForModule(MODULE,changed.canonical().getBytes(java.nio.charset.StandardCharsets.UTF_8)).digest().equals(changed.digest()));check(changed.effective(MODULE,ID,PKG).get("interval").equals(40L));check(changed.override("default").effective(MODULE,ID,PKG).get("enabled").equals(true));check(changed.effective(MODULE,READER,PKG).get("interval").equals(40L));
        HookSdk.Settings secondary=new HookSdk.Settings(Map.of(READER,true),ChatGptConfig.defaultsOptions(),changed);
        check(new HookSdk.Context(PKG,PKG,7,"a".repeat(64),Ext01Checks.class.getClassLoader(),secondary,e->{},(id,m)->{},new Object(),new PackHookApi(){public Builder hook(java.lang.reflect.Executable e){throw new IllegalStateException();}public void log(int p,String t,String m){}public void verbose(String e){}public boolean active(){return true;}}).packHost().options(MODULE,READER).equals(changed.profiles().get("quiet")));
        reject(()->changed.effective(MODULE,ID,"wrong.app"));reject(()->changed.put("bad",Map.of("enabled",true,"interval",41L,"mode","quiet")));reject(()->changed.put("bad",Map.of("enabled",true,"interval",40L,"mode","invalid")));reject(()->changed.put("bad",Map.of("enabled",true,"interval",40L,"mode","quiet","unknown",true)));reject(()->ModuleConfig.parseForModule("chatgpt",changed.canonical().getBytes(java.nio.charset.StandardCharsets.UTF_8)));
        check(ModuleConfig.read(MODULE,Map.of()).current.digest().equals(original.digest()));
        ModuleConfig.Frame frame=ModuleConfig.read(MODULE,Map.of(ModuleConfig.CURRENT,changed.canonical(),ModuleConfig.GENERATION,changed.digest(),ModuleConfig.PREVIOUS,original.canonical()));
        check(frame.current.digest().equals(changed.digest()));check(frame.previous.digest().equals(original.digest()));
        reject(()->ModuleConfig.read(MODULE,Map.of(ModuleConfig.CURRENT,changed.canonical(),ModuleConfig.GENERATION,original.digest(),ModuleConfig.PREVIOUS,"")));
        reject(()->ModuleConfig.read(MODULE,Map.of(ModuleConfig.CURRENT,changed.canonical(),ModuleConfig.GENERATION,changed.digest(),ModuleConfig.PREVIOUS,ChatGptConfig.defaults().canonical())));
        check(changed.remove("quiet").active().equals("default"));check(ModuleConfig.knownGroup(ModuleConfig.group(MODULE)));check(!ModuleConfig.knownGroup("hooklab.config.unreviewed.v1"));
        HookSdk.Settings settings=new HookSdk.Settings(Map.of(ID,true),ChatGptConfig.defaultsOptions(),changed);
        PackHookApi.Callback[] callback={null};int[] removed={0};boolean[] eligible={true};
        PackHookTransaction tx=new PackHookTransaction(ID,new PackHookTransaction.Backend(){
            public boolean permits(java.lang.reflect.Executable e){return e.getDeclaringClass()==Ext01Checks.class;}
            public PackHookTransaction.Handle install(java.lang.reflect.Executable e,String id,PackHookApi.Callback c){callback[0]=c;return ()->removed[0]++;}
            public void log(int p,String t,String m){}public void verbose(String e){}public void failed(String c){}
        },()->eligible[0]);
        HookSdk.Context ctx=new HookSdk.Context(PKG,PKG,7,"a".repeat(64),Ext01Checks.class.getClassLoader(),settings,e->{},(id,m)->{},new Object(),tx);
        check(ctx.packHost().options(MODULE,ID).equals(changed.profiles().get("quiet")));reject(()->ctx.packHost().options("chatgpt",ChatGptConfig.HOOK));
        java.lang.reflect.Method method=Ext01Checks.class.getDeclaredMethod("main",String[].class);
        reject(()->tx.hook(method).setId("hooklab.obtainx.neo.stolen").setExceptionMode(PackHookApi.ExceptionMode.PROTECTIVE).intercept(c->42));
        new com.mikeyphw.hooklab.modules.fieldtest.Entrypoint().install(ctx);check(!tx.active());tx.commit();check(tx.active());
        PackHookApi.Chain chain=new PackHookApi.Chain(){public Object getThisObject(){return null;}public Object getArg(int n){return null;}public Object proceed(){return 7;}public Object proceed(Object[] a){return 7;}};
        check(callback[0].intercept(chain).equals(40L));eligible[0]=false;check(callback[0].intercept(chain).equals(7));tx.rollback();check(removed[0]==1);
        HookPack.Verified pack=HookPack.verify(archive,key);PackPolicy.verifyMigration(pack);reject(()->PackPolicy.verifyMigration(HookPack.verify(bad,key)));
        PackStore store=new PackStore(Path.of(args[3]));store.trust(key,HookPack.signerFingerprint(key),"test");store.install(new ByteArrayInputStream(archive),sha);check(store.state().snapshot().choice(ID).equals("disabled"));reject(()->store.select(ID,false));store.select(ID,true);Remote remote=new Remote();reject(()->PackPublication.publish(store,remote));remote.scopes.add(PKG);PackSnapshot active=PackPublication.publish(store,remote);check(active.choice(ID).equals(sha));check(active.allows(ID,sha,PKG,PKG,7,true,true,true));check(!active.allows(ID,sha,PKG,PKG,8,true,true,true));check(!active.allows(ID,sha,PKG,PKG,7,true,false,true));check(PackPublication.reconcile(store,remote));store.disable(ID);check(PackPublication.publish(store,remote).choice(ID).equals("disabled"));
        Map<String,String> choices=new TreeMap<>(PackSnapshot.legacy().choices());choices.put(ID,"builtin");reject(()->PackSnapshot.create(null,"-",choices));
        String old=PackSnapshot.legacy().text.replace(PackPolicy.generation(),"c2f233ab5e39fcdeb3f971318e70f60b438a19615bcb7c3a56643ac82a0679f3").replace(ID+" disabled\n","").replace(READER+" disabled\n","");String oldDigest=HookPack.digest(old.getBytes(java.nio.charset.StandardCharsets.US_ASCII));reject(()->PackSnapshot.parse(old,oldDigest));
        System.out.println("EXT01_THIRD_MODULE_PASS checks="+count);
    }
}
