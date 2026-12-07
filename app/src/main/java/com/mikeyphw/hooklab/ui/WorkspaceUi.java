package com.mikeyphw.hooklab.ui;

import android.content.Context;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;
import com.google.android.material.materialswitch.MaterialSwitch;
import com.google.android.material.color.MaterialColors;
import com.mikeyphw.hooklab.R;
import java.util.function.Consumer;

/** Native shared workspace primitives; the row and the preference are separate targets. */
public final class WorkspaceUi {
    private WorkspaceUi(){}
    public static int dp(Context c,int n){return Math.round(c.getResources().getDisplayMetrics().density*n);}
    public static TextView label(Context context,CharSequence text,int sp,boolean secondary){
        TextView result=new TextView(context);result.setText(text);result.setTextSize(sp);
        result.setTextColor(MaterialColors.getColor(result,secondary?com.google.android.material.R.attr.colorOnSurfaceVariant:com.google.android.material.R.attr.colorOnSurface));return result;
    }
    public static LinearLayout column(Context c){LinearLayout v=new LinearLayout(c);v.setOrientation(LinearLayout.VERTICAL);return v;}
    public static LinearLayout row(Context c,CharSequence title,TextView detail,Runnable open){
        LinearLayout v=column(c);v.setMinimumHeight(dp(c,64));v.setPadding(dp(c,8),dp(c,8),dp(c,8),dp(c,8));
        v.addView(label(c,title,15,false));v.addView(detail);FlatUi.actionRow(v,x->open.run());return v;
    }
    public static LinearLayout header(Context context,android.widget.ImageView icon,LinearLayout summary,boolean compact){
        LinearLayout line=new LinearLayout(context);line.setGravity(android.view.Gravity.CENTER_VERTICAL);line.setPadding(dp(context,16),0,dp(context,16),dp(context,4));
        icon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);int size=dp(context,compact?40:60);
        line.addView(icon,new LinearLayout.LayoutParams(size,size));summary.setPadding(dp(context,12),0,0,0);line.addView(summary,new LinearLayout.LayoutParams(0,-2,1));return line;
    }
    public static com.google.android.material.button.MaterialButton tab(Context c,CharSequence label,boolean selected,Runnable open){
        var button=new com.google.android.material.button.MaterialButton(c);FlatUi.button(button);button.setMinimumHeight(dp(c,50));
        bindTab(button,label,selected);button.setOnClickListener(v->open.run());return button;
    }
    /** Update presentation without replacing the navigation target or its listener. */
    public static void bindTab(com.google.android.material.button.MaterialButton button,CharSequence label,boolean selected){
        if(!label.toString().contentEquals(button.getText()))button.setText(label);
        button.setSelected(selected);
        int fill=MaterialColors.getColor(button,selected?androidx.appcompat.R.attr.colorPrimary:com.google.android.material.R.attr.colorSurfaceContainer);
        int ink=MaterialColors.getColor(button,selected?com.google.android.material.R.attr.colorOnPrimary:com.google.android.material.R.attr.colorOnSurface);
        button.setBackgroundTintList(android.content.res.ColorStateList.valueOf(fill));button.setTextColor(ink);
    }
    public static com.google.android.material.dialog.MaterialAlertDialogBuilder preview(Context c,int title,CharSequence message){
        return new com.google.android.material.dialog.MaterialAlertDialogBuilder(c).setTitle(title).setMessage(message).setNegativeButton(android.R.string.cancel,null);
    }
    public static MaterialSwitch preference(Context c,CharSequence accessibleName){
        MaterialSwitch sw=new MaterialSwitch(c);sw.setMinimumHeight(dp(c,48));sw.setMinimumWidth(dp(c,48));sw.setContentDescription(accessibleName);return sw;
    }
    /** Never present an unknown preference as OFF, or optimistically show a requested value. */
    public static void bindPreference(MaterialSwitch sw, WorkspaceHookState state,Consumer<Boolean> request){
        sw.setOnCheckedChangeListener(null);
        sw.setVisibility(state.enabled==null?View.GONE:View.VISIBLE);
        sw.setChecked(Boolean.TRUE.equals(state.enabled));sw.setEnabled(state.writable);
        if(state.writable)sw.setOnCheckedChangeListener((view,wanted)->{
            sw.setOnCheckedChangeListener(null);sw.setChecked(Boolean.TRUE.equals(state.enabled));sw.setEnabled(false);
            request.accept(wanted);
        });
    }
    public static CharSequence preferenceStatus(Context c,WorkspaceHookState state){
        if(state.pending)return c.getString(R.string.ui_saving);
        if(state.enabled==null)return c.getString(R.string.uxm02_preference_unknown);
        return c.getString(state.enabled?R.string.uxm02_preference_on:R.string.uxm02_preference_off);
    }
    public static TextView notice(Context c,CharSequence message){
        TextView result=label(c,message,13,true);int p=dp(c,12);result.setPadding(p,p,p,p);return result;
    }
}
