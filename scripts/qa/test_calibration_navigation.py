"""Exercise the real pre-dispatch navigation guard with controlled Android APIs.
No synthetic fixture is claimed as emulator or visual acceptance.
"""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import native_smoke as smoke

QA = Path(__file__).resolve().parents[2] / 'app/src/androidTest/java/com/mikeyphw/hooklab/qa'


class CalibrationNavigationTests(unittest.TestCase):
    def test_exact_action_with_moving_and_invalid_views(self):
        sources = {
            'android/graphics/Rect.java': '''package android.graphics;
public class Rect {public int l,t,r,b;public int width(){return r-l;}public int height(){return b-t;}
@Override public boolean equals(Object o){return o instanceof Rect x&&l==x.l&&t==x.t&&r==x.r&&b==x.b;}
@Override public int hashCode(){return java.util.Objects.hash(l,t,r,b);}}''',
            'android/os/SystemClock.java': '''package android.os;
public class SystemClock {public static long now;public static long uptimeMillis(){return now;}}''',
            'android/view/MenuItem.java': '''package android.view;
public class MenuItem {public boolean visible=true,enabled=true;public boolean isVisible(){return visible;}public boolean isEnabled(){return enabled;}}''',
            'android/view/Menu.java': '''package android.view;
public class Menu {public MenuItem item=new MenuItem();public MenuItem findItem(int id){return id==202?item:null;}}''',
            'android/view/View.java': '''package android.view;
import android.graphics.Rect;public class View {
public View root=this,child;public int id,x,y,w=100,h=100,clip=0;public boolean attached=true,focused=true,hardware=true,shown=true,enabled=true,clickable=true,layout=false;
public int getId(){return id;}public View getRootView(){return root;}
@SuppressWarnings("unchecked") public <T extends View>T findViewById(int k){return child!=null&&child.id==k?(T)child:null;}
public boolean isAttachedToWindow(){return attached;}public boolean hasWindowFocus(){return focused;}public boolean isHardwareAccelerated(){return hardware;}
public boolean isShown(){return shown;}public boolean isEnabled(){return enabled;}public boolean isClickable(){return clickable;}public boolean isLayoutRequested(){return layout;}
public int getWidth(){return w;}public int getHeight(){return h;}
public boolean getGlobalVisibleRect(Rect r){r.l=x;r.t=y;r.r=x+w-clip;r.b=y+h;return shown;}
public void getLocationOnScreen(int[] p){p[0]=x;p[1]=y;}
public Resources getResources(){return new Resources();}public static class Resources {public Metrics getDisplayMetrics(){return new Metrics();}}public static class Metrics {public float density=1;}}
''',
            'com/google/android/material/navigation/NavigationBarView.java': '''package com.google.android.material.navigation;
public class NavigationBarView extends android.view.View {public android.view.Menu menu=new android.view.Menu();public android.view.Menu getMenu(){return menu;}}''',
            'com/mikeyphw/hooklab/R.java': '''package com.mikeyphw.hooklab;
public final class R {public static final class id {public static final int hooklab_primary_navigation=1;}}''',
            'org/hamcrest/Matcher.java': 'package org.hamcrest; public interface Matcher<T> {}',
            'androidx/test/espresso/UiController.java': '''package androidx.test.espresso;
public interface UiController {void loopMainThreadForAtLeast(long ms);}''',
            'androidx/test/espresso/ViewAction.java': '''package androidx.test.espresso;
import android.view.View;import org.hamcrest.Matcher;public interface ViewAction {Matcher<View> getConstraints();String getDescription();void perform(UiController ui,View v);}''',
            'androidx/test/espresso/matcher/ViewMatchers.java': '''package androidx.test.espresso.matcher;
import android.view.View;import org.hamcrest.Matcher;public class ViewMatchers {public static Matcher<View> isDisplayed(){return new Matcher<View>(){};}}''',
            'androidx/test/espresso/action/ViewActions.java': '''package androidx.test.espresso.action;
import androidx.test.espresso.*;import android.view.View;import org.hamcrest.Matcher;
public class ViewActions {public static int taps;public static boolean fail;public static ViewAction click(){return new ViewAction(){public Matcher<View> getConstraints(){return null;}public String getDescription(){return "fixture touch";}public void perform(UiController ui,View v){taps++;if(fail)throw new IllegalStateException("fixture dispatch failure");}};}}''',
            'com/mikeyphw/hooklab/qa/NavHarness.java': '''package com.mikeyphw.hooklab.qa;
import android.view.View;import android.os.SystemClock;import com.google.android.material.navigation.NavigationBarView;import androidx.test.espresso.action.ViewActions;
import static com.mikeyphw.hooklab.qa.TransitionReadiness.Condition.*;
public class NavHarness {
static int checks;static void need(boolean v){checks++;if(!v)throw new AssertionError("condition "+checks);}
static class State {View root=new View(),item=new View();NavigationBarView bar=new NavigationBarView();int frames;
State(){SystemClock.now=0;ViewActions.taps=0;ViewActions.fail=false;root.child=bar;bar.id=1;bar.root=root;bar.child=item;item.root=root;item.id=202;}
void tap(Runnable next){new CalibrationNavigationTap(root,202).perform(ms->{need(ms>0&&ms<=16);frames++;SystemClock.now+=ms;next.run();},item);}
void refuse(TransitionReadiness.Condition condition){try{tap(()->{});throw new IllegalStateException("unexpected success");}catch(TransitionReadiness.Failure e){need(e.operation==TransitionReadiness.Operation.CALIBRATION_NAVIGATION);need(e.missing().contains(condition));need(SystemClock.now==10000);need(ViewActions.taps==0);}}
}
public static void main(String[] args){
State a=new State();a.tap(()->{});need(a.frames==1&&ViewActions.taps==1);
State b=new State();b.tap(()->{if(b.frames<=3)b.item.x+=10;});need(b.frames==4&&ViewActions.taps==1);
State c=new State();c.root.focused=false;c.tap(()->{if(c.frames==3)c.root.focused=true;});need(c.frames==4&&ViewActions.taps==1);
State d=new State();d.item.layout=true;d.tap(()->{if(d.frames==2)d.item.layout=false;});need(d.frames==3&&ViewActions.taps==1);
State e=new State();e.item.clip=1;e.refuse(VISIBLE);
State f=new State();f.item.root=new View();f.refuse(TARGET);
State g=new State();g.bar.child=new View();g.refuse(TARGET);
State h=new State();h.bar.menu.item.enabled=false;h.refuse(ENABLED);
State i=new State();i.root.focused=false;i.refuse(FOCUSED);
State j=new State();j.item.attached=false;j.refuse(ATTACHED);
State k=new State();k.item.w=47;k.refuse(SIZE);
State l=new State();l.item.clickable=false;l.refuse(CLICKABLE);
State m=new State();ViewActions.fail=true;try{m.tap(()->{});throw new IllegalStateException("accepted failed dispatch");}catch(TransitionReadiness.Failure error){need(error.missing().contains(DISPATCH));need(ViewActions.taps==1&&m.frames==1);}
State n=new State();try{n.tap(()->n.item.x++);throw new IllegalStateException("accepted moving view");}catch(TransitionReadiness.Failure error){need(error.missing().contains(STABLE));need(ViewActions.taps==0&&SystemClock.now==10000);}
System.out.println("CALIBRATION_NAVIGATION_FIXTURE_PASS checks="+checks);
}}''',
        }
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, content in sources.items():
                path = folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding='utf-8')
            subprocess.run(['javac', '--release', '17', '-Xlint:all', '-Werror', '-d', tmp,
                            *[str(folder / name) for name in sources],
                            str(QA / 'TransitionReadiness.java'), str(QA / 'CalibrationNavigationTap.java')],
                           check=True, timeout=40)
            output = subprocess.check_output(['java', '-cp', tmp, 'com.mikeyphw.hooklab.qa.NavHarness'],
                                             text=True, timeout=20)
            self.assertIn('CALIBRATION_NAVIGATION_FIXTURE_PASS', output)
            print(output.strip())

    def test_sanitized_checkpoint_scoped_to_actual_callers(self):
        for method in ('realActivityPerformance', 'fullComposition', 'm01CandidatePerformance',
                       'candidateRemainingPerformance', 'pairedSwatches', 'm03CandidatePerformance'):
            row = {'schema': 'hooklab.qa.failure.v1', 'source': 'a' * 40, 'test': method,
                   'phase': 'ACTION', 'exception_classes': [], 'accessibility_checks': [],
                   'source_frames': [], 'readiness': {'operation': 'CALIBRATION_NAVIGATION',
                                                     'missing': ['VISIBLE', 'STABLE']}}
            with patch.object(smoke, 'raw', return_value=json.dumps(row).encode()):
                result = smoke.failure_checkpoint('a' * 40, 'fixture#' + method, {'ACTION'})
            if method in ('pairedSwatches', 'm03CandidatePerformance'):
                self.assertIsNone(result)
            else:
                self.assertEqual(result, row)

    def test_real_navigation_path_keeps_root_and_destination_checks(self):
        source = (QA / 'UxmPlatformCalibrationTest.java').read_text()
        nav = source.split('static void nav(', 1)[1].split('static void frame(', 1)[0]
        self.assertIn('inRoot(withDecorView(is(root))).perform(new CalibrationNavigationTap(root,id))', nav)
        action = (QA / 'CalibrationNavigationTap.java').read_text()
        self.assertEqual(action.count('click().perform(ui,item)'), 1)
        for forbidden in ('performClick(', 'setSelectedItemId(', 'requestFocus(', 'invalidate('):
            self.assertNotIn(forbidden, action)
        m01 = (QA / 'UxmM01PerformanceTest.java').read_text()
        self.assertIn('ready(s,r->catalog(r,"",false,false),r->initialDestination(r,202,R.string.uxm_modules,true))', m01)
        self.assertIn('frame(s,predicate,TransitionReadiness.Operation.M01_DESTINATION)', m01)


if __name__ == '__main__':
    unittest.main()
