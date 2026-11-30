package com.mikeyphw.hooklab.qa;

import android.graphics.Rect;
import android.view.MotionEvent;
import android.view.InputDevice;
import android.view.ViewConfiguration;
import android.view.View;
import android.view.Window;
import androidx.appcompat.view.WindowCallbackWrapper;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.test.espresso.UiController;
import androidx.test.espresso.ViewAction;
import androidx.test.espresso.action.Press;
import androidx.test.espresso.action.Tap;
import androidx.test.espresso.action.Tapper;
import androidx.test.platform.app.InstrumentationRegistry;
import com.google.android.material.navigation.NavigationBarView;
import org.hamcrest.Matcher;
import org.json.JSONObject;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import static androidx.test.espresso.matcher.ViewMatchers.*;
import static org.hamcrest.Matchers.allOf;

/** Resolve and settle the actual live navigation item inside Espresso's action,
 * after its root/accessibility preconditions. No synthetic selection or route retry. */
final class PrimaryNavigationTap implements ViewAction {
    private final Window window;
    private final View root;
    private final int destination;
    private final File folder;
    private final String phase;
    private final PrimaryNavigationReadiness readiness=new PrimaryNavigationReadiness();
    private PrimaryNavigationReadiness.Sample armed;
    private int before,after,down,up,cancel;
    private boolean downInside,upInside,downHandled,upHandled,attempted,returned;

    PrimaryNavigationTap(Window window,View root,int destination,File folder,String phase) {
        this.window=window;this.root=root;this.destination=destination;this.folder=folder;this.phase=phase;
    }
    @Override public Matcher<View> getConstraints(){
        return allOf(isAssignableFrom(NavigationBarView.class),isDisplayed(),isEnabled());
    }
    @Override public String getDescription(){return "one stable physical primary navigation tap";}

    private PrimaryNavigationReadiness.Sample sample(NavigationBarView nav,int minimum){
        if(window.getDecorView()!=root||nav.getRootView()!=root||!root.hasWindowFocus()||
            !root.isAttachedToWindow()||!nav.isAttachedToWindow()||!nav.isShown()||nav.isLayoutRequested())return null;
        View item=nav.findViewById(destination);
        if(item==null||item.getRootView()!=root||!item.isAttachedToWindow()||!item.isShown()||
            !item.isEnabled()||!item.isClickable()||item.isLayoutRequested()||!isDisplayingAtLeast(90).matches(item))return null;
        Rect local=new Rect(),visible=new Rect();
        if(!item.getGlobalVisibleRect(visible)||visible.width()<minimum||visible.height()<minimum||
            !item.getLocalVisibleRect(local)||local.isEmpty())return null;
        int[] location=new int[2];item.getLocationOnScreen(location);local.offset(location[0],location[1]);
        // Keep the selected point clear of system bars, display cutouts and
        // mandatory gestures. Measure these from the current attached decor.
        WindowInsetsCompat windowInsets=ViewCompat.getRootWindowInsets(root);
        if(windowInsets==null||windowInsets.isVisible(WindowInsetsCompat.Type.ime()))return null;
        Insets insets=windowInsets.getInsets(WindowInsetsCompat.Type.systemBars()|
            WindowInsetsCompat.Type.displayCutout()|WindowInsetsCompat.Type.mandatorySystemGestures());
        int[] origin=new int[2];root.getLocationOnScreen(origin);
        Rect safe=new Rect(origin[0]+insets.left,origin[1]+insets.top,
            origin[0]+root.getWidth()-insets.right,origin[1]+root.getHeight()-insets.bottom);
        Rect touch=new Rect(local);if(!touch.intersect(safe)||touch.isEmpty())return null;
        return new PrimaryNavigationReadiness.Sample(root,nav,item,nav.getSelectedItemId(),destination,
            local.left,local.top,local.right,local.bottom,touch.left,touch.top,touch.right,touch.bottom,touch.centerX(),touch.centerY());
    }
    private int selected(NavigationBarView nav){int value=nav.getSelectedItemId();return value>=201&&value<=203?value:0;}
    private void record(){
        try {
            JSONObject json=new JSONObject().put("schema","hooklab.uxr04.navigation-touch.v1")
                .put("source",InstrumentationRegistry.getArguments().getString("uxr04_source",""))
                .put("test","adaptiveJourney").put("phase",phase).put("destination",destination)
                .put("before_selected",before).put("after_selected",after)
                .put("stable_samples",readiness.consecutive()).put("attempted",attempted).put("returned",returned)
                .put("down",down).put("up",up).put("cancel",cancel).put("down_inside",downInside)
                .put("up_inside",upInside).put("down_handled",downHandled).put("up_handled",upHandled);
            File tmp=new File(folder,"navigation-touch.tmp"),target=new File(folder,"navigation-touch.json");
            Files.write(tmp.toPath(),json.toString().getBytes(StandardCharsets.UTF_8));
            Files.move(tmp.toPath(),target.toPath(),java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        } catch(Exception e){throw new IllegalStateException("ADAPTIVE_NAVIGATION_WITNESS_WRITE_FAILED",e);}
    }
    @Override public void perform(UiController ui,View view){
        NavigationBarView nav=(NavigationBarView)view;
        int minimum=Math.round(48*nav.getResources().getDisplayMetrics().density);
        before=selected(nav);
        Throwable primary=null;
        try {
            // All repeats below are observations before the only physical tap.
            // A new item, root, geometry, or selected route invalidates stability.
            PrimaryNavigationReadiness.Sample stable=null;
            for(int i=0;i<50;i++){
                ui.loopMainThreadUntilIdle();stable=readiness.observe(sample(nav,minimum),minimum);
                if(stable!=null)break;
                ui.loopMainThreadForAtLeast(200);
            }
            if(stable==null)throw new AssertionError("stable live navigation item missing");
            final PrimaryNavigationReadiness.Sample bound=stable;
            before=bound.selected;
            Window.Callback original=window.getCallback();
            if(original==null)throw new AssertionError("navigation window callback missing");
            WindowCallbackWrapper witness=new WindowCallbackWrapper(original){
                @Override public boolean dispatchTouchEvent(MotionEvent event){
                    int action=event.getActionMasked();
                    boolean inside=armed!=null&&armed.contains(event.getRawX(),event.getRawY());
                    boolean handled=super.dispatchTouchEvent(event);
                    if(attempted){
                        if(action==MotionEvent.ACTION_DOWN){down=Math.min(100,down+1);downInside=inside;downHandled=handled;}
                        else if(action==MotionEvent.ACTION_UP){up=Math.min(100,up+1);upInside=inside;upHandled=handled;}
                        else if(action==MotionEvent.ACTION_CANCEL){cancel=Math.min(100,cancel+1);}
                    }
                    return handled;
                }
            };
            window.setCallback(witness);
            try {
                // Validate immediately at the only input boundary. Do not resolve
                // a different View, reuse an obsolete point, or retry a tap that
                // was refused/long-pressed by the actual input injector.
                if(!bound.same(sample(nav,minimum)))
                    throw new AssertionError("navigation item changed before touch");
                View item=(View)bound.item;
                if(!isDisplayingAtLeast(90).matches(item))throw new AssertionError("navigation tap constraint failed");
                armed=bound;attempted=true;
                Tapper.Status status=Tap.SINGLE.sendTap(ui,new float[]{bound.x,bound.y},
                    Press.FINGER.describePrecision(),InputDevice.SOURCE_TOUCHSCREEN,0);
                if(status!=Tapper.Status.SUCCESS)throw new AssertionError("single navigation tap injection refused");
                int delay=ViewConfiguration.getPressedStateDuration();
                if(delay>0)ui.loopMainThreadForAtLeast(delay);
                ui.loopMainThreadUntilIdle();returned=true;
            } finally {
                // Restore only our own wrapper; never overwrite an unrelated callback.
                if(window.getCallback()==witness)window.setCallback(original);
            }
            // A repeated or cancelled touch is not a successful one-tap journey.
            // The actual route/readiness checks remain mandatory at the caller.
            if(down!=1||up!=1||cancel!=0||!downInside||!upInside||!downHandled||!upHandled)
                throw new AssertionError("single physical navigation touch not witnessed");
        } catch(RuntimeException|Error failure){primary=failure;throw failure;}
        finally {
            after=selected(nav);
            try{record();}catch(RuntimeException evidenceFailure){
                if(primary!=null)primary.addSuppressed(evidenceFailure);else throw evidenceFailure;
            }
        }
    }
}
