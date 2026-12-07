package com.mikeyphw.hooklab.qa;

import androidx.test.core.app.ActivityScenario;
import android.view.View;
import com.mikeyphw.hooklab.packs.PackManagerActivity;
import java.util.function.Function;

/** Preserve the M03 adapter; all frame registration is owned by the shared witness. */
public final class M03FrameWitness {
    private M03FrameWitness() {}
    public static View await(ActivityScenario<PackManagerActivity> scenario,Function<View,View> destination)throws InterruptedException{
        return ActivityFrameWitness.await(scenario,destination,TransitionReadiness.Operation.M03_FRAME);
    }
}
