package com.mikeyphw.hooklab.mcc;

/** Compatibility facade; the independent module owns the pure implementation. */
public final class MccDiamondPlacement {
    private MccDiamondPlacement() { }

    public static int[] position(int width, int height, int buttonWidth, int buttonHeight,
                                 int margin, int fallbackTop, int[] bounds) {
        return com.mikeyphw.hooklab.modules.mcc.MccDiamondPlacement.position(
                width, height, buttonWidth, buttonHeight, margin, fallbackTop, bounds);
    }
}
