package com.mikeyphw.hooklab.qa;

import android.graphics.Rect;
import android.os.SystemClock;
import android.view.View;
import androidx.test.espresso.Root;
import androidx.test.espresso.ViewInteraction;
import org.hamcrest.Matcher;
import java.util.EnumSet;
import java.util.concurrent.atomic.AtomicReference;
import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.action.ViewActions.click;
import static androidx.test.espresso.matcher.ViewMatchers.isDisplayingAtLeast;
import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.sameInstance;
import static com.mikeyphw.hooklab.qa.TransitionReadiness.Condition.*;

/** Wait for the actual focused, fully actionable control; never repeat a dispatched touch. */
public final class TransitionActions {
    private TransitionActions(){}
    private static ViewInteraction interaction(Matcher<View> target,Matcher<Root> root){
        ViewInteraction action=onView(target);return root==null?action:action.inRoot(root);
    }
    public static void clickReady(Matcher<View> target,Matcher<Root> root,Matcher<View> expectedRoot,TransitionReadiness.Operation operation){
        clickReady(target,root,expectedRoot,operation,false);
    }
    public static void scrollClickReady(Matcher<View> target,Matcher<Root> root,Matcher<View> expectedRoot,TransitionReadiness.Operation operation){
        clickReady(target,root,expectedRoot,operation,true);
    }
    private static void clickReady(Matcher<View> target,Matcher<Root> root,Matcher<View> expectedRoot,TransitionReadiness.Operation operation,boolean scroll){
        TransitionReadiness stable=new TransitionReadiness();
        long deadline=SystemClock.elapsedRealtime()+15000;
        do{
            AtomicReference<View> found=new AtomicReference<>();AtomicReference<Rect> geometry=new AtomicReference<>();
            EnumSet<TransitionReadiness.Condition> missing=EnumSet.of(TARGET);
            try{
                interaction(target,root).check((v,e)->{
                    if(e!=null)throw e;
                    missing.clear();found.set(v);Rect bounds=new Rect();View decor=v.getRootView();
                    if(!v.isAttachedToWindow())missing.add(ATTACHED);
                    if(!decor.hasWindowFocus())missing.add(FOCUSED);
                    if(!v.isShown())missing.add(SHOWN);
                    if(!v.isEnabled())missing.add(ENABLED);
                    if(!v.isClickable())missing.add(CLICKABLE);
                    if(!isDisplayingAtLeast(90).matches(v)||!v.getGlobalVisibleRect(bounds)||bounds.isEmpty()){
                        missing.add(VISIBLE);
                        if(scroll&&v.isAttachedToWindow()&&v.isShown()&&v.isEnabled()&&decor.hasWindowFocus())
                            v.requestRectangleOnScreen(new Rect(0,0,v.getWidth(),v.getHeight()),true);
                    }
                    if(expectedRoot!=null&&!expectedRoot.matches(decor))missing.add(TITLE);
                    geometry.set(bounds);
                });
            }catch(androidx.test.espresso.NoMatchingViewException|androidx.test.espresso.NoActivityResumedException ignored){/* not yet ready */}
            View current=found.get();
            if(stable.observe(current==null?null:current.getRootView(),current,null,geometry.get(),missing)){
                // Espresso re-resolves the exact view and enforces its click constraints.
                // Any failure after this point propagates; no duplicate click is attempted.
                try{interaction(allOf(target,sameInstance(current)),root).perform(click());return;}
                catch(androidx.test.espresso.PerformException failure){throw new TransitionReadiness.Failure(operation,EnumSet.of(DISPATCH),failure);}
            }
            SystemClock.sleep(missing.isEmpty()?16:50);
        }while(SystemClock.elapsedRealtime()<deadline);
        throw stable.failure(operation);
    }
}
