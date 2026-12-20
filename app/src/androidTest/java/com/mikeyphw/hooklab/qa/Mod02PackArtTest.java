package com.mikeyphw.hooklab.qa;

import android.content.Context;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import androidx.test.core.app.ActivityScenario;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.packs.PackManagerActivity;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import com.mikeyphw.hooklab.runtime.pack.PackStore;
import com.mikeyphw.hooklab.sdk.PackDefinitions;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import com.mikeyphw.hooklab.packs.VerifiedPackLoader;
import com.mikeyphw.hooklab.runtime.pack.HookPack;
import com.mikeyphw.hooklab.runtime.pack.PackPolicy;
import com.mikeyphw.hooklab.sdk.HookSdk;
import java.io.File;
import java.io.FileInputStream;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;

/** Loads independently built, signed real DEX and verifies external-only manager admission. No third-party host is invoked. */
@RunWith(AndroidJUnit4.class)
public final class Mod02PackArtTest {
    private static byte[] bytes(File path,int max)throws Exception {
        try(FileInputStream in=new FileInputStream(path)){return HookPack.readBounded(in,max);}
    }
    @Test public void verifiedMigratedDex()throws Exception {
        Context context=InstrumentationRegistry.getInstrumentation().getTargetContext();File dir=new File(context.getFilesDir(),"mod02-test");
        byte[] pub=bytes(new File(dir,"publisher-test.der"),2048);
        for(String module:PackPolicy.MODULES){
            byte[] archive=bytes(new File(dir,module+".hookpack"),HookPack.MAX_ARCHIVE);
            HookPack.Verified pack=HookPack.verify(archive,pub);assertEquals(module,pack.moduleId);assertEquals("test",pack.channel);
            Class<? extends HookSdk.Entrypoint> entry=VerifiedPackLoader.load(pack);assertEquals(pack.entrypoint,entry.getName());
            assertNotSame(HookSdk.class.getClassLoader(),entry.getClassLoader());assertSame(HookSdk.class,entry.getClassLoader().loadClass(HookSdk.class.getName()));assertNotNull(entry.getDeclaredConstructor().newInstance());
            if("merlin".equals(module)){
                // Separate test-only store: exercise production admission without
                // enrolling a key in the real manager's store or activating hooks.
                PackStore isolated=new PackStore(java.nio.file.Files.createTempDirectory(dir.toPath(),"sep03-merlin-"));
                java.io.ByteArrayInputStream input=new java.io.ByteArrayInputStream(archive);
                try{isolated.inspect(input);fail("untrusted Merlin accepted");}catch(IllegalArgumentException expected){/* fail closed */}
                isolated.trust(pub,pack.signer,"test");
                HookPack.Verified candidate=isolated.inspect(new java.io.ByteArrayInputStream(archive));
                assertEquals(pack.archiveSha256,candidate.archiveSha256);
                String before=isolated.state().reviewDigest();
                try{isolated.install(new java.io.ByteArrayInputStream(archive),"0".repeat(64));fail("unreviewed Merlin accepted");}
                catch(IllegalArgumentException expected){/* fail closed */}
                assertEquals(before,isolated.state().reviewDigest());
                isolated.install(new java.io.ByteArrayInputStream(archive),candidate.archiveSha256);
                assertEquals(candidate.archiveSha256,isolated.catalog().current.get(module).archiveSha256);
                String installed=isolated.state().reviewDigest(),hook="merlin.soundid.new_species";
                assertEquals("disabled",isolated.state().modes().get(hook));
                try{isolated.selectReviewed(hook,false,installed);fail("Merlin selected without scope");}
                catch(IllegalArgumentException expected){/* fail closed */}
                assertEquals(installed,isolated.state().reviewDigest());
            }
            if("obtainx".equals(module)){
                // Real signed DEX, isolated production store and exact reviewed per-hook cutover.
                PackStore isolated=new PackStore(java.nio.file.Files.createTempDirectory(dir.toPath(),"sep04-obtainx-"));
                isolated.trust(pub,pack.signer,"test");
                String neo="neostore.obtainx.manual",droid="droidify.obtainx.manual";
                assertEquals("builtin",isolated.state().modes().get(neo));
                assertEquals("builtin",isolated.state().modes().get(droid));
                HookPack.Verified candidate=isolated.inspect(new java.io.ByteArrayInputStream(archive));
                isolated.install(new java.io.ByteArrayInputStream(archive),candidate.archiveSha256);
                assertEquals("builtin",isolated.state().modes().get(neo));
                assertEquals("builtin",isolated.state().modes().get(droid));
                String reviewed=isolated.state().reviewDigest();
                try{isolated.selectReviewed(neo,false,reviewed);fail("scope-less cutover accepted");}
                catch(IllegalArgumentException expected){/* fail closed */}
                assertEquals(reviewed,isolated.state().reviewDigest());
                isolated.selectReviewed(neo,true,reviewed);
                assertEquals(candidate.archiveSha256,isolated.state().snapshot().choice(neo));
                assertEquals("builtin",isolated.state().snapshot().choice(droid));
                try{isolated.selectReviewed(droid,true,reviewed);fail("stale review accepted");}
                catch(IllegalArgumentException expected){/* fail closed */}
                isolated.selectReviewed(droid,true,isolated.state().reviewDigest());
                assertEquals(candidate.archiveSha256,isolated.state().snapshot().choice(droid));
                isolated.removeReviewed(module,isolated.state().reviewDigest());
                assertEquals("disabled",isolated.state().snapshot().choice(neo));
                assertEquals("disabled",isolated.state().snapshot().choice(droid));
            }
            if("chatgpt".equals(module)){
                assertTrue("ChatGPT custom UI input missing",pack.hasUi());
                assertEquals("com.mikeyphw.hooklab.moduleui.chatgpt.Provider",pack.uiEntrypoint());
                assertEquals(2L,PackDefinitions.current().definition(module).currentSettings());
                PackStore isolated=new PackStore(java.nio.file.Files.createTempDirectory(dir.toPath(),"sep05-chatgpt-"));
                isolated.trust(pub,pack.signer,"test");
                String copy="chatgpt.codeblock.copy.probe",handoff="chatgpt.codeblock.termux.handoff";
                assertEquals("builtin",isolated.state().snapshot().choice(copy));
                assertEquals("builtin",isolated.state().snapshot().choice(handoff));
                HookPack.Verified candidate=isolated.inspect(new java.io.ByteArrayInputStream(archive));
                isolated.install(new java.io.ByteArrayInputStream(archive),candidate.archiveSha256);
                String reviewed=isolated.state().reviewDigest();
                assertEquals("builtin",isolated.state().snapshot().choice(copy));
                assertEquals("builtin",isolated.state().snapshot().choice(handoff));
                try{isolated.selectReviewed(handoff,false,reviewed);fail("ChatGPT selected without scope");}
                catch(IllegalArgumentException expected){/* fail closed */}
                assertEquals(reviewed,isolated.state().reviewDigest());
                isolated.selectReviewed(copy,true,reviewed);
                assertEquals(candidate.archiveSha256,isolated.state().snapshot().choice(copy));
                assertEquals("builtin",isolated.state().snapshot().choice(handoff));
                try{isolated.selectReviewed(handoff,true,reviewed);fail("stale ChatGPT review accepted");}
                catch(IllegalArgumentException expected){/* fail closed */}
                isolated.selectReviewed(handoff,true,isolated.state().reviewDigest());
                assertEquals(candidate.archiveSha256,isolated.state().snapshot().choice(handoff));
                isolated.removeReviewed(module,isolated.state().reviewDigest());
                assertEquals("disabled",isolated.state().snapshot().choice(copy));
                assertEquals("disabled",isolated.state().snapshot().choice(handoff));
            }
            archive[archive.length/2]^=1;
            try{HookPack.verify(archive,pub);fail("tampered archive accepted");}catch(IllegalArgumentException|java.security.GeneralSecurityException expected){/* fail closed */}
        }
        // Verify the generic manager route for every runtime-only direct pack,
        // without trusting a test key or selecting a pack for runtime execution.
        PackStore store=new PackStore(new File(context.getFilesDir(),"hookpacks").toPath());
        String before=store.state().reviewDigest();
        for(HookSdk.ModuleDescriptor module:BuiltinRegistry.current().modules()){
            if(!PackPolicy.MODULES.contains(module.id)||PackDefinitions.current().definition(module.id).builtinFallback)continue;
            for(HookSdk.HookDescriptor hook:BuiltinRegistry.current().hooks()){
                if(!hook.moduleId.equals(module.id))continue;
                assertFalse(PackPolicy.builtinFallback(hook.id));
                assertEquals("external-only hooks start disabled",com.mikeyphw.hooklab.runtime.pack.PackSnapshot.DISABLED,store.state().modes().get(hook.id));
            }
            try(ActivityScenario<PackManagerActivity> activity=ActivityScenario.launch(PackManagerActivity.appsIntent(context,module.id))){
                long until=android.os.SystemClock.elapsedRealtime()+15000;
                java.util.concurrent.atomic.AtomicBoolean ready=new java.util.concurrent.atomic.AtomicBoolean();
                do{
                    InstrumentationRegistry.getInstrumentation().waitForIdleSync();
                    activity.onActivity(a->ready.set(!a.isFinishing()&&contains(a.getWindow().getDecorView(),module.title)&&contains(a.getWindow().getDecorView(),a.getString(R.string.mod03_pack_only))));
                    if(!ready.get())Thread.sleep(100);
                }while(!ready.get()&&android.os.SystemClock.elapsedRealtime()<until);
                assertTrue("external-only manager route not ready: "+module.id,ready.get());
            }
        }
        assertEquals("manager navigation must not activate packs",before,store.state().reviewDigest());
    }
    private static boolean contains(View view,String label){
        if(view instanceof TextView&&view.isShown()&&label.contentEquals(((TextView)view).getText()))return true;
        if(view instanceof ViewGroup){ViewGroup group=(ViewGroup)view;for(int i=0;i<group.getChildCount();i++)if(contains(group.getChildAt(i),label))return true;}
        return false;
    }
}
