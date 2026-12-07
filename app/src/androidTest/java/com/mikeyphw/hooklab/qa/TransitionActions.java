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
    // Espresso's root picker can temporarily refuse an unfocused window before
    // any touch. Only observation-phase root-selection failures are retryable.
    private static boolean pendingRoot(RuntimeException failure){
        return failure instanceof androidx.test.espresso.NoMatchingViewException
            ||failure instanceof androidx.test.espresso.NoActivityResumedException
            ||failure.getClass().getName().equals("androidx.test.espresso.base.RootViewPicker$RootViewWithoutFocusException")
            ||failure.getClass().getName().equals("androidx.test.espresso.NoMatchingRootException");
    }
    private static ViewInteraction interaction(Matcher<View> target,Matcher<Root> root){
        ViewInteraction action=onView(target);return root==null?action:action.inRoot(root);
    }
    private static void dispatch(ViewInteraction action,TransitionReadiness.Operation operation){
        try{action.perform(click());}
        catch(RuntimeException failure){throw new TransitionReadiness.Failure(operation,EnumSet.of(DISPATCH),failure);}
    }
    public static View clickReady(Matcher<View> target,Matcher<Root> root,Matcher<View> expectedRoot,TransitionReadiness.Operation operation){
        return clickReady(target,root,expectedRoot,operation,false,true);
    }
    public static View scrollClickReady(Matcher<View> target,Matcher<Root> root,Matcher<View> expectedRoot,TransitionReadiness.Operation operation){
        return clickReady(target,root,expectedRoot,operation,true,true);
    }
    /** Read-only readiness for an exact editor or dialog title, without touch dispatch. */
    public static View awaitReady(Matcher<View> target,Matcher<Root> root,Matcher<View> expectedRoot,TransitionReadiness.Operation operation,boolean scroll){
        return clickReady(target,root,expectedRoot,operation,scroll,false);
    }
    private static View clickReady(Matcher<View> target,Matcher<Root> root,Matcher<View> expectedRoot,TransitionReadiness.Operation operation,boolean scroll,boolean act){
        TransitionReadiness stable=new TransitionReadiness();
        long deadline=SystemClock.elapsedRealtime()+15000;
        do{
            AtomicReference<View> found=new AtomicReference<>(),foundRoot=new AtomicReference<>();AtomicReference<Rect> geometry=new AtomicReference<>();
            EnumSet<TransitionReadiness.Condition> missing=EnumSet.of(TARGET);
            try{
                interaction(target,root).check((v,e)->{
                    if(e!=null)throw e;
                    missing.clear();found.set(v);Rect bounds=new Rect();View decor=v.getRootView();foundRoot.set(decor);
                    if(!v.isAttachedToWindow())missing.add(ATTACHED);
                    if(!decor.hasWindowFocus())missing.add(FOCUSED);
                    if(!v.isShown())missing.add(SHOWN);
                    if(!v.isEnabled())missing.add(ENABLED);
                    if(act&&!v.isClickable())missing.add(CLICKABLE);
                    if(!isDisplayingAtLeast(90).matches(v)||!v.getGlobalVisibleRect(bounds)||bounds.isEmpty()){
                        missing.add(VISIBLE);
                        if(scroll&&v.isAttachedToWindow()&&v.isShown()&&v.isEnabled()&&decor.hasWindowFocus())
                            v.requestRectangleOnScreen(new Rect(0,0,v.getWidth(),v.getHeight()),true);
                    }
                    if(expectedRoot!=null&&!expectedRoot.matches(decor))missing.add(TITLE);
                    geometry.set(bounds);
                });
            }catch(RuntimeException failure){if(!pendingRoot(failure))throw failure;missing.add(FOCUSED);}
            View current=found.get();
            if(stable.observe(foundRoot.get(),current,null,geometry.get(),missing)&&SystemClock.elapsedRealtime()<deadline){
                if(!act)return current;
                // Espresso re-resolves the exact view and enforces its click constraints.
                // Any failure after this point propagates; no duplicate click is attempted.
                // A dialog can be replaced between observation and Espresso re-resolution.
                // Bind the dispatch to the exact observed root as well as the control.
                View observedRoot=foundRoot.get();
                Matcher<View> guarded=new org.hamcrest.TypeSafeMatcher<View>(){
                    @Override public void describeTo(org.hamcrest.Description description){description.appendText("same verified root and purpose");}
                    @Override protected boolean matchesSafely(View v){return v.getRootView()==observedRoot&&(expectedRoot==null||expectedRoot.matches(observedRoot));}
                };
                dispatch(interaction(allOf(target,sameInstance(current),guarded),root),operation);return current;
            }
            SystemClock.sleep(missing.isEmpty()?16:50);
        }while(SystemClock.elapsedRealtime()<deadline);
        throw stable.failure(operation);
    }
    /** Select a real dropdown row after its exact popup and geometry settle.
     * onData only locates/scrolls the row; the final click is never replayed. */
    public static void popupChoice(String option){
        TransitionReadiness stable=new TransitionReadiness();
        long deadline=SystemClock.elapsedRealtime()+15000;
        Matcher<Root> popup=androidx.test.espresso.matcher.RootMatchers.isPlatformPopup();
        do{
            AtomicReference<View> found=new AtomicReference<>();AtomicReference<Rect> geometry=new AtomicReference<>();
            EnumSet<TransitionReadiness.Condition> missing=EnumSet.of(TARGET);
            try{
                androidx.test.espresso.Espresso.onData(org.hamcrest.Matchers.is((Object)option)).inRoot(popup).check((v,e)->{
                    if(e!=null)throw e;
                    missing.clear();found.set(v);Rect bounds=new Rect();
                    if(!v.isAttachedToWindow())missing.add(ATTACHED);
                    if(!v.getRootView().hasWindowFocus())missing.add(FOCUSED);
                    if(!v.isShown())missing.add(SHOWN);
                    if(!v.isEnabled())missing.add(ENABLED);
                    if(!isDisplayingAtLeast(90).matches(v)||!v.getGlobalVisibleRect(bounds)||bounds.isEmpty())missing.add(VISIBLE);
                    geometry.set(bounds);
                });
            }catch(RuntimeException failure){if(!pendingRoot(failure))throw failure;missing.add(FOCUSED);}
            View current=found.get();
            if(stable.observe(current==null?null:current.getRootView(),current,null,geometry.get(),missing)&&SystemClock.elapsedRealtime()<deadline){
                dispatch(onView(sameInstance(current)).inRoot(popup),TransitionReadiness.Operation.M03_POPUP);return;
            }
            SystemClock.sleep(missing.isEmpty()?16:50);
        }while(SystemClock.elapsedRealtime()<deadline);
        throw stable.failure(TransitionReadiness.Operation.M03_POPUP);
    }
}
