package com.mikeyphw.hooklab.ui;

import android.content.Context;
import com.mikeyphw.hooklab.sdk.PackDefinitions;

/** Only host-reviewed drawable names are accepted. No imported image decoding. */
public final class PackIconProvider {
    private PackIconProvider(){}
    public static int resource(Context context,String module){
        PackDefinitions definitions=PackDefinitions.current();
        if(!definitions.modules().contains(module))return 0;
        String name=definitions.definition(module).icon;
        if(name.isEmpty())return 0;
        return context.getResources().getIdentifier(name,"drawable",context.getPackageName());
    }
}
