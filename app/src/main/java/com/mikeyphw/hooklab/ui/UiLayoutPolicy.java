package com.mikeyphw.hooklab.ui;

/** Pure layout rules: deterministic and testable without Android UI runtime. */
public final class UiLayoutPolicy {
    private UiLayoutPolicy() { }
    public static final int RAIL_BREAKPOINT_DP = 760;
    public static final int RAIL_WIDTH_DP = 230;
    public static final int MAX_CONTENT_WIDTH_DP = 900;

    public static boolean useRail(int screenWidthDp) {
        return screenWidthDp >= RAIL_BREAKPOINT_DP;
    }
    /** Secondary routes hide navigation; the bottom bar yields to an open IME. */
    public static boolean showNavigation(boolean secondary,boolean rail,boolean imeVisible){
        return !secondary&&(rail||!imeVisible);
    }
    public static int railWidthDp(float fontScale){return RAIL_WIDTH_DP;}
    public static int contentInsetDp(int screenWidthDp) {
        return useRail(screenWidthDp) ? 28 : screenWidthDp <= 360 ? 12 : 16;
    }
    /** Stack labelled actions before they compete with large text or a compact window. */
    public static boolean stackActions(int widthDp,float fontScale) {
        return widthDp < 360 || fontScale >= 1.6f;
    }
    /** Bound long review bodies independently of action rows; retain the complete text in a scroll container. */
    public static int reviewMessageHeightDp(int screenHeightDp){
        return Math.max(1,Math.min(360,Math.max(0,screenHeightDp)*2/5));
    }
    public static int contentWidthDp(int screenWidthDp,float fontScale) {
        if (!useRail(screenWidthDp)) return Math.max(0, screenWidthDp);
        return Math.min(MAX_CONTENT_WIDTH_DP,
                Math.max(0, screenWidthDp - railWidthDp(fontScale)));
    }
}
