package com.mikeyphw.hooklab.qa;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.view.View;
import org.json.JSONArray;
import org.json.JSONObject;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import static org.junit.Assert.*;

/** Hardware-rendered neutral test specimen. AndroidTest only; never a product route. */
final class NeutralRouteComposition extends View {
    private static final String SAMPLE="Aa 0123 neutral sample line · Aa 0123 neutral sample line · Aa 0123 neutral sample line · ";
    private final List<Op> ops=new ArrayList<>();
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final float density;
    private static final class Op {
        String kind; int[] box,clip; int color,chars; float radius,size; boolean bold;
    }
    static String sha(String data)throws Exception {
        byte[] hash=MessageDigest.getInstance("SHA-256").digest(data.getBytes(StandardCharsets.UTF_8));
        StringBuilder s=new StringBuilder(64);
        for(byte b:hash)s.append(Character.forDigit((b&255)>>>4,16)).append(Character.forDigit(b&15,16));
        return s.toString();
    }
    private static void keys(JSONObject obj,String... names){
        Set<String> actual=new HashSet<>();obj.keys().forEachRemaining(actual::add);
        assertEquals(Set.of(names),actual);
    }
    private static int integer(Object v,int lo,int hi){assertTrue(v instanceof Integer||v instanceof Long);long n=((Number)v).longValue();assertTrue(n>=lo&&n<=hi);return (int)n;}
    private static float number(Object v,float lo,float hi){assertTrue(v instanceof Number);double n=((Number)v).doubleValue();assertTrue(Double.isFinite(n)&&n>=lo&&n<=hi);return (float)n;}
    private static int[] rect(JSONArray a)throws Exception{
        assertEquals(4,a.length());int[] r=new int[4];for(int i=0;i<4;i++)r[i]=integer(a.get(i),-8192,8192);assertTrue(r[0]<r[2]&&r[1]<r[3]);return r;
    }
    private static boolean inside(int[] a,int[] b){return a[0]<=b[0]&&a[1]<=b[1]&&a[2]>=b[2]&&a[3]>=b[3];}
    static boolean workspaceViewport(String id,int w,int h,String theme){
        switch(id){
            case "workspace-chatgpt-tweaks":return w==390&&h==844&&theme.equals("dark");
            case "workspace-chatgpt-hook-independent":return w==390&&h==844&&theme.equals("dark");
            case "workspace-wordmaster-hook":return w==390&&h==844&&theme.equals("dark");
            case "workspace-chatgpt-hook":return w==390&&h==844&&theme.equals("dark");
            case "workspace-hook-safety":return w==390&&h==844&&theme.equals("dark");
            case "workspace-module-apps":return w==390&&h==844&&theme.equals("dark");
            case "workspace-module-activity":return w==390&&h==844&&theme.equals("dark");
            case "workspace-obtainx-tweaks":return w==390&&h==844&&theme.equals("dark");
            case "workspace-module-more":return w==390&&h==844&&theme.equals("dark");
            case "workspace-app-chatgpt":return w==390&&h==844&&theme.equals("dark");
            case "workspace-app-scope-confirm":return w==390&&h==844&&theme.equals("dark");
            case "workspace-chatgpt-draft":return w==390&&h==844&&theme.equals("dark");
            case "workspace-chatgpt-review":return w==390&&h==844&&theme.equals("dark");
            case "workspace-chatgpt-save":return w==390&&h==844&&theme.equals("dark");
            case "workspace-chatgpt-discard":return w==390&&h==844&&theme.equals("dark");
            case "workspace-profiles":return w==390&&h==844&&theme.equals("dark");
            case "workspace-profiles-invalid":return w==390&&h==844&&theme.equals("dark");
            case "workspace-profiles-new":return w==390&&h==844&&theme.equals("dark");
            case "workspace-profiles-remove":return w==390&&h==844&&theme.equals("dark");
            case "workspace-app-override":return w==390&&h==844&&theme.equals("dark");
            case "workspace-app-override-review":return w==390&&h==844&&theme.equals("dark");
            case "workspace-wordmaster-tweaks":return w==390&&h==844&&theme.equals("dark");
            case "workspace-wordmaster-preview":return w==390&&h==844&&theme.equals("dark");
            case "workspace-chatgpt-393":return w==393&&h==852&&theme.equals("dark");
            case "workspace-chatgpt-tablet":return w==840&&h==1000&&theme.equals("dark");
            case "workspace-chatgpt-wide":return w==1366&&h==900&&theme.equals("dark");
            case "workspace-chatgpt-landscape":return w==844&&h==390&&theme.equals("dark");
            case "workspace-extension-configuration-conflict-negative":return w==390&&h==700&&theme.equals("dark");
            case "workspace-extension-configuration-conflict-review":return w==390&&h==700&&theme.equals("dark");
            case "workspace-extension-failed-save-negative":return w==390&&h==700&&theme.equals("dark");
            case "workspace-extension-failed-save-review":return w==390&&h==700&&theme.equals("dark");
            case "workspace-extension-loading-unknown-negative":return w==390&&h==700&&theme.equals("dark");
            case "workspace-extension-loading-unknown-review":return w==390&&h==700&&theme.equals("dark");
            case "workspace-extension-import-export-reset-undo-negative":return w==390&&h==700&&theme.equals("dark");
            case "workspace-extension-import-export-reset-undo-review":return w==390&&h==700&&theme.equals("dark");
            case "workspace-extension-custom-ui-consent-negative":return w==390&&h==700&&theme.equals("dark");
            case "workspace-extension-custom-ui-consent-review":return w==390&&h==700&&theme.equals("dark");
            case "workspace-extension-process-death-negative":return w==390&&h==700&&theme.equals("dark");
            case "workspace-extension-process-death-review":return w==390&&h==700&&theme.equals("dark");
            default:return false;
        }
    }
    NeutralRouteComposition(Context context,JSONObject spec,int w,int h,String theme)throws Exception{
        super(context);density=getResources().getDisplayMetrics().density;assertEquals(2f,density,0f);
        keys(spec,"schema","case","viewport","theme","reference_geometry_sha256","ops","regions","approval","admission");
        assertEquals("hooklab.uxm.neutral-route.v1",spec.getString("schema"));assertEquals("PENDING_REVIEW",spec.getString("approval"));assertEquals(Boolean.FALSE,spec.get("admission"));assertEquals(theme,spec.getString("theme"));
        assertTrue(spec.getString("case").matches("[a-z0-9][a-z0-9-]{0,80}"));assertTrue(spec.getString("reference_geometry_sha256").matches("[0-9a-f]{64}"));
        JSONArray vp=spec.getJSONArray("viewport");assertEquals(2,vp.length());assertEquals(w,integer(vp.get(0),1,4096));assertEquals(h,integer(vp.get(1),1,4096));int[] screen={0,0,w,h};
        String id=spec.getString("case");boolean workspace=id.startsWith("workspace-");
        if(workspace)assertTrue("Unknown workspace fixture or viewport",workspaceViewport(id,w,h,theme));
        boolean extension=workspace&&id.startsWith("workspace-extension-");
        JSONObject regions=spec.getJSONObject("regions");assertTrue(regions.has("full")&&regions.has("content")&&regions.has("header"));
        if(extension)assertTrue(!regions.has("navigation")&&regions.has("status")&&regions.has("controls"));else assertTrue(regions.has("navigation"));
        if(workspace)assertTrue(regions.has("controls"));
        Set<String> allowed=new HashSet<>(Set.of("full","content","navigation","header","controls","rows","empty","metrics","status"));
        if(workspace)allowed.addAll(Set.of("workspace","tabs","profiles","preview","dialog","actions"));
        for(java.util.Iterator<String> it=regions.keys();it.hasNext();){String key=it.next();assertTrue(allowed.contains(key));assertTrue(inside(screen,rect(regions.getJSONArray(key))));}
        assertArrayEquals(screen,rect(regions.getJSONArray("full")));
        JSONArray items=spec.getJSONArray("ops");assertTrue(items.length()>0&&items.length()<=1024);boolean text=false,icon=false;
        for(int i=0;i<items.length();i++){
            JSONObject item=items.getJSONObject(i);Op op=new Op();op.kind=item.getString("kind");op.box=rect(item.getJSONArray("box"));op.clip=rect(item.getJSONArray("clip"));assertTrue(inside(screen,op.clip));assertTrue(Math.max(op.box[0],op.clip[0])<Math.min(op.box[2],op.clip[2])&&Math.max(op.box[1],op.clip[1])<Math.min(op.box[3],op.clip[3]));String c=item.getString("color");assertTrue(c.matches("#[0-9a-f]{8}"));op.color=Color.parseColor(c);
            switch(op.kind){
                case "fill":keys(item,"kind","box","clip","color","radius");op.radius=number(item.get("radius"),0,128);break;
                case "text":keys(item,"kind","box","clip","color","size","bold","chars");op.size=number(item.get("size"),8,72);assertTrue(item.get("bold") instanceof Boolean);op.bold=item.getBoolean("bold");op.chars=integer(item.get("chars"),1,64);text=true;break;
                case "icon":keys(item,"kind","box","clip","color");icon=true;break;
                default:throw new AssertionError("Unknown neutral drawing operation");
            }
            if(i==0){assertEquals("fill",op.kind);assertArrayEquals(screen,op.box);assertArrayEquals(screen,op.clip);assertEquals(255,Color.alpha(op.color));assertEquals(0f,op.radius,0f);}
            ops.add(op);
        }
        assertTrue(text&&(extension||icon));
    }
    @Override protected void onDraw(Canvas canvas){
        assertTrue(canvas.isHardwareAccelerated());canvas.save();canvas.scale(density,density);
        for(Op op:ops){int[] b=op.box,c=op.clip;float l=b[0],t=b[1],r=b[2],d=b[3];canvas.save();canvas.clipRect(c[0],c[1],c[2],c[3]);paint.setColor(op.color);paint.setStyle(Paint.Style.FILL);
            switch(op.kind){
                case "fill":float radius=Math.min(op.radius,Math.min((r-l)/2,(d-t)/2));canvas.drawRoundRect(l,t,r,d,radius,radius,paint);break;
                case "text":canvas.clipRect(l,t,r,d);paint.setTypeface(Typeface.create("sans-serif",op.bold?Typeface.BOLD:Typeface.NORMAL));paint.setTextSize(op.size);canvas.drawText(SAMPLE.substring(0,op.chars),l,d-op.size*.2f,paint);break;
                case "icon":float size=Math.min(r-l,d-t),x=(l+r-size)/2,y=(t+d-size)/2,m=size*.15f;paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(Math.min(2,size/5));canvas.drawRoundRect(x+m,y+m,x+size-m,y+size-m,m,m,paint);canvas.drawLine(x+size*.3f,y+size*.5f,x+size*.7f,y+size*.5f,paint);canvas.drawLine(x+size*.5f,y+size*.3f,x+size*.5f,y+size*.7f,paint);break;
                default:throw new AssertionError("Unknown neutral drawing operation");
            }
            canvas.restore();
        }
        canvas.restore();
    }
}
