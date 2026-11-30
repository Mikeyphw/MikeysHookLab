package com.mikeyphw.hooklab.qa;

import android.graphics.Rect;
import android.os.SystemClock;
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
import androidx.test.espresso.InjectEventSecurityException;
import androidx.test.espresso.action.MotionEvents;
import java.util.Arrays;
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
    private int before,after;
    private boolean attempted,returned,cleanupAttempted,cleanupAccepted;
    private String status="NOT_ATTEMPTED";
    private PrimaryNavigationReadiness.TouchWitness touch;
    private final int longPressTimeout=ViewConfiguration.getLongPressTimeout();
    private static final int TAP_DURATION_MS=24;
    private long duration(){return touch==null?-1:touch.eventDuration();}
    private long dispatchDuration(){return touch==null?-1:touch.dispatchDuration();}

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
            JSONObject json=new JSONObject().put("schema","hooklab.uxr04.navigation-touch.v2")
                .put("source",InstrumentationRegistry.getArguments().getString("uxr04_source",""))
                .put("test","adaptiveJourney").put("phase",phase).put("destination",destination)
                .put("before_selected",before).put("after_selected",after)
                .put("stable_samples",readiness.consecutive()).put("attempted",attempted).put("returned",returned)
                .put("down",touch==null?0:touch.down).put("up",touch==null?0:touch.up)
                .put("cancel",touch==null?0:touch.cancel).put("other",touch==null?0:touch.other)
                .put("down_inside",touch!=null&&touch.downInside).put("up_inside",touch!=null&&touch.upInside)
                .put("down_handled",touch!=null&&touch.downHandled).put("up_handled",touch!=null&&touch.upHandled)
                .put("status",status).put("cleanup_attempted",cleanupAttempted).put("cleanup_accepted",cleanupAccepted)
                .put("long_press_timeout_ms",longPressTimeout).put("scheduled_duration_ms",TAP_DURATION_MS)
                .put("event_duration_ms",duration()).put("dispatch_duration_ms",dispatchDuration())
                .put("down_event_ms",touch==null?-1:touch.downEvent).put("up_event_ms",touch==null?-1:touch.upEvent)
                .put("down_time_ms",touch==null?-1:touch.downTime).put("up_down_time_ms",touch==null?-1:touch.upDownTime)
                .put("down_dispatch_ms",touch==null?-1:touch.downDispatch).put("up_dispatch_ms",touch==null?-1:touch.upDispatch)
                .put("down_source",touch==null?-1:touch.downSource).put("up_source",touch==null?-1:touch.upSource)
                .put("down_device",touch==null?-1:touch.downDevice).put("up_device",touch==null?-1:touch.upDevice)
                .put("down_pointer",touch==null?-1:touch.downPointer).put("up_pointer",touch==null?-1:touch.upPointer)
                .put("down_finger",touch!=null&&touch.downFinger).put("up_finger",touch!=null&&touch.upFinger)
                .put("order_valid",touch!=null&&touch.orderValid)
                .put("target",armed==null?JSONObject.NULL:new JSONObject().put("x",armed.x).put("y",armed.y)
                    .put("left",armed.safeLeft).put("top",armed.safeTop).put("right",armed.safeRight).put("bottom",armed.safeBottom));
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
                    long received=SystemClock.uptimeMillis();
                    int action=event.getActionMasked();
                    boolean inside=armed!=null&&armed.contains(event.getRawX(),event.getRawY())&&
                        Math.abs(event.getRawX()-armed.x)<=1&&Math.abs(event.getRawY()-armed.y)<=1;
                    boolean finger=event.getPointerCount()==1&&event.getToolType(0)==MotionEvent.TOOL_TYPE_FINGER;
                    int pointer=event.getPointerCount()==1?event.getPointerId(0):-1;
                    long eventTime=event.getEventTime(),downTime=event.getDownTime();
                    int source=event.getSource(),device=event.getDeviceId();
                    boolean handled=super.dispatchTouchEvent(event);
                    if(attempted)touch.observe(action,inside,handled,finger,source,device,pointer,eventTime,downTime,received);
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
                if(TAP_DURATION_MS>=longPressTimeout)throw new AssertionError("invalid platform tap timeout");
                armed=bound;touch=new PrimaryNavigationReadiness.TouchWitness();
                float[] point={bound.x,bound.y};
                // Espresso 3.6.1's sequence implementation queues DOWN asynchronously,
                // waits for the scheduled UP off the main thread, and synchronizes after
                // the pair. In contrast Tap.SINGLE synchronizes and idles between events.
                // There is exactly one pair, with no retry or programmatic click.
                MotionEvent downEvent=MotionEvents.obtainDownEvent(point,Press.FINGER.describePrecision(),InputDevice.SOURCE_TOUCHSCREEN,0);
                MotionEvent upEvent=null;
                try {
                    upEvent=MotionEvents.obtainUpEvent(downEvent,downEvent.getEventTime()+TAP_DURATION_MS,point);
                    attempted=true;status="IN_PROGRESS";
                    if(!ui.injectMotionEventSequence(Arrays.asList(downEvent,upEvent))){
                        status="SEQUENCE_REFUSED";throw new AssertionError("single navigation input sequence refused");
                    }
                    int delay=ViewConfiguration.getPressedStateDuration();
                    if(delay>0)ui.loopMainThreadForAtLeast(delay);
                    ui.loopMainThreadUntilIdle();
                    if(!touch.valid(InputDevice.SOURCE_TOUCHSCREEN,longPressTimeout,TAP_DURATION_MS)){
                        status="DISPATCH_INVALID";throw new AssertionError("single physical navigation touch not witnessed");
                    }
                    status="SUCCESS";returned=true;
                } catch(InjectEventSecurityException e){
                    status="SECURITY_REFUSED";throw new IllegalStateException("navigation sequence security refusal",e);
                } finally {
                    // If transport failed before UP, cancel the unfinished gesture once.
                    // Never inject another DOWN/UP pair, even when route state is stale.
                    if(attempted&&!returned&&touch.up==0&&touch.cancel==0){
                        cleanupAttempted=true;
                        MotionEvent cancelEvent=MotionEvents.obtainUpEvent(downEvent,SystemClock.uptimeMillis(),point);
                        cancelEvent.setAction(MotionEvent.ACTION_CANCEL);
                        try{cleanupAccepted=ui.injectMotionEvent(cancelEvent);}
                        catch(InjectEventSecurityException|RuntimeException ignored){cleanupAccepted=false;}
                        finally{cancelEvent.recycle();}
                    }
                    if(upEvent!=null)upEvent.recycle();downEvent.recycle();
                }
            } finally {
                // Restore only our own wrapper; never overwrite an unrelated callback.
                if(window.getCallback()==witness)window.setCallback(original);
            }
            // The real destination readiness check remains mandatory at the caller.
            // It resolves the current Activity rather than promoting window consumption.
        } catch(RuntimeException|Error failure){if("IN_PROGRESS".equals(status))status="EXCEPTION";primary=failure;throw failure;}
        finally {
            after=window.getDecorView()==root&&nav.isAttachedToWindow()&&nav.getRootView()==root?selected(nav):0;
            try{record();}catch(RuntimeException evidenceFailure){
                if(primary!=null)primary.addSuppressed(evidenceFailure);else throw evidenceFailure;
            }
        }
    }
}
