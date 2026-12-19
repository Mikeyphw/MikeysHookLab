package com.mikeyphw.hooklab.ui;

import android.content.SharedPreferences;
import com.mikeyphw.hooklab.diagnostics.DiagnosticTimeline;
import android.widget.FrameLayout;
import com.google.android.material.navigation.NavigationBarView;
import com.google.android.material.navigationrail.NavigationRailView;
import android.os.Build;
import com.google.android.material.color.DynamicColors;
import android.view.Menu;
import android.view.MenuItem;
import android.widget.ImageView;
import androidx.activity.OnBackPressedCallback;
import com.google.android.material.appbar.MaterialToolbar;
import com.google.android.material.bottomnavigation.BottomNavigationView;
import com.google.android.material.chip.Chip;
import com.google.android.material.chip.ChipGroup;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import androidx.appcompat.app.AppCompatActivity;
import androidx.appcompat.app.AppCompatDelegate;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import com.google.android.material.button.MaterialButton;
import com.google.android.material.card.MaterialCardView;
import com.google.android.material.color.MaterialColors;
import com.google.android.material.materialswitch.MaterialSwitch;
import com.google.android.material.textview.MaterialTextView;
import com.mikeyphw.hooklab.HookLabApp;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.ui.Ui07ScopeModel;
import com.mikeyphw.hooklab.ui.Ui07Identity;
import com.mikeyphw.hooklab.ui.HookHealthModel;
import com.mikeyphw.hooklab.diagnostics.CaptureSession;
import com.mikeyphw.hooklab.ui.HomeDashboardModel;
import com.mikeyphw.hooklab.core.HookContext;
import com.mikeyphw.hooklab.core.HookGroupCatalog;
import com.mikeyphw.hooklab.core.HookDetailRoute;
import com.mikeyphw.hooklab.core.CatalogRoutes;
import com.mikeyphw.hooklab.core.TweakEngine;
import com.mikeyphw.hooklab.core.TweakCompatibility;
import com.mikeyphw.hooklab.core.TweakSpec;
import com.mikeyphw.hooklab.mcc.MccIds;
import com.mikeyphw.hooklab.mcc.MccControlActivity;
import android.content.Intent;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Framework-truth UI: no fake activation or optimistic preference writes. */
public final class MainActivity extends AppCompatActivity {
    private LinearLayout body;
    private ScrollView scroll;
    private SharedPreferences appearance;
    private static final int HOME = CatalogNavigation.HOME, MODULES = CatalogNavigation.MODULES, DIAGNOSTICS = CatalogNavigation.DIAGNOSTICS, APPS = CatalogNavigation.APPS;
    private static final int SETTINGS = 3, ABOUT = 4, SCOPE = 5, APP_DETAIL = 6, GROUP_DETAIL = 7, CAPTURE = 8, HELP = 9, HEALTH = 10, HEALTH_REPORT = 11, EVENT_REPORT = 12, PACKAGE_DETAIL = 13, PRIVACY = 14;
    private static final int MENU_SETTINGS = 100, MENU_SCOPE = 101, MENU_ABOUT = 102, MENU_DIAGNOSTICS = 103, MENU_THEME = 104;
    private boolean linkedDestination;
    private boolean fixedUxmPalette;
    private static final int NAV_HOME = CatalogNavigation.NAV_HOME, NAV_MODULES = CatalogNavigation.NAV_MODULES, NAV_APPS = CatalogNavigation.NAV_APPS, NAV_SETTINGS = CatalogNavigation.NAV_SETTINGS;
    private static final int THEME_AMOLED = 100;
    private int page;
    public static final String ACTION_OPEN_HOOK = "com.mikeyphw.hooklab.action.OPEN_HOOK";
    public static final String ACTION_OPEN_MODULES = "com.mikeyphw.hooklab.action.OPEN_MODULES";
    public static final String ACTION_OPEN_APP = "com.mikeyphw.hooklab.action.OPEN_APP";
    public static final String ACTION_MODULE_DIAGNOSTICS="com.mikeyphw.hooklab.action.MODULE_DIAGNOSTICS";
    public static Intent moduleDiagnosticsIntent(android.content.Context context,String module){return new Intent(context,MainActivity.class).setAction(ACTION_MODULE_DIAGNOSTICS).putExtra("module_id",module);}
    public static Intent modulesIntent(android.content.Context context){return new Intent(context,MainActivity.class).setAction(ACTION_OPEN_MODULES).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);}
    public static Intent appIntent(android.content.Context context,String pkg){return new Intent(context,MainActivity.class).setAction(ACTION_OPEN_APP).putExtra("package",pkg);}
    public static Intent workspaceHookIntent(android.content.Context context,String id){return new Intent(context,MainActivity.class).setAction(ACTION_OPEN_HOOK).putExtra("hook_id",id).putExtra("uxm.workspaceCaller",true);}
    private String selectedHookId;
    private int helpReturnPage=SETTINGS;
    private String healthFocusHookId;
    private int diagnosticTab=DIAGNOSTICS, healthReturnPage=HEALTH, eventReturnPage=DIAGNOSTICS;
    private DiagnosticWorkspaceState diagnosticState;
    private int diagnosticIndex(int route){return route==HEALTH?1:route==CAPTURE?2:0;}
    private boolean diagnosticRoot(int route){return route==DIAGNOSTICS||route==HEALTH||route==CAPTURE;}
    private boolean diagnosticRoute(int route){return diagnosticRoot(route)||route==HEALTH_REPORT||route==EVENT_REPORT;}
    private final Runnable diagnosticObserver=this::refreshDiagnosticObserver;
    private void refreshDiagnosticObserver(){
        if(!isFinishing()&&!isDestroyed()&&(diagnosticRoute(page)||page==HOME)){
            int previous=scroll.getScrollY();int target=page;
            if(page==DIAGNOSTICS&&diagnosticRows!=null)renderDiagnosticRows();else render();
            scroll.post(()->{if(page==target)scroll.scrollTo(0,previous);});
        }
    }
    private String selectedGroupId;
    private int detailReturnPage = MODULES;
    private static final String UI04_VIEW_KEY = "catalog.view";
    private static final String UI04_QUERY_KEY = "catalog.search";
    private static final int UI04_GROUPS = 0, UI04_BY_APP = 1;
    private final java.util.Map<Integer,CatalogNavigation.State> catalogStates=new java.util.HashMap<>();
    private UnifiedCatalog.Filter catalogFilter=UnifiedCatalog.Filter.INSTALLED;
    private java.util.Map<String,UnifiedCatalog.Update> catalogUpdates=java.util.Collections.emptyMap();
    private long updateGeneration,updateExpiresAt;
    private final android.os.Handler catalogHandler=new android.os.Handler(android.os.Looper.getMainLooper());
    private boolean catalogVisible;
    private final Runnable expireCatalogUpdates=()->{catalogUpdatesRequested=false;if(catalogVisible&&page==MODULES)reloadCatalogUpdates();};
    private boolean catalogRoute(int route){return CatalogNavigation.catalog(route);}
    private boolean primaryRoute(int route){return CatalogNavigation.primary(route);}
    private String catalogQuery = "";
    private LinearLayout catalogResults;
    private android.widget.EditText catalogSearch;
    private TextView catalogHeading;
    private int catalogScroll, catalogCursor, catalogSelectionEnd;
    private boolean catalogSearchFocused, catalogKeyboard;
    private boolean imeVisible;
    private long userInteractionGeneration;
    @Override public void onUserInteraction(){super.onUserInteraction();userInteractionGeneration++;}
    private String catalogFocusedRow;
    private String selectedAppPackage;
    private AppIconProvider icons;
    // Activity-owned presentation only, bounded by the registered catalog. A
    // row and its drawable have one owner, even while detached by search.
    private final java.util.Map<String,AppIconProvider.Entry> appPresentation=new java.util.HashMap<>();
    private final java.util.Map<String,View> appPresentationRows=new java.util.HashMap<>();
    private void clearAppPresentation(){appPresentation.clear();appPresentationRows.clear();}
    private final java.util.List<View> detachedHome=new java.util.ArrayList<>();
    private long homeRevision=-1;
    private void invalidateHome(){detachedHome.clear();homeRevision=-1;}
    private boolean reusableHome(){return homeRevision==diagnosticsStore().revision()
        && service()==null && snapshot.equals(FrameworkSnapshot.disconnected());}
    private boolean catalogUpdatesRequested;
    private void requestCatalogUpdates(){if(catalogVisible&&page==MODULES&&!catalogUpdatesRequested)reloadCatalogUpdates();}
    private boolean packageReceiverRegistered;
    private final android.content.BroadcastReceiver packageReceiver=new android.content.BroadcastReceiver(){
        @Override public void onReceive(android.content.Context context,Intent intent){
            if(intent.getData()==null||icons==null)return;
            String pkg=intent.getData().getSchemeSpecificPart();
            if(pkg==null||CatalogRoutes.members(environment.all(),pkg).isEmpty())return;
            icons.invalidate(pkg);clearAppPresentation();invalidateHome();
            catalogUpdatesRequested=false;
            if(catalogVisible&&page==MODULES)reloadCatalogUpdates();
            if(isFinishing()||isDestroyed())return;
            int position=scroll.getScrollY();int target=page;
            if(catalogRoute(page)&&catalogResults!=null)renderCatalogResults();else render();
            scroll.post(()->{if(page==target)scroll.scrollTo(0,position);});
        }
    };
    // Each frame preserves identity and the originating route, not a package-only shortcut.
    private final RouteTrail<Bundle> backRoutes=new RouteTrail<>();
    private boolean returning;
    private int renderedPage=-1;
    private boolean firstStart=true;
    private String pendingStaticFocus;
    // Only fixed resource-labelled actions on these routes may survive process loss.
    private boolean staticFocusRoute(){return page==SETTINGS||page==ABOUT||page==HELP||page==PRIVACY;}
    private String staticFocusKey(){
        View current=body==null?null:body.findFocus();
        if(current==null||!(current.getTag() instanceof String))return null;
        String tag=(String)current.getTag();
        if(staticFocusRoute()&&tag.matches("r04:action:[0-9]+"))return tag;
        return (page==SCOPE||page==HEALTH)&&tag.startsWith("uxm05:")?tag:null;
    }
    private View uniqueFocusTarget(View node,String key){
        java.util.List<View> matches=new java.util.ArrayList<>();collectFocusTargets(node,key,matches);
        return matches.size()==1?matches.get(0):null;
    }
    private void collectFocusTargets(View node,String key,java.util.List<View> matches){
        if(node.isEnabled()&&node.isFocusable()&&key.equals(node.getTag()))matches.add(node);
        if(node instanceof ViewGroup){ViewGroup group=(ViewGroup)node;for(int i=0;i<group.getChildCount();i++)collectFocusTargets(group.getChildAt(i),key,matches);}
    }
    private void restoreStaticFocus(String key,int target){
        if(key==null||!(staticFocusRoute()||page==SCOPE||page==HEALTH))return;
        scroll.post(()->{if(page==target&&!isFinishing()&&!isDestroyed()){View match=uniqueFocusTarget(body,key);if(match!=null)match.requestFocus();}});
    }
    private static final int MAX_RESTORED_SCROLL=1_000_000;
    private static int boundedScroll(int value){return Math.max(0,Math.min(MAX_RESTORED_SCROLL,value));}
    private int contentWidthDp(){
        android.content.res.Configuration config=getResources().getConfiguration();
        return UiLayoutPolicy.contentWidthDp(config.screenWidthDp,config.fontScale);
    }
    private boolean stackActions(){return UiLayoutPolicy.stackActions(contentWidthDp(),getResources().getConfiguration().fontScale);}
    private LinearLayout actionGroup(){LinearLayout line=horizontal();if(stackActions())line.setOrientation(LinearLayout.VERTICAL);return line;}
    private void addAction(LinearLayout line,View child){line.addView(child,line.getOrientation()==LinearLayout.VERTICAL?new LinearLayout.LayoutParams(-1,-2):new LinearLayout.LayoutParams(0,-2,1));}
    private Bundle routeFrame(){
        Bundle b=new Bundle();b.putInt("route",page);b.putString("hook",selectedHookId);
        b.putString("group",selectedGroupId);b.putString("app",selectedAppPackage);
        b.putString("health",healthFocusHookId);b.putString("event",diagnosticState.eventId);
        b.putInt("detail",detailReturnPage);b.putInt("healthBack",healthReturnPage);
        b.putInt("eventBack",eventReturnPage);b.putInt("helpBack",helpReturnPage);
        b.putInt("scroll",scroll==null?0:scroll.getScrollY());return b;
    }
    private boolean validFrame(Bundle b){
        int route=b.getInt("route",-1);
        if(route<HOME||route>APPS)return false;
        if(route==APP_DETAIL&&entryForId(b.getString("hook"))==null)return false;
        if(route==GROUP_DETAIL&&HookDetailRoute.group(HookGroupCatalog.groups(environment.all()),b.getString("group"))==null)return false;
        if(route==PACKAGE_DETAIL&&CatalogRoutes.members(environment.all(),b.getString("app")).isEmpty())return false;
        if(route==HEALTH_REPORT&&entryForId(b.getString("health"))==null)return false;
        return route!=EVENT_REPORT||diagnosticsStore().find(b.getString("event"))!=null;
    }
    private void pushOrigin(){
        if(returning)return;
        backRoutes.push(routeFrame());
    }
    private void rememberCatalog(){
        if(!catalogRoute(page)||catalogSearch==null)return;
        catalogScroll=scroll.getScrollY();catalogCursor=Math.max(0,catalogSearch.getSelectionStart());catalogSelectionEnd=Math.max(0,catalogSearch.getSelectionEnd());
        catalogSearchFocused=catalogSearch.hasFocus();
        View focused=catalogResults==null?null:catalogResults.findFocus();
        catalogFocusedRow=focused!=null&&focused.getTag() instanceof String?(String)focused.getTag():null;
        catalogKeyboard=ViewCompat.getRootWindowInsets(catalogSearch)!=null&&ViewCompat.getRootWindowInsets(catalogSearch).isVisible(WindowInsetsCompat.Type.ime());
        saveCatalogState(page);
    }
    private void restoreCatalog(){
        final android.widget.EditText field=catalogSearch;
        final TextView heading=catalogHeading;
        if(field==null)return;
        final boolean restoreSearch=catalogSearchFocused, restoreKeyboard=catalogKeyboard;
        final int cursor=catalogCursor, selectionEnd=catalogSelectionEnd, position=catalogScroll;
        final String rowKey=catalogFocusedRow;
        final long generation=userInteractionGeneration;
        // Restore focus and selection before the first traversal. Deferring
        // them until after layout lets the framework choose an incidental
        // editor focus first and then restart the input connection.
        if(!catalogRoute(page)||field!=catalogSearch||isFinishing()||isDestroyed()||generation!=userInteractionGeneration)return;
        if(restoreSearch){
            if(field.requestFocus()){
                field.setSelection(Math.min(cursor,field.length()),Math.min(selectionEnd,field.length()));
            }
        }else{
            View row=rowKey!=null&&catalogResults!=null?catalogResults.findViewWithTag(rowKey):null;
            if((row==null||!row.requestFocus())&&heading!=null&&heading==catalogHeading){
                heading.setFocusableInTouchMode(true);heading.requestFocus();
            }
        }
        // Geometry still requires a laid-out hierarchy. Do not steal focus
        // or scroll after a new user interaction or destination change.
        scroll.post(()->{
            if(!catalogRoute(page)||field!=catalogSearch||isFinishing()||isDestroyed()||generation!=userInteractionGeneration)return;
            scroll.scrollTo(0,position);
            if(restoreSearch&&field.hasFocus()){
                field.requestRectangleOnScreen(new android.graphics.Rect(0,0,field.getWidth(),field.getHeight()),true);
                // Preserve the deferred, user-owned keyboard restoration. Only
                // focus and selection moved before traversal, not the IME show.
                if(restoreKeyboard)field.post(()->{
                    if(catalogRoute(page)&&field==catalogSearch&&field.hasFocus()&&!isFinishing()&&!isDestroyed()&&generation==userInteractionGeneration){
                        android.view.inputmethod.InputMethodManager ime=getSystemService(android.view.inputmethod.InputMethodManager.class);
                        if(ime!=null)ime.showSoftInput(field,android.view.inputmethod.InputMethodManager.SHOW_IMPLICIT);
                    }
                });
            }
        });
    }

    private void revealFocusedCatalogSearch(){
        final android.widget.EditText field=catalogSearch;
        if(!imeVisible||!catalogRoute(page)||field==null||!field.hasFocus())return;
        final long generation=userInteractionGeneration;
        field.post(()->{
            // Never restore an obsolete route, steal focus, or reopen a closed IME.
            if(!imeVisible||!catalogRoute(page)||field!=catalogSearch||!field.hasFocus()
                    ||!field.isAttachedToWindow()||isFinishing()||isDestroyed()
                    ||generation!=userInteractionGeneration||field.getWidth()<=0||field.getHeight()<=0)return;
            field.requestRectangleOnScreen(new android.graphics.Rect(0,0,field.getWidth(),field.getHeight()),true);
        });
    }

    private LinearLayout cardTo(LinearLayout parent, CharSequence title, CharSequence description) {
        MaterialCardView surface = new MaterialCardView(this);
        FlatUi.section(surface);
        LinearLayout inner = new LinearLayout(this);
        inner.setOrientation(LinearLayout.VERTICAL);
        inner.setPadding(dp(DesignTokens.PANEL_PADDING), dp(DesignTokens.PANEL_PADDING), dp(DesignTokens.PANEL_PADDING), dp(DesignTokens.PANEL_PADDING));
        TextView titleView = text(title, DesignTokens.SECTION_SP);
        FlatUi.sectionHeading(titleView);
        inner.addView(titleView);
        TextView detail = text(description, 14);
        detail.setPadding(0, dp(8), 0, 0);
        inner.addView(detail);
        surface.addView(inner);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.topMargin = dp(12);
        parent.addView(surface, params);
        return inner;
    }
    private String groupName(HookGroupCatalog.Group group) {
        switch (group.id) {
            case "group.obtainx": return getString(R.string.ui_group_obtainx);
            case "group.chatgpt_termux": return getString(R.string.ui_group_chatgpt);
            case "group.mcc": return getString(R.string.ui_group_mcc);
            default: return group.title;
        }
    }
    private TweakEngine.Entry<HookContext> entryForId(String id) {
        if (id == null) return null;
        for (TweakEngine.Entry<HookContext> entry : environment.entries())
            if (id.equals(entry.spec.id)) return entry;
        return null;
    }
    private LinearLayout iconStack(List<String> packages){
        LinearLayout stack=horizontal();stack.setClipChildren(false);stack.setClipToPadding(false);
        for(String pkg:CatalogRoutes.iconPackages(packages,3)){
            ImageView icon=hostIcon(pkg);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(dp(28),dp(28));
            lp.setMarginStart(stack.getChildCount()==0?0:-dp(6));stack.addView(icon,lp);
        }
        if(new java.util.HashSet<>(packages).size()>3)stack.addView(text("+"+(new java.util.HashSet<>(packages).size()-3),12));
        stack.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        return stack;
    }
    private LinearLayout catalogSurface(LinearLayout parent){
        MaterialCardView surface=new MaterialCardView(this);FlatUi.section(surface);
        LinearLayout inner=new LinearLayout(this);inner.setOrientation(LinearLayout.VERTICAL);inner.setPadding(dp(8),dp(4),dp(8),dp(4));
        surface.addView(inner);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.topMargin=dp(8);parent.addView(surface,lp);return inner;
    }
    private void semantic(View view,String identity,String action){
        view.setTag(R.id.hooklab_uxm_identity,"uxm:"+identity+"#1");
        if(action!=null)view.setTag(R.id.hooklab_uxm_action,action);
    }
    private void catalogHeader(LinearLayout parent,String key,CharSequence title,CharSequence detail,List<String> packages,View.OnClickListener open){
        catalogHeader(parent,key,title,detail,packages,open,null);
    }
    private void catalogHeader(LinearLayout parent,String key,CharSequence title,CharSequence detail,List<String> packages,View.OnClickListener open,AppIconProvider.Entry appIcon){
        LinearLayout navigationRow=horizontal();navigationRow.setPadding(dp(12),dp(14),dp(12),dp(14));
        if(stackActions())navigationRow.setOrientation(LinearLayout.VERTICAL);
        int packIcon=page==MODULES?PackIconProvider.resource(this,key):0;
        if(packIcon!=0){ImageView icon=new ImageView(this);icon.setImageResource(packIcon);icon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);navigationRow.addView(icon,new LinearLayout.LayoutParams(dp(28),dp(28)));}
        else if(appIcon==null)navigationRow.addView(iconStack(packages));
        else{
            LinearLayout stack=horizontal();ImageView icon=hostIcon(appIcon);
            stack.addView(icon,new LinearLayout.LayoutParams(dp(28),dp(28)));
            stack.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);navigationRow.addView(stack);
        }
        LinearLayout labels=new LinearLayout(this);labels.setOrientation(LinearLayout.VERTICAL);labels.setPadding(dp(14),0,0,0);
        TextView name=text(title,15);name.setTypeface(name.getTypeface(),android.graphics.Typeface.BOLD);
        name.setAccessibilityHeading(true);semantic(name,"h3:"+title,null);labels.addView(name);
        labels.addView(muted(detail,13));navigationRow.addView(labels,stackActions()?new LinearLayout.LayoutParams(-1,-2):new LinearLayout.LayoutParams(0,-2,1));
        labels.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);navigationRow.setContentDescription(title+", "+detail+", "+android.text.TextUtils.join(", ",new java.util.TreeSet<>(packages)));
        navigationRow.setTag("r02:open:"+key);
        String action=(page==APPS?"app:":"module:")+key;
        semantic(navigationRow,action,action);
        FlatUi.actionRow(navigationRow,open);navigationRow.setMinimumHeight(dp(64));parent.addView(navigationRow,new LinearLayout.LayoutParams(-1,-2));
    }
    private void catalogCard(LinearLayout parent,TweakEngine.Entry<HookContext> entry){
        compactDiagnosticRow(parent,entry.title,appIdentity(entry.spec.packageName)+" · "+statusText(eligibility(entry.spec,service()))+"\n"+entry.description,entry.spec.packageName,v->showApp(entry)).setTag("r02:hook:"+entry.spec.id);
    }
    private String catalogKey(int route,String field){return "uxm.catalog."+(route==APPS?"apps":"modules")+"."+field;}
    private void saveCatalogState(int route){
        if(!catalogRoute(route))return;
        CatalogNavigation.State saved=new CatalogNavigation.State(catalogQuery,catalogCursor,catalogSelectionEnd,catalogScroll,catalogFocusedRow,catalogSearchFocused,catalogKeyboard,catalogFilter);
        catalogStates.put(route,saved);
        // Keep cursor/focus in memory even when persistent fields did not change.
        String queryKey=catalogKey(route,"query"),scrollKey=catalogKey(route,"scroll"),filterKey=catalogKey(route,"filter");
        if(saved.query.equals(appearance.getString(queryKey,""))&&saved.scroll==appearance.getInt(scrollKey,0)
                &&saved.filter.name().equals(appearance.getString(filterKey,"INSTALLED")))return;
        appearance.edit().putString(queryKey,saved.query).putInt(scrollKey,saved.scroll)
            .putString(filterKey,saved.filter.name()).apply();
    }
    private void loadCatalogState(int route){
        if(!catalogRoute(route))return;
        CatalogNavigation.State saved=catalogStates.get(route);
        if(saved==null)saved=new CatalogNavigation.State(appearance.getString(catalogKey(route,"query"),""),0,
                appearance.getInt(catalogKey(route,"scroll"),0),null,false,false,CatalogNavigation.filter(appearance.getString(catalogKey(route,"filter"),"INSTALLED")));
        catalogQuery=saved.query;catalogCursor=saved.cursor;catalogSelectionEnd=saved.selectionEnd;catalogScroll=saved.scroll;catalogFocusedRow=saved.focus;
        catalogSearchFocused=saved.searchFocused;catalogKeyboard=saved.keyboard;catalogFilter=saved.filter;
    }
    private Chip filterChip(int label,UnifiedCatalog.Filter filter){
        Chip chip=new Chip(this);chip.setText(label);chip.setCheckable(true);FlatUi.chip(chip);
        chip.setChecked(catalogFilter==filter);chip.setTextSize(15);
        if(fixedUxmPalette){int selected=getColor(R.color.uxm_accent),normal=getColor(R.color.uxm_panel);
            int[][] states={new int[]{android.R.attr.state_checked},new int[]{}};
            chip.setChipBackgroundColor(new android.content.res.ColorStateList(states,new int[]{selected,normal}));
            chip.setTextColor(new android.content.res.ColorStateList(states,new int[]{getColor(R.color.uxm_on_accent),getColor(R.color.uxm_muted)}));
            chip.setCheckedIconVisible(false);chip.setChipStrokeColor(android.content.res.ColorStateList.valueOf(getColor(R.color.uxm_line)));chip.setChipStrokeWidth(dp(1));
        }
        String action="filter:"+(filter==UnifiedCatalog.Filter.INSTALLED?"Installed":filter==UnifiedCatalog.Filter.ENABLED?"Enabled":filter==UnifiedCatalog.Filter.NEEDS_ATTENTION?"Needs attention":"Updates");
        chip.setTag(R.id.hooklab_uxm_identity,"uxm:"+action+"#1");
        chip.setTag(R.id.hooklab_uxm_action,action);
        chip.setOnClickListener(v->{catalogFilter=filter;saveCatalogState(MODULES);renderCatalogResults();});
        return chip;
    }
    private UnifiedCatalog.Update updateFor(UnifiedCatalog.Module module){return environment.catalogEpochSeconds()>=updateExpiresAt?UnifiedCatalog.Update.UNKNOWN:catalogUpdates.getOrDefault(module.descriptor.id,UnifiedCatalog.Update.UNKNOWN);}
    private void reloadCatalogUpdates(){
        catalogUpdatesRequested=true;
        final long generation=++updateGeneration;
        catalogHandler.removeCallbacks(expireCatalogUpdates);
        boolean hadUpdates=!catalogUpdates.isEmpty();
        catalogUpdates=java.util.Collections.emptyMap();updateExpiresAt=0;
        // Apps rows do not consume repository update state. Do not reconstruct
        // their views or repeat package-manager calls on unrelated callbacks.
        if(hadUpdates&&page==MODULES&&catalogResults!=null)renderCatalogResults();
        environment.app.frameworkTask(()->{
            java.util.Map<String,UnifiedCatalog.Update> result=java.util.Collections.emptyMap();long expires=0;
            try{
                com.mikeyphw.hooklab.runtime.pack.PackStore store=new com.mikeyphw.hooklab.runtime.pack.PackStore(environment.catalogRoot().resolve("hookpacks"));
                com.mikeyphw.hooklab.runtime.pack.PackStore.Catalog local=store.catalog();
                byte[] key=local.state.key();
                if(key!=null&&"personal".equals(local.state.channel())){
                    String repository=com.mikeyphw.hooklab.runtime.distribution.DistributionIndex.repository(getSharedPreferences("distribution_choices",MODE_PRIVATE).getString("reviewed_repository",com.mikeyphw.hooklab.runtime.distribution.DistributionIndex.OFFICIAL));
                    com.mikeyphw.hooklab.packs.distribution.GithubRepository.Cached cached=new com.mikeyphw.hooklab.packs.distribution.GithubRepository.Cache(environment.catalogRoot().resolve("repository-cache")).readReviewed(repository,key);
                    java.util.Map<String,Long> versions=environment.catalogVersions(unifiedCatalog.apps().keySet());
                    result=CatalogUpdates.project(unifiedCatalog,local,cached==null?null:cached.index,environment.catalogEpochSeconds(),versions);if(cached!=null)expires=cached.index.expiresAt;
                }
            }catch(Exception|LinkageError ignored){/* Unknown, not no update. Never fetch or install here. */}
            final java.util.Map<String,UnifiedCatalog.Update> observed=result;final long observedExpiry=expires;
            runOnUiThread(()->{if(!catalogVisible||generation!=updateGeneration||isFinishing()||isDestroyed())return;
                boolean changed=!catalogUpdates.equals(observed)||updateExpiresAt!=observedExpiry;
                catalogUpdates=observed;updateExpiresAt=observedExpiry;
                long seconds=observedExpiry-environment.catalogEpochSeconds();
                if(seconds>0)catalogHandler.postDelayed(expireCatalogUpdates,Math.min(seconds,86400L)*1000L);
                if(changed&&page==MODULES&&catalogResults!=null)renderCatalogResults();});
        });
    }
    private void renderCatalogResults(){
        if(catalogResults==null)return;
        View focused=catalogResults.findFocus();Object tag=focused==null?null:focused.getTag();
        android.widget.EditText search=catalogSearch;
        boolean searchOwned=search!=null&&search.hasFocus();
        int selectionStart=searchOwned?search.getSelectionStart():-1, selectionEnd=searchOwned?search.getSelectionEnd():-1;
        int visible=0;
        if(page==MODULES){
            catalogResults.removeAllViews();
            if(catalogFilter==UnifiedCatalog.Filter.UPDATES)catalogResults.addView(muted(getString(R.string.uxm_filter_update_note),13));
            for(UnifiedCatalog.Match match:unifiedCatalog.searchModules(catalogQuery,pkg->icons.load(pkg).label,module->groupName(module.group),catalogFilter,snapshot,this::updateFor)){
                UnifiedCatalog.Module module=match.module;UnifiedCatalog.State state=UnifiedCatalog.state(module,snapshot,updateFor(module));visible++;
                String description=module.descriptor.description+" · "+getString(R.string.ui_group_members,module.hooks.size(),module.group.packages.size())+"\n"+
                    getString(R.string.uxm_preference_summary,state.enabled,state.hookCount,state.unknown);
                if(state.attention>0)description+=" · "+getString(R.string.uxm_attention);
                if(state.update==UnifiedCatalog.Update.AVAILABLE)description+=" · "+getString(R.string.uxm_update_available);
                LinearLayout card=catalogSurface(catalogResults);
                catalogHeader(card,module.descriptor.id,module.descriptor.title,description,module.group.packages,v->openModule(module));
            }
        }else{
            // Unknown lookups are retried; known package presence is invalidated
            // by package broadcasts and foreground transitions. Search only
            // reconciles row membership, not icons, labels or Material widgets.
            java.util.Map<String,AppIconProvider.Entry> apps=appPresentation;
            apps.entrySet().removeIf(entry->{
                if(entry.getValue().availability!=AppIconProvider.Availability.UNKNOWN)return false;
                appPresentationRows.remove(entry.getKey());return true;
            });
            java.util.List<View> ordered=new java.util.ArrayList<>();
            for(UnifiedCatalog.Match match:unifiedCatalog.searchApps(catalogQuery,pkg->apps.computeIfAbsent(pkg,icons::load).label)){
                String pkg=match.packageName;AppIconProvider.Entry app=apps.computeIfAbsent(pkg,icons::load);List<TweakSpec> members=unifiedCatalog.apps().get(pkg);visible++;
                View row=appPresentationRows.get(pkg);
                if(row==null){
                    Boolean scope=snapshot.catalogScope(pkg);
                    String details=appIdentity(pkg,app)+" · "+getString(R.string.ui_app_members,members.size())+" · "+getString(scope==null?R.string.ui_scope_unknown:scope?R.string.ui_scope_approved:R.string.ui_scope_needed);
                    LinearLayout card=catalogSurface(catalogResults);
                    catalogHeader(card,pkg,app.label,details,java.util.Collections.singletonList(pkg),v->openCatalogApp(pkg),app);
                    row=(View)card.getParent();appPresentationRows.put(pkg,row);
                }
                ordered.add(row);
            }
            for(int i=catalogResults.getChildCount()-1;i>=0;i--)
                if(!ordered.contains(catalogResults.getChildAt(i)))catalogResults.removeViewAt(i);
            for(int i=0;i<ordered.size();i++){
                View row=ordered.get(i);
                if(catalogResults.indexOfChild(row)==i)continue;
                if(row.getParent()==catalogResults)catalogResults.removeView(row);
                catalogResults.addView(row,i);
            }
        }
        if(visible==0){TextView empty=muted(getString(page==APPS?R.string.uxm_no_apps:R.string.uxm_no_modules),15);empty.setPadding(dp(12),dp(20),dp(12),dp(20));semantic(empty,"empty",null);catalogResults.addView(empty);}
        if(searchOwned&&search==catalogSearch){
            if(!search.hasFocus()&&search.requestFocus()&&selectionStart>=0&&selectionEnd>=0)
                search.setSelection(Math.min(selectionStart,search.length()),Math.min(selectionEnd,search.length()));
        }else if(tag instanceof String){View next=catalogResults.findViewWithTag(tag);if(next!=null)next.requestFocus();}
    }
    private void hooksCatalog() {
        boolean apps=page==APPS;
        LinearLayout pageHead=horizontal();pageHead.setGravity(android.view.Gravity.TOP);body.addView(pageHead,new LinearLayout.LayoutParams(-1,-2));
        LinearLayout copy=new LinearLayout(this);copy.setOrientation(LinearLayout.VERTICAL);
        copy.addView(muted(getString(apps?R.string.uxm_apps_eyebrow:R.string.uxm_extensions_eyebrow),13));
        int titleId=apps?R.string.apps:R.string.uxm_modules;
        TextView title=text(getString(titleId),UiLayoutPolicy.useRail(getResources().getConfiguration().screenWidthDp)?29:27);
        title.setTypeface(title.getTypeface(),android.graphics.Typeface.BOLD);FlatUi.sectionHeading(title);semantic(title,"h1:"+getString(titleId),null);catalogHeading=title;copy.addView(title);
        copy.addView(muted(getString(apps?R.string.uxm_apps_intro:R.string.uxm_modules_intro),13));
        boolean stack= getResources().getConfiguration().fontScale>=1.6f;
        if(stack){pageHead.setOrientation(LinearLayout.VERTICAL);pageHead.addView(copy,new LinearLayout.LayoutParams(-1,-2));}
        else pageHead.addView(copy,new LinearLayout.LayoutParams(0,-2,1));
        if(!apps){
            MaterialButton browse=new MaterialButton(this);browse.setText(R.string.uxm_browse);FlatUi.button(browse);browse.setAllCaps(false);browse.setTextSize(15);browse.setMinWidth(dp(104));browse.setOnClickListener(v->startActivity(new Intent(this,com.mikeyphw.hooklab.packs.RepositoryActivity.class)));semantic(browse,"repository","repository");
            LinearLayout.LayoutParams browseLp=new LinearLayout.LayoutParams(-2,-2);if(stack)browseLp.topMargin=dp(8);else browseLp.setMarginStart(dp(12));pageHead.addView(browse,browseLp);
        }
        // Establish non-editor focus before attaching the editable view.
        // The initial focus must not create an unwanted IME connection.
        if(!catalogSearchFocused){title.setFocusableInTouchMode(true);title.requestFocus();}
        android.widget.EditText search = new android.widget.EditText(this);
        catalogSearch=search;
        search.setId(R.id.hooklab_catalog_search);
        search.setTag(R.id.hooklab_uxm_identity,"uxm:search#1");
        search.setFocusableInTouchMode(true);
        // Catalog terms are literal labels and identifiers, not prose. Do not
        // request dictionary suggestions, personalized learning or autofill.
        search.setSingleLine(true);
        // Set the literal input type last: single-line configuration must not
        // reintroduce prose input flags or restart a configured connection.
        search.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        search.setImeOptions(search.getImeOptions()|android.view.inputmethod.EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING);
        search.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        // CatalogNavigation owns query/cursor restoration; avoid a second
        // framework restore of the same EditText, which can restart input.
        search.setSaveEnabled(false);
        search.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(256)});
        search.setHint(apps?R.string.uxm_search_apps:R.string.uxm_search_modules);
        search.setText(catalogQuery);
        search.setTextColor(MaterialColors.getColor(search, com.google.android.material.R.attr.colorOnSurface));
        search.setHintTextColor(MaterialColors.getColor(search,
                com.google.android.material.R.attr.colorOnSurfaceVariant));
        android.graphics.drawable.GradientDrawable background = new android.graphics.drawable.GradientDrawable();
        background.setColor(MaterialColors.getColor(search,
                com.google.android.material.R.attr.colorSurfaceContainer));
        background.setCornerRadius(dp(16));
        background.setStroke(dp(1),MaterialColors.getColor(search,com.google.android.material.R.attr.colorOutlineVariant));
        search.setBackground(background);search.setTextSize(15);
        search.setCompoundDrawablesRelativeWithIntrinsicBounds(R.drawable.ic_uxm_search,0,0,0);search.setCompoundDrawablePadding(dp(12));
        search.setPadding(dp(12), dp(10), dp(12), dp(10));
        search.setMinimumHeight(dp(52));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = dp(20);
        body.addView(search, lp);
        if(!apps){
            ChipGroup filters=new ChipGroup(this);filters.setSingleSelection(true);filters.setSelectionRequired(true);filters.setChipSpacing(dp(8));filters.setPadding(0,dp(12),0,dp(12));
            filters.addView(filterChip(R.string.uxm_installed,UnifiedCatalog.Filter.INSTALLED));
            filters.addView(filterChip(R.string.uxm_enabled,UnifiedCatalog.Filter.ENABLED));
            filters.addView(filterChip(R.string.uxm_attention,UnifiedCatalog.Filter.NEEDS_ATTENTION));
            filters.addView(filterChip(R.string.uxm_updates,UnifiedCatalog.Filter.UPDATES));body.addView(filters);
        }
        catalogResults = new LinearLayout(this);
        catalogResults.setOrientation(LinearLayout.VERTICAL);
        body.addView(catalogResults, new LinearLayout.LayoutParams(-1, -2));
        search.addTextChangedListener(new android.text.TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) { }
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {
                catalogQuery = s.toString();
                saveCatalogState(page);
                renderCatalogResults(); // No full render: focus, cursor, and IME remain stable.
            }
            @Override public void afterTextChanged(android.text.Editable editable) { }
        });
        renderCatalogResults();

    }


    // DX-01: SAF import/export only. Imported log lines are immediately normalized
    // into a bounded redacted in-memory store; no implicit log access or root.
    private LinearLayout diagnosticRows,diagnosticEventRows;
    private MaterialButton diagnosticFilter,diagnosticPrevious,diagnosticNext;
    private TextView diagnosticCounts,diagnosticEmpty,diagnosticPageLabel;
    private final java.util.LinkedHashMap<String,LinearLayout> diagnosticEventViews=new java.util.LinkedHashMap<>();
    private static final int DX01_PAGE_SIZE = 30;
    private final androidx.activity.result.ActivityResultLauncher<String[]> diagnosticImportLauncher =
            registerForActivityResult(new androidx.activity.result.contract.ActivityResultContracts.OpenDocument(),
                    this::importDiagnosticDocument);
    private final androidx.activity.result.ActivityResultLauncher<String> diagnosticExportLauncher =
            registerForActivityResult(new androidx.activity.result.contract.ActivityResultContracts.CreateDocument("application/zip"),
                    this::exportDiagnosticDocument);

    // DX-02: explicit bounded reproduction. Only SAF imported files can add events.
    private static final int DX02_MAX_CHOICES=32;
    private final android.os.Handler captureDeadlineHandler =
            new android.os.Handler(android.os.Looper.getMainLooper());
    private TextView captureElapsedStatus;
    private MaterialButton captureImportAction,captureStopAction;
    private void refreshCaptureActions(){
        boolean available=!captureApp().captureImportRunning()&&!diagnosticState.pickerPending();
        if(page==CAPTURE&&captureImportAction!=null)captureImportAction.setEnabled(available);
        if(page==CAPTURE&&captureStopAction!=null)captureStopAction.setEnabled(!captureApp().captureImportRunning());
    }
    private CaptureSession captureStatusOwner;
    private final Runnable captureDeadlineRefresh = () -> {
        if(isFinishing()||isDestroyed())return;
        CaptureSession current=captureApp().capture();
        if(current!=null && current.expireIfNeeded(captureClock(),CaptureSession.latestOrdinal(diagnosticsStore()))!=CaptureSession.State.ACTIVE)captureApp().closeCapture();
        if(page==CAPTURE){
            if(current!=null&&current==captureStatusOwner&&current.state()==CaptureSession.State.ACTIVE&&captureElapsedStatus!=null){
                captureElapsedStatus.setText(getString(R.string.dx02_state,current.state().name(),current.source,current.elapsed(captureClock())/1000));
                refreshCaptureActions();
                scheduleCaptureDeadline();
            }else render();
        }else scheduleCaptureDeadline();
    };
    private void scheduleCaptureDeadline(){
        captureDeadlineHandler.removeCallbacks(captureDeadlineRefresh);
        CaptureSession active=captureApp().capture();
        if(active==null)return;
        long now=captureClock();
        if(active.expireIfNeeded(now,CaptureSession.latestOrdinal(diagnosticsStore()))!=CaptureSession.State.ACTIVE){captureApp().closeCapture();return;}
        long remaining=Math.max(1,CaptureSession.MAX_DURATION_MS-active.elapsed(now));
        captureDeadlineHandler.postDelayed(captureDeadlineRefresh,page==CAPTURE?Math.min(1000,remaining):remaining);
    }
    private final androidx.activity.result.ActivityResultLauncher<String> captureExportLauncher =
            registerForActivityResult(new androidx.activity.result.contract.ActivityResultContracts.CreateDocument("application/zip"),
                    this::exportCaptureDocument);
    private HookLabApp captureApp(){return (HookLabApp)getApplication();}
    private long captureClock(){return environment.elapsedRealtime();}
    /** Real individually actionable dialog rows; no dependence on ListView's
     * inaccessible item-click ownership or translated text for automation. */
    private void captureChoiceDialog(int title,String[] labels,int[] identities,java.util.function.IntConsumer selected){
        if(labels.length!=identities.length||labels.length==0)throw new IllegalArgumentException("capture choice roster");
        ScrollView choices=new ScrollView(this);
        LinearLayout rows=new LinearLayout(this);rows.setOrientation(LinearLayout.VERTICAL);
        choices.addView(rows,new ScrollView.LayoutParams(-1,-2));
        androidx.appcompat.app.AlertDialog dialog=new androidx.appcompat.app.AlertDialog.Builder(this)
            .setTitle(title).setView(choices).setNegativeButton(android.R.string.cancel,null).create();
        for(int i=0;i<labels.length;i++){
            final int index=i;MaterialTextView row=new MaterialTextView(this);
            if(identities[i]!=View.NO_ID)row.setId(identities[i]);
            row.setText(labels[i]);row.setTextSize(16);row.setGravity(android.view.Gravity.CENTER_VERTICAL);
            row.setPadding(dp(24),dp(12),dp(24),dp(12));
            FlatUi.actionRow(row,v->{dialog.dismiss();selected.accept(index);});
            rows.addView(row,new LinearLayout.LayoutParams(-1,-2));
        }
        dialog.show();
    }
    private void selectCaptureSource(TweakSpec hook,String researchPackage){
        final String[] ids={"LSPOSED_MODULE","LSPOSED_FRAMEWORK","ANDROID_LOGCAT_IMPORT"};
        final String[] labels={getString(R.string.dx01_module),getString(R.string.dx01_framework),
                getString(R.string.dx01_logcat_import)};
        captureChoiceDialog(R.string.dx02_choose_source,labels,
            new int[]{R.id.hooklab_capture_module,View.NO_ID,View.NO_ID},which -> {
                if(which<0 || which>=ids.length)return;
                com.mikeyphw.hooklab.diagnostics.DiagnosticTimeline timeline=diagnosticsStore();
                long mark=com.mikeyphw.hooklab.diagnostics.CaptureSession.latestOrdinal(timeline);
                long elapsed=captureClock(),wall=environment.wallTime();
                com.mikeyphw.hooklab.diagnostics.CaptureSession next;
                try {
                    next=hook!=null
                        ? com.mikeyphw.hooklab.diagnostics.CaptureSession.forHook(hook,ids[which],elapsed,wall,mark,timeline.dropped())
                        : com.mikeyphw.hooklab.diagnostics.CaptureSession.forResearch(researchPackage,ids[which],elapsed,wall,mark,timeline.dropped());
                }catch(IllegalArgumentException rejected){toast(R.string.dx02_target_invalid);return;}
                if(captureApp().captureImportRunning()||!captureApp().startCapture(next)){toast(R.string.dx02_active_exists);return;}
                // Starting or replacing a capture changes the current page model.
                // A same-page navigation normally does nothing; explicitly render this transition.
                goTo(CAPTURE, true);
            });
    }
    private void selectCaptureTarget(){
        final List<TweakSpec> specs=environment.all();
        if(specs.size()>DX02_MAX_CHOICES) {toast(R.string.dx02_target_invalid);return;}
        final String[] titles=new String[specs.size()+1];
        for(int i=0;i<specs.size();i++){
            final TweakSpec spec=specs.get(i);
            TweakEngine.Entry<HookContext> entry=entryForId(spec.id);
            titles[i]=(entry==null?spec.id:entry.title)+" · "+spec.packageName;
        }
        titles[specs.size()]=getString(R.string.dx02_research_target);
        int[] identities=new int[titles.length];java.util.Arrays.fill(identities,View.NO_ID);
        identities[specs.size()]=R.id.hooklab_capture_research;
        captureChoiceDialog(R.string.dx02_choose_target,titles,identities,index -> {
                if(index<specs.size()) {selectCaptureSource(specs.get(index),null);return;}
                android.widget.EditText input=new android.widget.EditText(this);
                input.setId(R.id.hooklab_capture_package);input.setSingleLine(true);input.setHint(R.string.dx02_package_hint);
                new androidx.appcompat.app.AlertDialog.Builder(this)
                    .setTitle(R.string.dx02_research_target)
                    .setView(input)
                    .setNegativeButton(android.R.string.cancel,null)
                    .setPositiveButton(android.R.string.ok,(confirm,button) -> {
                        String pkg=input.getText().toString().trim();
                        if(environment.knowsPackage(pkg)){
                            toast(R.string.dx02_research_registered);return;
                        }
                        if(!pkg.matches("[A-Za-z][A-Za-z0-9_]*(\\.[A-Za-z][A-Za-z0-9_]*)+")){
                            toast(R.string.dx02_target_invalid);return;
                        }
                        selectCaptureSource(null,pkg);
                    }).show();
            });
    }
    private void captureMarker(com.mikeyphw.hooklab.diagnostics.CaptureSession.MarkerCode code){
        com.mikeyphw.hooklab.diagnostics.CaptureSession capture=captureApp().capture();
        if(capture==null)return;
        try {capture.mark(code,captureClock(),
                    com.mikeyphw.hooklab.diagnostics.CaptureSession.latestOrdinal(diagnosticsStore()));
            render();
        }catch(IllegalArgumentException | IllegalStateException rejected){toast(R.string.dx02_marker_refused);}
    }
    private void previewCaptureExport(CaptureSession.Report report){
        if(diagnosticState.pickerPending()){toast(R.string.r01_picker_pending);return;}
        new com.google.android.material.dialog.MaterialAlertDialogBuilder(this)
            .setTitle(R.string.r01_redaction_preview)
            .setMessage(getString(R.string.r01_capture_export_preview,report.observed,report.missingDueToRetention))
            .setNegativeButton(android.R.string.cancel,null)
            .setPositiveButton(R.string.dx02_export,(d,w)->{
                if(diagnosticState.pickerPending())return;
                diagnosticState.pendingCaptureExport=report;
                try{captureExportLauncher.launch("hooklab-capture-redacted.zip");}
                catch(RuntimeException failed){diagnosticState.pendingCaptureExport=null;toast(R.string.dx02_export_failed);}
            }).show();
    }
    private void exportCaptureDocument(android.net.Uri uri){
        final CaptureSession.Report report=diagnosticState.pendingCaptureExport;
        diagnosticState.pendingCaptureExport=null;
        if(uri==null)return;
        if(report==null){toast(R.string.r01_stale_request);return;}
        captureApp().diagnosticTask(() -> {
            try {com.mikeyphw.hooklab.diagnostics.CaptureSaf.export(getContentResolver(),uri,report);
                diagnosticNotice(R.string.dx02_exported);}
            catch(java.io.IOException | RuntimeException rejected){diagnosticNotice(R.string.dx02_export_failed);}
        });
    }
    private void capturePage(){
        diagnosticHeader(CAPTURE);
        body.addView(text(getString(R.string.dx02_disclaimer),14));
        com.mikeyphw.hooklab.diagnostics.CaptureSession capture=captureApp().capture();
        if(capture==null){
            if(captureApp().interruptedCapture()){
                LinearLayout interrupted=card(getString(R.string.dx02_interrupted),getString(R.string.dx02_process_loss));
                interrupted.getChildAt(0).setId(R.id.hooklab_capture_interrupted);
            }
            button(card(getString(R.string.dx02_new),getString(R.string.dx02_instruction)),
                    R.string.dx02_choose_target,v -> selectCaptureTarget()).setId(R.id.hooklab_capture_target);
            return;
        }
        long now=captureClock();
        com.mikeyphw.hooklab.diagnostics.CaptureSession.State state=capture.expireIfNeeded(
                now,com.mikeyphw.hooklab.diagnostics.CaptureSession.latestOrdinal(diagnosticsStore()));
        if(state!=com.mikeyphw.hooklab.diagnostics.CaptureSession.State.ACTIVE)captureApp().closeCapture();
        LinearLayout header=card(capture.targetHookId.isEmpty()?capture.targetPackage:capture.targetHookId,
                getString(R.string.dx02_state,capture.state().name(),capture.source,
                        capture.elapsed(now)/1000));
        captureElapsedStatus=(TextView)header.getChildAt(1);captureStatusOwner=capture;
        header.addView(text(capture.probeSummary(),13));
        header.addView(text(getString(R.string.dx02_metadata_only),14));
        scheduleCaptureDeadline();
        if(state==com.mikeyphw.hooklab.diagnostics.CaptureSession.State.ACTIVE){
            captureImportAction=button(header,R.string.dx02_import,v -> {
                if(captureApp().captureImportRunning()){toast(R.string.dx02_import_pending);return;}
                launchDiagnosticImport(capture.source,capture);
            });
            button(header,R.string.dx02_mark_repro,v -> captureMarker(
                com.mikeyphw.hooklab.diagnostics.CaptureSession.MarkerCode.REPRODUCE_ACTION)).setId(R.id.hooklab_capture_mark);
            button(header,R.string.dx02_mark_problem,v -> captureMarker(
                com.mikeyphw.hooklab.diagnostics.CaptureSession.MarkerCode.OBSERVED_PROBLEM));
            button(header,R.string.dx02_mark_restart,v -> captureMarker(
                com.mikeyphw.hooklab.diagnostics.CaptureSession.MarkerCode.APP_RESTARTED));
            button(header,R.string.dx02_mark_permission,v -> captureMarker(
                com.mikeyphw.hooklab.diagnostics.CaptureSession.MarkerCode.PERMISSION_PROMPT));
            captureStopAction=button(header,R.string.dx02_stop,v -> {
                if(captureApp().captureImportRunning()){toast(R.string.dx02_import_pending);return;}
                capture.stop(captureClock(),com.mikeyphw.hooklab.diagnostics.CaptureSession.latestOrdinal(diagnosticsStore()));
                captureApp().closeCapture();render();
            });
            captureStopAction.setId(R.id.hooklab_capture_stop);refreshCaptureActions();
            button(header,R.string.dx02_cancel,v ->
                new androidx.appcompat.app.AlertDialog.Builder(this)
                    .setTitle(R.string.dx02_cancel).setMessage(R.string.dx02_cancel_warning)
                    .setNegativeButton(android.R.string.cancel,null)
                    .setPositiveButton(android.R.string.ok,(dialog,which)->{
                        if(captureApp().captureImportRunning()){toast(R.string.dx02_import_pending);return;}
                        capture.cancel();captureApp().closeCapture();render();
                    }).show());
        } else if(state!=com.mikeyphw.hooklab.diagnostics.CaptureSession.State.CANCELLED){
            com.mikeyphw.hooklab.diagnostics.CaptureSession.Report report=capture.report(diagnosticsStore(),now);
            card(getString(R.string.dx02_summary),getString(R.string.dx02_summary_count,
                    report.observed,capture.markersCount(),report.missingDueToRetention));
            for(CaptureSession.Marker marker:capture.markers())
                body.addView(text(getString(R.string.r01_marker, marker.code.name(),marker.elapsedMillis/1000),14));
            button(header,R.string.dx02_export,v -> previewCaptureExport(report));
        }else card(getString(R.string.dx02_cancel),getString(R.string.dx02_cancelled));
        if(state!=CaptureSession.State.ACTIVE)button(card(getString(R.string.dx02_next),getString(R.string.dx02_post_capture)),
                R.string.dx02_new,v -> {
                    if(captureApp().captureImportRunning()){toast(R.string.dx02_import_pending);return;}
                    if(capture.state()==com.mikeyphw.hooklab.diagnostics.CaptureSession.State.ACTIVE){
                        toast(R.string.dx02_active_exists);return;
                    }
                    selectCaptureTarget();
                });
    }

    private com.mikeyphw.hooklab.diagnostics.DiagnosticTimeline diagnosticsStore() {
        return ((HookLabApp)getApplication()).diagnostics();
    }
    private void diagnosticNotice(int message){
        // Application-context notice survives a configuration change; no raw data.
        new android.os.Handler(android.os.Looper.getMainLooper()).post(()->
            Toast.makeText(getApplicationContext(),message,Toast.LENGTH_SHORT).show());
    }
    private void launchDiagnosticImport(String source,CaptureSession capture){
        if(diagnosticState.pickerPending()){toast(R.string.r01_picker_pending);return;}
        if(capture!=null && (capture!=captureApp().capture()||!capture.canImport(captureClock(),CaptureSession.latestOrdinal(diagnosticsStore()))
                ||!captureApp().beginCaptureImport())){toast(R.string.dx02_import_pending);return;}
        diagnosticState.pendingImport=new DiagnosticWorkspaceState.ImportRequest(source,capture);refreshCaptureActions();
        try{diagnosticImportLauncher.launch(new String[]{"text/plain","application/octet-stream"});}
        catch(RuntimeException failed){diagnosticState.pendingImport=null;if(capture!=null)captureApp().endCaptureImport();refreshCaptureActions();toast(R.string.dx01_import_failed);}
    }
    private void importDiagnosticDocument(android.net.Uri uri){
        final DiagnosticWorkspaceState.ImportRequest request=diagnosticState.pendingImport;
        diagnosticState.pendingImport=null;
        if(request==null){if(uri!=null)toast(R.string.r01_stale_request);return;}
        final CaptureSession current=request.capture;
        if(uri==null){if(current!=null)captureApp().endCaptureImport();refreshCaptureActions();return;}
        final HookLabApp app=captureApp();
        final DiagnosticTimeline store=diagnosticsStore();
        final android.content.ContentResolver resolver=getContentResolver();
        app.diagnosticTask(()->{
            try{
                DiagnosticTimeline.ImportReceipt receipt;
                // The application-owned worker serializes all production imports.
                // Do not hold the timeline lock while acquiring a capture-session lock.
                {
                    if(current!=null && (current!=app.capture()||!current.canImport(captureClock(),CaptureSession.latestOrdinal(store)))){
                        if(current==app.capture()&&current.state()!=CaptureSession.State.ACTIVE)app.closeCapture();throw new IllegalStateException("Stale or full capture");
                    }
                    long before=CaptureSession.latestOrdinal(store);
                    receipt=com.mikeyphw.hooklab.diagnostics.DiagnosticSaf.importDocument(resolver,uri,store,request.source);
                    if(current!=null && !current.registerImport(request.source,before,
                            CaptureSession.latestOrdinal(store),captureClock())){
                        app.closeCapture();diagnosticNotice(R.string.r01_import_not_attributed);
                    }
                }
                final int count=receipt.accepted;
                new android.os.Handler(android.os.Looper.getMainLooper()).post(()->{
                    diagnosticState.pageIndex=0;
                    Toast.makeText(app,getString(R.string.dx01_import_success,count),Toast.LENGTH_SHORT).show();
                });
            }catch(java.io.IOException|RuntimeException refused){diagnosticNotice(R.string.dx01_import_failed);}
            finally{if(current!=null)app.endCaptureImport();app.diagnosticChanged();}
        });
    }
    private void previewDiagnosticSelection(DiagnosticTimeline.Selection selection,boolean export){
        if(selection==null||selection.events.isEmpty()){toast(R.string.dx01_no_imports);return;}
        if(diagnosticState.pickerPending()){toast(R.string.r01_picker_pending);return;}
        String preview=getString(R.string.r01_selection_preview,selection.events.size(),selection.dropped);
        DiagnosticTimeline.Event first=selection.events.get(0);
        preview+="\n\n"+first.code+" · "+first.source+"\n"+first.message;
        new com.google.android.material.dialog.MaterialAlertDialogBuilder(this)
            .setTitle(R.string.r01_redaction_preview).setMessage(preview)
            .setNegativeButton(android.R.string.cancel,null)
            .setPositiveButton(export?R.string.dx01_export_redacted:R.string.r01_copy,(d,w)->{
                if(!export){copyDiagnosticText(selection.jsonl());return;}
                if(diagnosticState.pickerPending())return;
                diagnosticState.pendingExport=selection;
                try{diagnosticExportLauncher.launch("hooklab-redacted-diagnostics.zip");}
                catch(RuntimeException refused){diagnosticState.pendingExport=null;toast(R.string.dx01_export_failed);}
            }).show();
    }
    private void exportDiagnosticDocument(android.net.Uri uri){
        final DiagnosticTimeline.Selection selected=diagnosticState.pendingExport;
        final HookHealthModel.Report health=diagnosticState.pendingHealthExport;
        diagnosticState.pendingExport=null;diagnosticState.pendingHealthExport=null;
        if(uri==null)return;
        if((selected==null)==(health==null)){toast(R.string.r01_stale_request);return;}
        captureApp().diagnosticTask(()->{
            try{
                if(selected!=null)com.mikeyphw.hooklab.diagnostics.DiagnosticSaf.exportRedactedZip(getContentResolver(),uri,selected.events,selected.dropped);
                else com.mikeyphw.hooklab.diagnostics.DiagnosticSaf.exportHealthZip(getContentResolver(),uri,health);
                diagnosticNotice(R.string.dx01_export_success);
            }
            catch(java.io.IOException|RuntimeException failed){diagnosticNotice(R.string.dx01_export_failed);}
        });
    }
    private void copyDiagnosticText(String redacted) {
        android.content.ClipboardManager clipboard=(android.content.ClipboardManager)
                getSystemService(android.content.Context.CLIPBOARD_SERVICE);
        if(clipboard==null) {toast(R.string.dx01_copy_failed);return;}
        try {
            clipboard.setPrimaryClip(android.content.ClipData.newPlainText(
                    getString(R.string.dx01_export_redacted),redacted));
            toast(R.string.dx01_copy_success);
        }catch(RuntimeException failure){toast(R.string.dx01_copy_failed);}
    }
    private void showDiagnosticDetail(String id){
        if(diagnosticsStore().find(id)==null){toast(R.string.r01_stale_event);return;}
        if(page==EVENT_REPORT&&id.equals(diagnosticState.eventId)||rewindTo(EVENT_REPORT,id))return;
        pushOrigin();diagnosticState.eventId=id;eventReturnPage=page==HEALTH_REPORT?HEALTH_REPORT:DIAGNOSTICS;
        returning=true;try{goTo(EVENT_REPORT,true);}finally{returning=false;}
    }
    private void eventReport(){
        DiagnosticTimeline.Event e=diagnosticsStore().find(diagnosticState.eventId);
        heading(R.string.r01_event_inspector);
        if(e==null){body.addView(text(getString(R.string.r01_stale_event),16));return;}
        LinearLayout report=card(e.code,e.severity+" · "+e.source+" · "+getString(R.string.r01_import_qualifier));
        report.addView(text(getString(R.string.dx01_inspector,e.source,e.collector,e.fileSha256,e.lineNumber,
                e.timestamp.isEmpty()?getString(R.string.dx01_clock_unknown):e.timestamp,e.correlation,e.message),14));
        report.addView(text(e.id(),13));
        button(report,R.string.dx01_copy_event,v->previewDiagnosticSelection(diagnosticsStore().selectEvent(e.id()),false));
        button(report,R.string.dx01_export_redacted,v->previewDiagnosticSelection(diagnosticsStore().selectEvent(e.id()),true));
    }
    private LinearLayout compactDiagnosticRow(LinearLayout parent,CharSequence title,CharSequence detail,String pkg,View.OnClickListener action){
        LinearLayout row=horizontal();row.setPadding(dp(12),dp(10),dp(12),dp(10));
        if(pkg!=null&&!pkg.isEmpty())row.addView(hostIcon(pkg));
        LinearLayout labels=new LinearLayout(this);labels.setOrientation(LinearLayout.VERTICAL);
        TextView name=text(title,DesignTokens.ROW_SP);labels.addView(name);labels.addView(muted(detail,13));
        row.addView(labels,new LinearLayout.LayoutParams(0,-2,1));
        labels.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);row.setContentDescription(title+", "+detail);
        FlatUi.actionRow(row,action);row.setMinimumHeight(dp(DesignTokens.ROW_DP));parent.addView(row,new LinearLayout.LayoutParams(-1,-2));
        return row;
    }
    private void renderDiagnosticRows(){
        if(diagnosticRows==null||page!=DIAGNOSTICS)return;
        DiagnosticTimeline store=diagnosticsStore();
        DiagnosticTimeline.Selection projection=store.select(diagnosticState.filter);
        List<DiagnosticTimeline.Event> visible=projection.events;
        diagnosticFilter.setText(getString(R.string.r01_filter_count,diagnosticState.filter.activeCount()));
        diagnosticCounts.setText(getString(R.string.dx01_event_counts,visible.size(),projection.total,projection.dropped));
        int pages=Math.max(1,(visible.size()+DX01_PAGE_SIZE-1)/DX01_PAGE_SIZE);
        diagnosticState.pageIndex=Math.max(0,Math.min(diagnosticState.pageIndex,pages-1));
        int begin=diagnosticState.pageIndex*DX01_PAGE_SIZE,end=Math.min(visible.size(),begin+DX01_PAGE_SIZE);
        java.util.LinkedHashSet<String> wanted=new java.util.LinkedHashSet<>();
        for(int i=begin;i<end;i++)wanted.add(visible.get(i).id());
        // A retained event's ID binds immutable redacted data. Never recycle its view for another event.
        java.util.Iterator<java.util.Map.Entry<String,LinearLayout>> iterator=diagnosticEventViews.entrySet().iterator();
        boolean lostFocus=false;
        while(iterator.hasNext()){
            java.util.Map.Entry<String,LinearLayout> entry=iterator.next();
            if(!wanted.contains(entry.getKey())){lostFocus|=entry.getValue().hasFocus();diagnosticEventRows.removeView(entry.getValue());iterator.remove();}
        }
        for(int i=begin;i<end;i++){
            DiagnosticTimeline.Event e=visible.get(i);LinearLayout row=diagnosticEventViews.get(e.id());
            if(row==null){row=compactDiagnosticRow(diagnosticEventRows,e.code,(e.timestamp.isEmpty()?getString(R.string.dx01_clock_unknown):e.timestamp)
                +" · "+e.severity+" · "+e.source+" · "+getString(R.string.r01_import_qualifier),null,v->showDiagnosticDetail(e.id()));
                row.setTag("uxm05:event:"+e.id());diagnosticEventViews.put(e.id(),row);}
            int index=i-begin;if(diagnosticEventRows.indexOfChild(row)!=index){
                // Only a moved row detaches. Its original action and identity remain bound.
                boolean focused=row.hasFocus();diagnosticEventRows.removeView(row);diagnosticEventRows.addView(row,index);
                if(focused)row.requestFocus();
            }
        }
        diagnosticEmpty.setVisibility(visible.isEmpty()?View.VISIBLE:View.GONE);
        diagnosticPageLabel.setText(getString(R.string.r01_page,diagnosticState.pageIndex+1,pages));
        diagnosticPrevious.setEnabled(diagnosticState.pageIndex>0);diagnosticNext.setEnabled(diagnosticState.pageIndex<pages-1);
        diagnosticPrevious.setVisibility(visible.isEmpty()?View.GONE:View.VISIBLE);diagnosticNext.setVisibility(visible.isEmpty()?View.GONE:View.VISIBLE);
        diagnosticPageLabel.setVisibility(visible.isEmpty()?View.GONE:View.VISIBLE);
        if(lostFocus)diagnosticFilter.requestFocus();
    }
    private void applyDiagnosticFilter(DiagnosticTimeline.Filter filter,String group){
        diagnosticState.filter=filter;diagnosticState.groupId=group;diagnosticState.pageIndex=0;
        renderDiagnosticRows();scroll.scrollTo(0,0);
    }
    private void diagnosticHeader(int current){
        heading(R.string.diagnostics);
        ChipGroup tabs=new ChipGroup(this);tabs.setSingleSelection(true);tabs.setSelectionRequired(true);
        final int[] routes={DIAGNOSTICS,HEALTH,CAPTURE};final int[] labels={R.string.r01_timeline,R.string.r01_health,R.string.dx02_capture};
        for(int i=0;i<routes.length;i++){
            int route=routes[i];Chip chip=new Chip(this);chip.setId(route==CAPTURE?R.id.hooklab_capture_tab:View.generateViewId());chip.setText(labels[i]);
            chip.setCheckable(true);FlatUi.chip(chip);chip.setChipMinHeight(dp(50));tabs.addView(chip);chip.setChecked(current==route);
            chip.setOnClickListener(v->goTo(route));
        }
        body.addView(tabs,new LinearLayout.LayoutParams(-1,-2));
    }
    private android.widget.EditText filterInput(LinearLayout parent,int label,String initial){
        TextView heading=text(getString(label),14);parent.addView(heading);
        android.widget.EditText edit=new android.widget.EditText(this);edit.setId(View.generateViewId());heading.setLabelFor(edit.getId());
        edit.setHint(label);edit.setText(initial);edit.setTextSize(14);edit.setSingleLine(true);edit.setMinHeight(dp(48));
        edit.setSaveEnabled(false);edit.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(256)});
        parent.addView(edit,new LinearLayout.LayoutParams(-1,-2));return edit;
    }
    private android.widget.Spinner filterChoice(LinearLayout parent,int title,String[] labels,int selected){
        TextView label=text(getString(title),14);parent.addView(label);android.widget.Spinner spinner=new android.widget.Spinner(this);
        spinner.setId(View.generateViewId());label.setLabelFor(spinner.getId());spinner.setMinimumHeight(dp(48));
        android.widget.ArrayAdapter<String> adapter=new android.widget.ArrayAdapter<>(this,android.R.layout.simple_spinner_item,labels);
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);spinner.setAdapter(adapter);
        spinner.setSelection(Math.max(0,selected));parent.addView(spinner,new LinearLayout.LayoutParams(-1,-2));return spinner;
    }
    private int choiceIndex(String[] ids,String key){for(int i=0;i<ids.length;i++)if(ids[i].equals(key))return i;return 0;}
    private String iso(long time){return time==0?"":java.time.Instant.ofEpochMilli(time).toString();}
    private long filterTime(android.widget.EditText edit){String value=edit.getText().toString().trim();if(value.isEmpty())return 0;
        long utc=java.time.Instant.parse(value).toEpochMilli();if(utc<=0)throw new IllegalArgumentException("clock");return utc;}
    private void showDiagnosticFilters(){
        final DiagnosticTimeline.Filter initial=diagnosticState.filter.copy();
        com.google.android.material.bottomsheet.BottomSheetDialog sheet=new com.google.android.material.bottomsheet.BottomSheetDialog(this);
        ScrollView sc=new ScrollView(this);LinearLayout panel=new LinearLayout(this);panel.setOrientation(LinearLayout.VERTICAL);int gutter=UiLayoutPolicy.contentInsetDp(getResources().getConfiguration().screenWidthDp);panel.setPadding(dp(gutter),dp(16),dp(gutter),dp(24));sc.setFillViewport(true);sc.addView(panel);sheet.setContentView(sc);
        TextView title=text(getString(R.string.r01_filters),20);FlatUi.sectionHeading(title);panel.addView(title);
        android.widget.EditText query=filterInput(panel,R.string.dx01_filter_search,initial.query);
        android.widget.EditText pkg=filterInput(panel,R.string.dx01_filter_package,initial.packageName);
        android.widget.EditText hook=filterInput(panel,R.string.dx01_filter_hook,initial.hookId);
        List<HookGroupCatalog.Group> groups=HookGroupCatalog.groups(environment.all());String[] groupIds=new String[groups.size()+1], groupLabels=new String[groupIds.length];
        groupIds[0]="";groupLabels[0]=getString(R.string.dx01_all);for(int i=0;i<groups.size();i++){groupIds[i+1]=groups.get(i).id;groupLabels[i+1]=groupName(groups.get(i));}
        android.widget.Spinner group=filterChoice(panel,R.string.r01_filter_group,groupLabels,choiceIndex(groupIds,diagnosticState.groupId));
        String[] sourceIds={"","LSPOSED_MODULE","LSPOSED_FRAMEWORK","ANDROID_LOGCAT_IMPORT"};
        android.widget.Spinner source=filterChoice(panel,R.string.r01_filter_source,new String[]{getString(R.string.dx01_all),getString(R.string.dx01_module),getString(R.string.dx01_framework),getString(R.string.dx01_logcat_import)},choiceIndex(sourceIds,initial.source));
        String[] severityIds={"","INFO","WARN","ERROR"};android.widget.Spinner severity=filterChoice(panel,R.string.r01_filter_severity,new String[]{getString(R.string.dx01_all),"INFO","WARN","ERROR"},choiceIndex(severityIds,initial.severity));
        android.widget.EditText after=filterInput(panel,R.string.r01_after,iso(initial.afterUtc)),before=filterInput(panel,R.string.r01_before,iso(initial.beforeUtc));
        panel.addView(text(getString(R.string.r01_time_help),13));
        button(panel,R.string.r01_apply,v->{
            DiagnosticTimeline.Filter next=new DiagnosticTimeline.Filter();next.query=query.getText().toString();next.packageName=pkg.getText().toString().trim();next.hookId=hook.getText().toString().trim();
            int sourceIndex=source.getSelectedItemPosition(), severityIndex=severity.getSelectedItemPosition(),g=group.getSelectedItemPosition();
            if(sourceIndex<0||sourceIndex>=sourceIds.length||severityIndex<0||severityIndex>=severityIds.length||g<0||g>=groupIds.length)return;
            next.source=sourceIds[sourceIndex];next.severity=severityIds[severityIndex];
            if(g>0){Set<String> members=new HashSet<>();for(TweakSpec spec:groups.get(g-1).members)members.add(spec.id);next.groupHooks=java.util.Collections.unmodifiableSet(members);}
            try{next.afterUtc=filterTime(after);next.beforeUtc=filterTime(before);if(next.afterUtc>0&&next.beforeUtc>0&&next.afterUtc>next.beforeUtc)throw new IllegalArgumentException("range");}
            catch(RuntimeException invalid){after.setError(getString(R.string.r01_bad_time));return;}
            sheet.dismiss();applyDiagnosticFilter(next,groupIds[g]);
        });
        button(panel,R.string.r01_clear,v->{sheet.dismiss();applyDiagnosticFilter(new DiagnosticTimeline.Filter(),"");});
        button(panel,android.R.string.cancel,v->sheet.dismiss());
        sheet.getBehavior().setSkipCollapsed(true);sheet.getBehavior().setState(com.google.android.material.bottomsheet.BottomSheetBehavior.STATE_EXPANDED);
        if(sheet.getWindow()!=null)sheet.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        sheet.show();
    }
    private void showImportSheet(){
        if(diagnosticState.pickerPending()){toast(R.string.r01_picker_pending);return;}
        com.google.android.material.bottomsheet.BottomSheetDialog sheet=new com.google.android.material.bottomsheet.BottomSheetDialog(this);
        ScrollView sc=new ScrollView(this);LinearLayout panel=new LinearLayout(this);panel.setOrientation(LinearLayout.VERTICAL);int gutter=UiLayoutPolicy.contentInsetDp(getResources().getConfiguration().screenWidthDp);panel.setPadding(dp(gutter),dp(16),dp(gutter),dp(24));sc.setFillViewport(true);sc.addView(panel);sheet.setContentView(sc);
        TextView title=text(getString(R.string.dx01_choose_source),20);FlatUi.sectionHeading(title);panel.addView(title);
        final String[] types={"LSPOSED_MODULE","LSPOSED_FRAMEWORK","ANDROID_LOGCAT_IMPORT"};final int[] labels={R.string.dx01_module,R.string.dx01_framework,R.string.dx01_logcat_import};
        for(int i=0;i<types.length;i++){String type=types[i];button(panel,labels[i],v->{sheet.dismiss();launchDiagnosticImport(type,null);});}
        button(panel,android.R.string.cancel,v->sheet.dismiss()).setId(R.id.hooklab_import_cancel);
        // Establish the expanded state before the dialog window acquires focus.
        // Keep the original scrollable import sheet and all three SAF choices.
        sheet.getBehavior().setSkipCollapsed(true);sheet.getBehavior().setState(com.google.android.material.bottomsheet.BottomSheetBehavior.STATE_EXPANDED);
        sheet.show();
    }
    private void diagnosticsTimelinePage(){
        body.addView(text(getString(R.string.dx01_import_only),14));
        LinearLayout actions=actionGroup();MaterialButton imp=new MaterialButton(this);imp.setId(R.id.hooklab_diagnostics_import);imp.setText(R.string.dx01_import);FlatUi.button(imp);imp.setOnClickListener(v->showImportSheet());addAction(actions,imp);
        diagnosticFilter=new MaterialButton(this);FlatUi.button(diagnosticFilter);diagnosticFilter.setTag("uxm05:filter");diagnosticFilter.setOnClickListener(v->showDiagnosticFilters());addAction(actions,diagnosticFilter);body.addView(actions);
        LinearLayout exports=actionGroup();MaterialButton copy=new MaterialButton(this);copy.setText(R.string.r01_copy);FlatUi.button(copy);copy.setOnClickListener(v->previewDiagnosticSelection(diagnosticsStore().select(diagnosticState.filter),false));addAction(exports,copy);
        MaterialButton save=new MaterialButton(this);save.setText(R.string.r01_export);FlatUi.button(save);save.setOnClickListener(v->previewDiagnosticSelection(diagnosticsStore().select(diagnosticState.filter),true));addAction(exports,save);body.addView(exports);
        diagnosticRows=catalogSurface(body);diagnosticEventViews.clear();
        diagnosticCounts=text("",14);diagnosticCounts.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);diagnosticRows.addView(diagnosticCounts);
        diagnosticEmpty=text(getString(R.string.dx01_no_imports),16);diagnosticRows.addView(diagnosticEmpty);
        diagnosticEventRows=new LinearLayout(this);diagnosticEventRows.setOrientation(LinearLayout.VERTICAL);diagnosticRows.addView(diagnosticEventRows);
        LinearLayout pagination=actionGroup();
        diagnosticPrevious=new MaterialButton(this);diagnosticPrevious.setText(R.string.dx01_previous);FlatUi.button(diagnosticPrevious);
        diagnosticPrevious.setOnClickListener(v->{diagnosticState.pageIndex--;renderDiagnosticRows();scroll.smoothScrollTo(0,0);});addAction(pagination,diagnosticPrevious);
        diagnosticPageLabel=text("",13);pagination.addView(diagnosticPageLabel);
        diagnosticNext=new MaterialButton(this);diagnosticNext.setText(R.string.dx01_next);FlatUi.button(diagnosticNext);
        diagnosticNext.setOnClickListener(v->{diagnosticState.pageIndex++;renderDiagnosticRows();scroll.smoothScrollTo(0,0);});addAction(pagination,diagnosticNext);diagnosticRows.addView(pagination);
        renderDiagnosticRows();
    }

    private MaterialToolbar toolbar;
    private NavigationBarView navigation;
    private UiEnvironment environment;
    private UnifiedCatalog unifiedCatalog;
    private FrameworkStateStore stateStore;
    private FrameworkSnapshot snapshot = FrameworkSnapshot.loading();
    private final Runnable frameworkObserver = () -> stateStore.refresh();

    @Override public void onCreate(Bundle state) {
        environment = UiEnvironmentFactory.create((HookLabApp) getApplication());
        unifiedCatalog = new UnifiedCatalog(environment.all());
        appearance = environment.appearance();
        int night = appearance.getInt("night", AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM);
        if (night == THEME_AMOLED) {
            setTheme(R.style.Theme_HookLab_Amoled);
            night = AppCompatDelegate.MODE_NIGHT_YES;
        }
        getDelegate().setLocalNightMode(night);
        super.onCreate(state);
        if (Build.VERSION.SDK_INT >= 31
                && appearance.getInt("night", AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM) != THEME_AMOLED
                && appearance.getBoolean("dynamicColors", true)) {
            try { DynamicColors.applyToActivityIfAvailable(this); }
            catch (RuntimeException ignored) { /* Fallback to packaged Material 3 palette. */ }
        }
        fixedUxmPalette=appearance.getInt("night",AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM)!=THEME_AMOLED
                && (Build.VERSION.SDK_INT<31||!appearance.getBoolean("dynamicColors",true));
        if(fixedUxmPalette)getTheme().applyStyle(R.style.ThemeOverlay_HookLab_Uxm01,true);
        linkedDestination=state!=null&&state.getBoolean("uxm.linkedDestination");
        // These are the catalog target packages declared individually in the manifest.
        CatalogIconState retainedIcons=new androidx.lifecycle.ViewModelProvider(this).get(CatalogIconState.class);
        String iconTheme=appearance.getInt("night",AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM)+":"+appearance.getBoolean("dynamicColors",true);
        icons=new AppIconProvider(this,new HashSet<>(com.mikeyphw.hooklab.core.HookGroupCatalog.byPackage(com.mikeyphw.hooklab.core.TweakCatalog.all()).keySet()),retainedIcons.icons,iconTheme);
        diagnosticState=new androidx.lifecycle.ViewModelProvider(this).get(DiagnosticWorkspaceState.class);
        stateStore = new FrameworkStateStore(environment);
        if(environment.currentService()==null)snapshot=FrameworkSnapshot.disconnected();
        page = state == null ? HOME : state.getInt("page",HOME);
        if(page<HOME||page>APPS)page=HOME;
        if(state!=null&&staticFocusRoute()){String key=state.getString("r04.staticFocus");if(key!=null&&key.matches("r04:action:[0-9]+"))pendingStaticFocus=key;}
        selectedHookId = state == null ? null : state.getString("selectedHookId");
        helpReturnPage = state == null ? SETTINGS : state.getInt("helpReturnPage", SETTINGS);
        if(helpReturnPage != SETTINGS && helpReturnPage != SCOPE && helpReturnPage != ABOUT) helpReturnPage=SETTINGS;
        healthFocusHookId=state==null?null:state.getString("healthFocusHookId");
        diagnosticTab=state==null?DIAGNOSTICS:state.getInt("diagnosticTab",DIAGNOSTICS);
        if(!diagnosticRoot(diagnosticTab))diagnosticTab=DIAGNOSTICS;
        healthReturnPage=state==null?HEALTH:state.getInt("healthReturnPage",HEALTH);
        if(healthReturnPage!=HEALTH&&healthReturnPage!=APP_DETAIL)healthReturnPage=HEALTH;
        eventReturnPage=state==null?DIAGNOSTICS:state.getInt("eventReturnPage",DIAGNOSTICS);
        if(eventReturnPage!=DIAGNOSTICS&&eventReturnPage!=HEALTH_REPORT)eventReturnPage=DIAGNOSTICS;
        if(state!=null&&!diagnosticState.generation.equals(state.getString("diagnosticGeneration"))&&diagnosticRoute(page)){
            Toast.makeText(this,R.string.r01_process_loss,Toast.LENGTH_LONG).show();
        }
        if(page==EVENT_REPORT && diagnosticsStore().find(diagnosticState.eventId)==null)page=DIAGNOSTICS;
        if(page==HEALTH_REPORT&&entryForId(healthFocusHookId)==null)page=HEALTH;
        selectedGroupId = state == null ? null : state.getString("selectedGroupId");
        selectedAppPackage=state==null?null:state.getString("selectedAppPackage");
        catalogScroll=boundedScroll(state==null?appearance.getInt("catalog.scroll",0):state.getInt("catalogScroll"));
        catalogCursor=state==null?0:Math.max(0,state.getInt("catalogCursor"));
        catalogSelectionEnd=state==null?0:Math.max(0,state.getInt("catalogSelectionEnd",catalogCursor));
        catalogSearchFocused=state!=null&&state.getBoolean("catalogSearchFocused");catalogKeyboard=state!=null&&state.getBoolean("catalogKeyboard");catalogFocusedRow=state==null?null:state.getString("catalogFocusedRow");
        if(state!=null){java.util.ArrayList<Bundle> history=state.getParcelableArrayList("r02BackRoutes");if(history!=null)for(Bundle frame:history)if(frame!=null&&validFrame(frame))backRoutes.push(frame);}
        detailReturnPage = state == null ? MODULES : state.getInt("detailReturnPage", MODULES);
        if (detailReturnPage != MODULES && detailReturnPage != APPS && detailReturnPage != HOME
                && detailReturnPage != GROUP_DETAIL && detailReturnPage != HEALTH_REPORT && detailReturnPage != PACKAGE_DETAIL) detailReturnPage = MODULES;
        // UI-08: a pre-UI-04 package-only selection is safe ONLY if unique.
        // Never pick the first hook when multiple registered hooks share one app.
        if (selectedHookId == null && state != null) {
            String oldPackage = state.getString("selectedPackage");
            selectedHookId = Ui08LegacySelection.resolveUnique(environment.all(),oldPackage);
        }
        boolean newCatalogSchema=appearance.getBoolean("uxm.catalog.v1",false);
        boolean legacyByApp=appearance.getInt(UI04_VIEW_KEY,UI04_GROUPS)==UI04_BY_APP;
        page=CatalogNavigation.restoreRoute(page,legacyByApp,state!=null&&state.getBoolean("uxm.catalog.v1"));
        if(!newCatalogSchema){int old=legacyByApp?APPS:MODULES;
            appearance.edit().putString(catalogKey(old,"query"),appearance.getString(UI04_QUERY_KEY,""))
                .putInt(catalogKey(old,"scroll"),appearance.getInt("catalog.scroll",0)).putBoolean("uxm.catalog.v1",true).apply();}
        if(state!=null){for(int route:new int[]{MODULES,APPS}){Bundle saved=state.getBundle(catalogKey(route,"saved"));if(saved!=null)catalogStates.put(route,new CatalogNavigation.State(saved.getString("query"),saved.getInt("cursor"),saved.getInt("selectionEnd",saved.getInt("cursor")),saved.getInt("scroll"),saved.getString("focus"),saved.getBoolean("searchFocused"),saved.getBoolean("keyboard"),CatalogNavigation.filter(saved.getString("filter"))));}}
        loadCatalogState(page);
        // Explicit-component deep link accepts only an exact registered hook ID.
        if (state == null && getIntent() != null
                && ACTION_OPEN_HOOK.equals(getIntent().getAction())) {
            try {
                String requested = getIntent().getStringExtra("hook_id");
                if (HookDetailRoute.hook(environment.all(), requested) != null) {
                    selectedHookId = requested;
                    detailReturnPage = MODULES;
                    page = APP_DETAIL; linkedDestination=getIntent().getBooleanExtra("uxm.workspaceCaller",false);
                }
            } catch (RuntimeException ignored) { /* Reject malformed untrusted extras. */ }
        }
        if(state==null&&getIntent()!=null&&ACTION_OPEN_MODULES.equals(getIntent().getAction()))page=MODULES;
        if(state==null&&getIntent()!=null&&ACTION_OPEN_APP.equals(getIntent().getAction()))try{
            UnifiedCatalog.Target target=unifiedCatalog.target(UnifiedCatalog.Kind.APP,getIntent().getStringExtra("package"));
            if(target!=null){selectedAppPackage=target.id;page=PACKAGE_DETAIL;linkedDestination=true;}
        }catch(RuntimeException ignored){}
        if(state==null&&getIntent()!=null&&ACTION_MODULE_DIAGNOSTICS.equals(getIntent().getAction()))try{
            UnifiedCatalog.Module module=unifiedCatalog.module(getIntent().getStringExtra("module_id"));
            if(module!=null){DiagnosticTimeline.Filter filter=new DiagnosticTimeline.Filter();Set<String> members=new HashSet<>();for(TweakSpec hook:module.hooks)members.add(hook.id);filter.groupHooks=java.util.Collections.unmodifiableSet(members);diagnosticState.filter=filter;diagnosticState.groupId=module.group.id;diagnosticState.pageIndex=0;diagnosticState.scroll[0]=0;page=DIAGNOSTICS;linkedDestination=true;}
        }catch(RuntimeException ignored){}
        UnifiedCatalog.Module restoredModule=page==GROUP_DETAIL?unifiedCatalog.group(selectedGroupId):null;
        if(page==GROUP_DETAIL){page=MODULES;loadCatalogState(page);}
        if (page == APP_DETAIL && selectedEntry() == null) page = MODULES;
        if(page==PACKAGE_DETAIL&&CatalogRoutes.members(environment.all(),selectedAppPackage).isEmpty())page=APPS;
        if(detailReturnPage==GROUP_DETAIL)detailReturnPage=MODULES;
        if(catalogRoute(page))loadCatalogState(page);
        WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
        // DS-01: the same content/behavior on phone and tablet, with a native rail
        // on wide windows. Never tie navigation choices to hook preference writes.
        int widthDp = getResources().getConfiguration().screenWidthDp;
        boolean wide = UiLayoutPolicy.useRail(widthDp);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        root.setBackgroundColor(FlatUi.canvas(this));
        ViewCompat.setOnApplyWindowInsetsListener(root, (v, w) -> {
            Insets i = w.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            int ime=w.getInsets(WindowInsetsCompat.Type.ime()).bottom;
            boolean keyboard=w.isVisible(WindowInsetsCompat.Type.ime());
            // Keep the real input field focused when the IME changes the usable
            // viewport. Bottom navigation yields vertical room; rail stays put.
            android.widget.EditText field=catalogSearch;
            boolean preserve=catalogRoute(page)&&field!=null&&field.hasFocus();
            boolean opening=keyboard&&!imeVisible;
            if(imeVisible!=keyboard){imeVisible=keyboard;updateNavigationVisibility();}
            v.setPadding(i.left, i.top, i.right, Math.max(i.bottom,ime));
            if(preserve&&!field.hasFocus()&&catalogRoute(page)&&field==catalogSearch)field.requestFocus();
            if(opening&&preserve)revealFocusedCatalogSearch();
            return w;
        });
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        if (wide) {
            NavigationRailView rail = new NavigationRailView(this);
            navigation = rail;
            root.addView(rail, new LinearLayout.LayoutParams(dp(UiLayoutPolicy.railWidthDp(getResources().getConfiguration().fontScale)), -1));
            FrameLayout center = new AdaptiveContentFrame(this,UiLayoutPolicy.MAX_CONTENT_WIDTH_DP);
            FrameLayout.LayoutParams centered = new FrameLayout.LayoutParams(
                -1, -1, android.view.Gravity.CENTER_HORIZONTAL);
            center.addView(content, centered);
            root.addView(center, new LinearLayout.LayoutParams(0, -1, 1));
        } else {
            root.addView(content, new LinearLayout.LayoutParams(-1, -1));
        }

        toolbar = new MaterialToolbar(this);
        FlatUi.toolbar(toolbar);
        toolbar.setTitle(R.string.app_name);
        toolbar.getMenu().add(Menu.NONE, MENU_SETTINGS, 0, R.string.settings)
                .setIcon(R.drawable.ic_nav_settings).setShowAsAction(MenuItem.SHOW_AS_ACTION_NEVER);
        toolbar.getMenu().add(Menu.NONE, MENU_SCOPE, 1, R.string.scope);
        toolbar.getMenu().add(Menu.NONE, MENU_ABOUT, 2, R.string.about);
        toolbar.getMenu().add(Menu.NONE,MENU_DIAGNOSTICS,3,R.string.diagnostics).setIcon(R.drawable.ic_nav_diagnostics).setShowAsAction(MenuItem.SHOW_AS_ACTION_NEVER);
        toolbar.getMenu().add(Menu.NONE,MENU_THEME,4,R.string.uxm_toggle_theme).setIcon(R.drawable.ic_uxm_theme).setShowAsAction(MenuItem.SHOW_AS_ACTION_ALWAYS);
        toolbar.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->bindChromeSemantics());
        toolbar.setOnMenuItemClickListener(item -> {
            if (item.getItemId() == MENU_SETTINGS) goTo(SETTINGS);
            else if (item.getItemId() == MENU_SCOPE) goTo(SCOPE);
            else if (item.getItemId() == MENU_ABOUT) goTo(ABOUT);
            else if (item.getItemId() == MENU_DIAGNOSTICS) goTo(diagnosticTab);
            else if (item.getItemId() == MENU_THEME) {
                boolean dark=(getResources().getConfiguration().uiMode&android.content.res.Configuration.UI_MODE_NIGHT_MASK)==android.content.res.Configuration.UI_MODE_NIGHT_YES;
                appearance.edit().putInt("night",dark?AppCompatDelegate.MODE_NIGHT_NO:AppCompatDelegate.MODE_NIGHT_YES).apply();recreate();
            }
            else return false;
            return true;
        });
        toolbar.setNavigationOnClickListener(v -> navigateBack());
        content.addView(toolbar, new LinearLayout.LayoutParams(-1, -2));

        scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        // Inset dispatch precedes the resized ScrollView layout on older Android.
        // Reveal the real focused field again after the actual viewport shrinks.
        scroll.addOnLayoutChangeListener((view,l,t,r,b,ol,ot,or,ob)->{
            if(b-t<ob-ot&&imeVisible)revealFocusedCatalogSearch();
        });
        body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        int insetDp = UiLayoutPolicy.contentInsetDp(widthDp);
        body.setPadding(dp(insetDp), dp(22), dp(insetDp), dp(24));
        scroll.addView(body);
        content.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));

        if (!wide) navigation = new BottomNavigationView(this);
        navigation.setId(R.id.hooklab_primary_navigation);
        navigation.getMenu().add(Menu.NONE,NAV_HOME,0,R.string.home).setIcon(R.drawable.ic_nav_home);
        navigation.getMenu().add(Menu.NONE,NAV_MODULES,1,R.string.uxm_modules).setIcon(R.drawable.ic_uxm_modules);
        navigation.getMenu().add(Menu.NONE,NAV_APPS,2,R.string.apps).setIcon(R.drawable.ic_nav_apps);
        navigation.getMenu().add(Menu.NONE,NAV_SETTINGS,3,R.string.settings).setIcon(R.drawable.ic_nav_settings);
        navigation.setLabelVisibilityMode(NavigationBarView.LABEL_VISIBILITY_LABELED);
        navigation.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->bindChromeSemantics());
        bindChromeSemantics();
        navigation.setOnItemReselectedListener(item->selectPrimary(item.getItemId()));
        navigation.setOnItemSelectedListener(item->selectPrimary(item.getItemId()));
        // The edge-to-edge root already allocates all system-bar/cutout insets.
        // Material navigation otherwise pads itself again (landscape rail lost 117px).
        ViewCompat.setOnApplyWindowInsetsListener(navigation,(v,insets)->insets);
        FlatUi.navigation(navigation);
        if(fixedUxmPalette){
            int selected=getColor(R.color.uxm_accent),normal=getColor(R.color.uxm_muted);
            android.content.res.ColorStateList colors=new android.content.res.ColorStateList(new int[][]{new int[]{android.R.attr.state_checked},new int[]{}},new int[]{selected,normal});
            navigation.setItemTextColor(colors);navigation.setItemIconTintList(colors);navigation.setItemActiveIndicatorEnabled(false);
        }
        FlatUi.adaptiveNavigationLabels(navigation);
        FlatUi.enforceChromeTargets(toolbar,navigation);
        if (!wide) content.addView(navigation, new LinearLayout.LayoutParams(-1, -2));
        setContentView(root);
        ViewCompat.requestApplyInsets(root);
        root.post(this::bindChromeSemantics);
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override public void handleOnBackPressed() {
                if (page == HOME) finish();
                else navigateBack();
            }
        });
        render();
        if(restoredModule!=null)openModule(restoredModule);
        restoreDiagnosticScroll(page);
        if(catalogRoute(page))restoreCatalog();
        else if(state!=null&&!diagnosticRoot(page)&&page==state.getInt("page",HOME)){
            final int restoredPage=page,position=boundedScroll(state.getInt("r04.scroll"));
            scroll.post(()->{if(page==restoredPage)scroll.scrollTo(0,position);});
        }
    }
    private void bindChromeSemantics(){
        if(toolbar!=null){View theme=toolbar.findViewById(MENU_THEME);if(theme!=null){semantic(theme,"theme","theme");theme.setContentDescription(getString(R.string.uxm_toggle_theme));}}
        if(navigation==null)return;String[] names={"home","modules","apps","settings"};int[] ids={NAV_HOME,NAV_MODULES,NAV_APPS,NAV_SETTINGS};
        for(int i=0;i<ids.length;i++){View item=navigation.findViewById(ids[i]);if(item!=null)semantic(item,"nav:"+names[i],"nav:"+names[i]);}
    }
    @Override protected void onNewIntent(Intent intent){
        super.onNewIntent(intent);
        if(intent!=null&&ACTION_OPEN_MODULES.equals(intent.getAction())){
            setIntent(intent);linkedDestination=false;selectPrimary(NAV_MODULES);
        }
    }
    private void restoreDiagnosticScroll(int target){
        if(!diagnosticRoot(target))return;
        final int position=diagnosticState.scroll[diagnosticIndex(target)];
        scroll.post(()->{if(page==target)scroll.scrollTo(0,position);});
    }
    private String routeId(Bundle frame){
        switch(frame.getInt("route")){
            case APP_DETAIL:return frame.getString("hook");
            case GROUP_DETAIL:return frame.getString("group");
            case PACKAGE_DETAIL:return frame.getString("app");
            case HEALTH_REPORT:return frame.getString("health");
            case EVENT_REPORT:return frame.getString("event");
            default:return null;
        }
    }
    private boolean rewindTo(int route,String id){
        Bundle frame=backRoutes.rewind(b->b.getInt("route")==route&&java.util.Objects.equals(routeId(b),id)&&validFrame(b));
        if(frame==null)return false;
        restoreRoute(frame);return true;
    }
    private void restoreRoute(Bundle frame){
        selectedHookId=frame.getString("hook");selectedGroupId=frame.getString("group");selectedAppPackage=frame.getString("app");
        healthFocusHookId=frame.getString("health");diagnosticState.eventId=frame.getString("event");
        detailReturnPage=frame.getInt("detail",MODULES);healthReturnPage=frame.getInt("healthBack",HEALTH);eventReturnPage=frame.getInt("eventBack",DIAGNOSTICS);helpReturnPage=frame.getInt("helpBack",SETTINGS);
        int target=frame.getInt("route");if(target==GROUP_DETAIL){UnifiedCatalog.Module module=unifiedCatalog.group(selectedGroupId);returning=true;try{goTo(MODULES,true);}finally{returning=false;}openModule(module);return;}returning=true;try{goTo(target,true);}finally{returning=false;}
        if(!catalogRoute(target)){int position=boundedScroll(frame.getInt("scroll"));scroll.post(()->{if(page==target)scroll.scrollTo(0,position);});}
    }
    private void navigateBack(){
        Bundle frame=backRoutes.pop(this::validFrame);
        if(frame!=null){restoreRoute(frame);return;}
        if(linkedDestination){finish();return;}
        returning=true;try{legacyBack();}finally{returning=false;}
    }
    private void legacyBack(){
        if(page==HELP){goTo(helpReturnPage);return;}
        if(page==EVENT_REPORT){diagnosticState.eventId=null;goTo(eventReturnPage);return;}
        if(page==HEALTH_REPORT){goTo(healthReturnPage);return;}
        if (page == APP_DETAIL) {
            int destination = (detailReturnPage == GROUP_DETAIL && selectedGroup() == null)
                    || (detailReturnPage == PACKAGE_DETAIL && CatalogRoutes.members(environment.all(),selectedAppPackage).isEmpty())
                    ? MODULES : detailReturnPage;
            goTo(destination);
        } else goTo(page==PACKAGE_DETAIL?APPS:page==GROUP_DETAIL?MODULES:HOME);
    }
    private boolean selectPrimary(int item){int target=CatalogNavigation.routeForItem(item);if(target<0)return false;
        linkedDestination=false;backRoutes.clear();returning=true;try{goTo(target);}finally{returning=false;}return true;}
    private void goTo(int target) {
        goTo(target, false);
    }
    private void goTo(int target, boolean refreshSamePage) {
        if(target==GROUP_DETAIL){openModule(unifiedCatalog.group(selectedGroupId));return;}
        if (target == page && !refreshSamePage) return;
        if(page!=target){
            if(!returning&&rewindTo(target,null))return;
            rememberCatalog();
            // An unfocused, hidden editor has no IME session to cancel. A
            // needless hide IPC on a cold Modules -> Apps transition can race
            // the next editor's real user-initiated show request. Still cancel
            // an outgoing focused editor (including a pending show).
            if(catalogRoute(page)&&catalogSearch!=null&&CatalogNavigation.shouldDismissIme(catalogSearch.hasFocus(),catalogKeyboard)){
                android.view.inputmethod.InputMethodManager ime=getSystemService(android.view.inputmethod.InputMethodManager.class);
                if(ime!=null)ime.hideSoftInputFromWindow(catalogSearch.getWindowToken(),0);
            }
            if(!returning&&!(diagnosticRoot(page)&&diagnosticRoot(target)))pushOrigin();
        }
        if(diagnosticRoot(page)&&page!=target)diagnosticState.scroll[diagnosticIndex(page)]=scroll.getScrollY();
        if(page!=target&&catalogRoute(target))loadCatalogState(target);
        page = target;
        if(diagnosticRoot(target))diagnosticTab=target;
        render();
        scroll.scrollTo(0, 0);
        if(catalogRoute(target))restoreCatalog();

        // UI-08: keyboard/TalkBack navigation begins at the new page heading.
        // Only user-directed navigation changes focus; asynchronous framework
        // snapshot updates keep their existing search-focus/scroll preservation.
        final long navigationGeneration=userInteractionGeneration;
        scroll.post(() -> {
            if (page != target || body == null || body.getChildCount() == 0 || navigationGeneration!=userInteractionGeneration) return;
            View first = body.getChildAt(0);
            if (first instanceof TextView && !(catalogRoute(target)&&catalogSearchFocused)) {
                first.setFocusableInTouchMode(true);
                first.requestFocus();
            }
            if(diagnosticRoot(target)&&!refreshSamePage)restoreDiagnosticScroll(target);
        });
    }
    @Override protected void onStart() {
        super.onStart();catalogVisible=true;if(page==MODULES)reloadCatalogUpdates();
        android.content.IntentFilter packages=new android.content.IntentFilter();packages.addAction(Intent.ACTION_PACKAGE_ADDED);packages.addAction(Intent.ACTION_PACKAGE_REMOVED);packages.addAction(Intent.ACTION_PACKAGE_CHANGED);packages.addAction(Intent.ACTION_PACKAGE_REPLACED);packages.addDataScheme("package");
        androidx.core.content.ContextCompat.registerReceiver(this,packageReceiver,packages,androidx.core.content.ContextCompat.RECEIVER_EXPORTED);packageReceiverRegistered=true;
        ((HookLabApp) getApplication()).addObserver(frameworkObserver);
        captureApp().addDiagnosticObserver(diagnosticObserver);
        scheduleCaptureDeadline();
        // onCreate already rendered the restored destination synchronously. Do
        // not discard freshly restored rows/focus before the first frame. Real
        // subsequent starts still refresh after returning from another Activity.
        boolean initial=firstStart;firstStart=false;
        if(!initial){
            if(diagnosticRoute(page)){if(page==DIAGNOSTICS&&diagnosticRows!=null)renderDiagnosticRows();else render();restoreDiagnosticScroll(page);}
            else if(catalogRoute(page)&&catalogResults!=null)renderCatalogResults();
            else {int position=scroll.getScrollY();int current=page;render();scroll.post(()->{if(page==current)scroll.scrollTo(0,position);});}
        }
        stateStore.start(next -> {
            if (isFinishing() || isDestroyed() || snapshot.equals(next)) return;
            int previousScroll = scroll.getScrollY();
            FrameworkSnapshot previous=snapshot;
            snapshot = next;invalidateHome();
            // Apps consumes only the three-valued per-package scope projection.
            // Loading -> disconnected and unrelated hook changes do not justify
            // rebuilding all cards or repeating package-manager work.
            if (catalogRoute(page) && catalogResults != null) {
                if(page==APPS&&previous.sameCatalogScope(next,unifiedCatalog.apps().keySet()))return;
                clearAppPresentation();renderCatalogResults();
            }
            else if(page==DIAGNOSTICS&&diagnosticRows!=null)renderDiagnosticRows();
            else if(page!=CAPTURE&&page!=EVENT_REPORT&&page!=HELP&&page!=PRIVACY)render();
            int current=page;long generation=userInteractionGeneration;
            scroll.post(() -> {
                if(page!=current||isFinishing()||isDestroyed()||generation!=userInteractionGeneration)return;
                if(catalogRoute(page)&&catalogSearch!=null&&catalogSearch.hasFocus()&&imeVisible){revealFocusedCatalogSearch();return;}
                if(scroll.getScrollY()!=previousScroll)scroll.scrollTo(0,previousScroll);
            });
        });
    }
    @Override protected void onStop() {
        catalogVisible=false;catalogUpdatesRequested=false;clearAppPresentation();invalidateHome();++updateGeneration;catalogHandler.removeCallbacks(expireCatalogUpdates);rememberCatalog();if(packageReceiverRegistered){unregisterReceiver(packageReceiver);packageReceiverRegistered=false;}if(!isChangingConfigurations())icons.clear();
        if(diagnosticRoot(page))diagnosticState.scroll[diagnosticIndex(page)]=scroll.getScrollY();
        captureDeadlineHandler.removeCallbacks(captureDeadlineRefresh);
        ((HookLabApp) getApplication()).removeObserver(frameworkObserver);
        captureApp().removeDiagnosticObserver(diagnosticObserver);
        stateStore.stop();
        super.onStop();
    }
    @Override protected void onDestroy() {
        // Only final destruction cancels a still-unreturned picker; a rotation retains its request.
        if(!isChangingConfigurations()&&diagnosticState.pendingImport!=null){
            if(diagnosticState.pendingImport.capture!=null)captureApp().endCaptureImport();diagnosticState.pendingImport=null;
        }
        stateStore.close();
        super.onDestroy();
    }
    @Override protected void onSaveInstanceState(Bundle out) {
        out.putInt("r04.scroll",boundedScroll(scroll.getScrollY()));
        out.putString("r04.staticFocus",staticFocusRoute()?staticFocusKey():null);
        rememberCatalog();out.putString("selectedAppPackage",selectedAppPackage);out.putInt("catalogScroll",catalogScroll);out.putInt("catalogCursor",catalogCursor);out.putInt("catalogSelectionEnd",catalogSelectionEnd);out.putBoolean("catalogSearchFocused",catalogSearchFocused);out.putBoolean("catalogKeyboard",catalogKeyboard);out.putString("catalogFocusedRow",catalogFocusedRow);out.putParcelableArrayList("r02BackRoutes",new java.util.ArrayList<>(backRoutes.snapshot()));
        out.putBoolean("uxm.catalog.v1",true);out.putBoolean("uxm.linkedDestination",linkedDestination);
        for(java.util.Map.Entry<Integer,CatalogNavigation.State> entry:catalogStates.entrySet()){
            CatalogNavigation.State v=entry.getValue();Bundle saved=new Bundle();saved.putString("query",v.query);saved.putInt("cursor",v.cursor);saved.putInt("selectionEnd",v.selectionEnd);saved.putInt("scroll",v.scroll);saved.putString("focus",v.focus);saved.putBoolean("searchFocused",v.searchFocused);saved.putBoolean("keyboard",v.keyboard);saved.putString("filter",v.filter.name());out.putBundle(catalogKey(entry.getKey(),"saved"),saved);
        }
        out.putInt("page", page); out.putString("selectedHookId", selectedHookId);
        out.putInt("helpReturnPage", helpReturnPage);
        out.putString("healthFocusHookId", healthFocusHookId);
        out.putInt("diagnosticTab",diagnosticTab);out.putInt("healthReturnPage",healthReturnPage);out.putInt("eventReturnPage",eventReturnPage);
        out.putString("diagnosticGeneration",diagnosticState.generation);
        if(diagnosticRoot(page))diagnosticState.scroll[diagnosticIndex(page)]=scroll.getScrollY();
        out.putString("selectedGroupId", selectedGroupId);
        out.putInt("detailReturnPage", detailReturnPage);
        super.onSaveInstanceState(out);
    }
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private UiEnvironment.Port service() { return environment.currentService(); }
    private boolean ready(UiEnvironment.Port s) {
        return s != null && s == service() && snapshot.ready() && stateStore.ownsReadySnapshot(s);
    }
    private MaterialTextView text(CharSequence value, int sp) {
        MaterialTextView t = new MaterialTextView(this); t.setText(value); t.setTextSize(sp);
        t.setTextColor(MaterialColors.getColor(t, com.google.android.material.R.attr.colorOnSurface));
        return t;
    }
    private MaterialTextView muted(CharSequence value,int sp){
        MaterialTextView t=text(value,sp);t.setTextColor(MaterialColors.getColor(t,com.google.android.material.R.attr.colorOnSurfaceVariant));return t;
    }
    private void sectionTitle(int id){
        TextView t=text(getString(id),DesignTokens.SECTION_SP);t.setTypeface(t.getTypeface(),android.graphics.Typeface.BOLD);
        t.setPadding(0,dp(16),0,dp(8));FlatUi.sectionHeading(t);if(primaryRoute(page))semantic(t,"h2:"+getString(id),null);body.addView(t);
    }
    private void row(LinearLayout parent,int title,CharSequence detail,View.OnClickListener action){
        compactDiagnosticRow(parent,getString(title),detail,null,action).setTag("r04:action:"+title);
    }
    private void heading(int id) {
        TextView t = text(getString(id), primaryRoute(page)?(UiLayoutPolicy.useRail(getResources().getConfiguration().screenWidthDp)?29:27):(diagnosticRoute(page)||page==SCOPE||page==HELP||page==ABOUT||page==PRIVACY?26:DesignTokens.HERO_SP)); t.setTypeface(t.getTypeface(), android.graphics.Typeface.BOLD);
        t.setAccessibilityHeading(true);if(primaryRoute(page)||page==PACKAGE_DETAIL)semantic(t,"h1:"+getString(id),null); body.addView(t);
    }
    private LinearLayout card(CharSequence title, CharSequence description) {
        MaterialCardView card = new MaterialCardView(this); FlatUi.section(card);
        LinearLayout inner = new LinearLayout(this); inner.setOrientation(LinearLayout.VERTICAL);
        inner.setPadding(dp(DesignTokens.PANEL_PADDING), dp(DesignTokens.PANEL_PADDING), dp(DesignTokens.PANEL_PADDING), dp(DesignTokens.PANEL_PADDING));
        TextView titleView = text(title, DesignTokens.SECTION_SP);
        FlatUi.sectionHeading(titleView);
        inner.addView(titleView);
        TextView detail = text(description, DesignTokens.DETAIL_SP); detail.setPadding(0, dp(8), 0, 0); inner.addView(detail);
        card.addView(inner);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = dp(DesignTokens.SPACE); body.addView(card, lp);
        return inner;
    }
    private MaterialButton button(LinearLayout parent, int label, View.OnClickListener click) {
        MaterialButton b = new MaterialButton(this); b.setText(label); b.setMinHeight(dp(48));
        FlatUi.button(b);
        b.setTag("r04:action:"+label);
        b.setOnClickListener(click); parent.addView(b, new ViewGroup.LayoutParams(-1, -2));
        return b;
    }
    private void toast(int message) { Toast.makeText(this, message, Toast.LENGTH_LONG).show(); }
    private void toast(String message) { Toast.makeText(this, message, Toast.LENGTH_LONG).show(); }
    private String connection(UiEnvironment.Port s) {
        switch (snapshot.connection) {
            case LOADING: return getString(R.string.ui_loading_framework);
            case UNSUPPORTED: return getString(R.string.status_unsupported, snapshot.apiVersion);
            case CONNECTED:
                return getString(R.string.status_connected,
                        snapshot.frameworkName == null ? "LSPosed" : snapshot.frameworkName,
                        snapshot.frameworkVersion == null ? "?" : snapshot.frameworkVersion,
                        snapshot.apiVersion);
            case UNAVAILABLE: return getString(R.string.ui_framework_read_failed);
            default: return getString(R.string.status_disconnected);
        }
    }
    private Set<String> scopedPackages(UiEnvironment.Port s) {
        return ready(s) ? snapshot.scope : null;
    }
    private TweakEngine.Entry<HookContext> selectedEntry() {
        TweakSpec verified = HookDetailRoute.hook(environment.all(), selectedHookId);
        return verified == null ? null : entryForId(verified.id);
    }

    /** Framework-observable configuration only; never assert that a hook ran. */
    private TweakCompatibility.State eligibility(TweakSpec spec, UiEnvironment.Port s) {
        return snapshot.eligibility(spec);
    }
    private String statusText(TweakCompatibility.State state) {
        if (snapshot.connection == FrameworkSnapshot.Connection.LOADING)
            return getString(R.string.ui_loading_framework);
        switch (state) {
            case FRAMEWORK_UNAVAILABLE: return getString(R.string.ui_framework_unavailable);
            case SCOPE_UNKNOWN: return getString(R.string.ui_scope_unknown);
            case OUT_OF_SCOPE: return getString(R.string.ui_scope_needed);
            case QUARANTINED: return getString(R.string.ui_safety_locked);
            case DISABLED: return getString(R.string.ui_disabled);
            case VERSION_UNVERIFIED: return getString(R.string.ui_version_unverified);
            case VERSION_UNSUPPORTED: return getString(R.string.ui_version_unsupported);
            case ELIGIBLE: return getString(R.string.ui_eligible);
            default: return getString(R.string.ui_unknown);
        }
    }
    private LinearLayout horizontal() {
        LinearLayout line = new LinearLayout(this);
        line.setOrientation(LinearLayout.HORIZONTAL);
        line.setGravity(android.view.Gravity.CENTER_VERTICAL);
        return line;
    }
    private String appIdentity(String pkg){return appIdentity(pkg,icons.load(pkg));}
    private String appIdentity(String pkg,AppIconProvider.Entry app){
        return (app.label.equals(pkg)?pkg:app.label+" · "+pkg)+" · "+getString(app.availability==AppIconProvider.Availability.NOT_INSTALLED?R.string.r02_not_installed:app.availability==AppIconProvider.Availability.UNKNOWN?R.string.r02_unknown:R.string.r02_installed);
    }
    private ImageView hostIcon(String pkg){return hostIcon(icons.load(pkg));}
    private ImageView hostIcon(AppIconProvider.Entry entry){
        ImageView icon=new ImageView(this);icon.setImageDrawable(entry.drawable);
        icon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);icon.setContentDescription(null);
        LinearLayout.LayoutParams size=new LinearLayout.LayoutParams(dp(44),dp(44));size.setMarginEnd(dp(14));icon.setLayoutParams(size);return icon;
    }
    private void showApp(TweakEngine.Entry<HookContext> entry){
        if(entry==null||entryForId(entry.spec.id)==null)return;
        if(page==APP_DETAIL&&entry.spec.id.equals(selectedHookId))return;
        backRoutes.removeMatching(b->b.getInt("route")==APP_DETAIL&&entry.spec.id.equals(routeId(b)));
        pushOrigin();detailReturnPage=page==GROUP_DETAIL?GROUP_DETAIL:page==PACKAGE_DETAIL?PACKAGE_DETAIL:page==HOME?HOME:page==HEALTH_REPORT?HEALTH_REPORT:page==APPS?APPS:MODULES;
        selectedHookId = entry.spec.id;
        returning=true;try{goTo(APP_DETAIL,true);}finally{returning=false;}
    }
    private void openModule(UnifiedCatalog.Module module){
        if(module==null||unifiedCatalog.target(UnifiedCatalog.Kind.MODULE,module.descriptor.id)==null)return;
        rememberCatalog();startActivity(com.mikeyphw.hooklab.packs.PackManagerActivity.workspaceIntent(this,module.descriptor.id));
    }
    private void openCatalogGroup(HookGroupCatalog.Group group){if(group!=null)openModule(unifiedCatalog.group(group.id));}
    private void openCatalogApp(String pkg){
        UnifiedCatalog.Target route=unifiedCatalog.target(UnifiedCatalog.Kind.APP,pkg);if(route==null)return;
        if(page==PACKAGE_DETAIL&&route.id.equals(selectedAppPackage))return;
        backRoutes.removeMatching(b->b.getInt("route")==PACKAGE_DETAIL&&route.id.equals(routeId(b)));
        pushOrigin();selectedAppPackage=route.id;returning=true;try{goTo(PACKAGE_DETAIL,true);}finally{returning=false;}
    }
    private void packageDetail(){
        heading(R.string.r02_app_hooks);String pkg=selectedAppPackage;
        List<TweakSpec> members=CatalogRoutes.members(environment.all(),pkg);
        if(members.isEmpty()){body.addView(text(getString(R.string.ui_catalog_empty),16));return;}
        LinearLayout summary=card(icons.load(pkg).label,appIdentity(pkg));summary.addView(hostIcon(pkg));
        UiEnvironment.Port expected=service();Boolean approved=snapshot.ready()?snapshot.inScope(pkg):null;
        summary.addView(text(getString(approved==null?R.string.ui_scope_unknown:approved?R.string.ui_scope_approved:R.string.ui_scope_needed),14));
        if(ready(expected)&&approved!=null)button(summary,approved?R.string.scope_remove:R.string.scope_add,v->{if(approved)removeScope(expected,pkg);else requestScope(expected,pkg);}).setEnabled(!stateStore.pendingScope(pkg));
        if(stateStore.pendingScope(pkg))summary.addView(WorkspaceUi.notice(this,getString(R.string.ui_saving)));
        for(UnifiedCatalog.Module module:unifiedCatalog.ownersOfApp(pkg))compactDiagnosticRow(summary,module.descriptor.title,getString(R.string.uxm_module_workspace),pkg,v->openModule(module));
        for(TweakSpec spec:members){TweakEngine.Entry<HookContext> entry=entryForId(spec.id);if(entry!=null)catalogCard(body,entry);}
    }
    private void apps() {
        hooksCatalog();
    }



    private HookGroupCatalog.Group selectedGroup() {
        return HookDetailRoute.group(HookGroupCatalog.groups(environment.all()), selectedGroupId);
    }
    private void showGroup(HookGroupCatalog.Group group){openCatalogGroup(group);}
    private void appDetail() {
        TweakEngine.Entry<HookContext> entry = selectedEntry();
        if (entry == null) { goTo(MODULES); return; }
        TweakSpec spec = entry.spec;
        UiEnvironment.Port s = service();
        heading(R.string.ui_app_configuration);
        LinearLayout tweakCard = card(getString(R.string.ui_tweak_setting),getString(R.string.ui_status_caution));
        MaterialSwitch sw=WorkspaceUi.preference(this,getString(R.string.ui_enable_tweak));
        sw.setText(R.string.ui_enable_tweak);sw.setContentDescription(null);sw.setSingleLine(false);sw.setTag("uxm02:preference:"+spec.id);
        WorkspaceHookState preference=WorkspaceHookState.project(spec,snapshot,stateStore.pendingPreference(spec.id),ready(s));
        WorkspaceUi.bindPreference(sw,preference,wanted->saveTweak(s,spec.id,wanted));
        tweakCard.addView(sw,new ViewGroup.LayoutParams(-1,-2));
        TextView preferenceStatus=text(WorkspaceUi.preferenceStatus(this,preference),14);
        preferenceStatus.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);tweakCard.addView(preferenceStatus);
        if(Boolean.TRUE.equals(preference.locked))tweakCard.addView(WorkspaceUi.notice(this,getString(R.string.ui_safety_locked)));

        LinearLayout overview = card(entry.title, entry.description);
        LinearLayout iconLine = horizontal();
        iconLine.addView(hostIcon(spec.packageName));
        iconLine.addView(text(appIdentity(spec.packageName), 14),
                new LinearLayout.LayoutParams(0, -2, 1));
        overview.addView(iconLine);
        overview.addView(text(getString(R.string.ui_current_status) + ": " +
                statusText(eligibility(spec, s)), 16));
        overview.addView(text(getString(R.string.ui_status_caution), 14));
        button(overview,R.string.dx03_view_health,v->openHookHealth(spec));
        HookGroupCatalog.Group owningGroup = HookDetailRoute.groupForHook(
                HookGroupCatalog.groups(environment.all()), spec.id);
        if (owningGroup != null) {
            compactDiagnosticRow(overview,groupName(owningGroup),getString(R.string.r02_group_context),null,v->showGroup(owningGroup));
        }
        UnifiedCatalog.Module module=unifiedCatalog.owner(spec.id);
        if(module!=null){button(overview,R.string.mod03_module_details,v->startActivity(com.mikeyphw.hooklab.packs.PackManagerActivity.workspaceIntent(this,module.descriptor.id)));
            button(overview,R.string.uxm02_runtime_evidence,v->startActivity(com.mikeyphw.hooklab.packs.PackManagerActivity.activityIntent(this,module.descriptor.id)));
            if(com.mikeyphw.hooklab.sdk.ModuleConfig.configured(module.descriptor.id))button(overview,R.string.uxm03_edit_override,v->startActivity(com.mikeyphw.hooklab.packs.PackManagerActivity.appProfileIntent(this,module.descriptor.id)));}
        FrameworkSnapshot.Flag observedFlag = snapshot.flag(spec.id);
        String versionText = observedFlag == null || observedFlag.installedVersion == null
                ? getString(R.string.ui05_version_unknown)
                : Long.toString(observedFlag.installedVersion);
        LinearLayout safety = card(getString(R.string.ui05_hook_evidence),getString(R.string.ui05_version_observed,versionText)+" · "+getString(preference.compatibility==WorkspaceHookState.Compatibility.UNKNOWN?R.string.mod03_unknown:preference.compatibility==WorkspaceHookState.Compatibility.COMPATIBLE?R.string.mod03_compatible:R.string.mod03_incompatible));
        if (observedFlag == null || observedFlag.locked == null || !ready(s)) {
            safety.addView(text(getString(R.string.ui05_safety_unknown), 14));
        } else {
            boolean lock = observedFlag.locked;
            safety.addView(text(getString(lock ? R.string.ui_safety_locked :
                    R.string.diagnostics_unlocked), 14));
            button(safety, lock ? R.string.diagnostics_reset_quarantine :
                    R.string.diagnostics_enable_lock,
                    v -> confirmSafetyLock(s, spec.id, !lock))
                    .setEnabled(!stateStore.pendingPreference("lock:" + spec.id));
        }


        Set<String> scope = scopedPackages(s);
        boolean scoped = scope != null && scope.contains(spec.packageName);
        LinearLayout scopeCard = card(getString(R.string.scope),
                scope == null ? getString(R.string.ui_scope_unknown) :
                scoped ? getString(R.string.ui_scope_approved) : getString(R.string.ui_scope_needed));
        if (ready(s) && scope != null) {
            button(scopeCard, scoped ? R.string.scope_remove : R.string.scope_add,
                    v -> { if (scoped) removeScope(s, spec.packageName);
                           else requestScope(s, spec.packageName); })
                    .setEnabled(!stateStore.pendingScope(spec.packageName));
            if(stateStore.pendingScope(spec.packageName)) {
                TextView pending=text(getString(R.string.ui_saving),14);
                pending.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
                scopeCard.addView(pending);
            }
        }

        if (MccIds.DIAMOND_MANUAL.equals(spec.id)) {
            button(tweakCard, R.string.mcc_open_control, v ->
                    startActivity(new Intent(this, MccControlActivity.class)));
            tweakCard.addView(text(getString(R.string.mcc_version_warning), 14));
        } else {
            tweakCard.addView(text(getString(R.string.tweak_version,
                    spec.packageName, spec.minVersion, spec.maxVersion), 14));
        }
        LinearLayout next = card(getString(R.string.ui_next_steps),
                getString(R.string.ui_restart_target));
        next.addView(text(getString(R.string.ui_host_log_note), 14));
        button(next,R.string.dx03_inspect,v->{diagnosticState.filter=new DiagnosticTimeline.Filter();diagnosticState.filter.hookId=spec.id;diagnosticState.groupId="";diagnosticState.pageIndex=0;diagnosticState.scroll[0]=0;goTo(DIAGNOSTICS);});
        LinearLayout technical=card(getString(R.string.uxm02_technical),null);
        TextView details=text(getString(R.string.ui05_hook_identity,spec.id,spec.packageName)+"\n"+getString(R.string.ui05_main_process_only)+"\n"+getString(R.string.ui_host_log_note),14);
        details.setVisibility(View.GONE);button(technical,R.string.uxm02_technical,v->details.setVisibility(details.getVisibility()==View.VISIBLE?View.GONE:View.VISIBLE));technical.addView(details);
    }

    private void home() {
        body.addView(muted(getString(R.string.uxm_manager_overview),12));
        heading(R.string.home);
        body.addView(muted(getString(R.string.r03_home_intro),14));
        // UI-06: truthful projection of the framework snapshot and DX-01 imports.
        // No read or write path here can install, toggle, scope or start hooks.
        HomeDashboardModel.Summary summary = HomeDashboardModel.project(
                environment.all(), HookGroupCatalog.groups(environment.all()),
                snapshot, diagnosticsStore());
        LinearLayout framework=card(getString(R.string.ui06_readiness),connection(service()));
        TextView connectionBadge=muted(getString(snapshot.ready()?R.string.r03_connected:R.string.r03_unconfirmed),14);
        connectionBadge.setTextColor(snapshot.ready()?MaterialColors.getColor(connectionBadge,androidx.appcompat.R.attr.colorPrimary):getColor(fixedUxmPalette?R.color.uxm_warn:R.color.hooklab_warning));
        connectionBadge.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        framework.addView(connectionBadge);
        framework.addView(muted(getString(R.string.ui06_not_runtime),14));
        if (!ready(service()))framework.addView(muted(getString(R.string.ui_framework_help),14));
        row(framework,R.string.r03_scope,getString(R.string.ui06_scoped,
                summary.scopedPackageCount<0?getString(R.string.ui_unknown):Integer.toString(summary.scopedPackageCount)),v->goTo(SCOPE));
        LinearLayout metrics=new LinearLayout(this);
        int width=Math.max(0,contentWidthDp()-2*UiLayoutPolicy.contentInsetDp(getResources().getConfiguration().screenWidthDp));
        boolean columns=DesignTokens.columns(width,getResources().getConfiguration().fontScale)==3;
        metrics.setOrientation(columns?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        body.addView(metrics,new LinearLayout.LayoutParams(-1,-2));
        metric(metrics,summary.groupCount,R.string.r03_groups,columns);
        metric(metrics,summary.hookCount,R.string.r03_hooks,columns);
        metric(metrics,summary.packageCount,R.string.r03_apps,columns);
        LinearLayout readiness=card(getString(R.string.ui06_overview),getString(R.string.ui06_readiness_counts,
                summary.eligibleConfigurations,summary.problems,summary.disabled,summary.unknown));
        readiness.addView(muted(getString(R.string.ui06_counts,summary.hookCount,summary.groupCount,summary.packageCount),12));
        if (!summary.attentionHookIds.isEmpty()) {
            LinearLayout issue=card(getString(R.string.ui06_needs_attention),getString(R.string.r03_attention_summary,summary.problems));
            for(UnifiedCatalog.Module module:unifiedCatalog.modules()){
                UnifiedCatalog.State state=UnifiedCatalog.state(module,snapshot,updateFor(module));
                if(state.attention==0)continue;
                String detail=getString(R.string.uxm_module_attention_count,state.attention);
                View item=compactDiagnosticRow(issue,module.descriptor.title,detail,null,v->openModule(module));
                String action="module:"+module.descriptor.id;semantic(item,action,action);
            }
        } else if (summary.unknown > 0) {
            card(getString(R.string.ui06_unknown_title), getString(R.string.ui06_unknown_detail));
        }
        LinearLayout shortcuts = card(getString(R.string.ui06_quick_actions),
                getString(R.string.ui06_quick_help));
        row(shortcuts,R.string.ui06_browse_hooks,getString(R.string.ui_catalog_intro),v->goTo(MODULES));
        row(shortcuts,R.string.ui06_open_diagnostics,getString(R.string.ui07_help_logs_title),v->goTo(diagnosticTab));
        View diagnosticsAction=shortcuts.getChildAt(shortcuts.getChildCount()-1);diagnosticsAction.setId(R.id.hooklab_home_diagnostics);semantic(diagnosticsAction,"diagnostics","diagnostics");
        row(shortcuts,R.string.uxm_repository,getString(R.string.uxm_repository_intro),v->startActivity(new Intent(this,com.mikeyphw.hooklab.packs.RepositoryActivity.class)));
        semantic(shortcuts.getChildAt(shortcuts.getChildCount()-1),"repository","repository");
        if (summary.latestImported == null) {
            card(getString(R.string.ui06_recent), getString(R.string.ui06_no_imports));
        } else {
            com.mikeyphw.hooklab.diagnostics.DiagnosticTimeline.Event event = summary.latestImported;
            String when = event.timestamp.isEmpty() ? getString(R.string.dx01_clock_unknown) : event.timestamp;
            LinearLayout recent = card(getString(R.string.ui06_recent),
                    getString(R.string.ui06_recent_format, event.source, event.code, event.correlation, when));
            recent.addView(text(getString(R.string.ui06_import_warning), 14));
            recent.addView(text(getString(R.string.ui06_import_retention,
                    summary.importedCount, summary.evictedCount), 14));
            row(recent,R.string.r01_event_inspector,event.code,v->showDiagnosticDetail(event.id()));
        }
        // DX-02 capture exists under Diagnostics; Home quick actions remain navigation-only.
    }
    private void metric(LinearLayout parent,int value,int label,boolean columns){
        MaterialCardView surface=new MaterialCardView(this);FlatUi.section(surface);
        LinearLayout content=new LinearLayout(this);content.setOrientation(LinearLayout.VERTICAL);content.setPadding(dp(12),dp(12),dp(12),dp(12));
        content.addView(text(Integer.toString(value),26));content.addView(muted(getString(label),12));surface.addView(content);
        LinearLayout.LayoutParams lp=columns?new LinearLayout.LayoutParams(0,-2,1):new LinearLayout.LayoutParams(-1,-2);
        lp.topMargin=dp(8);if(columns&&parent.getChildCount()>0)lp.setMarginStart(dp(8));parent.addView(surface,lp);
    }
    private void saveTweak(UiEnvironment.Port s, String id, boolean enabled) {
        if (!ready(s) || stateStore.pendingPreference(id)) return;
        stateStore.writeTweak(s, id, enabled, success -> {

            toast(success ? R.string.tweak_saved : R.string.tweak_failed);
        });
    }
    private void requestScope(UiEnvironment.Port s, String pkg) {
        if (!ready(s) || !environment.knowsPackage(pkg) || stateStore.pendingScope(pkg)) return;
        stateStore.requestScope(s, pkg, confirmed -> {

            toast(confirmed ? R.string.scope_added : R.string.ui_scope_request_unconfirmed);
        });
    }
    private void removeScope(UiEnvironment.Port s, String pkg) {
        if (!ready(s) || !environment.knowsPackage(pkg) || stateStore.pendingScope(pkg)) return;
        new androidx.appcompat.app.AlertDialog.Builder(this)
                .setTitle(R.string.scope_remove).setMessage(pkg)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(android.R.string.ok, (dialog, which) -> {
                    if (!ready(s) || stateStore.pendingScope(pkg)) return;
                    stateStore.removeScope(s, pkg, requested -> {

                        toast(requested ? R.string.scope_removed : R.string.ui_scope_request_unconfirmed);
                    });
                }).show();
    }
    private String scopeRowStatus(Ui07ScopeModel.State state){
        switch(state){
            case APPROVED:return getString(R.string.ui_scope_approved);
            case NEEDS_APPROVAL:return getString(R.string.ui_scope_needed);
            case PENDING:return getString(R.string.ui_saving);
            case FRAMEWORK_UNAVAILABLE:return getString(R.string.scope_unavailable);
            default:return getString(R.string.ui_scope_unknown);
        }
    }
    /** UI-07 uses only the immutable framework snapshot; never infer missing scope. */
    private void scopePage() {
        heading(R.string.r03_scope);
        UiEnvironment.Port expected=service();
        Ui07ScopeModel.Listing listing=Ui07ScopeModel.project(environment.all(),
                ready(expected),scopedPackages(expected),stateStore.pendingScope());
        LinearLayout summary=card(getString(R.string.ui07_scope_heading),
                getString(R.string.ui07_scope_summary,
                listing.targets.size(),listing.reviewedApproved<0?getString(R.string.ui_unknown):
                    Integer.toString(listing.reviewedApproved)));
        summary.addView(text(getString(R.string.ui07_scope_warning),14));
        if(listing.otherApproved>0)
            summary.addView(text(getString(R.string.ui07_scope_other,listing.otherApproved),14));
        if(!ready(expected) || listing.reviewedApproved<0){
            summary.addView(text(getString(R.string.ui07_scope_connection_help),14));
            button(summary,R.string.ui07_open_help,v -> openHelp());
        }
        for(Ui07ScopeModel.Row row:listing.targets){
            LinearLayout target=catalogSurface(body);
            compactDiagnosticRow(target,appIdentity(row.packageName),scopeRowStatus(row.state),row.packageName,v->openCatalogApp(row.packageName)).setTag("uxm05:scope:"+row.packageName);
            if(row.canRequest()){
                button(target,R.string.scope_add,v -> requestScope(expected,row.packageName)).setTag("uxm05:scope-request:"+row.packageName);
            } else if(row.canRemove()){
                // The existing removeScope() confirmation is never bypassed.
                button(target,R.string.scope_remove,v -> removeScope(expected,row.packageName)).setTag("uxm05:scope-remove:"+row.packageName);
            }
            if(row.state==Ui07ScopeModel.State.PENDING)
                target.addView(text(getString(R.string.ui_saving),14));
        }
        LinearLayout next=card(getString(R.string.ui07_next_steps),
                getString(R.string.ui_restart_target));
        button(next,R.string.ui07_open_hooks,v -> goTo(MODULES));
        button(next,R.string.ui07_open_help,v -> openHelp());
    }
    /** Framework-truth diagnostics. Per-process events live only in Xposed logs. */
    /** DX-03: immutable framework truth plus sanitized imported evidence only. */
    private String healthAxis(HookHealthModel.Axis value) {
        switch(value){
            case OK: return getString(R.string.dx03_axis_ok);
            case PROBLEM: return getString(R.string.dx03_axis_problem);
            case OPTED_OUT: return getString(R.string.dx03_axis_opted_out);
            default: return getString(R.string.ui_unknown);
        }
    }
    private String healthAdvice(HookHealthModel.Advice value) {
        switch(value){
            case CONNECT_FRAMEWORK: return getString(R.string.dx03_advice_framework);
            case REVIEW_SCOPE: return getString(R.string.dx03_advice_scope);
            case INSPECT_SAFETY_LOCK: return getString(R.string.dx03_advice_safety);
            case ENABLE_OPT_IN: return getString(R.string.dx03_advice_optin);
            case VERIFY_TARGET_VERSION: return getString(R.string.dx03_advice_version);
            case IMPORT_EVIDENCE: return getString(R.string.dx03_advice_import);
            case INSPECT_REPORTED_ERRORS: return getString(R.string.dx03_advice_errors);
            default: return getString(R.string.dx03_advice_review);
        }
    }
    private String healthGap(String value) {
        switch(value){
            case "NO_IMPORTED_SOURCE": return getString(R.string.dx03_gap_no_source);
            case "NO_EXACT_HOOK_ASSOCIATION": return getString(R.string.dx03_gap_unattributed);
            case "EVIDENCE_RETAINED_WITH_EVICTIONS": return getString(R.string.dx03_gap_evictions);
            default: return getString(R.string.dx03_gap_imported);
        }
    }
    private void openHookHealth(TweakSpec spec){
        if(spec==null||entryForId(spec.id)==null)return;
        if(page==HEALTH_REPORT&&spec.id.equals(healthFocusHookId)||rewindTo(HEALTH_REPORT,spec.id))return;
        pushOrigin();healthFocusHookId=spec.id;healthReturnPage=page==APP_DETAIL?APP_DETAIL:HEALTH;
        returning=true;try{goTo(HEALTH_REPORT,true);}finally{returning=false;}
    }
    private void hookHealthPanel(){
        body.addView(text(getString(R.string.dx03_truth),14));
        DiagnosticTimeline.Selection selection=diagnosticsStore().select(null);
        int globalUnknown=0;for(DiagnosticTimeline.Event event:selection.events)if("ERROR".equals(event.severity)&&event.hookId.isEmpty())globalUnknown++;
        body.addView(text(getString(R.string.dx03_global_unattributed,globalUnknown,selection.total,selection.dropped),13));
        for(TweakEngine.Entry<HookContext> entry:environment.entries()){
            HookHealthModel.Report report=HookHealthModel.projectSelection(entry.spec,snapshot,selection);
            compactDiagnosticRow(body,entry.title,appIdentity(entry.spec.packageName)+" · "+statusText(report.eligibility)+" · "+getString(R.string.r01_health_counts,report.matchingImports,report.reportedErrors),entry.spec.packageName,v->openHookHealth(entry.spec)).setTag("uxm05:health:"+entry.spec.id);
        }
    }
    private void healthReportPage(){
        heading(R.string.dx03_title);TweakEngine.Entry<HookContext> entry=entryForId(healthFocusHookId);
        if(entry==null){body.addView(text(getString(R.string.dx03_invalid_selection),14));return;}
        TweakSpec spec=entry.spec;HookHealthModel.Report report=HookHealthModel.project(spec,snapshot,diagnosticsStore());
        LinearLayout details=card(entry.title,getString(R.string.dx03_truth));
        LinearLayout identity=horizontal();identity.addView(hostIcon(spec.packageName));identity.addView(text(appIdentity(spec.packageName),14),new LinearLayout.LayoutParams(0,-2,1));details.addView(identity);
        details.addView(text(getString(R.string.dx03_dimensions,healthAxis(report.framework),healthAxis(report.scope),healthAxis(report.optIn),healthAxis(report.quarantine),healthAxis(report.version),statusText(report.eligibility)),14));
        details.addView(text(getString(R.string.dx03_source_summary,report.matchingImports,report.reportedErrors,report.reportedWarnings,report.sourceSummary.isEmpty()?getString(R.string.dx03_none):report.sourceSummary,healthGap(report.collectorGap),report.retainedDropped),14));
        details.addView(text(getString(R.string.dx03_advice,healthAdvice(report.advice)),14));
        for(DiagnosticTimeline.Event event:report.recent)compactDiagnosticRow(details,event.code,getString(R.string.dx03_event_source,event.code,event.source,event.fileSha256,event.lineNumber),null,v->showDiagnosticDetail(event.id()));
        button(details,R.string.dx03_open_setup,v->showApp(entry));
        button(details,R.string.dx03_inspect,v->{diagnosticState.filter=new DiagnosticTimeline.Filter();diagnosticState.filter.hookId=spec.id;diagnosticState.groupId="";diagnosticState.pageIndex=0;diagnosticState.scroll[0]=0;goTo(DIAGNOSTICS);});
        button(details,R.string.dx03_capture,v->goTo(CAPTURE));
        button(details,R.string.dx03_copy,v->previewHealthReport(report,false));
        button(details,R.string.r01_export_health,v->previewHealthReport(report,true));
        UiEnvironment.Port port=service();FrameworkSnapshot.Flag flag=snapshot.flag(spec.id);
        if(ready(port)&&flag!=null&&flag.enabled!=null&&flag.locked!=null){
            boolean lock=!flag.locked;button(details,lock?R.string.diagnostics_enable_lock:R.string.diagnostics_reset_quarantine,v->confirmSafetyLock(port,spec.id,lock)).setEnabled(!stateStore.pendingPreference("lock:"+spec.id));
        }else details.addView(text(getString(R.string.diagnostics_unavailable),14));
        details.addView(text(getString(R.string.diagnostics_note),14));
    }
    private void previewHealthReport(HookHealthModel.Report report,boolean export){
        if(diagnosticState.pickerPending()){toast(R.string.r01_picker_pending);return;}
        final String redacted=HookHealthModel.redactedJson(report);
        new com.google.android.material.dialog.MaterialAlertDialogBuilder(this)
            .setTitle(R.string.r01_redaction_preview).setMessage(redacted)
            .setNegativeButton(android.R.string.cancel,null).setPositiveButton(export?R.string.r01_export:R.string.r01_copy,(d,w)->{
                if(!export){copyDiagnosticText(redacted);return;}
                if(diagnosticState.pickerPending())return;
                diagnosticState.pendingHealthExport=report;
                try{diagnosticExportLauncher.launch("hooklab-health-redacted.zip");}
                catch(RuntimeException failed){diagnosticState.pendingHealthExport=null;toast(R.string.dx01_export_failed);}
            }).show();
    }
    private void diagnosticsPage(){diagnosticHeader(DIAGNOSTICS);diagnosticsTimelinePage();}
    private void healthPage(){diagnosticHeader(HEALTH);hookHealthPanel();}

    private void confirmSafetyLock(UiEnvironment.Port s, String id, boolean locked) {
        if (!ready(s) || stateStore.pendingPreference("lock:" + id)) return;
        new androidx.appcompat.app.AlertDialog.Builder(this)
                .setTitle(locked ? R.string.diagnostics_enable_lock : R.string.diagnostics_reset_quarantine)
                .setMessage(locked ? R.string.diagnostics_lock_confirm : R.string.diagnostics_reset_confirm)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(android.R.string.ok, (dialog, which) -> {
                    if (!ready(s) || stateStore.pendingPreference("lock:" + id)) return;
                    stateStore.writeSafetyLock(s, id, locked, success -> {

                        toast(success ? R.string.diagnostics_reset_success : R.string.diagnostics_reset_failed);
                    });
                }).show();
    }

    private void verboseLogging() {
        LinearLayout panel = card(getString(R.string.verbose_lsposed_heading),
                getString(R.string.ui_logging_summary));
        MaterialSwitch sw = new MaterialSwitch(this);
        boolean available = ready(service()) && snapshot.verboseLogging != null
                && !stateStore.pendingPreference("verbose");
        sw.setText(R.string.verbose_lsposed_logs);
        sw.setSingleLine(false);
        sw.setMinimumHeight(dp(DesignTokens.ROW_DP));
        sw.setChecked(Boolean.TRUE.equals(snapshot.verboseLogging));
        sw.setEnabled(available);
        sw.setOnCheckedChangeListener((view, wanted) -> {
            sw.setOnCheckedChangeListener(null);
            sw.setChecked(Boolean.TRUE.equals(snapshot.verboseLogging));
            sw.setEnabled(false);
            writeVerboseLogging(service(), wanted);
        });
        panel.addView(sw, new ViewGroup.LayoutParams(-1, -2));
        panel.addView(text(getString(R.string.verbose_lsposed_description), 14));
        if (!available) panel.addView(text(getString(stateStore.pendingPreference("verbose")
                ? R.string.ui_saving : R.string.settings_unavailable), 14));
    }
    private void writeVerboseLogging(UiEnvironment.Port expected, boolean value) {
        if (!ready(expected) || stateStore.pendingPreference("verbose")) return;
        stateStore.writeVerbose(expected, value, success -> {

            toast(success ? R.string.verbose_lsposed_saved : R.string.tweak_failed);
        });
    }
    /** UI-07: installed-package and signer identity, not compile-time claims. */
    private void aboutPage(){
        heading(R.string.about);
        String version=getString(R.string.ui07_identity_unavailable);
        String signer=getString(R.string.ui07_identity_unavailable);
        try{
            android.content.pm.PackageInfo info=getPackageManager().getPackageInfo(
                    getPackageName(),android.content.pm.PackageManager.GET_SIGNING_CERTIFICATES);
            version=Ui07Identity.versionDisplay(info.versionName,info.getLongVersionCode());
            if(info.signingInfo!=null){
                android.content.pm.Signature[] certificates=info.signingInfo.getApkContentsSigners();
                if(certificates!=null && certificates.length==1){
                    String digest=Ui07Identity.signerFingerprint(certificates[0].toByteArray());
                    if(!digest.isEmpty())signer=digest;
                }
            }
        }catch(android.content.pm.PackageManager.NameNotFoundException | RuntimeException error){
            // Missing identity is not reported as verification success.
        }
        LinearLayout identity=card(getString(R.string.ui07_about_identity),
                getString(R.string.ui07_app_identity,getPackageName(),version));
        identity.addView(text(getString(R.string.ui07_signer_fingerprint,signer),14));
        row(identity,R.string.r03_repository,getString(R.string.r03_repository_hint),v->{
            try{startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse("https://github.com/Mikeyphw/MikeysHookLab")));}
            catch(android.content.ActivityNotFoundException | SecurityException unavailable){toast(R.string.r03_repository_unavailable);}
        });
        identity.addView(text(getString(R.string.r03_source,getString(R.string.hooklab_build_source)),14));
        card(getString(R.string.ui07_framework_contract),
                getString(R.string.ui07_framework_help,connection(service())));
        LinearLayout privacy=catalogSurface(body);row(privacy,R.string.r03_privacy,getString(R.string.ui07_privacy_note),v->goTo(PRIVACY));
        LinearLayout next=card(getString(R.string.ui07_next_steps),
                getString(R.string.ui07_about_limitations));
        button(next,R.string.ui07_open_help,v -> openHelp());
        button(next,R.string.ui07_open_diagnostics,v -> goTo(DIAGNOSTICS));
    }
    private void openHelp(){
        helpReturnPage=page==HELP?SETTINGS:page;
        goTo(HELP);
    }
    private void helpPage(){
        heading(R.string.ui07_help_title);
        LinearLayout setup=card(getString(R.string.ui07_help_setup_title),getString(R.string.ui07_help_setup_body));
        row(setup,R.string.ui07_open_hooks,getString(R.string.ui_catalog_intro),v->goTo(MODULES));
        card(getString(R.string.ui07_help_scope_title),getString(R.string.ui07_help_scope_body));
        LinearLayout manual=catalogSurface(body);
        row(manual,R.string.ui07_help_mcc_title,getString(R.string.ui07_help_mcc_body),v->startActivity(new Intent(this,MccControlActivity.class)));
        LinearLayout logs=card(getString(R.string.ui07_help_logs_title),getString(R.string.ui07_help_logs_body));
        row(logs,R.string.ui07_open_diagnostics,getString(R.string.ui06_import_warning),v->goTo(DIAGNOSTICS));
        LinearLayout privacy=catalogSurface(body);row(privacy,R.string.r03_privacy,getString(R.string.ui07_help_privacy_body),v->goTo(PRIVACY));
        LinearLayout actions=card(getString(R.string.ui07_next_steps),getString(R.string.ui07_help_action_warning));
        button(actions,R.string.ui07_open_scope,v -> goTo(SCOPE));
    }
    private void privacyPage(){
        heading(R.string.r03_privacy_heading);
        body.addView(muted(getString(R.string.r03_privacy_intro),14));
        card(getString(R.string.r03_collection),getString(R.string.ui07_privacy_note));
        card(getString(R.string.r03_retention),getString(R.string.r03_retention_detail));
        card(getString(R.string.r03_copy_export),getString(R.string.r03_copy_export_detail));
        card(getString(R.string.r03_framework_logs),getString(R.string.verbose_lsposed_description));
        LinearLayout next=catalogSurface(body);row(next,R.string.ui07_open_diagnostics,getString(R.string.ui07_help_logs_body),v->goTo(DIAGNOSTICS));
    }
    private void settings() {
        heading(R.string.settings);
        body.addView(muted(getString(R.string.r03_settings_intro),14));
        sectionTitle(R.string.appearance);
        LinearLayout appearanceCard=catalogSurface(body);
        int current=appearance.getInt("night",AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM);
        final int[] modes={AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM,AppCompatDelegate.MODE_NIGHT_NO,AppCompatDelegate.MODE_NIGHT_YES,THEME_AMOLED};
        final int[] labels={R.string.system_theme,R.string.light_theme,R.string.dark_theme,R.string.ui_amoled_theme};
        int selected=0;for(int i=0;i<modes.length;i++)if(modes[i]==current)selected=i;
        final int checked=selected;
        row(appearanceCard,R.string.r03_theme,getString(labels[checked]),v->{
            CharSequence[] options=new CharSequence[labels.length];for(int i=0;i<labels.length;i++)options[i]=getString(labels[i]);
            new com.google.android.material.dialog.MaterialAlertDialogBuilder(this).setTitle(R.string.r03_theme)
                .setSingleChoiceItems(options,checked,(dialog,which)->{dialog.dismiss();if(modes[which]!=current){appearance.edit().putInt("night",modes[which]).apply();recreate();}})
                .setNegativeButton(android.R.string.cancel,null).show();
        });
        appearanceCard.addView(text(getString(R.string.ui07_appearance_scope),14));
        if(Build.VERSION.SDK_INT>=31){
            MaterialSwitch dynamic=new MaterialSwitch(this);
            dynamic.setText(R.string.ui_dynamic_colors);
            dynamic.setMinimumHeight(dp(DesignTokens.ROW_DP));
            dynamic.setSingleLine(false);
            dynamic.setChecked(appearance.getBoolean("dynamicColors",true));
            dynamic.setEnabled(current!=THEME_AMOLED);
            dynamic.setOnCheckedChangeListener((view,wanted)->{
                appearance.edit().putBoolean("dynamicColors",wanted).apply();
                recreate();
            });
            appearanceCard.addView(dynamic);
            appearanceCard.addView(text(getString(R.string.ui_dynamic_colors_detail),14));
        }else appearanceCard.addView(text(getString(R.string.r04_dynamic_unavailable),14));
        sectionTitle(R.string.ui07_framework_section);
        LinearLayout framework=card(getString(R.string.ui07_framework_section),
                connection(service())+"\n"+getString(R.string.ui07_framework_warning));
        row(framework,R.string.r03_scope,getString(R.string.ui07_scope_warning),v->goTo(SCOPE));
        row(framework,R.string.ui07_open_hooks,getString(R.string.ui_catalog_intro),v->goTo(MODULES));
        verboseLogging(); // Existing framework-owned preference + verified commit/readback.
        LinearLayout packCard=card(getString(R.string.pack_title),getString(R.string.pack_settings_detail));
        button(packCard,R.string.pack_title,v->startActivity(new Intent(this,com.mikeyphw.hooklab.packs.PackManagerActivity.class)));
        LinearLayout privileged=card(getString(R.string.root01_title),getString(R.string.root01_settings_detail));
        button(privileged,R.string.root01_title,v->startActivity(new Intent(this,com.mikeyphw.hooklab.root.RootCapabilityActivity.class)));
        LinearLayout termux=card(getString(R.string.termux_r05_settings_label),
                getString(R.string.termux_r05_settings_description));
        button(termux,R.string.termux_r05_settings_label,v -> startActivity(
                new Intent(this,com.mikeyphw.hooklab.termux.TermuxBridgeActivity.class)
                    .setAction(com.mikeyphw.hooklab.termux.TermuxCommandPolicy.ACTION_SETTINGS)));
        sectionTitle(R.string.diagnostics);
        LinearLayout logs=catalogSurface(body);row(logs,R.string.r03_privacy,getString(R.string.r03_privacy_intro),v->goTo(PRIVACY));
        sectionTitle(R.string.r03_information);
        LinearLayout support=catalogSurface(body);
        row(support,R.string.about,getString(R.string.r03_repository),v->goTo(ABOUT));
        row(support,R.string.ui07_open_help,getString(R.string.ui07_settings_support),v->openHelp());
    }
    private void updateNavigationVisibility(){
        if(navigation==null)return;
        boolean secondary=!primaryRoute(page);
        boolean rail=navigation instanceof NavigationRailView;
        navigation.setVisibility(UiLayoutPolicy.showNavigation(secondary,rail,imeVisible)?View.VISIBLE:View.GONE);
    }
    private void render() {
        if (body == null) return;
        String focus=renderedPage==page?staticFocusKey():pendingStaticFocus;
        pendingStaticFocus=null;
        if(renderedPage==HOME&&page!=HOME&&reusableHome()){
            detachedHome.clear();
            for(int i=0;i<body.getChildCount();i++)detachedHome.add(body.getChildAt(i));
            View oldFocus=body.findFocus();if(oldFocus!=null)oldFocus.clearFocus();
        }else if(renderedPage==HOME)invalidateHome();
        renderedPage=page;
        int navId=CatalogNavigation.itemForRoute(page);
        if(navId>=0)navigation.getMenu().findItem(navId).setChecked(true);
        boolean secondary = !primaryRoute(page);
        updateNavigationVisibility();
        for(int item:new int[]{MENU_SETTINGS,MENU_SCOPE,MENU_ABOUT,MENU_DIAGNOSTICS,MENU_THEME})toolbar.getMenu().findItem(item).setVisible(!secondary);
        if (secondary) {
            toolbar.setNavigationIcon(R.drawable.ic_nav_back);
            toolbar.setNavigationContentDescription(R.string.ui_back);
        } else {
            toolbar.setNavigationIcon((android.graphics.drawable.Drawable) null);
        }
        switch (page) {
            case MODULES: toolbar.setTitle(R.string.uxm_modules); break;
            case APPS: toolbar.setTitle(R.string.apps); break;
            case DIAGNOSTICS: toolbar.setTitle(R.string.diagnostics); break;
            case CAPTURE: case HEALTH: toolbar.setTitle(R.string.diagnostics); break;
            case HEALTH_REPORT: toolbar.setTitle(R.string.dx03_title);break;
            case EVENT_REPORT: toolbar.setTitle(R.string.r01_event_inspector);break;
            case SETTINGS: toolbar.setTitle(R.string.settings); break;
            case ABOUT: toolbar.setTitle(R.string.about); break;
            case SCOPE: toolbar.setTitle(R.string.r03_scope); break;
            case PRIVACY: toolbar.setTitle(R.string.r03_privacy); break;
            case HELP: toolbar.setTitle(R.string.r03_help_bar); break;
            case GROUP_DETAIL:
                HookGroupCatalog.Group group = selectedGroup();
                toolbar.setTitle(group == null ? R.string.ui_hooks : R.string.r02_group_details);
                break;
            case PACKAGE_DETAIL: toolbar.setTitle(R.string.r02_app_hooks);break;
            case APP_DETAIL:
                TweakEngine.Entry<HookContext> entry = selectedEntry();
                toolbar.setTitle(entry == null ? R.string.apps : R.string.r02_hook_configuration);
                break;
            default: toolbar.setTitle(R.string.app_name);
        }
        captureElapsedStatus=null;captureStatusOwner=null;captureImportAction=null;captureStopAction=null;diagnosticRows=null;diagnosticEventRows=null;diagnosticFilter=null;diagnosticCounts=null;diagnosticEmpty=null;diagnosticPrevious=null;diagnosticNext=null;diagnosticPageLabel=null;diagnosticEventViews.clear();catalogResults=null;catalogSearch=null;catalogHeading=null;clearAppPresentation();body.removeAllViews();
        switch (page) {
            case MODULES: case APPS: apps();requestCatalogUpdates(); break;
            case DIAGNOSTICS: diagnosticsPage(); break;
            case CAPTURE: capturePage(); break;
            case HEALTH: healthPage();break;
            case HEALTH_REPORT: healthReportPage();break;
            case EVENT_REPORT: eventReport();break;
            case SETTINGS: settings(); break;
            case ABOUT: aboutPage(); break;
            case HELP: helpPage(); break;
            case PRIVACY: privacyPage(); break;
            case SCOPE: scopePage(); break;
            case APP_DETAIL: appDetail(); break;
            case PACKAGE_DETAIL: packageDetail();break;
            case GROUP_DETAIL: throw new IllegalStateException("Legacy group route must resolve to module");
            default:
                if(reusableHome()&&!detachedHome.isEmpty()){
                    for(View child:detachedHome)body.addView(child);detachedHome.clear();
                }else{
                    invalidateHome();long revision=diagnosticsStore().revision();
                    home();
                    if(service()==null&&snapshot.equals(FrameworkSnapshot.disconnected()))homeRevision=revision;
                }
                break;
        }
        restoreStaticFocus(focus,page);
    }

}
