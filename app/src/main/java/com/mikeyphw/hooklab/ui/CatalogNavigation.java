package com.mikeyphw.hooklab.ui;

import java.util.Objects;

/** Stable saved route and catalog state, independent of Activity and row count.
 * IDs 201/202 are retained; old diagnostics ID 203 is never reused for another route.
 */
public final class CatalogNavigation {
    public static final int HOME = 0, MODULES = 1, DIAGNOSTICS = 2, SETTINGS = 3, APPS = 15;
    public static final int NAV_HOME = 201, NAV_MODULES = 202, NAV_APPS = 204, NAV_SETTINGS = 205;
    private CatalogNavigation() { }
    public static boolean primary(int route) { return route==HOME||route==MODULES||route==APPS||route==SETTINGS; }
    public static boolean catalog(int route) { return route==MODULES||route==APPS; }
    /** Cancel visible or potentially pending input only when the outgoing editor owns it. */
    public static boolean shouldDismissIme(boolean editorFocused, boolean imeVisible) {
        return editorFocused||imeVisible;
    }
    public static int routeForItem(int item) {
        switch (item) {
            case NAV_HOME: return HOME;
            case NAV_MODULES: return MODULES;
            case NAV_APPS: return APPS;
            case NAV_SETTINGS: return SETTINGS;
            default: return -1;
        }
    }
    public static int itemForRoute(int route) {
        switch (route) {
            case HOME: return NAV_HOME;
            case MODULES: return NAV_MODULES;
            case APPS: return NAV_APPS;
            case SETTINGS: return NAV_SETTINGS;
            default: return -1;
        }
    }
    public static int restoreRoute(int route, boolean legacyByApp, boolean newSchema) {
        if (route<HOME||route>APPS) return HOME;
        return !newSchema&&route==MODULES&&legacyByApp?APPS:route;
    }
    public static final class State {
        public final String query, focus;
        public final int cursor, selectionEnd, scroll;
        public final boolean searchFocused, keyboard;
        public final UnifiedCatalog.Filter filter;
        public State(String query,int cursor,int scroll,String focus,boolean searchFocused,boolean keyboard,UnifiedCatalog.Filter filter) {
            this(query,cursor,cursor,scroll,focus,searchFocused,keyboard,filter);
        }
        public State(String query,int cursor,int selectionEnd,int scroll,String focus,boolean searchFocused,boolean keyboard,UnifiedCatalog.Filter filter) {
            String q=query==null?"":query;
            this.query=q.substring(0,Math.min(q.length(),256));
            this.cursor=Math.max(0,Math.min(cursor,this.query.length()));
            this.selectionEnd=Math.max(0,Math.min(selectionEnd,this.query.length()));
            this.scroll=Math.max(0,Math.min(scroll,1000000));
            this.focus=focus!=null&&focus.length()<=256?focus:null;
            this.searchFocused=searchFocused;
            this.keyboard=searchFocused&&keyboard;
            this.filter=Objects.requireNonNull(filter);
        }
    }
    public static UnifiedCatalog.Filter filter(String stored) {
        try { return UnifiedCatalog.Filter.valueOf(stored==null?"INSTALLED":stored); }
        catch(IllegalArgumentException invalid){return UnifiedCatalog.Filter.INSTALLED;}
    }
}
