package com.mikeyphw.hooklab.mcc;

import android.app.Activity;
import android.app.ActivityOptions;
import android.content.ComponentName;
import android.content.Intent;
import android.os.Build;
import android.widget.Toast;
import com.mikeyphw.hooklab.core.VerboseLogs;

/** Host-owned, navigation-only boundary. No command, amount or data extras. */
final class MccNavigationBroker {
    private MccNavigationBroker() { }

    /** A tap ONLY opens HookLab's visible confirmation screen; no root side effect. */
    static void openControl(Activity activity) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed() ||
                !MccIds.PACKAGE.equals(activity.getPackageName())) return;
        VerboseLogs.emit(VerboseLogs.Event.MCC_CONTROL_OPEN);
        try {
            Intent intent = new Intent(MccRefillCommand.ACTION_FROM_TARGET);
            intent.setComponent(new ComponentName("com.mikeyphw.hooklab",
                    "com.mikeyphw.hooklab.mcc.MccControlActivity"));
            if (Build.VERSION.SDK_INT >= 34) {
                ActivityOptions options = ActivityOptions.makeBasic();
                options.setShareIdentityEnabled(true);
                activity.startActivity(intent, options.toBundle());
            } else {
                activity.startActivity(intent);
            }
        } catch (RuntimeException ex) {
            VerboseLogs.emit(VerboseLogs.Event.MCC_CONTROL_OPEN_REFUSED);
            Toast.makeText(activity, "HookLab diamond control unavailable", Toast.LENGTH_LONG).show();
        }
    }

}
