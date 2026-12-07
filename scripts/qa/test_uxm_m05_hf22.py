"""HF22 exact frame-witness execution against controlled window/observer fixtures.

The Java harness exercises the actual witness class with simulated Android APIs;
this is not Android emulator qualification. No touch or elapsed sample is forged.
"""
import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import native_smoke as n
import uxm_m03_candidate as m
from uxm_candidate_failure import terminal_details

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / 'app/src/androidTest/java/com/mikeyphw/hooklab/qa'
SOURCE = 'a' * 40


class HF22(unittest.TestCase):
    def test_real_witness_controlled_api(self):
        files = {
            'android/os/SystemClock.java': '''package android.os;
public class SystemClock {public static long time; public static long elapsedRealtime(){return time;} public static void sleep(long ms){time+=ms;}}''',
            'android/view/ViewTreeObserver.java': '''package android.view;
public class ViewTreeObserver {public boolean alive=true,deliver=true;public int registrations,unregisters; public Runnable callback;
public boolean isAlive(){return alive;} public void registerFrameCommitCallback(Runnable r){if(!alive)throw new AssertionError("dead observer");registrations++;callback=r;}
public boolean unregisterFrameCommitCallback(Runnable r){unregisters++;callback=null;return true;}}''',
            'android/view/View.java': '''package android.view;
public class View {public boolean attached=true,focused=true,hardware=true,shown=true,enabled=true;public View parent=this;
public ViewTreeObserver observer=new ViewTreeObserver();public boolean isAttachedToWindow(){return attached;}public boolean hasWindowFocus(){return focused;}
public boolean isHardwareAccelerated(){return hardware;}public int getWidth(){return 100;}public int getHeight(){return 100;}
public boolean isShown(){return shown;}public boolean isEnabled(){return enabled;}public View getRootView(){return parent;}
public ViewTreeObserver getViewTreeObserver(){return observer;}public void invalidate(){}public void postInvalidateOnAnimation(){if(observer.deliver)observer.callback.run();else android.os.SystemClock.time+=10000;}}''',
            'android/app/Activity.java': '''package android.app;
import android.view.View;public class Activity {public View root=new View(); public View target=new View();public boolean finished;
public Activity(){target.parent=root;}public boolean isFinishing(){return finished;}public boolean isDestroyed(){return false;}
public Window getWindow(){return new Window();}public class Window{public View getDecorView(){return root;}}}''',
            'com/mikeyphw/hooklab/packs/PackManagerActivity.java': '''package com.mikeyphw.hooklab.packs;
public class PackManagerActivity extends android.app.Activity {}''',
            'androidx/test/core/app/ActivityScenario.java': '''package androidx.test.core.app;
import java.util.function.Consumer;public class ActivityScenario<T extends android.app.Activity>{public T activity;public int calls;public Runnable before=()->{};
public ActivityScenario(T a){activity=a;}public void onActivity(Consumer<T> action){calls++;before.run();action.accept(activity);}}''',
            'androidx/test/platform/app/InstrumentationRegistry.java': '''package androidx.test.platform.app;
public class InstrumentationRegistry {public static InstrumentationRegistry getInstrumentation(){return new InstrumentationRegistry();}
public void runOnMainSync(Runnable action){action.run();}}''',
            'androidx/test/runner/lifecycle/Stage.java': '''package androidx.test.runner.lifecycle; public enum Stage { RESUMED }''',
            'androidx/test/runner/lifecycle/ActivityLifecycleMonitorRegistry.java': '''package androidx.test.runner.lifecycle;
import android.app.Activity; public class ActivityLifecycleMonitorRegistry {public static java.util.List<Activity> resumed=java.util.List.of(); public static ActivityLifecycleMonitorRegistry getInstance(){return new ActivityLifecycleMonitorRegistry();} public java.util.Collection<Activity> getActivitiesInStage(Stage stage){return resumed;}}''',
            'com/mikeyphw/hooklab/qa/FrameHarness.java': '''package com.mikeyphw.hooklab.qa;
import android.os.SystemClock;import android.view.View;import androidx.test.core.app.ActivityScenario;
import com.mikeyphw.hooklab.packs.PackManagerActivity;import static com.mikeyphw.hooklab.qa.TransitionReadiness.Condition.*;
public class FrameHarness {
static void need(boolean value){if(!value)throw new AssertionError("test condition");}
static void fails(ActivityScenario<PackManagerActivity> s,TransitionReadiness.Condition expected)throws Exception{
try{M03FrameWitness.await(s,r->s.activity.target);throw new AssertionError("unexpected acceptance");}
catch(TransitionReadiness.Failure e){need(e.operation==TransitionReadiness.Operation.M03_FRAME&&e.missing().contains(expected));}}
public static void main(String[] args)throws Exception{
var a=new PackManagerActivity();var s=new ActivityScenario<>(a);a.root.focused=false;
s.before=()->{if(s.calls==4)a.root.focused=true;};
need(M03FrameWitness.await(s,r->a.target)==a.target);need(s.calls>=6);need(a.root.observer.registrations==1&&a.root.observer.unregisters==1);
SystemClock.time=0;var b=new PackManagerActivity();b.root.focused=false;var t=new ActivityScenario<>(b);fails(t,FOCUSED);need(b.root.observer.registrations==0);
SystemClock.time=0;var c=new PackManagerActivity();c.root.observer.alive=false;fails(new ActivityScenario<>(c),OBSERVER);need(c.root.observer.registrations==0);
SystemClock.time=0;var d=new PackManagerActivity();d.target.attached=false;fails(new ActivityScenario<>(d),DESTINATION);need(d.root.observer.registrations==0);
SystemClock.time=0;var e=new PackManagerActivity();var u=new ActivityScenario<>(e);View old=e.root;
u.before=()->{if(u.calls==3){e.root=new View();e.target=new View();e.target.parent=e.root;}};fails(u,STABLE);need(old.observer.unregisters==1&&e.root.observer.registrations==0);
SystemClock.time=0;var f=new PackManagerActivity();f.root.observer.deliver=false;fails(new ActivityScenario<>(f),FRAME);need(f.root.observer.unregisters==1);
SystemClock.time=0;var g=new PackManagerActivity();g.finished=true;fails(new ActivityScenario<>(g),ACTIVITY);
SystemClock.time=0;var h=new PackManagerActivity();h.root.hardware=false;fails(new ActivityScenario<>(h),HARDWARE);
// Generic scenario and cross-Activity observation are the exact shared implementation.
SystemClock.time=0;var main=new android.app.Activity();var ms=new ActivityScenario<>(main);main.root.focused=false;
ms.before=()->{if(ms.calls==4)main.root.focused=true;};
need(ActivityFrameWitness.await(ms,r->main.target,TransitionReadiness.Operation.M02_SCOPE_FRAME)==main.target);
need(main.root.observer.registrations==1&&main.root.observer.unregisters==1);
SystemClock.time=0;var other=new android.app.Activity();
androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry.resumed=java.util.List.of(main,other);
try{ActivityFrameWitness.awaitResumed(x->true,r->r,TransitionReadiness.Operation.M02_ROUTE_FRAME);throw new AssertionError("ambiguous owner accepted");}
catch(TransitionReadiness.Failure err){need(err.operation==TransitionReadiness.Operation.M02_ROUTE_FRAME&&err.missing().contains(ACTIVITY));}
need(other.root.observer.registrations==0);
SystemClock.time=0;need(ActivityFrameWitness.awaitResumed(x->x==other,r->other.target,TransitionReadiness.Operation.M02_ROUTE_FRAME)==other.target);
SystemClock.time=0;var v=new android.app.Activity();var vs=new ActivityScenario<>(v);View[] secondary={new View()};secondary[0].parent=v.root;
vs.before=()->{if(vs.calls==3){secondary[0]=new View();secondary[0].parent=v.root;}};
try{ActivityFrameWitness.awaitDestination(vs,r->new ActivityFrameWitness.Destination(v.target,secondary[0],java.util.EnumSet.noneOf(TransitionReadiness.Condition.class)),TransitionReadiness.Operation.WORKSPACE_DESTINATION);throw new AssertionError("changed destination accepted");}
catch(TransitionReadiness.Failure err){need(err.missing().contains(STABLE));}need(v.root.observer.unregisters==1);
}}''',
        }
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for name, source in files.items():
                path = folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source)
            subprocess.run(['javac', '--release', '17', '-Xlint:all', '-Werror', '-d', directory,
                            *[str(folder / name) for name in files], str(QA / 'M03FrameWitness.java'), str(QA / 'ActivityFrameWitness.java'),
                            str(QA / 'TransitionReadiness.java')], check=True, timeout=40)
            subprocess.run(['java', '-cp', directory, 'com.mikeyphw.hooklab.qa.FrameHarness'], check=True, timeout=20)

    def progress(self):
        return {'schema': 'hooklab.m03.progress.v1', 'source': SOURCE, 'status': 'DIAGNOSTIC_NOT_ADMISSION',
                'rows': [{'trial': trial, 'operation': op, 'elapsed_ns': 10, 'components_ns': [1, 2, 3, 4]}
                         for trial in range(1, 8) for op in m.PROGRESS_OPS]}

    def test_progress_bound_complete_and_partial(self):
        row = self.progress()
        samples = {op: [10] * 7 for op in m.PROGRESS_OPS}
        self.assertEqual(m.progress_records(json.dumps(row).encode(), SOURCE, samples), row)
        for size in (1, 9, 10, 37, 69):
            with self.subTest(size=size):
                partial = {**row, 'rows': row['rows'][:size]}
                self.assertEqual(m.progress_records(json.dumps(partial).encode(), SOURCE), partial)
                with self.assertRaises(ValueError):
                    m.progress_records(json.dumps(partial).encode(), SOURCE, samples)
        for key, value in [('source', 'b'*40), ('status', 'PASS'), ('rows', [])]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                m.progress_records(json.dumps({**row, key: value}).encode(), SOURCE)
        for key, value in [('trial', True), ('trial', 2), ('operation', 'private text'), ('elapsed_ns', False),
                           ('elapsed_ns', 11), ('components_ns', [1, 2, 3, 5]), ('components_ns', [1, 2, 'secret', 4]),
                           ('components_ns', [1, 2, -3, 10]), ('raw', 'secret')]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                changed = copy.deepcopy(row)
                changed['rows'][0][key] = value
                m.progress_records(json.dumps(changed).encode(), SOURCE)
        with self.assertRaises(ValueError):
            m.progress_records(json.dumps(row).encode(), SOURCE, {**samples, m.PROGRESS_OPS[0]: [11]*7})
        with self.assertRaises(ValueError):
            m.progress_records(json.dumps(row).encode(), SOURCE, {**samples, m.PROGRESS_OPS[0]: [10]})

    def test_precise_failure_allowlist_and_terminal_binding(self):
        phase = 'M03_1_OVERRIDE_SET'
        method = 'm03CandidatePerformance'
        test_id = m.c.TEST + method
        row = {'schema':'hooklab.qa.failure.v1','source':SOURCE,'test':method,'phase':phase,'exception_classes':[],
               'accessibility_checks':[],'source_frames':[], 'readiness':{'operation':'M03_FRAME','missing':['FOCUSED','OBSERVER']}}
        self.assertIn(phase, m.M03_PHASES)
        with patch.object(n, 'raw', return_value=json.dumps(row).encode()):
            self.assertEqual(n.failure_checkpoint(SOURCE,test_id,m.M03_PHASES),row)
        stdout = ('INSTRUMENTATION_STATUS: class='+test_id.split('#')[0]+'\nINSTRUMENTATION_STATUS: test='+method+
                  '\nINSTRUMENTATION_STATUS: stack=java.lang.AssertionError: CALIBRATION_PHASE_'+phase+'\nINSTRUMENTATION_STATUS_CODE: -2\n')
        self.assertEqual(terminal_details(stdout,test_id,m.M03_PHASES,())['phases'],[phase])
        for bad in ('M03_8_OVERRIDE_SET','M03_1_PRIVATE_CONTENT'):
            with self.subTest(bad=bad),patch.object(n,'raw',return_value=json.dumps({**row,'phase':bad}).encode()):
                self.assertIsNone(n.failure_checkpoint(SOURCE,test_id,m.M03_PHASES))

    def test_dialog_purpose_and_no_repeated_touch(self):
        fixture = (QA.parent/'packs/UxmM03ConfigurationFixture.java').read_text()
        self.assertIn('dialogPurpose(title,previousRoot,same,captured)', fixture)
        self.assertIn('management,true)', fixture)
        self.assertIn('R.string.mod03_remove_profile,TransitionReadiness.Operation.M03_DIALOG,management,false)',fixture)
        self.assertIn('m03Dialog(android.R.string.ok,R.string.uxm03_discard)',fixture)
        self.assertNotIn('m03Dialog(android.R.string.ok);',fixture)
        self.assertIn('M03FrameWitness.await',fixture)
        self.assertIn('assertDraft(module,created.choose("quiet").override("quiet"))',fixture)
        actions=(QA/'TransitionActions.java').read_text()
        self.assertEqual(actions.count('.perform(click())'),1)
        self.assertIn('v.getRootView()==observedRoot',actions)
        self.assertNotIn('performClick(',actions)


if __name__=='__main__':unittest.main()
