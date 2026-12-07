package com.mikeyphw.hooklab.qa;

import android.app.Activity;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewTreeObserver;
import androidx.test.core.app.ActivityScenario;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry;
import androidx.test.runner.lifecycle.Stage;
import java.util.EnumSet;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;
import static com.mikeyphw.hooklab.qa.TransitionReadiness.Condition.*;

/** Shared read-only frame witness. Never replays an input or repairs application state. */
public final class ActivityFrameWitness {
    private ActivityFrameWitness() {}
    @FunctionalInterface private interface Source { void observe(Consumer<Activity> action); }
    public static final class Destination {
        final View target,content;
        final EnumSet<TransitionReadiness.Condition> missing;
        public Destination(View target,View content,EnumSet<TransitionReadiness.Condition> missing){
            this.target=target;this.content=content;this.missing=missing.clone();
        }
        static Destination of(View target){return new Destination(target,null,EnumSet.noneOf(TransitionReadiness.Condition.class));}
    }
    private static EnumSet<TransitionReadiness.Condition> conditions(Activity a,View root,Destination destination){
        var missing=destination.missing.clone();
        if(a.isFinishing()||a.isDestroyed())missing.add(ACTIVITY);
        if(!root.isAttachedToWindow())missing.add(ATTACHED);
        if(!root.hasWindowFocus())missing.add(FOCUSED);
        if(!root.isHardwareAccelerated())missing.add(HARDWARE);
        if(root.getWidth()<=0||root.getHeight()<=0)missing.add(SIZE);
        if(!root.getViewTreeObserver().isAlive())missing.add(OBSERVER);
        if(!valid(root,destination.target)||(destination.content!=null&&!valid(root,destination.content)))missing.add(DESTINATION);
        return missing;
    }
    private static boolean valid(View root,View target){
        return target!=null&&target.isAttachedToWindow()&&target.getRootView()==root&&target.isShown()&&target.isEnabled();
    }
    public static <A extends Activity> View await(ActivityScenario<A> scenario,Function<View,View> destination,TransitionReadiness.Operation operation)throws InterruptedException{
        return awaitDestination(scenario,r->Destination.of(destination.apply(r)),operation);
    }
    public static <A extends Activity> View awaitDestination(ActivityScenario<A> scenario,Function<View,Destination> destination,TransitionReadiness.Operation operation)throws InterruptedException{
        return awaitSource(action->scenario.onActivity(action::accept),destination,operation);
    }
    /** Cross-Activity navigation: select exactly one resumed matching Activity, never a stale background root. */
    public static View awaitResumed(Predicate<Activity> owner,Function<View,View> destination,TransitionReadiness.Operation operation)throws InterruptedException{
        return awaitSource(action->InstrumentationRegistry.getInstrumentation().runOnMainSync(()->{
            Activity found=null;
            for(Activity a:ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED)){
                if(!owner.test(a))continue;
                if(found!=null){action.accept(null);return;}
                found=a;
            }
            action.accept(found);
        }),r->Destination.of(destination.apply(r)),operation);
    }
    private static View awaitSource(Source source,Function<View,Destination> destination,TransitionReadiness.Operation operation)throws InterruptedException{
        long deadline=SystemClock.elapsedRealtime()+10000;
        var stable=new TransitionReadiness();
        final View[] root=new View[1],target=new View[1],content=new View[1];
        final Activity[] owner=new Activity[1];
        final ViewTreeObserver[] observer=new ViewTreeObserver[1];
        final boolean[] registrationAttempted={false};
        CountDownLatch committed=new CountDownLatch(1);
        Runnable callback=committed::countDown;
        Throwable primary=null;
        try{
            do{
                source.observe(a->{
                    if(a==null){stable.observe(null,null,null,null,EnumSet.of(ACTIVITY));return;}
                    View r=a.getWindow().getDecorView();Destination d=destination.apply(r);
                    var missing=conditions(a,r,d);
                    ViewTreeObserver current=r.getViewTreeObserver();
                    // Observer and secondary content identities participate in the stable sample.
                    if(stable.observe(r,d.target,d.content,current,missing)&&SystemClock.elapsedRealtime()<deadline){
                        owner[0]=a;root[0]=r;target[0]=d.target;content[0]=d.content;observer[0]=current;
                        registrationAttempted[0]=true;
                        current.registerFrameCommitCallback(callback);r.invalidate();r.postInvalidateOnAnimation();
                    }
                });
                if(root[0]!=null)break;
                long remaining=deadline-SystemClock.elapsedRealtime();if(remaining>0)SystemClock.sleep(Math.min(16,remaining));
            }while(SystemClock.elapsedRealtime()<deadline);
            if(root[0]==null)throw stable.failure(operation);
            long remaining=deadline-SystemClock.elapsedRealtime();
            if(remaining<=0||!committed.await(remaining,TimeUnit.MILLISECONDS))throw new TransitionReadiness.Failure(operation,EnumSet.of(FRAME));
            source.observe(a->{
                if(a==null)throw new TransitionReadiness.Failure(operation,EnumSet.of(ACTIVITY));
                View r=a.getWindow().getDecorView();Destination d=destination.apply(r);
                var missing=conditions(a,r,d);
                if(a!=owner[0]||r!=root[0]||d.target!=target[0]||d.content!=content[0]||r.getViewTreeObserver()!=observer[0])missing.add(STABLE);
                if(SystemClock.elapsedRealtime()>=deadline)missing.add(FRAME);
                if(!missing.isEmpty())throw new TransitionReadiness.Failure(operation,missing);
            });
            return target[0];
        }catch(RuntimeException|Error|InterruptedException failure){primary=failure;throw failure;}
        finally{
            try{if(registrationAttempted[0])InstrumentationRegistry.getInstrumentation().runOnMainSync(()->{
                if(observer[0].isAlive())observer[0].unregisterFrameCommitCallback(callback);
            });}catch(RuntimeException|Error cleanup){if(primary==null)throw cleanup;primary.addSuppressed(cleanup);}
        }
    }
}
