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
import android.view.ViewGroup;
import android.widget.EditText;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import com.google.android.material.appbar.MaterialToolbar;
import com.google.android.material.navigation.NavigationBarView;
import android.view.View;
import android.widget.FrameLayout;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.UiDevice;
import com.mikeyphw.hooklab.HookLabApp;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.ui.MainActivity;
import com.mikeyphw.hooklab.packs.PackManagerActivity;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import com.mikeyphw.hooklab.runtime.pack.PackStore;
import android.widget.TextView;
import android.widget.Button;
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
import static androidx.test.espresso.matcher.ViewMatchers.withTagValue;
import static androidx.test.espresso.matcher.ViewMatchers.isDescendantOfA;
import static androidx.test.espresso.matcher.RootMatchers.withDecorView;
import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.is;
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
    private String phase="SETUP";
    static Context app(){return InstrumentationRegistry.getInstrumentation().getTargetContext();}
    private static File folder(){return new File(app().getFilesDir(),"uxm-calibration");}
    static void guard(){
        assertEquals(36,Build.VERSION.SDK_INT);
        assertTrue(Build.HARDWARE.contains("ranchu")||Build.HARDWARE.contains("goldfish"));
        assertTrue((app().getApplicationInfo().flags&ApplicationInfo.FLAG_DEBUGGABLE)!=0);
        assertNull(((HookLabApp)app().getApplicationContext()).currentService());
        assertTrue(folder().isDirectory()||folder().mkdirs());
    }
    static void json(String name,JSONObject o)throws Exception{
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
    interface Ready { boolean check(View root); }
    static <T extends View> T find(View v,Class<T> type){
        if(type.isInstance(v))return type.cast(v);
        if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++){T found=find(g.getChildAt(i),type);if(found!=null)return found;}}
        return null;
    }
    /** Observe real focused Activity and two consecutive stable samples, without repairing its state. */
    static View ready(ActivityScenario<MainActivity> s,Ready predicate){
        var ins=InstrumentationRegistry.getInstrumentation();View previous=null;
        for(int i=0;i<50;i++){
            ins.waitForIdleSync();final View[] observed={null};s.onActivity(a->{View root=a.getWindow().getDecorView();
                if(root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated()&&root.getWidth()>0&&root.getHeight()>0&&predicate.check(root))observed[0]=root;});
            if(observed[0]!=null&&observed[0]==previous)return observed[0];previous=observed[0];SystemClock.sleep(observed[0]==null?200:16);
        }
        throw new AssertionError("Focused hardware Activity or destination not ready");
    }
    static boolean route(View root,int menu,int title){
        NavigationBarView nav=root.findViewById(R.id.hooklab_primary_navigation);MaterialToolbar toolbar=find(root,MaterialToolbar.class);
        return nav!=null&&nav.getSelectedItemId()==menu&&toolbar!=null&&root.getContext().getString(title).contentEquals(toolbar.getTitle()==null?"":toolbar.getTitle());
    }
    static boolean catalog(View root,String query,boolean keyboard,boolean focused){
        return catalog(root,202,R.string.uxm_modules,query,keyboard,focused);
    }
    static boolean catalog(View root,int menu,int title,String query,boolean keyboard,boolean focused){
        EditText field=root.findViewById(R.id.hooklab_catalog_search);NavigationBarView nav=root.findViewById(R.id.hooklab_primary_navigation);
        WindowInsetsCompat insets=ViewCompat.getRootWindowInsets(root);Rect bounds=new Rect();
        return route(root,menu,title)&&field!=null&&field.isAttachedToWindow()&&field.isShown()&&field.isEnabled()&&field.getWidth()>0
            &&field.getHeight()>=Math.round(48*root.getResources().getDisplayMetrics().density)&&(!focused||field.getGlobalVisibleRect(bounds))&&query.contentEquals(field.getText())&&(!focused||field.hasFocus())
            &&insets!=null&&insets.isVisible(WindowInsetsCompat.Type.ime())==keyboard&&nav.isShown()==(nav instanceof com.google.android.material.navigationrail.NavigationRailView||!keyboard);
    }
    static void nav(ActivityScenario<MainActivity> s,int id){
        View root=ready(s,r->{NavigationBarView bar=r.findViewById(R.id.hooklab_primary_navigation);View item=bar==null?null:bar.findViewById(id);Rect b=new Rect();int min=Math.round(48*r.getResources().getDisplayMetrics().density);
            return item!=null&&item.isAttachedToWindow()&&item.isShown()&&item.isClickable()&&item.isEnabled()&&item.getGlobalVisibleRect(b)&&b.width()>=min&&b.height()>=min;});
        onView(allOf(withId(id),isDescendantOfA(withId(R.id.hooklab_primary_navigation)),isDisplayed())).inRoot(withDecorView(is(root))).perform(click());
    }
    static void frame(ActivityScenario<MainActivity> s)throws Exception{
        View observed=ready(s,r->true);CountDownLatch latch=new CountDownLatch(1);
        s.onActivity(a->{View root=a.getWindow().getDecorView();assertSame("Activity changed before frame request",observed,root);
            assertTrue(root.isHardwareAccelerated());android.view.ViewTreeObserver observer=root.getViewTreeObserver();assertTrue(observer.isAlive());
            observer.registerFrameCommitCallback(latch::countDown);root.invalidate();root.postInvalidateOnAnimation();});
        assertTrue("Frame commit missing",latch.await(10,TimeUnit.SECONDS));
        InstrumentationRegistry.getInstrumentation().waitForIdleSync();
    }
    @Test public void pairedSwatches()throws Exception{
        phase="SETUP";
        try{guard();captureSwatches();}catch(Exception|AssertionError failure){QaFailureEvidence.record(app(),"pairedSwatches",phase,failure);throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}
    }
    private void captureSwatches()throws Exception{
        var ins=InstrumentationRegistry.getInstrumentation();
        try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
            for(String theme:THEMES)for(int w:WIDTHS){
                phase="SWATCH_"+theme.toUpperCase(java.util.Locale.ROOT)+"_"+w;
                final Swatch[] v={null};s.onActivity(a->{Swatch x=new Swatch(a,w,theme);v[0]=x;assertEquals(2f,x.density,0f);FrameLayout.LayoutParams lp=new FrameLayout.LayoutParams(w*2,HEIGHT*2,Gravity.CENTER);a.addContentView(x,lp);x.bringToFront();});
                frame(s);UiDevice.getInstance(ins).waitForIdle(1000);final Rect bounds=new Rect();s.onActivity(a->{int[] pos=new int[2];v[0].getLocationOnScreen(pos);bounds.set(pos[0],pos[1],pos[0]+v[0].getWidth(),pos[1]+v[0].getHeight());assertEquals(w*2,bounds.width());assertEquals(HEIGHT*2,bounds.height());assertTrue(v[0].isHardwareAccelerated());Rect visible=new Rect();assertTrue(v[0].getGlobalVisibleRect(visible));assertEquals(bounds.width(),visible.width());assertEquals(bounds.height(),visible.height());});
                String key=theme+"-"+w;Bitmap b=ins.getUiAutomation().takeScreenshot();assertNotNull(b);try{assertTrue(bounds.left>=0&&bounds.top>=0&&bounds.right<=b.getWidth()&&bounds.bottom<=b.getHeight());png(key+".png",b);json(key+".json",new JSONObject().put("source",app().getString(R.string.hooklab_build_source)).put("fixture","independent-platform-swatch-v1").put("theme",theme).put("width_dp",w).put("height_dp",HEIGHT).put("density",2).put("hardware_accelerated",true).put("bounds_px",new JSONArray().put(bounds.left).put(bounds.top).put(bounds.right).put(bounds.bottom)).put("screen_px",new JSONArray().put(b.getWidth()).put(b.getHeight())));}finally{b.recycle();}
                s.onActivity(a->((android.view.ViewGroup)v[0].getParent()).removeView(v[0]));
            }
        }
    }
    // The hosted adaptive matrix already establishes the actual rotation through
    // UiAutomation before the Activity launch. A WindowManager settings readback
    // alone is not a witness: the emulator launcher can insist on portrait.
    static int calibrationRotation(){
        String value=InstrumentationRegistry.getArguments().getString("uxm_calibration_rotation","");
        if(value.isEmpty())return -1;assertTrue("Invalid calibration rotation",value.equals("0")||value.equals("1"));return Integer.parseInt(value);
    }
    static void prepareCalibrationOrientation(int rotation){
        if(rotation==-1)return;assertTrue(rotation==0||rotation==1);
        assertTrue("Calibration rotation freeze refused",InstrumentationRegistry.getInstrumentation().getUiAutomation().setRotation(rotation==1
                ?android.app.UiAutomation.ROTATION_FREEZE_90:android.app.UiAutomation.ROTATION_FREEZE_0));
    }
    static void awaitCalibrationOrientation(ActivityScenario<MainActivity> s,int rotation,int[] screen){
        if(rotation==-1)return;
        var ins=InstrumentationRegistry.getInstrumentation();View previous=null;int stable=0;
        for(int i=0;i<50;i++){
            ins.waitForIdleSync();final View[] observed={null};
            // Observe only the real resumed MainActivity. Avoid blocking on a
            // stale ActivityScenario instance while it is being recreated.
            ins.runOnMainSync(()->{
                var resumed=androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(androidx.test.runner.lifecycle.Stage.RESUMED);
                if(resumed.size()!=1)return;android.app.Activity a=resumed.iterator().next();
                if(!(a instanceof MainActivity)||a.isFinishing()||a.isDestroyed())return;
                View root=a.getWindow().getDecorView();android.view.Display display=root.getDisplay();if(display==null)return;
                android.graphics.Point size=new android.graphics.Point();display.getRealSize(size);
                if(root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated()&&display.getRotation()==rotation
                    &&a.getResources().getConfiguration().orientation==(rotation==1?android.content.res.Configuration.ORIENTATION_LANDSCAPE:android.content.res.Configuration.ORIENTATION_PORTRAIT)
                    &&(rotation==1?size.x>size.y:size.x<size.y)&&(screen==null||(size.x==screen[0]&&size.y==screen[1])))observed[0]=root;
            });
            stable=observed[0]!=null&&observed[0]==previous?stable+1:observed[0]!=null?1:0;
            if(stable>=2)return;previous=observed[0];
            // Bounded reassertion of the same requested orientation; no fallback.
            if(i==10||i==25){prepareCalibrationOrientation(rotation);stable=0;previous=null;}
            SystemClock.sleep(200);
        }
        throw new AssertionError("Requested calibration Activity orientation not stably observed");
    }
    private static JSONObject viewportEvidence(View root,Bitmap screenshot)throws Exception{
        android.view.WindowInsets in=root.getRootWindowInsets();assertNotNull(in);
        android.graphics.Insets bars=in.getInsetsIgnoringVisibility(android.view.WindowInsets.Type.systemBars()|android.view.WindowInsets.Type.displayCutout());
        return new JSONObject().put("source",app().getString(R.string.hooklab_build_source))
                .put("density",root.getResources().getDisplayMetrics().density)
                .put("rotation",root.getDisplay().getRotation())
                .put("insets_px",new JSONArray().put(bars.left).put(bars.top).put(bars.right).put(bars.bottom))
                .put("screen_px",new JSONArray().put(screenshot.getWidth()).put(screenshot.getHeight()))
                .put("hardware_accelerated",root.isHardwareAccelerated());
    }
    @Test public void fullViewportWitness()throws Exception{
        phase="FULL_VIEWPORT_GUARD";
        try{
            guard();var ins=InstrumentationRegistry.getInstrumentation();
            phase="FULL_VIEWPORT_ORIENTATION";int rotation=calibrationRotation();prepareCalibrationOrientation(rotation);
            phase="FULL_VIEWPORT_LAUNCH";
            try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
                phase="FULL_VIEWPORT_ORIENTATION_READY";awaitCalibrationOrientation(s,rotation,null);
                phase="FULL_VIEWPORT_FRAME";UxmM04RepositoryCandidateTest.viewportFrame(s);
                phase="FULL_VIEWPORT_CAPTURE";Bitmap b=ins.getUiAutomation().takeScreenshot();assertNotNull(b);
                try{
                    JSONObject[] result={null};s.onActivity(a->{try{result[0]=viewportEvidence(a.getWindow().getDecorView(),b);
                        if(rotation!=-1){assertEquals(rotation,result[0].getInt("rotation"));assertTrue(rotation==1?b.getWidth()>b.getHeight():b.getWidth()<b.getHeight());}
                    }catch(Exception e){throw new AssertionError(e);}});
                    phase="FULL_VIEWPORT_WRITE";json("viewport.json",result[0]);
                }finally{b.recycle();}
            }
        }catch(Exception|AssertionError|LinkageError failure){QaFailureEvidence.record(app(),"fullViewportWitness",phase,failure);throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}
    }
    /** Neutral full-screen composition. Never a product screenshot or admitted route. */
    private static final class Composition extends View {
        final int w,h;final boolean rail;final float d;final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);final int[] colors;
        Composition(Context a,int w,int h,String theme){super(a);this.w=w;this.h=h;d=getResources().getDisplayMetrics().density;rail=w>=600;
            String[] c=theme.equals("dark")?new String[]{"#111318","#191c23","#232730","#343943","#e8eaf0","#a7afbf","#bed0ff","#172b52","#9bd7b0","#f4ca87","#ffb4ab"}:new String[]{"#f7f8fc","#ffffff","#e9edf5","#d7dce6","#1b2331","#536073","#315b9c","#ffffff","#256b42","#805100","#9c302c"};colors=new int[c.length];for(int i=0;i<c.length;i++)colors[i]=Color.parseColor(c[i]);
        }
        void box(Canvas a,float l,float t,float r,float b,float radius,int color){p.setStyle(Paint.Style.FILL);p.setColor(colors[color]);a.drawRoundRect(l,t,r,b,radius,radius,p);}
        void text(Canvas a,String label,float x,float y,float sp,int color,boolean bold){p.setStyle(Paint.Style.FILL);p.setColor(colors[color]);p.setTypeface(Typeface.create("sans-serif",bold?Typeface.BOLD:Typeface.NORMAL));p.setTextSize(sp);a.drawText(label,x,y,p);}
        void icon(Canvas a,float x,float y){p.setColor(colors[6]);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(2);a.drawRoundRect(x,y,x+18,y+18,3,3,p);a.drawLine(x+4,y+9,x+14,y+9,p);a.drawLine(x+9,y+4,x+9,y+14,p);p.setStyle(Paint.Style.FILL);}
        @Override protected void onDraw(Canvas a){assertTrue(a.isHardwareAccelerated());a.save();a.scale(d,d);float x=rail?88:0,r=w-16;
            box(a,0,0,w,h,0,0);box(a,x,0,w,64,0,1);icon(a,x+20,22);text(a,"Neutral route",x+52,40,20,4,true);
            text(a,"Neutral composition",x+16,104,27,4,true);text(a,"Calibration only · 11 sp",x+16,126,11,5,false);
            box(a,x+16,146,r,198,22,2);icon(a,x+30,163);text(a,"Search sample",x+60,178,15,5,false);
            for(int i=0;i<3;i++){float top=214+i*104;box(a,x+16,top,r,top+92,16,1);icon(a,x+30,top+16);text(a,"Example item "+(i+1),x+60,top+30,15,4,true);text(a,"Wrapped secondary line",x+30,top+53,13,5,false);text(a,"Second line · mixed weights",x+30,top+73,11,5,false);}
            box(a,x+16,534,r,596,14,2);text(a,"Confirmed",x+30,558,15,8,true);text(a,"Pending",x+30,580,13,9,false);
            box(a,x+16,612,r,660,16,6);text(a,"Review sample",x+30,643,15,7,true);
            if(rail){box(a,0,0,88,h,0,1);for(int i=0;i<4;i++){icon(a,35,90+i*88);text(a,"Tab "+(i+1),26,126+i*88,11,5,false);}}
            else {box(a,0,h-56,w,h,0,1);for(int i=0;i<4;i++){float q=(i+.5f)*w/4;icon(a,q-9,h-48);text(a,"Tab "+(i+1),q-14,h-13,11,5,false);}}
            a.restore();
        }
    }
    private static int[] ints(JSONArray values,int count)throws Exception{
        assertEquals(count,values.length());int[] result=new int[count];
        for(int i=0;i<count;i++)result[i]=values.getInt(i);
        return result;
    }
    private static int[] windowInsets(View root){
        android.view.WindowInsets in=root.getRootWindowInsets();assertNotNull("Missing window insets",in);
        android.graphics.Insets bars=in.getInsetsIgnoringVisibility(android.view.WindowInsets.Type.systemBars()|android.view.WindowInsets.Type.displayCutout());
        return new int[]{bars.left,bars.top,bars.right,bars.bottom};
    }
    private static boolean placementReady(View root,View fixture,int[] bounds){
        if(fixture==null||fixture.getParent()!=root||!fixture.isAttachedToWindow()||!fixture.isShown()||!fixture.isHardwareAccelerated()||!fixture.isLaidOut()||fixture.isLayoutRequested())return false;
        int[] p=new int[2];fixture.getLocationOnScreen(p);Rect visible=new Rect();
        return p[0]==bounds[0]&&p[1]==bounds[1]&&fixture.getWidth()==bounds[2]-bounds[0]&&fixture.getHeight()==bounds[3]-bounds[1]
            &&fixture.getGlobalVisibleRect(visible)&&visible.width()==fixture.getWidth()&&visible.height()==fixture.getHeight();
    }
    @Test public void fullComposition()throws Exception{
        phase="FULL_COMPOSITION_GUARD";
        try{guard();captureFullComposition();}
        catch(Exception|AssertionError|LinkageError failure){QaFailureEvidence.record(app(),"fullComposition",phase,failure);throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}
    }
    private void captureFullComposition()throws Exception{
        phase="FULL_COMPOSITION_SPEC";
        JSONObject spec=new JSONObject(QaFixtureInput.readUtf8(new File(folder(),"full-spec.json")));
        int w=spec.getInt("width"),h=spec.getInt("height");String theme=spec.getString("theme");
        String routeHash=spec.optString("route_spec_sha256", "");
        final JSONObject routeSpec;
        if(spec.has("route_spec_sha256")){
            assertTrue(routeHash.matches("[0-9a-f]{64}"));String raw=QaFixtureInput.readUtf8(new File(folder(),"route-spec.json"));assertEquals(routeHash,NeutralRouteComposition.sha(raw));routeSpec=new JSONObject(raw);
        }else routeSpec=null;
        assertTrue((w==320&&h==720)||(w==360&&h==800)||(w==390&&h==844)||(w==1024&&h==844)||(routeSpec!=null&&w==360&&h==500)||(routeSpec!=null&&NeutralRouteComposition.workspaceViewport(routeSpec.getString("case"),w,h,theme)));assertTrue(theme.equals("dark")||theme.equals("light"));
        int[] screen=ints(spec.getJSONArray("screen_px"),2),insets=ints(spec.getJSONArray("insets_px"),4);
        int rotation=spec.getInt("rotation");assertEquals(w>h?1:0,rotation);assertEquals("Runner and fixture rotation differ",rotation,calibrationRotation());
        int[] bounds=FullViewportPlacement.bounds(screen,insets,w*2,h*2);
        var ins=InstrumentationRegistry.getInstrumentation();phase="FULL_COMPOSITION_ORIENTATION";prepareCalibrationOrientation(rotation);
        phase="FULL_COMPOSITION_LAUNCH";
        try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
            phase="FULL_COMPOSITION_ORIENTATION_READY";awaitCalibrationOrientation(s,rotation,screen);
            phase="FULL_COMPOSITION_INITIAL_FRAME";frame(s);
            final View[] fixture={null};
            try{
                phase="FULL_COMPOSITION_ATTACH";
                s.onActivity(a->{
                    View root=a.getWindow().getDecorView();assertTrue("Expected FrameLayout decor",root instanceof FrameLayout);
                    assertEquals("Orientation changed after viewport witness",rotation,root.getDisplay().getRotation());
                    assertArrayEquals("Insets changed after viewport witness",insets,windowInsets(root));
                    FrameLayout parent=(FrameLayout)root;int[] p=new int[2];parent.getLocationOnScreen(p);
                    int[] margin=FullViewportPlacement.margins(bounds,p,new int[]{parent.getPaddingLeft(),parent.getPaddingTop(),parent.getPaddingRight(),parent.getPaddingBottom()},parent.getWidth(),parent.getHeight());
                    View c;
                    try{c=routeSpec==null?new Composition(a,w,h,theme):new NeutralRouteComposition(a,routeSpec,w,h,theme);}catch(Exception failure){throw new AssertionError(failure);}
                    assertEquals(2f,c.getResources().getDisplayMetrics().density,0f);
                    FrameLayout.LayoutParams lp=new FrameLayout.LayoutParams(w*2,h*2,Gravity.TOP|Gravity.LEFT);
                    lp.leftMargin=margin[0];lp.topMargin=margin[1];parent.addView(c,lp);fixture[0]=c;c.bringToFront();c.requestLayout();c.invalidate();
                });
                // The content frame can be smaller or padded differently from the real window.
                // Use the measured decor host, then require the exact actual laid-out visible rectangle.
                phase="FULL_COMPOSITION_LAYOUT";ready(s,root->placementReady(root,fixture[0],bounds));
                phase="FULL_COMPOSITION_FRAME";frame(s);
                phase="FULL_COMPOSITION_CAPTURE";Bitmap b=ins.getUiAutomation().takeScreenshot();assertNotNull(b);
                try{
                    phase="FULL_COMPOSITION_GEOMETRY";JSONObject[] result={null};
                    s.onActivity(a->{try{
                        View root=a.getWindow().getDecorView(),v=fixture[0];JSONObject info=viewportEvidence(root,b);
                        assertEquals("Screen width changed",screen[0],b.getWidth());assertEquals("Screen height changed",screen[1],b.getHeight());
                        assertEquals("Orientation changed at capture",rotation,info.getInt("rotation"));
                        assertArrayEquals("Insets changed at capture",insets,ints(info.getJSONArray("insets_px"),4));
                        assertTrue("Fixture clipped or displaced",placementReady(root,v,bounds));
                        int[] p=new int[2];v.getLocationOnScreen(p);
                        result[0]=info.put("fixture",routeSpec==null?"neutral-full-composition-v1":"neutral-route-v1").put("viewport",new JSONArray().put(w).put(h)).put("theme",theme).put("bounds_px",new JSONArray().put(p[0]).put(p[1]).put(p[0]+v.getWidth()).put(p[1]+v.getHeight()));
                        if(routeSpec!=null)result[0].put("route_spec_sha256",routeHash);
                    }catch(Exception e){throw new AssertionError(e);}});
                    phase="FULL_COMPOSITION_WRITE";png("full.png",b);json("full.json",result[0]);
                }finally{b.recycle();}
            }finally{
                if(fixture[0]!=null)s.onActivity(a->{if(fixture[0].getParent() instanceof ViewGroup)((ViewGroup)fixture[0].getParent()).removeView(fixture[0]);});
            }
        }
    }
    private interface Action{void run()throws Exception;}
    private void timed(Map<String,JSONArray> data,int sample,String name,ActivityScenario<MainActivity> s,Action a,Ready destination)throws Exception{
        String key="PERF_"+sample+"_"+name.replace('-','_').toUpperCase(java.util.Locale.ROOT);
        phase=key+"_ACTION";long start=SystemClock.elapsedRealtimeNanos();a.run();
        phase=key+"_READY";ready(s,destination);
        phase=key+"_FRAME";frame(s);long elapsed=SystemClock.elapsedRealtimeNanos()-start;
        assertTrue(elapsed>0);data.computeIfAbsent(name,k->new JSONArray()).put(elapsed);
    }
    @Test public void m03CandidatePerformance()throws Exception{
        try{
        phase="M03_SETUP";guard();com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.beginProgress();Context ctx=app();PackStore store=new PackStore(new File(ctx.getFilesDir(),"hookpacks").toPath());String before=store.state().reviewDigest();Map<String,?> appearance=new LinkedHashMap<>(ctx.getSharedPreferences("appearance",Context.MODE_PRIVATE).getAll());Map<String,JSONArray> data=new LinkedHashMap<>();
        for(String module:new String[]{"chatgpt"}){phase="M03_FAILED_READBACK";com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.failedReadback(module);phase="M03_USE_LATEST";com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.useLatest(module);phase="M03_LIFECYCLE";com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.lifecycle(module);for(int i=0;i<7;i++){phase="M03_MEASURE_"+(i+1);com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.trial(i+1);com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.measure(module,data);phase="M03_CONFLICT_"+(i+1);com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.conflict(module,data);}}
        phase="M03_WRITE";com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.endProgress();assertEquals(appearance,ctx.getSharedPreferences("appearance",Context.MODE_PRIVATE).getAll());assertEquals(before,store.state().reviewDigest());guard();JSONObject samples=new JSONObject();for(var e:data.entrySet())samples.put(e.getKey(),e.getValue());json("m03-candidate-performance.json",new JSONObject().put("source",ctx.getString(R.string.hooklab_build_source)).put("unit","nanoseconds").put("real_activity",true).put("scope","candidate-m03-synthetic-service").put("synthetic_framework_only",true).put("independent_fixture_server_readback",true).put("cancel_no_write",true).put("installed_state_unchanged",true).put("appearance_unchanged",true).put("before_state_sha256",before).put("after_state_sha256",store.state().reviewDigest()).put("samples",samples));
        }catch(Exception|AssertionError|LinkageError failure){phase=com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.currentPhase(phase);QaFailureEvidence.record(app(),"m03CandidatePerformance",phase,failure);throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}
        finally{com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.endProgress();}
    }
    @Test public void m03CandidateDraftStage()throws Exception{phase="M03_STAGE";try{guard();Context ctx=app();PackStore store=new PackStore(new File(ctx.getFilesDir(),"hookpacks").toPath());String before=store.state().reviewDigest();var args=InstrumentationRegistry.getArguments();JSONObject row=com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.stage(args.getString("m03_module"),args.getString("m03_nonce"));assertEquals(before,store.state().reviewDigest());guard();json("m03-candidate-stage.json",row.put("source",ctx.getString(R.string.hooklab_build_source)).put("before_state_sha256",before).put("after_state_sha256",store.state().reviewDigest()));}catch(Exception|AssertionError|LinkageError failure){QaFailureEvidence.record(app(),"m03CandidateDraftStage",phase,failure);throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}}
    @Test public void m03CandidateDraftRestore()throws Exception{phase="M03_RESTORE";try{guard();Context ctx=app();PackStore store=new PackStore(new File(ctx.getFilesDir(),"hookpacks").toPath());String before=store.state().reviewDigest();var args=InstrumentationRegistry.getArguments();JSONObject row=com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.restore(args.getString("m03_module"),args.getString("m03_nonce"),Integer.parseInt(args.getString("m03_previous_pid")),args.getString("m03_revision"));assertEquals(before,store.state().reviewDigest());guard();json("m03-candidate-restore.json",row.put("source",ctx.getString(R.string.hooklab_build_source)).put("before_state_sha256",before).put("after_state_sha256",store.state().reviewDigest()));}catch(Exception|AssertionError|LinkageError failure){QaFailureEvidence.record(app(),"m03CandidateDraftRestore",phase,failure);throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}}
    @Test public void realActivityPerformance()throws Exception{
        phase="SETUP";
        try{guard();measurePerformance();}catch(Exception|AssertionError failure){QaFailureEvidence.record(app(),"realActivityPerformance",phase,failure);throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}
    }
    private void measurePerformance()throws Exception{
        Map<String,JSONArray> data=new LinkedHashMap<>();
        for(int i=1;i<=3;i++){
            // Legacy native baseline intentionally visits By app and persists it.
            // Isolate only the catalog fixture, outside all measured intervals.
            phase="SETUP";assertTrue(app().getSharedPreferences("appearance",Context.MODE_PRIVATE).edit()
                .remove("catalog.view").remove("catalog.search").remove("catalog.scroll")
                .remove("catalog.expanded.group").remove("catalog.expanded.app").remove("catalog.search.collapsed")
                .remove("uxm.catalog.modules.query").remove("uxm.catalog.modules.scroll").remove("uxm.catalog.modules.filter")
                .remove("uxm.catalog.apps.query").remove("uxm.catalog.apps.scroll").remove("uxm.catalog.apps.filter").commit());
            phase="PERF_"+i+"_LAUNCH_ACTION";
            long start=SystemClock.elapsedRealtimeNanos();try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
                phase="PERF_"+i+"_LAUNCH_READY";ready(s,r->route(r,201,R.string.app_name));phase="PERF_"+i+"_LAUNCH_FRAME";frame(s);
                long elapsed=SystemClock.elapsedRealtimeNanos()-start;assertTrue(elapsed>0);data.computeIfAbsent("launch",k->new JSONArray()).put(elapsed);
                timed(data,i,"catalog-open",s,()->nav(s,202),r->catalog(r,"",false,false));
                timed(data,i,"search-edit",s,()->{View root=ready(s,r->catalog(r,"",false,false));onView(withId(R.id.hooklab_catalog_search)).inRoot(withDecorView(is(root))).perform(scrollTo(),click());
                    ready(s,r->catalog(r,"",true,true));onView(withId(R.id.hooklab_catalog_search)).perform(replaceText("ObtainX"));},r->catalog(r,"ObtainX",true,true));
                timed(data,i,"search-clear",s,()->{onView(withId(R.id.hooklab_catalog_search)).perform(replaceText(""));closeSoftKeyboard();},r->catalog(r,"",false,true));
                timed(data,i,"catalog-recreate",s,s::recreate,r->catalog(r,"",false,true));
                timed(data,i,"diagnostics-open",s,()->{nav(s,201);onView(androidx.test.espresso.matcher.ViewMatchers.withText(R.string.ui06_open_diagnostics)).perform(scrollTo(),click());},r->route(r,201,R.string.diagnostics));
                timed(data,i,"home-return",s,()->pressBack(),r->route(r,201,R.string.app_name));
                timed(data,i,"catalog-reopen",s,()->nav(s,202),r->catalog(r,"",false,false));
                phase="PERF_"+i+"_GROUP_OPEN_ACTION";long openStart=SystemClock.elapsedRealtimeNanos();
                onView(withTagValue(is((Object)"r02:open:obtainx"))).perform(scrollTo(),click());
                phase="PERF_"+i+"_GROUP_OPEN_READY";View workspace=awaitResumedWorkspace("obtainx");
                phase="PERF_"+i+"_GROUP_OPEN_FRAME";commitWorkspaceFrame(workspace);data.computeIfAbsent("group-open",k->new JSONArray()).put(SystemClock.elapsedRealtimeNanos()-openStart);
                timed(data,i,"group-back",s,()->pressBack(),r->catalog(r,"",false,false));
            }
        }
        phase="WRITE_PERFORMANCE";JSONObject samples=new JSONObject();for(Map.Entry<String,JSONArray> e:data.entrySet())samples.put(e.getKey(),e.getValue());json("performance.json",new JSONObject().put("source",app().getString(R.string.hooklab_build_source)).put("unit","nanoseconds").put("real_activity",true).put("samples",samples));
    }

    private static View awaitResumedWorkspace(String module){
        var ins=InstrumentationRegistry.getInstrumentation();View previous=null;
        String selected=app().getString(R.string.mod03_configure)+" · "+app().getString(R.string.mod03_selected);
        for(int i=0;i<75;i++){
            ins.waitForIdleSync();final View[] observed={null};ins.runOnMainSync(()->{
                for(android.app.Activity activity:androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(androidx.test.runner.lifecycle.Stage.RESUMED)){
                    if(!(activity instanceof PackManagerActivity)||!module.equals(activity.getIntent().getStringExtra("module_id")))continue;
                    View root=activity.getWindow().getDecorView();if(root.hasWindowFocus()&&root.isHardwareAccelerated()&&workspaceControl(root,selected,true))observed[0]=root;
                }
            });
            if(observed[0]!=null&&observed[0]==previous)return observed[0];previous=observed[0];SystemClock.sleep(observed[0]==null?200:16);
        }
        throw new AssertionError("Selected workspace not ready");
    }
    private static void commitWorkspaceFrame(View root)throws Exception{
        CountDownLatch latch=new CountDownLatch(1);var ins=InstrumentationRegistry.getInstrumentation();
        ins.runOnMainSync(()->{assertTrue(root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated());assertTrue(root.getViewTreeObserver().isAlive());root.getViewTreeObserver().registerFrameCommitCallback(latch::countDown);root.invalidate();root.postInvalidateOnAnimation();});
        assertTrue("Workspace frame commit missing",latch.await(10,TimeUnit.SECONDS));ins.waitForIdleSync();
    }

    /** Measure existing module navigation only. These are not migrated route budgets. */
    private static boolean workspaceControl(View v,String label,boolean button){
        if(v instanceof TextView&&((v instanceof Button)==button)&&v.isAttachedToWindow()&&v.isShown()&&v.isEnabled()&&label.contentEquals(((TextView)v).getText()))return true;
        if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++)if(workspaceControl(g.getChildAt(i),label,button))return true;}
        return false;
    }
    private static int workspaceIndex(int tab){
        if(tab==R.string.mod03_overview)return 0;if(tab==R.string.mod03_configure)return 1;
        if(tab==R.string.mod03_logs)return 2;if(tab==R.string.mod03_versions)return 3;
        throw new IllegalArgumentException("unknown workspace tab");
    }
    private static View workspaceTagged(View v,String tag){
        if(tag.equals(v.getTag()))return v;
        if(v instanceof ViewGroup){ViewGroup group=(ViewGroup)v;for(int i=0;i<group.getChildCount();i++){View found=workspaceTagged(group.getChildAt(i),tag);if(found!=null)return found;}}
        return null;
    }
    private static View workspaceReady(ActivityScenario<PackManagerActivity> s,String title,int tab){
        var ins=InstrumentationRegistry.getInstrumentation();TransitionReadiness stable=new TransitionReadiness();
        String label=app().getString(tab),selected=label+" · "+app().getString(R.string.mod03_selected);int index=workspaceIndex(tab);
        for(int i=0;i<75;i++){
            ins.waitForIdleSync();final View[] observed={null};final boolean[] ready={false};s.onActivity(a->{
                View root=a.getWindow().getDecorView();MaterialToolbar toolbar=find(root,MaterialToolbar.class);
                View button=workspaceTagged(root,"uxm02:tab:"+index),heading=workspaceTagged(root,"uxm02:heading:"+index);
                var missing=java.util.EnumSet.noneOf(TransitionReadiness.Condition.class);
                if(!root.isAttachedToWindow())missing.add(TransitionReadiness.Condition.ATTACHED);
                if(!root.hasWindowFocus())missing.add(TransitionReadiness.Condition.FOCUSED);
                if(!root.isHardwareAccelerated())missing.add(TransitionReadiness.Condition.HARDWARE);
                if(root.getWidth()<=0||root.getHeight()<=0)missing.add(TransitionReadiness.Condition.SIZE);
                if(toolbar==null||!title.contentEquals(toolbar.getTitle()==null?"":toolbar.getTitle()))missing.add(TransitionReadiness.Condition.TITLE);
                if(!(button instanceof Button)||!button.isSelected()||!selected.contentEquals(((Button)button).getText()))missing.add(TransitionReadiness.Condition.SELECTED);
                if(button==null||!button.isAttachedToWindow()||!button.isShown()||!button.isEnabled())missing.add(TransitionReadiness.Condition.ENABLED);
                if(!(heading instanceof TextView)||heading instanceof Button||!heading.isAttachedToWindow()||!heading.isShown()||!heading.isEnabled()||!label.contentEquals(((TextView)heading).getText()))missing.add(TransitionReadiness.Condition.HEADING);
                ready[0]=missing.isEmpty();if(stable.observe(root,button,heading,null,missing))observed[0]=root;
            });
            if(observed[0]!=null)return observed[0];SystemClock.sleep(ready[0]?16:200);
        }
        throw stable.failure(TransitionReadiness.Operation.WORKSPACE_DESTINATION);
    }
    private static void workspaceFrame(ActivityScenario<PackManagerActivity> s,String title,int tab)throws Exception{
        View observed=workspaceReady(s,title,tab);CountDownLatch latch=new CountDownLatch(1);
        s.onActivity(a->{View root=a.getWindow().getDecorView();assertSame("Workspace changed before frame request",observed,root);assertTrue(root.isHardwareAccelerated());android.view.ViewTreeObserver observer=root.getViewTreeObserver();assertTrue(observer.isAlive());observer.registerFrameCommitCallback(latch::countDown);root.invalidate();root.postInvalidateOnAnimation();});
        assertTrue("Workspace frame commit missing",latch.await(10,TimeUnit.SECONDS));InstrumentationRegistry.getInstrumentation().waitForIdleSync();
    }
    private void workspaceElapsed(Map<String,JSONArray> data,int sample,String operation,ActivityScenario<PackManagerActivity> s,String title,int tab,long start)throws Exception{
        String key="WORKSPACE_"+sample+"_"+operation.replace('-','_').toUpperCase(java.util.Locale.ROOT);
        phase=key+"_READY";workspaceReady(s,title,tab);phase=key+"_FRAME";workspaceFrame(s,title,tab);long elapsed=SystemClock.elapsedRealtimeNanos()-start;assertTrue(elapsed>0);data.computeIfAbsent(operation,k->new JSONArray()).put(elapsed);
    }
    private void workspaceAction(Map<String,JSONArray> data,int sample,String operation,ActivityScenario<PackManagerActivity> s,String title,int tab,Action action)throws Exception{
        phase="WORKSPACE_"+sample+"_"+operation.replace('-','_').toUpperCase(java.util.Locale.ROOT)+"_ACTION";long start=SystemClock.elapsedRealtimeNanos();action.run();workspaceElapsed(data,sample,operation,s,title,tab,start);
    }
    private static void workspaceTab(int label){
        var target=allOf(androidx.test.espresso.matcher.ViewMatchers.isAssignableFrom(Button.class),withTagValue(is((Object)("uxm02:tab:"+workspaceIndex(label)))),androidx.test.espresso.matcher.ViewMatchers.withText(label));
        TransitionActions.scrollClickReady(target,null,null,TransitionReadiness.Operation.WORKSPACE_TAB);
    }
    private static java.util.List<View> workspaceTabs(ActivityScenario<PackManagerActivity> s){
        java.util.List<View> result=new java.util.ArrayList<>();
        s.onActivity(a->{for(int i=0;i<4;i++){View button=workspaceTagged(a.getWindow().getDecorView(),"uxm02:tab:"+i);assertNotNull(button);result.add(button);}});
        return result;
    }
    private static void sameWorkspaceTabs(ActivityScenario<PackManagerActivity> s,java.util.List<View> expected){
        java.util.List<View> actual=workspaceTabs(s);for(int i=0;i<4;i++)assertSame("Workspace tab replaced during ordinary render",expected.get(i),actual.get(i));
    }
    @Test public void workspacePerformance()throws Exception{
        phase="WORKSPACE_SETUP";
        try{
            guard();PackStore store=new PackStore(new File(app().getFilesDir(),"hookpacks").toPath());String before=store.state().reviewDigest();Map<String,JSONArray> data=new LinkedHashMap<>();String after=null;Throwable primary=null;
            try{
                for(String module:new String[]{"chatgpt"}){
                    String title=null;for(var d:BuiltinRegistry.current().modules())if(d.id.equals(module))title=d.title;assertNotNull(title);final String expected=title;
                    for(int i=1;i<=3;i++){
                        phase="WORKSPACE_"+i+"_"+module.toUpperCase(java.util.Locale.ROOT)+"_OPEN_ACTION";long start=SystemClock.elapsedRealtimeNanos();
                        try(ActivityScenario<PackManagerActivity> s=ActivityScenario.launch(PackManagerActivity.appsIntent(app(),module))){
                            workspaceElapsed(data,i,module+"-open",s,expected,R.string.mod03_overview,start);
                            var beforeTabs=workspaceTabs(s);
                            workspaceAction(data,i,module+"-configure",s,expected,R.string.mod03_configure,()->workspaceTab(R.string.mod03_configure));sameWorkspaceTabs(s,beforeTabs);
                            workspaceAction(data,i,module+"-recreate",s,expected,R.string.mod03_configure,s::recreate);
                            var recreatedTabs=workspaceTabs(s);for(int j=0;j<4;j++)assertNotSame(beforeTabs.get(j),recreatedTabs.get(j));
                            workspaceAction(data,i,module+"-logs",s,expected,R.string.mod03_logs,()->workspaceTab(R.string.mod03_logs));sameWorkspaceTabs(s,recreatedTabs);
                            workspaceAction(data,i,module+"-versions",s,expected,R.string.mod03_versions,()->workspaceTab(R.string.mod03_versions));sameWorkspaceTabs(s,recreatedTabs);
                            workspaceAction(data,i,module+"-overview",s,expected,R.string.mod03_overview,()->workspaceTab(R.string.mod03_overview));sameWorkspaceTabs(s,recreatedTabs);
                        }
                    }
                }
            }catch(Exception|AssertionError|LinkageError failure){primary=failure;throw failure;}
            finally{
                try{after=store.state().reviewDigest();assertEquals("Read-only module measurements changed installed state",before,after);assertNull(((HookLabApp)app().getApplicationContext()).currentService());}
                catch(Exception|AssertionError|LinkageError cleanup){if(primary==null)throw cleanup;primary.addSuppressed(cleanup);}
            }
            phase="WORKSPACE_WRITE";JSONObject samples=new JSONObject();for(Map.Entry<String,JSONArray> e:data.entrySet())samples.put(e.getKey(),e.getValue());json("workspace-performance.json",new JSONObject().put("source",app().getString(R.string.hooklab_build_source)).put("unit","nanoseconds").put("real_activity",true).put("scope","legacy-module-actions").put("installed_state_unchanged",true).put("before_state_sha256",before).put("after_state_sha256",after).put("samples",samples));
        }catch(Exception|AssertionError|LinkageError failure){QaFailureEvidence.record(app(),"workspacePerformance",phase,failure);throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}
    }
    private static View awaitM02Hook(String hookId){
        var ins=InstrumentationRegistry.getInstrumentation();View previous=null;
        long deadline=SystemClock.elapsedRealtime()+15_000;
        while(SystemClock.elapsedRealtime()<deadline){
            ins.waitForIdleSync();final View[] observed={null};ins.runOnMainSync(()->{
                for(android.app.Activity activity:androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(androidx.test.runner.lifecycle.Stage.RESUMED)){
                    if(!(activity instanceof MainActivity)||!hookId.equals(activity.getIntent().getStringExtra("hook_id")))continue;
                    View root=activity.getWindow().getDecorView();MaterialToolbar toolbar=find(root,MaterialToolbar.class);
                    if(root.isAttachedToWindow()&&root.hasWindowFocus()&&root.isHardwareAccelerated()&&toolbar!=null&&app().getString(R.string.r02_hook_configuration).contentEquals(toolbar.getTitle())&&workspaceControl(root,app().getString(R.string.ui_tweak_setting),false))observed[0]=root;
                }
            });
            if(observed[0]!=null&&observed[0]==previous)return observed[0];previous=observed[0];SystemClock.sleep(Math.min(16,Math.max(0,deadline-SystemClock.elapsedRealtime())));
        }
        throw new AssertionError("Hook activation route not ready");
    }
    @Test public void m02CandidatePerformance()throws Exception{
        phase="M02_SETUP";
        try{
            guard();Context ctx=app();android.content.SharedPreferences prefs=ctx.getSharedPreferences("appearance",Context.MODE_PRIVATE);
            Map<String,?> original=new LinkedHashMap<>(prefs.getAll());PackStore store=new PackStore(new File(ctx.getFilesDir(),"hookpacks").toPath());
            String before=store.state().reviewDigest();Map<String,JSONArray> data=new LinkedHashMap<>();Throwable primary=null;
            try{
                for(int i=1;i<=7;i++){
                    phase="M02_CATALOG_SETUP";assertTrue(prefs.edit().remove("catalog.view").remove("catalog.search").remove("catalog.scroll").remove("catalog.expanded.group").remove("catalog.expanded.app").remove("catalog.search.collapsed").commit());
                    try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
                        ready(s,r->route(r,201,R.string.app_name));nav(s,202);ready(s,r->catalog(r,"",false,false));
                        var row=withTagValue(is((Object)"r02:open:obtainx"));onView(row).perform(scrollTo());frame(s);
                        phase="M02_CATALOG_TO_CONFIGURE";long start=SystemClock.elapsedRealtimeNanos();onView(row).perform(click());
                        View workspace=awaitResumedWorkspace("obtainx");commitWorkspaceFrame(workspace);
                        data.computeIfAbsent("catalog-row-to-tweaks",k->new JSONArray()).put(SystemClock.elapsedRealtimeNanos()-start);
                        String hookId="neostore.obtainx.manual";var hook=withTagValue(is((Object)("uxm02:detail:"+hookId)));
                        onView(hook).perform(scrollTo());commitWorkspaceFrame(workspace);
                        phase="M02_HOOK_DETAIL";start=SystemClock.elapsedRealtimeNanos();onView(hook).perform(click());
                        commitWorkspaceFrame(awaitM02Hook(hookId));
                        data.computeIfAbsent("hook-detail",k->new JSONArray()).put(SystemClock.elapsedRealtimeNanos()-start);
                        pressBack();awaitResumedWorkspace("obtainx");pressBack();ready(s,r->catalog(r,"",false,false));
                    }
                }
                phase="M02_SCOPE_FIXTURE";com.mikeyphw.hooklab.ui.FrameworkFixtureTest.m02MeasureScope(data);
                phase="M02_PREFERENCE_FIXTURE";com.mikeyphw.hooklab.ui.FrameworkFixtureTest.m02WorkspacePreferences();
            }catch(Exception|AssertionError|LinkageError failure){primary=failure;throw failure;}
            finally{
                try{var edit=prefs.edit().clear();for(var e:original.entrySet()){
                    String k=e.getKey();Object v=e.getValue();if(v instanceof String)edit.putString(k,(String)v);else if(v instanceof Boolean)edit.putBoolean(k,(Boolean)v);else if(v instanceof Integer)edit.putInt(k,(Integer)v);else if(v instanceof Long)edit.putLong(k,(Long)v);else if(v instanceof Float)edit.putFloat(k,(Float)v);else if(v instanceof java.util.Set){java.util.Set<String> set=new java.util.HashSet<>();for(Object item:(java.util.Set<?>)v){assertTrue(item instanceof String);set.add((String)item);}edit.putStringSet(k,set);}else throw new AssertionError("Unsupported appearance value");
                }assertTrue(edit.commit());assertEquals(original,prefs.getAll());assertEquals(before,store.state().reviewDigest());guard();}
                catch(Exception|AssertionError|LinkageError cleanup){if(primary==null)throw cleanup;primary.addSuppressed(cleanup);}
            }
            JSONObject samples=new JSONObject();for(var e:data.entrySet())samples.put(e.getKey(),e.getValue());
            json("m02-candidate-performance.json",new JSONObject().put("source",ctx.getString(R.string.hooklab_build_source)).put("unit","nanoseconds").put("real_activity",true).put("scope","candidate-m02-actions").put("synthetic_framework_only",true).put("installed_state_unchanged",true).put("appearance_unchanged",true).put("before_state_sha256",before).put("after_state_sha256",store.state().reviewDigest()).put("samples",samples));
        }catch(Exception|AssertionError|LinkageError failure){QaFailureEvidence.record(app(),"m02CandidatePerformance",phase,failure);throw new AssertionError("CALIBRATION_PHASE_"+phase,failure);}
    }
}
