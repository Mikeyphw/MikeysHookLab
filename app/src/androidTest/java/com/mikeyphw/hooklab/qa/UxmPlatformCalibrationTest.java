package com.mikeyphw.hooklab.qa;

import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.os.Build;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.UiDevice;
import com.mikeyphw.hooklab.HookLabApp;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.ui.MainActivity;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.Espresso.pressBack;
import static androidx.test.espresso.Espresso.closeSoftKeyboard;
import static androidx.test.espresso.action.ViewActions.click;
import static androidx.test.espresso.action.ViewActions.scrollTo;
import static androidx.test.espresso.action.ViewActions.replaceText;
import static androidx.test.espresso.matcher.ViewMatchers.withId;
import static androidx.test.espresso.matcher.ViewMatchers.withText;
import static androidx.test.espresso.matcher.ViewMatchers.isDisplayed;
import static androidx.test.espresso.assertion.ViewAssertions.matches;
import static org.junit.Assert.*;

/** Independent calibration swatches, never a replacement production route or golden. */
@RunWith(AndroidJUnit4.class)
@androidx.test.filters.SdkSuppress(minSdkVersion=36,maxSdkVersion=36)
public final class UxmPlatformCalibrationTest {
    private static final int[] WIDTHS={280,320,360,390};
    private static final int HEIGHT=384;
    private static final String[] THEMES={"dark","light"};
    private static Context app(){return InstrumentationRegistry.getInstrumentation().getTargetContext();}
    private static File folder(){return new File(app().getFilesDir(),"uxm-calibration");}
    private static void guard(){
        assertEquals(36,Build.VERSION.SDK_INT);
        assertTrue(Build.HARDWARE.contains("ranchu")||Build.HARDWARE.contains("goldfish"));
        assertTrue((app().getApplicationInfo().flags&ApplicationInfo.FLAG_DEBUGGABLE)!=0);
        assertNull(((HookLabApp)app().getApplicationContext()).currentService());
        assertTrue(folder().isDirectory()||folder().mkdirs());
    }
    private static void json(String name,JSONObject o)throws Exception{
        try(FileOutputStream f=new FileOutputStream(new File(folder(),name))){f.write(o.toString().getBytes(StandardCharsets.UTF_8));}
    }
    private static void png(String name,Bitmap b)throws Exception{
        try(FileOutputStream f=new FileOutputStream(new File(folder(),name))){assertTrue(b.compress(Bitmap.CompressFormat.PNG,100,f));}
    }
    private static final class Swatch extends View {
        final int w; final float density; final int[] c; final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
        Swatch(Context a,int width,String theme){super(a);w=width;density=getResources().getDisplayMetrics().density;
            String[] colors=theme.equals("dark")?new String[]{"#111318","#191c23","#232730","#343943","#e8eaf0","#a7afbf","#bed0ff","#172b52","#9bd7b0","#f4ca87","#ffb4ab"}:new String[]{"#f7f8fc","#ffffff","#e9edf5","#d7dce6","#1b2331","#536073","#315b9c","#ffffff","#256b42","#805100","#9c302c"};
            c=new int[colors.length];for(int i=0;i<c.length;i++)c[i]=Color.parseColor(colors[i]);
        }
        void box(Canvas a,float l,float t,float r,float b,float radius,int col){p.setColor(c[col]);a.drawRoundRect(l,t,r,b,radius,radius,p);}
        void label(Canvas a,String text,float l,float b,float size,int col,boolean bold){p.setColor(c[col]);p.setTextSize(size);p.setTypeface(Typeface.create("sans-serif",bold?Typeface.BOLD:Typeface.NORMAL));a.drawText(text,l,b,p);}
        @Override protected void onDraw(Canvas a){super.onDraw(a);assertTrue(a.isHardwareAccelerated());a.save();a.scale(density,density);
            box(a,0,0,w,HEIGHT,0,0);box(a,12,12,w-12,132,16,1);label(a,"HookLab Aa 0123",24,48,26,4,true);label(a,"Independent renderer",24,77,15,5,false);label(a,"Regular 13 / sample",24,105,13,4,false);
            box(a,12,144,w-12,208,16,2);label(a,"Settings",24,169,20,4,true);label(a,"Not a native UI golden",24,193,13,5,false);box(a,w-76,157,w-24,193,18,6);box(a,w-55,161,w-27,189,14,7);
            box(a,12,220,w-12,221,0,3);label(a,"Confirmed",16,247,15,8,false);label(a,"Pending",16,273,15,9,false);label(a,"Failed",16,299,15,10,false);box(a,12,320,w-12,372,16,6);label(a,"Review changes",24,352,15,7,true);a.restore();}
    }
    private static void frame(ActivityScenario<MainActivity> s)throws Exception{
        CountDownLatch latch=new CountDownLatch(1);
        s.onActivity(a->{View root=a.getWindow().getDecorView();root.getViewTreeObserver().registerFrameCommitCallback(latch::countDown);root.invalidate();});
        assertTrue("Frame commit missing",latch.await(10,TimeUnit.SECONDS));
        InstrumentationRegistry.getInstrumentation().waitForIdleSync();
    }
    @Test public void pairedSwatches()throws Exception{
        guard();var ins=InstrumentationRegistry.getInstrumentation();
        try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
            for(String theme:THEMES)for(int w:WIDTHS){
                final Swatch[] v={null};s.onActivity(a->{Swatch x=new Swatch(a,w,theme);v[0]=x;assertEquals(2f,x.density,0f);FrameLayout.LayoutParams lp=new FrameLayout.LayoutParams(w*2,HEIGHT*2,Gravity.CENTER);a.addContentView(x,lp);x.bringToFront();});
                frame(s);UiDevice.getInstance(ins).waitForIdle(1000);final Rect bounds=new Rect();s.onActivity(a->{int[] pos=new int[2];v[0].getLocationOnScreen(pos);bounds.set(pos[0],pos[1],pos[0]+v[0].getWidth(),pos[1]+v[0].getHeight());assertEquals(w*2,bounds.width());assertEquals(HEIGHT*2,bounds.height());assertTrue(v[0].isHardwareAccelerated());Rect visible=new Rect();assertTrue(v[0].getGlobalVisibleRect(visible));assertEquals(bounds.width(),visible.width());assertEquals(bounds.height(),visible.height());});
                String key=theme+"-"+w;Bitmap b=ins.getUiAutomation().takeScreenshot();assertNotNull(b);try{assertTrue(bounds.left>=0&&bounds.top>=0&&bounds.right<=b.getWidth()&&bounds.bottom<=b.getHeight());png(key+".png",b);json(key+".json",new JSONObject().put("source",app().getString(R.string.hooklab_build_source)).put("fixture","independent-platform-swatch-v1").put("theme",theme).put("width_dp",w).put("height_dp",HEIGHT).put("density",2).put("hardware_accelerated",true).put("bounds_px",new JSONArray().put(bounds.left).put(bounds.top).put(bounds.right).put(bounds.bottom)).put("screen_px",new JSONArray().put(b.getWidth()).put(b.getHeight())));}finally{b.recycle();}
                s.onActivity(a->((android.view.ViewGroup)v[0].getParent()).removeView(v[0]));
            }
        }
    }
    private interface Action{void run()throws Exception;}
    private static void timed(Map<String,JSONArray> data,String name,ActivityScenario<MainActivity> s,Action a)throws Exception{
        long start=SystemClock.elapsedRealtimeNanos();a.run();frame(s);long elapsed=SystemClock.elapsedRealtimeNanos()-start;assertTrue(elapsed>0);data.computeIfAbsent(name,k->new JSONArray()).put(elapsed);
    }
    @Test public void realActivityPerformance()throws Exception{
        guard();Map<String,JSONArray> data=new LinkedHashMap<>();
        for(int i=0;i<3;i++){
            long start=SystemClock.elapsedRealtimeNanos();try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
                frame(s);data.computeIfAbsent("launch",k->new JSONArray()).put(SystemClock.elapsedRealtimeNanos()-start);
                timed(data,"catalog-open",s,()->{onView(withId(202)).perform(click());onView(withId(R.id.hooklab_catalog_search)).check(matches(isDisplayed()));});
                timed(data,"search-edit",s,()->onView(withId(R.id.hooklab_catalog_search)).perform(replaceText("ObtainX")));
                timed(data,"search-clear",s,()->{onView(withId(R.id.hooklab_catalog_search)).perform(replaceText(""));closeSoftKeyboard();});
                timed(data,"catalog-recreate",s,()->{s.recreate();onView(withId(R.id.hooklab_catalog_search)).check(matches(isDisplayed()));});
                timed(data,"diagnostics-open",s,()->onView(withId(203)).perform(click()));
                timed(data,"home-return",s,()->onView(withId(201)).perform(click()));
                timed(data,"catalog-reopen",s,()->onView(withId(202)).perform(click()));
                timed(data,"group-open",s,()->onView(withText(R.string.ui_group_obtainx)).perform(scrollTo(),click()));
                timed(data,"group-back",s,()->{pressBack();onView(withId(R.id.hooklab_catalog_search)).check(matches(isDisplayed()));});
            }
        }
        JSONObject samples=new JSONObject();for(Map.Entry<String,JSONArray> e:data.entrySet())samples.put(e.getKey(),e.getValue());json("performance.json",new JSONObject().put("source",app().getString(R.string.hooklab_build_source)).put("unit","nanoseconds").put("real_activity",true).put("samples",samples));
    }
}
