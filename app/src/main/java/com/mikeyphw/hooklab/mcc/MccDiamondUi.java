package com.mikeyphw.hooklab.mcc;

import android.app.Activity;
import com.mikeyphw.hooklab.core.HookContext;
import com.mikeyphw.hooklab.core.VerboseLogs;
import com.mikeyphw.hooklab.modules.mcc.MccDiamondPresentation;
import io.github.libxposed.api.XposedInterface;
import java.util.concurrent.atomic.AtomicBoolean;

/** Host-owned installation and scope; presentation has no root or navigation authority. */
public final class MccDiamondUi {
    private static final AtomicBoolean INSTALLED = new AtomicBoolean();
    private MccDiamondUi() { }

    private static void attach(Activity activity) {
        if (activity == null || !MccIds.PACKAGE.equals(activity.getPackageName())) return;
        if (MccDiamondPresentation.attach(activity, () -> MccNavigationBroker.openControl(activity))) {
            VerboseLogs.emit(VerboseLogs.Event.MCC_BUTTON_ATTACHED);
        }
    }

    /** Compatibility only: no automatic handoff is permitted in this release. */
    @Deprecated static boolean requestAutomatic() { return false; }

    public static void install(HookContext ctx) throws Exception {
        if (!MccIds.PACKAGE.equals(ctx.packageName)) throw new SecurityException("MCC scope mismatch");
        if (!INSTALLED.compareAndSet(false,true)) return;
        XposedInterface framework = ctx.framework(XposedInterface.class);
        try {
            framework.hook(Activity.class.getDeclaredMethod("onResume"))
                .setId("hooklab.mcc.manual.resume")
                .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                .intercept(chain -> {
                    Object result = chain.proceed();
                    Activity activity = (Activity)chain.getThisObject();
                    if (activity != null) activity.runOnUiThread(() -> {
                        try { attach(activity); } catch (RuntimeException ignored) { }
                    });
                    return result;
                });
            framework.hook(Activity.class.getDeclaredMethod("onWindowFocusChanged", boolean.class))
                .setId("hooklab.mcc.manual.window_focus")
                .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                .intercept(chain -> {
                    Object result = chain.proceed();
                    if (Boolean.TRUE.equals(chain.getArg(0))) {
                        Activity activity = (Activity)chain.getThisObject();
                        if (activity != null) activity.runOnUiThread(() -> {
                            try { attach(activity); } catch (RuntimeException ignored) { }
                        });
                    }
                    return result;
                });
            VerboseLogs.emit(VerboseLogs.Event.MCC_HOOK_INSTALLED);
        } catch (Throwable failure) {
            INSTALLED.set(false);
            if (failure instanceof Exception) throw (Exception)failure;
            if (failure instanceof Error) throw (Error)failure;
            throw new IllegalStateException(failure);
        }
    }
}
