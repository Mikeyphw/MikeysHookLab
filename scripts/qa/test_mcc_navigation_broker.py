"""Exercise the actual host navigation broker against an isolated Activity fixture.

This fixture executes the production broker, not Android's task manager. Actual
Activity behavior and manual-confirmation refusal remain Android instrumentation.
"""
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
MCC=ROOT/'app/src/main/java/com/mikeyphw/hooklab/mcc'
STUBS={
    'android/app/Activity.java':'''package android.app;
    import android.content.Intent;
    public class Activity {
        public String pkg; public boolean finishing,destroyed,refuse;
        public int attempts; public Intent launched; public Object options;
        public Activity(String p){pkg=p;}
        public boolean isFinishing(){return finishing;}
        public boolean isDestroyed(){return destroyed;}
        public String getPackageName(){return pkg;}
        public void startActivity(Intent i){startActivity(i,null);}
        public void startActivity(Intent i,Object b){
            attempts++; if(refuse)throw new SecurityException("refused"); launched=i;options=b;
        }
    }''',
    'android/app/ActivityOptions.java':'''package android.app;
    public class ActivityOptions {
        public boolean share;
        public static ActivityOptions makeBasic(){return new ActivityOptions();}
        public void setShareIdentityEnabled(boolean value){share=value;}
        public Object toBundle(){return this;}
    }''',
    'android/content/Intent.java':'''package android.content;
    public class Intent {
        public final String action; public ComponentName component;
        public Intent(String a){action=a;}
        public Intent setComponent(ComponentName c){component=c;return this;}
    }''',
    'android/content/ComponentName.java':'''package android.content;
    public class ComponentName {
        public final String pkg,cls;
        public ComponentName(String p,String c){pkg=p;cls=c;}
    }''',
    'android/os/Build.java':'''package android.os;
    public class Build {public static class VERSION{public static int SDK_INT;}}''',
    'android/widget/Toast.java':'''package android.widget;
    public class Toast {
        public static int LENGTH_LONG=1,shown;
        public static Toast makeText(android.app.Activity a,String s,int length){return new Toast();}
        public void show(){shown++;}
    }''',
    'com/mikeyphw/hooklab/core/VerboseLogs.java':'''package com.mikeyphw.hooklab.core;
    public class VerboseLogs {
        public enum Event {MCC_CONTROL_OPEN,MCC_CONTROL_OPEN_REFUSED}
        public static final java.util.List<Event> events=new java.util.ArrayList<>();
        public static void emit(Event e){events.add(e);}
    }''',
    'com/mikeyphw/hooklab/mcc/NavigationChecks.java':'''package com.mikeyphw.hooklab.mcc;
    import android.app.Activity;
    import android.app.ActivityOptions;
    import android.os.Build;
    import android.widget.Toast;
    import com.mikeyphw.hooklab.core.VerboseLogs;
    public final class NavigationChecks {
        static void check(boolean condition){if(!condition)throw new AssertionError();}
        static void fixedRoute(Activity a){
            check(a.attempts==1&&a.launched!=null);
            check(MccRefillCommand.ACTION_FROM_TARGET.equals(a.launched.action));
            check("com.mikeyphw.hooklab".equals(a.launched.component.pkg));
            check("com.mikeyphw.hooklab.mcc.MccControlActivity".equals(a.launched.component.cls));
        }
        public static void main(String[] args){
            Activity wrong=new Activity("unrelated");
            Activity closed=new Activity(MccIds.PACKAGE);closed.finishing=true;
            Activity dead=new Activity(MccIds.PACKAGE);dead.destroyed=true;
            MccNavigationBroker.openControl(null);
            MccNavigationBroker.openControl(wrong);
            MccNavigationBroker.openControl(closed);
            MccNavigationBroker.openControl(dead);
            check(wrong.attempts==0&&closed.attempts==0&&dead.attempts==0);
            check(VerboseLogs.events.isEmpty());
            Build.VERSION.SDK_INT=33;
            Activity legacy=new Activity(MccIds.PACKAGE);
            MccNavigationBroker.openControl(legacy);fixedRoute(legacy);
            check(legacy.options==null);
            Build.VERSION.SDK_INT=34;
            Activity modern=new Activity(MccIds.PACKAGE);
            MccNavigationBroker.openControl(modern);fixedRoute(modern);
            check(((ActivityOptions)modern.options).share);
            Activity refusal=new Activity(MccIds.PACKAGE);refusal.refuse=true;
            MccNavigationBroker.openControl(refusal);
            check(refusal.attempts==1&&refusal.launched==null&&Toast.shown==1);
            check(VerboseLogs.events.equals(java.util.List.of(
                VerboseLogs.Event.MCC_CONTROL_OPEN,VerboseLogs.Event.MCC_CONTROL_OPEN,
                VerboseLogs.Event.MCC_CONTROL_OPEN,VerboseLogs.Event.MCC_CONTROL_OPEN_REFUSED)));
            System.out.println("MCC_NAVIGATION_BROKER_FIXTURE_PASS");
        }
    }''',
}


class MccNavigationBrokerTests(unittest.TestCase):
    def test_actual_broker_with_activity_fixture(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for name,source in STUBS.items():
                p=root/name
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_text(source)
            classes=root/'classes'
            classes.mkdir()
            subprocess.run(['javac','--release','17','-proc:none','-d',str(classes),
                            *map(str,sorted(root.rglob('*.java'))),
                            *(str(MCC/n) for n in ('MccNavigationBroker.java','MccIds.java','MccRefillCommand.java'))],
                           check=True,timeout=30)
            result=subprocess.check_output(
                ['java','-cp',str(classes),'com.mikeyphw.hooklab.mcc.NavigationChecks'],
                text=True,timeout=15)
            self.assertIn('MCC_NAVIGATION_BROKER_FIXTURE_PASS',result)
