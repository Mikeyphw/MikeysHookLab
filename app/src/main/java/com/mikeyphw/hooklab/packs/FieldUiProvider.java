package com.mikeyphw.hooklab.packs;

import android.content.Context;
import com.mikeyphw.hooklab.R;
import com.mikeyphw.hooklab.sdk.FieldConfig;
import com.mikeyphw.hooklab.sdk.PackDefinitions;
import java.util.Map;
import java.util.TreeMap;

/** Native bounded editor for a parent-reviewed scalar settings declaration. */
final class FieldUiProvider extends ProfileEditor<FieldConfig,Map<String,Object>> {
    FieldUiProvider(Context context,FieldConfig original,Save<FieldConfig> save){super(context,FieldConfig.class,original,save);}
    @Override protected int overrideLabel(){return R.string.uxm03_app_profile;}
    private void change(String key,Object value){Map<String,Object> next=new TreeMap<>(draft.profiles().get(profile));next.put(key,value);update(draft.put(profile,next),profile);}
    @Override protected void renderOptions(Map<String,Object> values){
        for(PackDefinitions.Field field:draft.schema().fields().values()){
            Object value=values.get(field.key);
            switch(field.type){
                case "boolean":switchControl(field.label,(Boolean)value,on->change(field.key,on));break;
                case "integer":sliderControl(field.label,Math.toIntExact(field.min),Math.toIntExact(field.max),Math.toIntExact(field.step),Math.toIntExact((Long)value),n->change(field.key,(long)n));break;
                case "enum":choice(field.label,field.choices,field.choices.indexOf(value),index->change(field.key,field.choices.get(index)));break;
                default:throw new IllegalStateException("unreviewed configuration field");
            }
        }
    }
}
