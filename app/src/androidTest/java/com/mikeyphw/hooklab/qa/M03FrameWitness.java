package com.mikeyphw.hooklab.qa;

import android.os.SystemClock;
import android.view.View;
import android.view.ViewTreeObserver;
import androidx.test.core.app.ActivityScenario;
import com.mikeyphw.hooklab.packs.PackManagerActivity;
import java.util.EnumSet;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;
import static com.mikeyphw.hooklab.qa.TransitionReadiness.Condition.*;

/** Read-only witness. Never retries an interaction; the entire wait belongs to the journey. */
public final class M03FrameWitness {
    private M03FrameWitness() {}
    private static EnumSet<TransitionReadiness.Condition> conditions(View root,View target){
        var missing=EnumSet.noneOf(TransitionReadiness.Condition.class);
        if(!root.isAttachedToWindow())missing.add(ATTACHED);
        if(!root.hasWindowFocus())missing.add(FOCUSED);
        if(!root.isHardwareAccelerated())missing.add(HARDWARE);
        if(root.getWidth()<=0||root.getHeight()<=0)missing.add(SIZE);
        if(!root.getViewTreeObserver().isAlive())missing.add(OBSERVER);
        if(target==null)missing.add(DESTINATION);
        else if(!target.isAttachedToWindow()||target.getRootView()!=root||!target.isShown()||!target.isEnabled())missing.add(DESTINATION);
        return missing;
    }
    public static View await(ActivityScenario<PackManagerActivity> scenario,Function<View,View> destination)throws InterruptedException{
        long deadline=SystemClock.elapsedRealtime()+10000;
        var stable=new TransitionReadiness();
        final View[] root=new View[1],target=new View[1];
        final ViewTreeObserver[] observer=new ViewTreeObserver[1];
        CountDownLatch committed=new CountDownLatch(1);
        Runnable callback=committed::countDown;
        do{
            scenario.onActivity(a->{
                View r=a.getWindow().getDecorView(),v=destination.apply(r);
                var missing=conditions(r,v);
                if(a.isFinishing()||a.isDestroyed())missing.add(ACTIVITY);
                if(stable.observe(r,v,r.getViewTreeObserver(),null,missing)&&SystemClock.elapsedRealtime()<deadline){
                    root[0]=r;target[0]=v;observer[0]=r.getViewTreeObserver();
                    observer[0].registerFrameCommitCallback(callback);r.invalidate();r.postInvalidateOnAnimation();
                }
            });
            if(root[0]!=null)break;
            long remaining=deadline-SystemClock.elapsedRealtime();if(remaining>0)SystemClock.sleep(Math.min(16,remaining));
        }while(SystemClock.elapsedRealtime()<deadline);
        if(root[0]==null)throw stable.failure(TransitionReadiness.Operation.M03_FRAME);
        try{
            long remaining=deadline-SystemClock.elapsedRealtime();
            if(remaining<=0||!committed.await(remaining,TimeUnit.MILLISECONDS))throw new TransitionReadiness.Failure(TransitionReadiness.Operation.M03_FRAME,EnumSet.of(FRAME));
            scenario.onActivity(a->{
                View r=a.getWindow().getDecorView(),v=destination.apply(r);
                var missing=conditions(r,v);
                if(a.isFinishing()||a.isDestroyed())missing.add(ACTIVITY);
                if(r!=root[0]||v!=target[0]||r.getViewTreeObserver()!=observer[0])missing.add(STABLE);
                if(!missing.isEmpty())throw new TransitionReadiness.Failure(TransitionReadiness.Operation.M03_FRAME,missing);
            });
            return target[0];
        }finally{
            // Cleanup must not depend on a still-resumed Activity: the old
            // observer may survive a replaced window. It is never reused.
            androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().runOnMainSync(()->{
                if(observer[0].isAlive())observer[0].unregisterFrameCommitCallback(callback);
            });
        }
    }
}
