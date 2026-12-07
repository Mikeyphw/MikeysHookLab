"""Read-only timing observer and catalog focus ownership regressions."""
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / 'app/src/androidTest/java/com/mikeyphw/hooklab/qa'
UI = ROOT / 'app/src/main/java/com/mikeyphw/hooklab/ui'


class Hf14Tests(unittest.TestCase):
    def test_real_stable_observation_deadline_and_identity(self):
        witness = r'''package com.mikeyphw.hooklab.qa;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicInteger;
public final class M01ObservationChecks {
    static void check(boolean condition){if(!condition)throw new AssertionError("condition failed");}
    static void refused(Runnable test){try{test.run();}catch(AssertionError expected){return;}throw new IllegalStateException("accepted invalid evidence");}
    public static void main(String[] args){
        Object a=new Object(),b=new Object();AtomicLong clock=new AtomicLong(100);AtomicInteger calls=new AtomicInteger();
        Object[] samples={a,null,a,b,b};
        Object result=M01StableObservation.await(100,clock::get,clock::addAndGet,d->{check(d==200);return samples[calls.getAndIncrement()];});
        check(result==b&&calls.get()==5&&clock.get()==164);
        clock.set(0);calls.set(0);
        refused(()->M01StableObservation.await(50,clock::get,clock::addAndGet,d->{calls.incrementAndGet();return null;}));
        check(clock.get()==50&&calls.get()==4);
        clock.set(0);calls.set(0);
        refused(()->M01StableObservation.await(50,clock::get,clock::addAndGet,d->{if(calls.incrementAndGet()==2)clock.set(d);return a;}));
        check(calls.get()==2&&clock.get()==50);
        clock.set(0);calls.set(0);
        result=M01StableObservation.await(100,clock::get,clock::addAndGet,d->{calls.incrementAndGet();return a;});
        check(result==a&&clock.get()==16&&calls.get()==2);
        System.out.println("M01_STABLE_OBSERVATION_PASS");
    }
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'M01ObservationChecks.java'
            source.write_text(witness)
            subprocess.run(['javac', '--release', '17', '-d', tmp, str(QA / 'M01StableObservation.java'), str(source)], check=True, timeout=30)
            result = subprocess.check_output(['java', '-cp', tmp, 'com.mikeyphw.hooklab.qa.M01ObservationChecks'], text=True, timeout=20)
        self.assertEqual(result.strip(), 'M01_STABLE_OBSERVATION_PASS')

    def test_real_observer_and_focus_ordering(self):
        source = (QA / 'UxmM01PerformanceTest.java').read_text()
        observer = source.split('private static View ready(', 1)[1].split('private void timed(', 1)[0]
        for marker in ('M01StableObservation.await(10_000', 'getActivitiesInStage', 'resumed.size()!=1',
                       'root.hasWindowFocus()', 'root.isHardwareAccelerated()', 'predicate.check(root)',
                       'main.post(observation)', 'done.await(remaining', 'main.removeCallbacks(observation)'):
            self.assertIn(marker, observer)
        for forbidden in ('requestFocus(', 'showSoftInput(', 'performClick(', 'setText(', 'waitForIdleSync('):
            self.assertNotIn(forbidden, observer)
        self.assertIn('frame(s,predicate,TransitionReadiness.Operation.M01_DESTINATION);long end=SystemClock.elapsedRealtimeNanos()', source)
        activity = (UI / 'MainActivity.java').read_text()
        restore = activity.split('private void restoreCatalog()', 1)[1].split('private void revealFocusedCatalogSearch()', 1)[0]
        self.assertLess(restore.index('field.requestFocus()'), restore.index('scroll.post('))
        self.assertLess(restore.index('scroll.post('), restore.index('ime.showSoftInput('))
        self.assertIn('generation==userInteractionGeneration', restore)
        self.assertLess(activity.index('if(!catalogSearchFocused){title.setFocusableInTouchMode(true);title.requestFocus();}'),
                        activity.index('body.addView(search, lp)'))
        icons = (UI / 'AppIconProvider.java').read_text()
        self.assertLess(icons.index('manager.getPackageInfo(pkg,0)'), icons.index('cache.get(pkg,version,info.lastUpdateTime)'))
        self.assertIn('label=cached.label', icons)
        self.assertIn('new CachedIcon(state,label)', icons)
        self.assertEqual(icons.count('manager.getApplicationLabel(app)'), 1)
