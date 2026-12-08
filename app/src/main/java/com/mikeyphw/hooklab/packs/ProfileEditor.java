package com.mikeyphw.hooklab.packs;

import android.content.Context;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.AdapterView;
import androidx.appcompat.app.AlertDialog;
import com.google.android.material.button.MaterialButton;
import com.google.android.material.dialog.MaterialAlertDialogBuilder;
import com.google.android.material.slider.Slider;
import com.google.android.material.switchmaterial.SwitchMaterial;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.sdk.ModuleConfig;
import com.mikeyphw.hooklab.ui.FlatUi;
import com.mikeyphw.hooklab.ui.WorkspaceUi;
import java.util.ArrayList;
import java.util.List;

/** Shared native profile controls. A production edit is displayed only after
 * the owning session has durably accepted it. The host owns the sticky review bar. */
abstract class ProfileEditor<D extends ModuleConfig.ProfileDocument<D,V>,V> {
    interface Save<D> {void review(D draft);}
    interface Change<D> {boolean stage(D draft,String editing);}
    protected final Context context;private final Save<D> save;private final Class<D> documentType;
    protected final LinearLayout panel;
    protected D draft;protected String profile;private boolean active,busy,destroyed,rendering;private long renderGeneration;
    private Change<D> change;private AlertDialog management;private long managementGeneration;private TextView summary;
    ProfileEditor(Context context,Class<D> documentType,D original,Save<D> save){this.context=context;this.documentType=documentType;this.save=save;draft=original;profile=original.active();panel=WorkspaceUi.column(context);}
    void durable(Change<D> listener){if(active||destroyed)throw new IllegalStateException("editor already active");change=java.util.Objects.requireNonNull(listener);}
    View create(){render();return panel;}
    D draft(){return draft;}
    String profile(){return profile;}
    void restore(ModuleConfig.ProfileDocument<?,?> document,String editing){if(!destroyed&&documentType.isInstance(document)){D typed=documentType.cast(document);if(typed.profiles().containsKey(editing)){draft=typed;profile=editing;}}}
    void resume(){if(!destroyed){active=true;enabled(panel,!busy);}}
    void pause(){active=false;closeManagement();enabled(panel,false);}
    void busy(boolean value){busy=value;if(value)closeManagement();enabled(panel,active&&!busy);}
    void destroy(){destroyed=true;active=false;closeManagement();panel.removeAllViews();}
    protected boolean usable(){return active&&!busy&&!destroyed&&!rendering;}
    protected int dp(int n){return WorkspaceUi.dp(context,n);}
    private void enabled(View v,boolean on){v.setEnabled(on);if(v instanceof android.view.ViewGroup){android.view.ViewGroup g=(android.view.ViewGroup)v;for(int i=0;i<g.getChildCount();i++)enabled(g.getChildAt(i),on);}}
    protected void label(int id){label(panel,context.getString(id));}
    private TextView label(LinearLayout parent,CharSequence title){TextView t=WorkspaceUi.label(context,title,16,false);parent.addView(t);FlatUi.sectionHeading(t);return t;}
    protected void button(int id,Runnable run){button(panel,context.getString(id),run);}
    private MaterialButton button(LinearLayout parent,CharSequence title,Runnable run){MaterialButton b=new MaterialButton(context);FlatUi.button(b);b.setText(title);b.setOnClickListener(v->{if(usable())run.run();});parent.addView(b);return b;}
    protected interface Choice {void select(int index);}
    protected void choice(int label,List<String> options,int selected,Choice update){choice(panel,label,options,selected,update);}
    private void choice(LinearLayout parent,int label,List<String> options,int selected,Choice update){choice(parent,context.getString(label),options,selected,update);}
    protected void choice(CharSequence label,List<String> options,int selected,Choice update){choice(panel,label,options,selected,update);}
    private void choice(LinearLayout parent,CharSequence label,List<String> options,int selected,Choice update){
        label(parent,label);final boolean managed=parent!=panel;
        final long generation=managed?managementGeneration:renderGeneration;
        Spinner spinner=new Spinner(context,Spinner.MODE_DROPDOWN);spinner.setMinimumHeight(dp(48));spinner.setContentDescription(label);
        ArrayAdapter<String> adapter=new ArrayAdapter<>(context,android.R.layout.simple_spinner_dropdown_item,options);spinner.setAdapter(adapter);spinner.setSelection(selected,false);parent.addView(spinner);
        spinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            private int previous=selected;
            public void onNothingSelected(AdapterView<?> p){}
            public void onItemSelected(AdapterView<?> p,View view,int position,long id){
                boolean current=managed?management!=null&&management.isShowing()&&generation==managementGeneration:generation==renderGeneration;
                if(usable()&&current&&position>=0&&position<options.size()&&position!=previous){previous=position;update.select(position);}
            }
        });
    }
    protected final boolean update(D candidate,String editing){
        if(!usable())return false;
        if(change!=null&&!change.stage(candidate,editing)){closeManagement();render();return false;}
        draft=candidate;profile=editing;return true;
    }
    protected final void replace(D candidate){if(update(candidate,profile))render();}
    private void closeManagement(){AlertDialog old=management;management=null;managementGeneration++;if(old!=null)old.dismiss();}
    private String summaryText(){return context.getString(R.string.uxm03_profile_summary,draft.active(),draft.appOverride().isEmpty()?context.getString(R.string.mod03_inherit_profile):draft.appOverride());}
    private void updateSummary(){if(summary!=null)summary.setText(summaryText());}
    private boolean currentManagement(long generation){return usable()&&management!=null&&management.isShowing()&&generation==managementGeneration;}
    void manageProfiles(){
        if(!usable())return;closeManagement();final long generation=managementGeneration;final long editorGeneration=renderGeneration;
        LinearLayout body=WorkspaceUi.column(context);body.setPadding(dp(16),0,dp(16),dp(8));
        body.addView(WorkspaceUi.label(context,context.getString(R.string.uxm03_manage_explanation),13,true));
        List<String> names=new ArrayList<>(draft.profiles().keySet());
        java.util.Map<String,TextView> states=new java.util.LinkedHashMap<>();
        java.util.Map<String,MaterialButton> activate=new java.util.LinkedHashMap<>();
        Runnable bindActive=()->{for(String name:names){boolean selected=name.equals(draft.active());states.get(name).setText(name+" · "+context.getString(selected?R.string.uxm03_active:R.string.uxm03_inactive));activate.get(name).setVisibility(selected?View.GONE:View.VISIBLE);}};
        for(String name:names){
            states.put(name,label(body,""));
            activate.put(name,button(body,context.getString(R.string.uxm03_activate_profile,name),()->{if(currentManagement(generation)&&!name.equals(draft.active())&&update(draft.choose(name),profile)){updateSummary();bindActive.run();}}));
            if(!"default".equals(name))button(body,context.getString(R.string.uxm03_remove_named,name),()->{if(!currentManagement(generation))return;closeManagement();new MaterialAlertDialogBuilder(context).setTitle(R.string.mod03_remove_profile).setMessage(context.getString(R.string.uxm03_remove_prompt,name)).setNegativeButton(android.R.string.cancel,null).setPositiveButton(android.R.string.ok,(d,w)->{if(usable()&&editorGeneration==renderGeneration&&update(draft.remove(name),name.equals(profile)?"default":profile)){render();manageProfiles();}}).show();});
        }
        bindActive.run();
        List<String> overrides=new ArrayList<>();overrides.add(context.getString(R.string.mod03_inherit_profile));overrides.addAll(names);
        choice(body,overrideLabel(),overrides,draft.appOverride().isEmpty()?0:names.indexOf(draft.appOverride())+1,i->{if(currentManagement(generation)&&update(draft.override(i==0?"":names.get(i-1)),profile))updateSummary();});
        if(names.size()<ModuleConfig.MAX_PROFILES){
            EditText input=new EditText(context);input.setSingleLine(true);input.setHint(R.string.mod03_profile_hint);body.addView(input);
            button(body,context.getString(R.string.mod03_new_profile),()->{
                if(!currentManagement(generation))return;String n=input.getText().toString().trim();try{if(draft.profiles().containsKey(n))throw new IllegalArgumentException();if(update(draft.put(n,draft.profiles().get(profile)),n)){closeManagement();render();}}
                catch(IllegalArgumentException bad){input.setError(context.getString(R.string.mod03_profile_invalid));}
            });
        }
        ScrollView scroll=new ScrollView(context);scroll.addView(body);management=new MaterialAlertDialogBuilder(context).setTitle(R.string.uxm03_manage_profiles).setView(scroll).setPositiveButton(android.R.string.ok,null).create();AlertDialog dialog=management;dialog.setOnDismissListener(d->{if(management==dialog){management=null;managementGeneration++;}});dialog.show();
    }
    protected final void render(){closeManagement();renderGeneration++;rendering=true;try{panel.removeAllViews();List<String> names=new ArrayList<>(draft.profiles().keySet());
        choice(R.string.mod03_edit_profile,names,names.indexOf(profile),i->{if(update(draft,names.get(i)))render();});
        summary=WorkspaceUi.label(context,summaryText(),13,true);panel.addView(summary);
        button(R.string.uxm03_manage_profiles,this::manageProfiles);
        renderOptions(draft.profiles().get(profile));
        // Standalone legacy fixture/host callback remains available. Production
        // Activity exclusively owns its separate sticky review control.
        if(change==null)button(R.string.mod03_save_profile,()->save.review(draft));
    }finally{rendering=false;enabled(panel,active&&!busy);}}
    protected abstract int overrideLabel();
    protected abstract void renderOptions(V value);
    protected void switchControl(int id,boolean initial,java.util.function.Consumer<Boolean> update){switchControl(context.getString(id),initial,update);}
    protected void switchControl(CharSequence label,boolean initial,java.util.function.Consumer<Boolean> update){
        SwitchMaterial control=new SwitchMaterial(context);control.setText(label);control.setMinHeight(dp(48));control.setChecked(initial);panel.addView(control);
        final long generation=renderGeneration;control.setOnCheckedChangeListener((v,on)->{if(usable()&&generation==renderGeneration)update.accept(on);});
    }
    protected void sliderControl(int id,int minimum,int maximum,int step,int initial,java.util.function.IntConsumer update){sliderControl(context.getString(id),minimum,maximum,step,initial,update);}
    protected void sliderControl(CharSequence label,int minimum,int maximum,int step,int initial,java.util.function.IntConsumer update){
        label(panel,label);Slider slider=new Slider(context);slider.setContentDescription(label);slider.setValueFrom(minimum);slider.setValueTo(maximum);slider.setStepSize(step);slider.setValue(initial);slider.setMinimumHeight(dp(48));panel.addView(slider);
        final long generation=renderGeneration;slider.addOnChangeListener((view,value,fromUser)->{if(fromUser&&usable()&&generation==renderGeneration)update.accept(Math.round(value));});
    }
}
