package com.mikeyphw.hooklab.ui;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Build;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import com.google.android.material.card.MaterialCardView;
import com.google.android.material.color.DynamicColors;
import com.google.android.material.color.MaterialColors;
import com.mikeyphw.hooklab.R;

/** Native remaining-surface components. No authority to execute a reviewed action. */
public final class RemainingSurfaceUi {
    private RemainingSurfaceUi() { }
    private static int dp(Context c,int value){return Math.round(c.getResources().getDisplayMetrics().density*value);}
    public static void palette(AppCompatActivity activity,SharedPreferences appearance){
        if(appearance.getInt("night",-1)==100)return; // AMOLED is a distinct palette.
        if(Build.VERSION.SDK_INT>=31&&appearance.getBoolean("dynamicColors",true)){
            try{if(DynamicColors.isDynamicColorAvailable()){DynamicColors.applyToActivityIfAvailable(activity);return;}}
            catch(RuntimeException unavailable){/* deterministic bundled fallback */}
        }
        activity.getTheme().applyStyle(R.style.ThemeOverlay_HookLab_Uxm01,true);
    }
    public static void insets(AppCompatActivity activity,View root){
        WindowCompat.setDecorFitsSystemWindows(activity.getWindow(),false);
        activity.getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        ViewCompat.setOnApplyWindowInsetsListener(root,(v,insets)->{
            Insets bars=insets.getInsets(WindowInsetsCompat.Type.systemBars()|WindowInsetsCompat.Type.displayCutout());
            Insets ime=insets.getInsets(WindowInsetsCompat.Type.ime());
            v.setPadding(bars.left,bars.top,bars.right,Math.max(bars.bottom,ime.bottom));
            return WindowInsetsCompat.CONSUMED;
        });
        ViewCompat.requestApplyInsets(root);
    }
    public static LinearLayout content(Context c,LinearLayout root,int maximumDp){
        ScrollView scroll=new ScrollView(c);scroll.setFillViewport(true);
        LinearLayout content=new LinearLayout(c);content.setOrientation(LinearLayout.VERTICAL);
        int gutter=UiLayoutPolicy.contentInsetDp(c.getResources().getConfiguration().screenWidthDp);
        content.setPadding(dp(c,gutter),dp(c,12),dp(c,gutter),dp(c,24));
        scroll.addView(content,new ScrollView.LayoutParams(-1,-2));
        AdaptiveContentFrame centered=new AdaptiveContentFrame(c,maximumDp);
        centered.addView(scroll,new FrameLayout.LayoutParams(-1,-1,android.view.Gravity.CENTER_HORIZONTAL));
        root.addView(centered,new LinearLayout.LayoutParams(-1,0,1));return content;
    }
    public static TextView label(Context c,CharSequence value,int sp,boolean muted){
        TextView text=new TextView(c);text.setText(value);text.setTextSize(sp);
        text.setTextColor(MaterialColors.getColor(text,muted?com.google.android.material.R.attr.colorOnSurfaceVariant:com.google.android.material.R.attr.colorOnSurface));
        text.setSingleLine(false);text.setEllipsize(null);return text;
    }
    public static TextView heading(LinearLayout parent,CharSequence value,int sp){
        TextView title=label(parent.getContext(),value,sp,false);title.setTypeface(title.getTypeface(),android.graphics.Typeface.BOLD);
        FlatUi.sectionHeading(title);parent.addView(title,new LinearLayout.LayoutParams(-1,-2));return title;
    }
    public static LinearLayout panel(LinearLayout parent){
        Context c=parent.getContext();MaterialCardView card=new MaterialCardView(c);FlatUi.section(card);
        LinearLayout content=new LinearLayout(c);content.setOrientation(LinearLayout.VERTICAL);
        int p=dp(c,DesignTokens.PANEL_PADDING);content.setPadding(p,p,p,p);card.addView(content,new FrameLayout.LayoutParams(-1,-2));
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.topMargin=dp(c,DesignTokens.SPACE);parent.addView(card,lp);return content;
    }
    public static void field(TextView label,View field){
        if(field.getId()==View.NO_ID)field.setId(View.generateViewId());label.setLabelFor(field.getId());
        field.setMinimumHeight(dp(field.getContext(),Ui08QualityPolicy.MIN_TOUCH_DP));
        field.setMinimumWidth(dp(field.getContext(),Ui08QualityPolicy.MIN_TOUCH_DP));
    }
    /** For long provenance/configuration reviews, keep the complete message scrollable
     * without allowing it to consume the independently laid-out action panel. */
    public static View reviewMessage(Context context,CharSequence message){
        ScrollView scroll=new ScrollView(context){
            @Override protected void onMeasure(int widthSpec,int heightSpec){
                int cap=dp(getContext(),UiLayoutPolicy.reviewMessageHeightDp(getResources().getConfiguration().screenHeightDp));
                if(View.MeasureSpec.getMode(heightSpec)!=View.MeasureSpec.UNSPECIFIED)cap=Math.min(cap,View.MeasureSpec.getSize(heightSpec));
                super.onMeasure(widthSpec,View.MeasureSpec.makeMeasureSpec(cap,View.MeasureSpec.AT_MOST));
            }
        };
        TextView text=label(context,message,16,false);text.setPadding(dp(context,24),dp(context,8),dp(context,24),dp(context,12));
        scroll.addView(text,new ScrollView.LayoutParams(-1,-2));return scroll;
    }
    public static AlertDialog review(AlertDialog dialog){
        dialog.show();for(int which:new int[]{AlertDialog.BUTTON_POSITIVE,AlertDialog.BUTTON_NEGATIVE,AlertDialog.BUTTON_NEUTRAL}){
            android.widget.Button action=dialog.getButton(which);if(action!=null){
                action.setMinimumHeight(dp(action.getContext(),Ui08QualityPolicy.MIN_TOUCH_DP));
                action.setMinimumWidth(dp(action.getContext(),Ui08QualityPolicy.MIN_TOUCH_DP));
                action.setSingleLine(false);action.setEllipsize(null);action.setFilterTouchesWhenObscured(true);
            }
        }
        android.content.res.Configuration config=dialog.getContext().getResources().getConfiguration();
        if(UiLayoutPolicy.stackActions(config.screenWidthDp,config.fontScale))stackReviewActions(dialog);
        return dialog;
    }
    /** Retain the actual AlertDialog buttons, listeners, IDs and touch-security
     * flags. A plain vertical panel cannot be re-stacked by ButtonBarLayout's
     * width heuristic during the compact large-font measurement pass. */
    private static final class ReviewActionPanel extends LinearLayout {
        ReviewActionPanel(Context context){super(context);}
        @Override protected void onMeasure(int widthSpec,int heightSpec){
            super.onMeasure(widthSpec,heightSpec);
            // AlertDialogLayout first measures its buttonPanel unconstrained,
            // then reserves the reported minimum before allocating message space.
            if(View.MeasureSpec.getMode(heightSpec)==View.MeasureSpec.UNSPECIFIED
                    &&getMeasuredHeight()!=getMinimumHeight())setMinimumHeight(getMeasuredHeight());
        }
    }
    private static void stackReviewActions(AlertDialog dialog){
        java.util.List<android.widget.Button> actions=new java.util.ArrayList<>();
        for(int which:new int[]{AlertDialog.BUTTON_NEGATIVE,AlertDialog.BUTTON_NEUTRAL,AlertDialog.BUTTON_POSITIVE}){
            android.widget.Button action=dialog.getButton(which);
            if(action!=null&&action.getVisibility()==View.VISIBLE)actions.add(action);
        }
        if(actions.isEmpty()||!(actions.get(0).getParent() instanceof android.view.ViewGroup))return;
        android.view.ViewGroup old=(android.view.ViewGroup)actions.get(0).getParent();
        for(android.widget.Button action:actions)if(action.getParent()!=old)return;
        if(!(old.getParent() instanceof android.view.ViewGroup))return;
        android.view.ViewGroup parent=(android.view.ViewGroup)old.getParent();
        int index=parent.indexOfChild(old);android.view.ViewGroup.LayoutParams params=old.getLayoutParams();
        LinearLayout stacked=new ReviewActionPanel(dialog.getContext());stacked.setOrientation(LinearLayout.VERTICAL);
        stacked.setId(old.getId());stacked.setPadding(old.getPaddingLeft(),old.getPaddingTop(),old.getPaddingRight(),old.getPaddingBottom());
        int minHeight=stacked.getPaddingTop()+stacked.getPaddingBottom();
        for(android.widget.Button action:actions){
            old.removeView(action);action.setHorizontallyScrolling(false);
            stacked.addView(action,new LinearLayout.LayoutParams(-1,-2));
            minHeight+=action.getMinimumHeight();
        }
        stacked.setMinimumHeight(minHeight);
        parent.removeViewAt(index);parent.addView(stacked,index,params);
    }
}
