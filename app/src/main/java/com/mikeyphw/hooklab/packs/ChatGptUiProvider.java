package com.mikeyphw.hooklab.packs;

import android.content.Context;
import android.widget.TextView;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.sdk.ChatGptConfig;
import com.mikeyphw.hooklab.ui.WorkspaceUi;

/** Configuration for the existing exact-build ChatGPT handoff; not an execution port. */
final class ChatGptUiProvider extends ProfileEditor<ChatGptConfig.Document,ChatGptConfig.Options> {
    ChatGptUiProvider(Context context,ChatGptConfig.Document original,Save<ChatGptConfig.Document> save){super(context,ChatGptConfig.Document.class,original,save);}
    @Override protected int overrideLabel(){return R.string.mod03_chatgpt_app_override;}
    @Override protected void renderOptions(ChatGptConfig.Options options){
        switchControl(R.string.mod03_chatgpt_show_run,options.showRun,on->{ChatGptConfig.Options old=draft.profiles().get(profile);replace(draft.put(profile,new ChatGptConfig.Options(on,old.layoutDiagnostics,old.tapIntervalMs)));});
        TextView interval=WorkspaceUi.label(context,context.getString(R.string.uxm03_interval_value,options.tapIntervalMs),13,true);
        if(options.showRun){
            switchControl(R.string.mod03_chatgpt_layout_diagnostics,options.layoutDiagnostics,on->{ChatGptConfig.Options old=draft.profiles().get(profile);update(draft.put(profile,new ChatGptConfig.Options(old.showRun,on,old.tapIntervalMs)),profile); });
            sliderControl(R.string.mod03_chatgpt_interval,ChatGptConfig.MIN_INTERVAL_MS,ChatGptConfig.MAX_INTERVAL_MS,100,options.tapIntervalMs,value->{ChatGptConfig.Options old=draft.profiles().get(profile);if(update(draft.put(profile,new ChatGptConfig.Options(old.showRun,old.layoutDiagnostics,value)),profile))interval.setText(context.getString(R.string.uxm03_interval_value,value));});
            panel.addView(interval);
        }
        label(R.string.mod03_chatgpt_preview);
        panel.addView(WorkspaceUi.notice(context,context.getString(options.showRun?R.string.uxm03_code_preview_run:R.string.uxm03_code_preview_copy)));
        panel.addView(WorkspaceUi.label(context,context.getString(R.string.uxm03_code_preview_caution),13,true));
    }
}
