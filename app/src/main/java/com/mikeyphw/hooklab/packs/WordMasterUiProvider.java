package com.mikeyphw.hooklab.packs;

import android.content.Context;
import android.view.View;
import android.widget.TextView;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.sdk.ModuleConfig;
import com.mikeyphw.hooklab.ui.WorkspaceUi;
import java.util.List;

/** Typed filter controls with an illustrative, live preview, not execution evidence. */
final class WordMasterUiProvider extends ProfileEditor<ModuleConfig.Document,ModuleConfig.Filter> {
    WordMasterUiProvider(Context context,ModuleConfig.Document original,Save<ModuleConfig.Document> save){super(context,ModuleConfig.Document.class,original,save);}
    @Override protected int overrideLabel(){return R.string.mod03_app_override;}
    @Override protected void renderOptions(ModuleConfig.Filter f){
        android.widget.FrameLayout frame=new android.widget.FrameLayout(context);frame.setBackgroundColor(0xffaaaaaa);frame.setMinimumHeight(dp(112));
        View overlay=new View(context);overlay.setBackgroundColor(f.color());overlay.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);frame.addView(overlay,new android.widget.FrameLayout.LayoutParams(-1,dp(112)));
        TextView opacity=WorkspaceUi.label(context,context.getString(R.string.uxm03_opacity_value,f.opacity),13,true);
        switchControl(R.string.mod03_custom_filter,f.custom,on->replace(draft.put(profile,new ModuleConfig.Filter(on,f.opacity,f.tone))));
        if(f.custom){
            sliderControl(R.string.mod03_opacity,40,128,1,f.opacity,value->{if(update(draft.put(profile,new ModuleConfig.Filter(true,value,draft.profiles.get(profile).tone)),profile)){overlay.setBackgroundColor(draft.profiles.get(profile).color());opacity.setText(context.getString(R.string.uxm03_opacity_value,value));}});
            panel.addView(opacity);
            List<String> tones=List.of("navy","neutral","warm");List<String> labels=List.of(context.getString(R.string.uxm03_tone_navy),context.getString(R.string.uxm03_tone_neutral),context.getString(R.string.uxm03_tone_warm));choice(R.string.mod03_tone,labels,tones.indexOf(f.tone),i->replace(draft.put(profile,new ModuleConfig.Filter(true,draft.profiles.get(profile).opacity,tones.get(i)))));
        }
        label(R.string.mod03_preview);panel.addView(frame);panel.addView(WorkspaceUi.label(context,context.getString(R.string.uxm03_filter_preview_caution),13,true));
    }
}
