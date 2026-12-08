package com.mikeyphw.hooklab.qa;

import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.graphics.Bitmap;
import android.graphics.Rect;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.SeekBar;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.UiDevice;
import com.google.android.material.shape.MaterialShapeDrawable;
import com.mikeyphw.hooklab.HookLabApp;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.ui.MainActivity;
import com.mikeyphw.hooklab.ui.UxmCatalogFixture;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.Espresso.pressBack;
import static androidx.test.espresso.action.ViewActions.click;
import static androidx.test.espresso.action.ViewActions.replaceText;
import static androidx.test.espresso.matcher.ViewMatchers.withId;
import static androidx.test.espresso.matcher.ViewMatchers.withTagValue;
import static androidx.test.espresso.matcher.ViewMatchers.isDisplayed;
import static androidx.test.espresso.assertion.ViewAssertions.matches;
import static org.hamcrest.Matchers.is;
import static org.junit.Assert.*;

/** Instrumentation-only reader of real production views. No replacement Activity. */
@RunWith(AndroidJUnit4.class)
@androidx.test.filters.SdkSuppress(minSdkVersion=36,maxSdkVersion=36)
public final class UxmJourneyTest {
    private static final String PREFIX="uxm:";
    private static final String FOLDER="uxm-native";
    private static Context app(){return InstrumentationRegistry.getInstrumentation().getTargetContext();}
    private static File file(String n){return new File(new File(app().getFilesDir(),FOLDER),n);}
    private static void guard(){
        assertEquals(36,Build.VERSION.SDK_INT);
        assertTrue(Build.HARDWARE.contains("ranchu")||Build.HARDWARE.contains("goldfish"));
        assertTrue((app().getApplicationInfo().flags&ApplicationInfo.FLAG_DEBUGGABLE)!=0);
        assertNull(((HookLabApp)app().getApplicationContext()).currentService());
    }
    private static String color(int n){return String.format(java.util.Locale.ROOT,"rgba(%d, %d, %d, %.3f)",(n>>16)&255,(n>>8)&255,n&255,((n>>>24)&255)/255.0);}
    private static int surfaceColor(Drawable d,View v){
        if(d instanceof ColorDrawable)return ((ColorDrawable)d).getColor();
        if(d instanceof GradientDrawable){android.content.res.ColorStateList c=((GradientDrawable)d).getColor();return c==null?0:c.getColorForState(v.getDrawableState(),c.getDefaultColor());}
        if(d instanceof MaterialShapeDrawable){android.content.res.ColorStateList c=((MaterialShapeDrawable)d).getFillColor();return c==null?0:c.getColorForState(v.getDrawableState(),c.getDefaultColor());}
        return 0;
    }
    private static float radius(Drawable d,View v){
        if(d instanceof GradientDrawable)return ((GradientDrawable)d).getCornerRadius();
        if(d instanceof MaterialShapeDrawable)return ((MaterialShapeDrawable)d).getShapeAppearanceModel().getTopLeftCornerSize().getCornerSize(new android.graphics.RectF(0,0,v.getWidth(),v.getHeight()));
        return 0;
    }
    private static String role(View v){
        Object action=v.getTag(R.id.hooklab_uxm_action);
        if(action instanceof String&&(((String)action).startsWith("filter:")||((String)action).startsWith("nav:")))return "button";
        if(v instanceof CompoundButton)return "switch";
        if(v instanceof SeekBar)return "slider";
        if(v instanceof EditText)return "textbox";
        if(v instanceof android.widget.Spinner)return "combobox";
        if(v.isAccessibilityHeading())return "heading";
        if(v.isClickable())return "button";
        return "group";
    }
    private static JSONArray rect(View v,float d,int left,int top)throws org.json.JSONException{int[] p=new int[2];v.getLocationOnScreen(p);return new JSONArray().put((p[0]-left)/d).put((p[1]-top)/d).put(v.getWidth()/d).put(v.getHeight()/d);}
    private static JSONObject observe(View v,String id,float d,int left,int top)throws Exception{
        String label=v.getContentDescription()!=null?v.getContentDescription().toString():v instanceof TextView?((TextView)v).getText().toString():"";
        if(v instanceof EditText){CharSequence hint=((EditText)v).getHint();if(hint!=null)label=hint.toString();}
        JSONObject state=new JSONObject();
        Object action=v.getTag(R.id.hooklab_uxm_action);
        boolean filter=action instanceof String&&((String)action).startsWith("filter:");
        boolean nav=action instanceof String&&((String)action).startsWith("nav:");
        if(v instanceof CompoundButton&&!filter)state.put("checked",((CompoundButton)v).isChecked());
        if(v instanceof EditText)state.put("value",((EditText)v).getText().toString());
        if(v instanceof SeekBar)state.put("value",Integer.toString(((SeekBar)v).getProgress()));
        if(v instanceof android.widget.Spinner)state.put("value",String.valueOf(((android.widget.Spinner)v).getSelectedItem()));
        if(nav&&selected(v))state.put("aria-current","page");
        else if(!nav&&!filter&&v.isSelected())state.put("selected",true);
        if(filter){
            assertTrue(v instanceof CompoundButton);
            state.put("aria-pressed",Boolean.toString(((CompoundButton)v).isChecked()));
        }
        if(!v.isEnabled())state.put("disabled",true);
        Rect clipped=new Rect();boolean visible=v.getGlobalVisibleRect(clipped);
        float scaled=v.getResources().getDisplayMetrics().scaledDensity;
        return new JSONObject().put("id",id).put("role",role(v)).put("label",label.replaceAll("\\s+"," ").trim()).put("state",state)
            .put("action",action instanceof String?action:JSONObject.NULL).put("bounds",rect(v,d,left,top)).put("visible",visible).put("clickable",v.isClickable()).put("focusable",v.isFocusable())
            .put("font_sp",v instanceof TextView?((TextView)v).getTextSize()/scaled:0)
            .put("color",v instanceof TextView?color(((TextView)v).getCurrentTextColor()):color(0))
            .put("background",color(surfaceColor(v.getBackground(),v))).put("radius",radius(v.getBackground(),v)/d)
            .put("touch_dp",new JSONArray().put(v.getWidth()/d).put(v.getHeight()/d));
    }
    private static void collect(View v,JSONArray rows,HashSet<String> seen,float d,int left,int top)throws Exception{
        if(!v.isShown()||v.getWidth()==0||v.getHeight()==0)return;
        Object t=v.getTag(R.id.hooklab_uxm_identity);if(t==null)t=v.getTag();if(t instanceof String&&((String)t).startsWith(PREFIX)){
            String id=((String)t).substring(PREFIX.length());assertTrue("duplicate UXM semantic id",seen.add(id));rows.put(observe(v,id,d,left,top));
        }
        if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++)collect(g.getChildAt(i),rows,seen,d,left,top);}
    }
    private static void write(String name,byte[] data)throws Exception{try(FileOutputStream f=new FileOutputStream(file(name))){f.write(data);}}
    private static Object identity(View v){Object tag=v.getTag(R.id.hooklab_uxm_identity);return tag==null?v.getTag():tag;}
    private static void matching(View root,String id,List<View> found){
        if(root.isShown()&&(PREFIX+id).equals(identity(root)))found.add(root);
        if(root instanceof ViewGroup){ViewGroup g=(ViewGroup)root;for(int i=0;i<g.getChildCount();i++)matching(g.getChildAt(i),id,found);}
    }
    private static org.hamcrest.Matcher<View> tagged(String id){return new org.hamcrest.TypeSafeMatcher<View>(){
        @Override public boolean matchesSafely(View v){return (PREFIX+id).equals(identity(v));}
        @Override public void describeTo(org.hamcrest.Description d){d.appendText("UX-M identity "+id);}
    };}
    private static final Set<String> PREDICATES=Set.of("text","contains","checked","enabled","focused","visible","selected","count","action");
    private static void validateStep(JSONObject step)throws Exception{
        String op=step.getString("op");Set<String> keys=new HashSet<>();step.keys().forEachRemaining(keys::add);
        if(op.equals("back")||op.equals("recreate")){assertEquals(Set.of("op"),keys);return;}
        assertTrue(step.get("id") instanceof String);assertTrue(step.getString("id").matches("[A-Za-z0-9][A-Za-z0-9:._ #/-]{0,159}"));
        if(op.equals("await")){
            assertEquals(Set.of("op","id","contains"),keys);
            assertTrue(step.get("contains") instanceof String);String t=step.getString("contains");
            assertTrue(!t.isEmpty()&&t.length()<=512&&t.indexOf(0)<0);return;
        }
        if(op.equals("expect")){
            keys.remove("op");keys.remove("id");assertFalse(keys.isEmpty());assertTrue(PREDICATES.containsAll(keys));
            for(String k:keys){Object v=step.get(k);
                if(k.equals("count")){assertTrue(v instanceof Integer);int n=(Integer)v;assertTrue(n>=0&&n<=256);assertTrue(keys.size()==1||n==1);}
                else if(k.equals("text")||k.equals("contains")||k.equals("action")){assertTrue(v instanceof String);String t=(String)v;assertTrue(t.length()<=512&&t.indexOf(0)<0&&(k.equals("text")||!t.isEmpty()));}
                else assertTrue(v instanceof Boolean);
            }
        }else if(op.equals("click")){
            assertEquals(Set.of("op","id","action","destination"),keys);assertTrue(step.get("action") instanceof String);String a=step.getString("action");assertTrue(!a.isEmpty()&&a.length()<=512&&a.indexOf(0)<0);assertTrue(step.get("destination") instanceof String);assertTrue(step.getString("destination").matches("[A-Za-z0-9][A-Za-z0-9:._ #/-]{0,159}"));
        }else if(op.equals("text")||op.equals("check")){
            assertEquals(Set.of("op","id","value"),keys);assertTrue(op.equals("text")?step.get("value") instanceof String:step.get("value") instanceof Boolean);
            if(op.equals("text")){String t=step.getString("value");assertTrue(t.length()<=512&&t.indexOf(0)<0);}
        }else fail("Unknown UX-M operation "+op);
    }
    private static String viewText(View v){return v instanceof TextView?((TextView)v).getText().toString():v.getContentDescription()==null?"":v.getContentDescription().toString();}
    private static boolean selected(View v){return v instanceof CompoundButton?((CompoundButton)v).isChecked():v.isSelected();}
    private static void execute(ActivityScenario<MainActivity> s,JSONObject step)throws Exception{
        validateStep(step);String op=step.getString("op");if(op.equals("back")){pressBack();return;}if(op.equals("recreate")){s.recreate();return;}
        String id=step.getString("id");var v=onView(tagged(id));
        switch(op){
            case "click":v.check((view,e)->{if(e!=null)throw e;assertEquals(step.optString("action"),view.getTag(R.id.hooklab_uxm_action));assertTrue(view.isEnabled());});v.perform(click());onView(tagged(step.getString("destination"))).check(matches(isDisplayed()));break;
            case "text":v.perform(click(),replaceText(step.getString("value")));androidx.test.espresso.Espresso.closeSoftKeyboard();break;
            case "await": {
                long deadline=android.os.SystemClock.elapsedRealtime()+12000;boolean found=false;
                String witness=step.getString("contains");
                while(!found&&android.os.SystemClock.elapsedRealtime()<deadline){
                    final boolean[] present={false};s.onActivity(a->{List<View> rows=new ArrayList<>();matching(a.getWindow().getDecorView(),id,rows);if(rows.size()==1){View row=rows.get(0);Rect bounds=new Rect();present[0]=row.isShown()&&row.getGlobalVisibleRect(bounds)&&viewText(row).contains(witness);}});
                    found=present[0];if(!found)android.os.SystemClock.sleep(50);
                }
                assertTrue("Timed out awaiting visible source-bound witness "+id,found);break;
            }
            case "check":final boolean[] change={false};v.check((view,e)->{if(e!=null)throw e;assertTrue(view instanceof CompoundButton);change[0]=((CompoundButton)view).isChecked()!=step.optBoolean("value");});if(change[0])v.perform(click());v.check((view,e)->{if(e!=null)throw e;assertEquals(step.optBoolean("value"),((CompoundButton)view).isChecked());});break;
            case "expect":
                if(step.has("count")){InstrumentationRegistry.getInstrumentation().waitForIdleSync();s.onActivity(a->{List<View> found=new ArrayList<>();matching(a.getWindow().getDecorView(),id,found);assertEquals("UX-M count "+id,step.optInt("count"),found.size());});if(step.length()==3)break;}
                v.check((view,e)->{if(e!=null)throw e;try{if(step.has("text"))assertEquals(step.getString("text"),viewText(view));if(step.has("contains"))assertTrue(viewText(view).contains(step.getString("contains")));if(step.has("action"))assertEquals(step.getString("action"),view.getTag(R.id.hooklab_uxm_action));if(step.has("selected"))assertEquals(step.getBoolean("selected"),selected(view));if(step.has("checked")){assertTrue(view instanceof CompoundButton);assertEquals(step.getBoolean("checked"),((CompoundButton)view).isChecked());}if(step.has("enabled"))assertEquals(step.getBoolean("enabled"),view.isEnabled());if(step.has("focused"))assertEquals(step.getBoolean("focused"),view.isFocused());if(step.has("visible")){Rect r=new Rect();assertEquals(step.getBoolean("visible"),view.isShown()&&view.getGlobalVisibleRect(r));}}catch(org.json.JSONException ex){throw new AssertionError(ex);}});break;
            default:throw new AssertionError("Unsupported UX-M operation");
        }
    }
    /** Exercise real catalog identity, filter and saved state in isolated readback. */
    @Test public void catalogPredicates()throws Exception{
        guard();try(UxmCatalogFixture fixture=UxmCatalogFixture.open();ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
            onView(withId(202)).perform(click());onView(withId(R.id.hooklab_catalog_search)).check(matches(isDisplayed()));
            execute(s,new JSONObject().put("op","text").put("id","search#1").put("value","zz_no_hook_qa_zz"));
            execute(s,new JSONObject().put("op","expect").put("id","module:obtainx#1").put("count",0));
            execute(s,new JSONObject().put("op","expect").put("id","search#1").put("contains","no_hook"));
            // A reviewed external-only module is discoverable without installing or selecting a pack.
            execute(s,new JSONObject().put("op","text").put("id","search#1").put("value","Merlin"));
            execute(s,new JSONObject().put("op","expect").put("id","module:merlin#1").put("count",1));
            execute(s,new JSONObject().put("op","expect").put("id","module:chatgpt#1").put("count",0));
            execute(s,new JSONObject().put("op","text").put("id","search#1").put("value","ObtainX"));
            execute(s,new JSONObject().put("op","expect").put("id","module:obtainx#1").put("count",1));
            execute(s,new JSONObject().put("op","expect").put("id","module:chatgpt#1").put("count",0));
            androidx.test.espresso.Espresso.closeSoftKeyboard();onView(withId(204)).perform(click());
            execute(s,new JSONObject().put("op","expect").put("id","search#1").put("text",""));
            execute(s,new JSONObject().put("op","text").put("id","search#1").put("value","com.openai.chatgpt"));
            execute(s,new JSONObject().put("op","expect").put("id","app:com.openai.chatgpt#1").put("count",1));
            androidx.test.espresso.Espresso.closeSoftKeyboard();onView(withId(202)).perform(click());
            execute(s,new JSONObject().put("op","expect").put("id","search#1").put("text","ObtainX"));
            s.recreate();execute(s,new JSONObject().put("op","expect").put("id","search#1").put("text","ObtainX"));
            androidx.test.espresso.Espresso.closeSoftKeyboard();onView(withId(204)).perform(click());
            execute(s,new JSONObject().put("op","expect").put("id","search#1").put("text","com.openai.chatgpt"));
            execute(s,new JSONObject().put("op","expect").put("id","app:com.openai.chatgpt#1").put("count",1));
            try{validateStep(new JSONObject().put("op","expect").put("id","search#1").put("ignored",true));fail("unknown predicate accepted");}catch(AssertionError expected){assertNotEquals("unknown predicate accepted",expected.getMessage());}
        }
    }
    /** Real Updates filter with an isolated signed archive/index; no activation. */
    @Test public void signedUpdatesPredicate()throws Exception{
        guard();try(UxmCatalogFixture fixture=UxmCatalogFixture.openSigned();ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
            onView(withId(202)).perform(click());
            execute(s,new JSONObject().put("op","click").put("id","filter:Updates#1").put("action","filter:Updates").put("destination","search#1"));
            long deadline=android.os.SystemClock.elapsedRealtime()+12000;boolean found=false;
            while(!found&&android.os.SystemClock.elapsedRealtime()<deadline){
                final boolean[] present={false};s.onActivity(a->{List<View> rows=new ArrayList<>();matching(a.getWindow().getDecorView(),"module:chatgpt#1",rows);present[0]=rows.size()==1;});found=present[0];if(!found)android.os.SystemClock.sleep(50);
            }
            assertTrue("Signed update projection did not settle",found);
            execute(s,new JSONObject().put("op","expect").put("id","module:chatgpt#1").put("visible",true));
            execute(s,new JSONObject().put("op","expect").put("id","module:obtainx#1").put("count",0));
            execute(s,new JSONObject().put("op","expect").put("id","filter:Updates#1").put("selected",true));
        }
    }
    /** Foundation witness uses the existing actual catalog, never a fake migrated screen. */
    @Test public void foundationWitness()throws Exception{
        guard();try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
            onView(withId(202)).perform(click());onView(withId(R.id.hooklab_catalog_search)).check(matches(isDisplayed()));
            final JSONObject[] evidence={null};s.onActivity(a->{try{View root=a.getWindow().getDecorView();View search=root.findViewById(R.id.hooklab_catalog_search);assertNotNull(search);float d=search.getResources().getDisplayMetrics().density;evidence[0]=new JSONObject().put("route","unified-modules").put("real_activity",true).put("source",app().getString(R.string.hooklab_build_source)).put("search",observe(search,"search#1",d,0,0));}catch(Exception e){throw new AssertionError(e);}});
            assertTrue(file("").isDirectory()||file("").mkdirs());write("foundation.json",evidence[0].toString().getBytes(StandardCharsets.UTF_8));
        }
    }
    /** An admitted case executes its exact source-bound steps against tagged real views. */
    @Test public void admittedJourney()throws Exception{
        guard();JSONObject spec=new JSONObject(QaFixtureInput.readUtf8(file("case.json")));
        String fixtureId=spec.getString("fixture");assertTrue(Set.of("disconnected-debug","catalog-readback-debug","catalog-signed-readback-debug").contains(fixtureId));
        JSONArray viewport=spec.getJSONArray("viewport");int rotation=viewport.getInt(0)>viewport.getInt(1)?1:0;
        assertEquals(rotation,UxmPlatformCalibrationTest.calibrationRotation());UxmPlatformCalibrationTest.prepareCalibrationOrientation(rotation);
        try(UxmCatalogFixture fixture=fixtureId.equals("catalog-signed-readback-debug")?UxmCatalogFixture.openSigned():fixtureId.equals("catalog-readback-debug")?UxmCatalogFixture.open():null;ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
            UxmPlatformCalibrationTest.awaitCalibrationOrientation(s,rotation,null);
            JSONArray steps=spec.getJSONArray("steps");for(int i=0;i<steps.length();i++)execute(s,steps.getJSONObject(i));
            var ins=InstrumentationRegistry.getInstrumentation();ins.waitForIdleSync();UiDevice.getInstance(ins).waitForIdle(1000);
            final JSONObject[] data={null};
            onView(tagged(spec.getString("capture_root"))).check((v,e)->{if(e!=null)throw e;try{
                View decor=v.getRootView();assertEquals(rotation,decor.getDisplay().getRotation());float d=decor.getResources().getDisplayMetrics().density;WindowInsets in=decor.getRootWindowInsets();assertNotNull(in);android.graphics.Insets bars=in.getInsetsIgnoringVisibility(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
                JSONArray rows=new JSONArray();collect(decor,rows,new HashSet<>(),d,bars.left,bars.top);assertTrue(rows.length()>0);
                data[0]=new JSONObject().put("case",spec.getString("id")).put("fixture",spec.getString("fixture")).put("source",app().getString(R.string.hooklab_build_source)).put("journey_steps",steps.length()).put("theme",(decor.getResources().getConfiguration().uiMode & android.content.res.Configuration.UI_MODE_NIGHT_MASK)==android.content.res.Configuration.UI_MODE_NIGHT_YES?"dark":"light").put("density",d).put("insets_px",new JSONArray().put(bars.left).put(bars.top).put(bars.right).put(bars.bottom)).put("components",rows);
            }catch(Exception x){throw new AssertionError(x);}});
            assertNotNull(data[0]);Bitmap b=ins.getUiAutomation().takeScreenshot();assertNotNull(b);try(FileOutputStream f=new FileOutputStream(file("case.png"))){assertTrue(b.compress(Bitmap.CompressFormat.PNG,100,f));}finally{b.recycle();}
            write("case-result.json",data[0].toString().getBytes(StandardCharsets.UTF_8));
        }
    }
}
