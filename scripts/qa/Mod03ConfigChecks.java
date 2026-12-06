import com.mikeyphw.hooklab.sdk.ModuleConfig;
import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import com.mikeyphw.hooklab.chatgpt.ChatGptOfferChecks;
import com.mikeyphw.hooklab.sdk.HookSdk;
import com.mikeyphw.hooklab.diagnostics.DiagnosticTimeline;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.TreeMap;

/** Production classes exercised on the host JVM; never claims Android/device acceptance. */
public final class Mod03ConfigChecks {
    private static int count;
    private static void check(boolean condition){if(!condition)throw new AssertionError("MOD03 check "+count);count++;}
    private static void reject(Runnable step){try{step.run();throw new AssertionError("accepted invalid config");}catch(IllegalArgumentException|ArithmeticException|IllegalStateException expected){count++;}}
    private static byte[] bytes(String s){return s.getBytes(StandardCharsets.UTF_8);}
    public static void main(String[] args)throws Exception{
        ChatGptConfig.Document chat=ChatGptConfig.defaults();ChatGptConfig.Options initial=chat.effective(ChatGptConfig.MODULE,ChatGptConfig.HOOK,ChatGptConfig.TARGET);
        check(initial.showRun&&initial.layoutDiagnostics&&initial.tapIntervalMs==500);
        ChatGptConfig.Options hidden=new ChatGptConfig.Options(false,false,1500);
        ChatGptConfig.Document edited=chat.put("quiet",hidden).choose("quiet");
        check(!edited.effective(ChatGptConfig.MODULE,ChatGptConfig.HOOK,ChatGptConfig.TARGET).showRun);
        check(edited.override("default").effective(ChatGptConfig.MODULE,ChatGptConfig.HOOK,ChatGptConfig.TARGET).showRun);
        check(edited.remove("quiet").active().equals("default"));check(edited.override("quiet").remove("quiet").appOverride().isEmpty());
        check(ChatGptConfig.parse(bytes(edited.canonical())).canonical().equals(edited.canonical()));check(ModuleConfig.parseDocument(bytes(edited.canonical())).module().equals("chatgpt"));
        check(!chat.digest().equals(edited.digest()));
        ChatGptConfig.Frame before=ChatGptConfig.read(Map.of());check(before.current.digest().equals(chat.digest())&&before.previous==null);
        ChatGptConfig.Frame applied=ChatGptConfig.read(ChatGptConfig.replacement(before,edited));check(applied.current.digest().equals(edited.digest())&&applied.previous.digest().equals(chat.digest()));
        check(ChatGptConfig.read(ChatGptConfig.replacement(applied,applied.previous)).current.digest().equals(chat.digest()));
        reject(()->new ChatGptConfig.Options(true,true,400));reject(()->new ChatGptConfig.Options(true,true,2100));reject(()->new ChatGptConfig.Options(true,true,550));
        reject(()->edited.choose("missing"));reject(()->edited.put("bad/profile",hidden));reject(()->edited.override("missing"));
        reject(()->edited.effective("chatgpt","chatgpt.codeblock.copy.probe",ChatGptConfig.TARGET));reject(()->edited.effective("chatgpt",ChatGptConfig.HOOK,"other.app"));
        reject(()->ModuleConfig.parseForModule("unknown",bytes(edited.canonical())));reject(()->edited.remove("default"));
        reject(()->ChatGptConfig.parse(bytes(edited.canonical().replace("\"tap_interval_ms\":1500","\"tap_interval_ms\":1500,\"skip_confirmation\":true"))));
        reject(()->ChatGptConfig.parse(bytes(edited.canonical().replace("\"show_run\":false","\"show_run\":false,\"show_run\":true"))));
        reject(()->ChatGptConfig.read(Map.of(ModuleConfig.CURRENT,edited.canonical())));
        Map<String,String> invalidChat=new TreeMap<>(ChatGptConfig.replacement(before,edited));invalidChat.put(ModuleConfig.GENERATION,"0".repeat(64));reject(()->ChatGptConfig.read(invalidChat));
        check(!new HookSdk.Settings(Map.of(ChatGptConfig.HOOK,true),hidden).chatGptOptions().showRun);
        check(new HookSdk.Settings(Map.of(ChatGptConfig.HOOK,true)).chatGptOptions().tapIntervalMs==500);
        reject(()->new HookSdk.Settings(Map.of("chatgpt.codeblock.copy.probe",true),hidden).chatGptOptions());
        count+=ChatGptOfferChecks.run();
        DiagnosticTimeline t=new DiagnosticTimeline();String sha="a".repeat(64),gen="b".repeat(64);String marker="I/HookLabPack(12345): com.mikeyphw.hooklab: PACK_INSTALLED id=neostore.obtainx.manual module=obtainx version=1.0.0 sha256="+sha+" generation="+gen;
        t.importStream(new ByteArrayInputStream(bytes(marker+"\n"+marker.replace("module=obtainx","module=chatgpt")+"\n"+marker+" token=PRIVATE\n"+marker.replace("version=1.0.0","version=01.0.0"))),"ANDROID_LOGCAT_IMPORT");
        DiagnosticTimeline.Event e=t.filtered(null).get(0);check(e.code.equals("PACK_INSTALLED")&&e.hookId.equals("neostore.obtainx.manual")&&e.moduleId.equals("obtainx")&&e.archiveSha256.equals(sha)&&e.registryGeneration.equals(gen)&&e.correlation.equals("ASSOCIATED"));
        check(t.filtered(null).stream().filter(row->row.code.equals("PACK_INSTALLED")).count()==1);String out=DiagnosticTimeline.toJsonl(t.filtered(null));check(out.contains("\"archive_sha256\":\""+sha+"\"")&&!out.contains("PRIVATE"));System.out.println("MOD03_CONFIG_CHECKS_PASS="+count);
    }
}
