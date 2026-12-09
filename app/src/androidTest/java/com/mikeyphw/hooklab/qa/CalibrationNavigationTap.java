package com.mikeyphw.hooklab.qa;

import android.graphics.Rect;
import android.os.SystemClock;
import android.view.View;
import android.view.MenuItem;
import androidx.test.espresso.UiController;
import androidx.test.espresso.ViewAction;
import com.google.android.material.navigation.NavigationBarView;
import com.mikeyphw.hooklab.R;
import org.hamcrest.Matcher;
import java.util.EnumSet;
import static androidx.test.espresso.action.ViewActions.click;
import static androidx.test.espresso.matcher.ViewMatchers.isDisplayed;
import static com.mikeyphw.hooklab.qa.TransitionReadiness.Condition.*;

/** Observe the exact real navigation item immediately before its one Espresso tap.
 * This is a test-input readiness guard, not a replacement navigation action. */
final class CalibrationNavigationTap implements ViewAction {
    private final View root;
    private final int itemId;
    CalibrationNavigationTap(View root,int itemId){this.root=root;this.itemId=itemId;}
    @Override public Matcher<View> getConstraints(){return isDisplayed();}
    @Override public String getDescription(){return "one stable primary navigation tap";}
    private record Geometry(Rect visible,int x,int y,int width,int height){}
    @Override public void perform(UiController ui,View item){
        TransitionReadiness stable=new TransitionReadiness();
        long deadline=SystemClock.uptimeMillis()+10_000;
        while(SystemClock.uptimeMillis()<deadline){
            EnumSet<TransitionReadiness.Condition> failed=EnumSet.noneOf(TransitionReadiness.Condition.class);
            NavigationBarView bar=root.findViewById(R.id.hooklab_primary_navigation);
            MenuItem menu=bar==null?null:bar.getMenu().findItem(itemId);
            if(bar==null||menu==null||!menu.isVisible()||bar.findViewById(itemId)!=item||item.getId()!=itemId||item.getRootView()!=root)failed.add(TARGET);
            if(!root.isAttachedToWindow()||bar==null||!bar.isAttachedToWindow()||!item.isAttachedToWindow())failed.add(ATTACHED);
            if(!root.hasWindowFocus())failed.add(FOCUSED);
            if(!root.isHardwareAccelerated())failed.add(HARDWARE);
            if(bar==null||!bar.isShown()||!item.isShown())failed.add(SHOWN);
            if(bar==null||!bar.isEnabled()||!item.isEnabled()||menu==null||!menu.isEnabled())failed.add(ENABLED);
            if(!item.isClickable())failed.add(CLICKABLE);
            if(root.isLayoutRequested()||bar==null||bar.isLayoutRequested()||item.isLayoutRequested())failed.add(STABLE);
            Rect visible=new Rect();int[] position=new int[2];
            int width=item.getWidth(),height=item.getHeight();
            int min=Math.round(48*root.getResources().getDisplayMetrics().density);
            if(width<min||height<min)failed.add(SIZE);
            if(!item.getGlobalVisibleRect(visible)||visible.width()!=width||visible.height()!=height)failed.add(VISIBLE);
            item.getLocationOnScreen(position);
            Geometry geometry=new Geometry(visible,position[0],position[1],width,height);
            if(stable.observe(root,item,bar,geometry,failed)&&SystemClock.uptimeMillis()<deadline){
                try{click().perform(ui,item);}
                catch(RuntimeException failure){throw new TransitionReadiness.Failure(TransitionReadiness.Operation.CALIBRATION_NAVIGATION,EnumSet.of(DISPATCH),failure);}
                return; // Never repeat a dispatched touch or repair the destination.
            }
            long remaining=deadline-SystemClock.uptimeMillis();
            if(remaining>0)ui.loopMainThreadForAtLeast(Math.min(16,remaining));
        }
        throw stable.failure(TransitionReadiness.Operation.CALIBRATION_NAVIGATION);
    }
}
