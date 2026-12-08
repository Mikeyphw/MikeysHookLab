"""Prospective case-shaped neutral calibration; no route, budget or golden approval.

The fixture is derived from measured frozen reference DOM geometry and neutral
sample glyphs, before migrated native production screens exist. No product
pixels or native errors enter the specimen. Reuse the proven display lifecycle.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import re
import subprocess
from pathlib import Path

import uxm_contract as u
from qualification import canonical, require
from uxm_calibration import obj, read, roster, sha, write

ROOT=u.ROOT;FOLDER=ROOT/u.REL/'review-candidates/f09';SCHEMA='hooklab.uxm.neutral-route.v1';REVIEW='PENDING_REVIEW'
REGIONS={'full','content','navigation','header','controls','rows','empty','metrics','status'}
# Real CSS geometry, neutral text lengths from measured line width, never text
# content, input values, raster pixels or production-native measurements.
LAYOUT=r'''() => {
 const w=innerWidth,h=innerHeight,ops=[],groups={},screen=[0,0,w,h];
 const box=r=>[Math.floor(r.left),Math.floor(r.top),Math.ceil(r.right),Math.ceil(r.bottom)];
 const cut=(a,b)=>[Math.max(a[0],b[0]),Math.max(a[1],b[1]),Math.min(a[2],b[2]),Math.min(a[3],b[3])];
 const positive=b=>b[2]>b[0]&&b[3]>b[1];
 function clip(e){let c=screen.slice();for(let p=e.parentElement;p;p=p.parentElement){const s=getComputedStyle(p),b=box(p.getBoundingClientRect());if(/auto|scroll|hidden|clip/.test(s.overflowX)){c[0]=Math.max(c[0],b[0]);c[2]=Math.min(c[2],b[2]);}if(/auto|scroll|hidden|clip/.test(s.overflowY)){c[1]=Math.max(c[1],b[1]);c[3]=Math.min(c[3],b[3]);}}return c;}
 function color(s){const m=s.match(/^rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)$/);if(!m)return null;const a=Math.round((m[4]===undefined?1:Number(m[4]))*255);return a?'#'+[a,...m.slice(1,4).map(Number)].map(n=>n.toString(16).padStart(2,'0')).join(''):null;}
 function emit(kind,b,c,col,extra={}){if(col&&positive(b)&&positive(cut(b,c)))ops.push({kind,box:b,clip:c,color:col,...extra});}
 function text(b,c,s){const n=parseFloat(s.fontSize);if(n>=8&&n<=72)emit('text',b,c,color(s.color),{size:Math.round(n*1000)/1000,bold:Number(s.fontWeight)>=600,chars:Math.max(1,Math.min(64,Math.floor((b[2]-b[0])/(n*.55))))});}
 function region(name,e){const b=cut(box(e.getBoundingClientRect()),clip(e));if(positive(b))(groups[name]??=[]).push(b);}
 const bg=color(getComputedStyle(document.body).backgroundColor)||color(getComputedStyle(document.documentElement).backgroundColor);emit('fill',screen,screen,bg,{radius:0});
 for(const e of document.body.querySelectorAll('*')){
  if(e.closest('script,style,template,dialog:not([open]),#toast')||e.closest('svg')&&e.tagName.toLowerCase()!=='svg')continue;
  const s=getComputedStyle(e),b=box(e.getBoundingClientRect()),c=clip(e);if(!positive(b)||!positive(cut(b,c))||s.visibility!=='visible'||s.display==='none'||!e.checkVisibility())continue;
  for(const [name,selector] of Object.entries({content:'.main',navigation:'#rail,#bottom',header:'#top,.pagehead',controls:'.search,.filters',rows:'#content .row',empty:'.empty',metrics:'.metric',status:'.notice,.statusline'}))if(e.matches(selector))region(name,e);
  emit('fill',b,c,color(s.backgroundColor),{radius:Math.round(Math.min(128,Math.max(0,parseFloat(s.borderTopLeftRadius)||0))*1000)/1000});
  for(const side of ['Top','Right','Bottom','Left']){const bw=Math.ceil(parseFloat(s['border'+side+'Width'])||0);if(!bw||s['border'+side+'Style']==='none')continue;const q=b.slice();if(side==='Top')q[3]=Math.min(q[3],q[1]+bw);if(side==='Bottom')q[1]=Math.max(q[1],q[3]-bw);if(side==='Left')q[2]=Math.min(q[2],q[0]+bw);if(side==='Right')q[0]=Math.max(q[0],q[2]-bw);emit('fill',q,c,color(s['border'+side+'Color']),{radius:0});}
  if(e.tagName.toLowerCase()==='svg'){emit('icon',b,c,color(s.color));continue;}
  for(const n of e.childNodes){if(n.nodeType!==Node.TEXT_NODE||!n.textContent.trim())continue;const range=document.createRange();range.selectNodeContents(n);for(const line of range.getClientRects())text(box(line),cut(c,b),s);}
  if(e.matches('input:not([type=checkbox]):not([type=range])')){const q=[b[0]+Math.ceil(parseFloat(s.paddingLeft)||0),b[1]+Math.floor((b[3]-b[1]-parseFloat(s.fontSize))/2),b[2]-Math.ceil(parseFloat(s.paddingRight)||0),b[1]+Math.ceil((b[3]-b[1]+parseFloat(s.fontSize))/2)];text(q,cut(c,b),s);}
 }
 const regions={full:screen};for(const [k,boxes] of Object.entries(groups))regions[k]=boxes.reduce((a,b)=>[Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[2],b[2]),Math.max(a[3],b[3])]);return {ops,regions};
}'''

def digest(data):return hashlib.sha256(data).hexdigest()
def cases():
    from uxm_f07 import browser_cases
    r={x['id']:x for x in browser_cases()};require(len(r)==15,'Neutral route roster drift');return r

def native_cases():
    from phone_scope import phone_viewport
    return {k:v for k,v in cases().items() if phone_viewport(v['viewport'])}

def box(x):return type(x) is list and len(x)==4 and all(type(v) is int and -8192<=v<=8192 for v in x) and x[0]<x[2] and x[1]<x[3]
def cut(a,b):return [max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])]
def inside(a,b):return box(b) and cut(a,b)==b

def validate_spec(s,c,h,geometry=None):
    require(type(s) is dict and set(s)=={'schema','case','viewport','theme','reference_geometry_sha256','ops','regions','approval','admission'},'Neutral spec fields')
    require(s['schema']==SCHEMA and s['case']==c['id'] and s['viewport']==c['viewport'] and s['theme']==c['theme'] and s['approval']==REVIEW and s['admission'] is False and s['reference_geometry_sha256']==h and re.fullmatch('[0-9a-f]{64}',h),'Neutral fixture identity/approval drift')
    screen=[0,0,*s['viewport']];r=s['regions'];ops=s['ops'];require(type(r) is dict and {'full','content','navigation','header'}<=set(r)<=REGIONS and r['full']==screen and all(inside(screen,b) for b in r.values()),'Neutral region roster/geometry')
    nav=r['navigation'];content=r['content']
    if screen[2]>=760:require(nav==[0,0,230,screen[3]] and content==[230,0,*screen[2:]],'Neutral rail must be 230dp')
    else:require(nav[0]==0 and nav[2:]==screen[2:] and content[:2]==[0,0] and content[2]==screen[2] and content[3] in (nav[1],nav[1]+1),'Neutral phone chrome drift')
    require(('empty' in r)==(c['id'] in ('apps-empty','modules-empty')),'Neutral empty state geometry drift')
    if geometry is not None:
        chrome=geometry['chrome']
        def rounded(b):return [math.floor(b[0]),math.floor(b[1]),math.ceil(b[2]),math.ceil(b[3])]
        require(chrome['viewport']==c['viewport'] and r['content']==rounded(chrome['content']) and r['navigation']==(rounded(chrome['nav']) if chrome['mobile'] else [0,0,math.ceil(chrome['content'][0]),screen[3]]),'Neutral measured chrome differs')
        if c['id'].startswith(('modules','apps')) or c['id']=='shell-short-search':require('controls' in r,'Neutral controls missing')
    require(type(ops) is list and 0<len(ops)<=1024,'Neutral drawing roster')
    for op in ops:
        require(type(op) is dict,'Neutral drawing operation');k=op.get('kind');fields={'fill':{'radius'},'text':{'size','bold','chars'},'icon':set()}
        require(k in fields and set(op)=={'kind','box','clip','color'}|fields[k],'Neutral operation fields')
        require(box(op['box']) and inside(screen,op['clip']) and box(cut(op['box'],op['clip'])) and re.fullmatch('#[0-9a-f]{8}',op['color']),'Neutral operation geometry/color')
        if k=='fill':require(u.number(op['radius'],0,128),'Neutral radius')
        if k=='text':require(u.number(op['size'],8,72) and type(op['bold']) is bool and type(op['chars']) is int and 1<=op['chars']<=64,'Neutral text fixture')
    require(ops[0]['kind']=='fill' and ops[0]['box']==screen and ops[0]['clip']==screen and ops[0]['radius']==0 and ops[0]['color'][1:3]=='ff','Opaque full neutral background required')
    require(any(x['kind']=='text' for x in ops) and any(x['kind']=='icon' for x in ops),'Neutral typography/icon missing');return s

def collect(page,c,data,path):
    layout=page.evaluate(LAYOUT);s={'schema':SCHEMA,'case':c['id'],'viewport':c['viewport'],'theme':c['theme'],'reference_geometry_sha256':digest(canonical(data)+b'\n'),**layout,'approval':REVIEW,'admission':False};write(path,validate_spec(s,c,s['reference_geometry_sha256'],data))

def layouts(layout,ref,ident):
    from uxm_f07 import FOLDER as F07
    from uxm_f07 import verify_pair
    reference=verify_pair(ref);engine='PINNED_PLAYWRIGHT' if ident is not None else 'LOCAL_BROWSER_OVERRIDE';require(obj(ref/'binding.json')=={**(ident or {}),'engine':engine,'reference_sha256':u.HTML_SHA,'extensions':{k:sha(F07/k) for k in ('scroll.css','scroll.js','shell-cases.json','performance-proposal.json')},'approval':REVIEW,'records':reference},'Neutral reference identity drift')
    roster(layout,('first','second'));m=cases();result={}
    for p in ('first','second'):roster(layout/p,[k+'.json' for k in m])
    for k,c in m.items():
        a=layout/'first'/(k+'.json');b=layout/'second'/(k+'.json');validate_spec(obj(a),c,reference[k]['json'],obj(ref/'first'/(k+'.json')));validate_spec(obj(b),c,reference[k]['json'],obj(ref/'second'/(k+'.json')));require(read(a)==read(b),'Neutral layout repeat drift '+k);result[k]=sha(a)
    return result

def browser_records(out,layout,ref,ident):
    from uxm_visual import image
    specs=layouts(layout,ref,ident);m=cases();r={};roster(out,('first','second','binding.json') if (out/'binding.json').exists() else ('first','second'))
    for p in ('first','second'):roster(out/p,[k+'.png' for k in m])
    for k,c in m.items():
        a=out/'first'/(k+'.png');b=out/'second'/(k+'.png');image(a,c['viewport']);image(b,c['viewport']);require(sha(a)==sha(b),'Neutral browser repeat drift '+k);r[k]={'spec_sha256':specs[k],'png_sha256':sha(a)}
    return {'identity':ident,'engine':'PINNED_PLAYWRIGHT' if ident is not None else 'LOCAL_BROWSER_OVERRIDE','renderer_sha256':sha(FOLDER/'composition.html'),'reference_binding_sha256':sha(ref/'binding.json'),'approval':REVIEW,'admission':False,'records':r}

def browser_binding(out,layout,ref,ident):
    r=browser_records(out,layout,ref,ident);require(obj(out/'binding.json')==r,'Neutral browser binding drift');return r

def browser(out,layout,ref,executable=None):
    import native_smoke as n
    from playwright.sync_api import sync_playwright
    from uxm_f07 import RASTER_ARGS
    ident=None if executable else n.expected_identity();layouts(layout,ref,ident);out.mkdir(parents=True,exist_ok=False);m=cases()
    with sync_playwright() as p:
        driver=p.chromium.launch(executable_path=executable,headless=True,args=list(RASTER_ARGS))
        for part in ('first','second'):
            dest=out/part;dest.mkdir()
            for k,c in m.items():
                w,h=c['viewport'];ctx=driver.new_context(viewport={'width':w,'height':h},device_scale_factor=1,locale='en-US',timezone_id='UTC');ctx.route('**/*',lambda r:r.abort());page=ctx.new_page();page.set_content((FOLDER/'composition.html').read_text());page.evaluate('document.fonts.ready');require(page.evaluate('(s)=>window.renderNeutral(s)',obj(layout/part/(k+'.json')))==SCHEMA,'Neutral renderer fixture drift');page.screenshot(path=dest/(k+'.png'));ctx.close();print('UXM_NEUTRAL_BROWSER',k,part,flush=True)
        driver.close()
    write(out/'binding.json',browser_records(out,layout,ref,ident));print('UXM_NEUTRAL_ROUTE_BROWSER_REPEAT_PASS 15; REVIEW_PENDING',flush=True)

def capture_case(out,layout,ident,app,test,k,c,current):
    import native_smoke as n
    import uxm_full_calibration as f
    raw=read(layout/'first'/(k+'.json'));h=digest(raw)
    def send(name,data):
        subprocess.run(['adb','-s',n.SERIAL,'shell','-T','run-as',n.PKG,'sh','-c',"'cat > "+f.BASE+name+"'"],input=data,check=True,timeout=30);require(f.pull(name)==data,'Neutral input drift '+name)
    send('route-spec.json',raw);w,hg=c['viewport'];send('full-spec.json',canonical({'width':w,'height':hg,'theme':c['theme'],'screen_px':current['screen_px'],'insets_px':current['insets_px'],'rotation':current['rotation'],'route_spec_sha256':h}))
    for part in ('first','second'):
        f.set_rotation(f.locked_state(current['rotation']));n.adb('shell','run-as',n.PKG,'rm','-f',f.BASE+'full.json',f.BASE+'full.png');f.instrument('fullComposition',out,ident,app,test,'neutral:'+k,part,rotation=current['rotation']);(out/part/(k+'.json')).write_bytes(f.pull('full.json'));(out/part/(k+'.png')).write_bytes(f.pull('full.png'));print('UXM_NEUTRAL_NATIVE',k,part,flush=True)

def native(out,layout,ref,browser_path):
    import native_smoke as n
    import uxm_full_calibration as f
    n.guard();ident=n.expected_identity();browser_binding(browser_path,layout,ref,ident);out.mkdir(parents=True,exist_ok=False);app=n.digest(n.one('app/build/outputs/apk/debug/*.apk'));test=n.digest(n.one('app/build/outputs/apk/androidTest/debug/*.apk'));n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test);original=f.display_snapshot(out,ident,app,test);write(out/'original.json',original);(out/'first').mkdir();(out/'second').mkdir();primary=None
    try:
        # Minimize transitions; same size still checked by each instrumentation.
        previous=None;current=None
        for k,c in sorted(native_cases().items(),key=lambda row:tuple(row[1]['viewport'])):
            size=c['viewport']
            if size!=previous:current=f.configure_viewport(size,out,ident,app,test,'neutral:'+k);previous=size
            capture_case(out,layout,ident,app,test,k,c,current)
    except BaseException as failure:primary=failure;raise
    finally:
        try:write(out/'restored.json',f.restore_display(original,out,ident,app,test))
        except (ValueError,OSError,subprocess.SubprocessError):
            write(out/'restoration-failure.json',{**ident,'schema':'hooklab.uxm.neutral-restoration-failure.v1','status':'FAILED_NOT_APPROVAL','primary_failure':primary is not None,'app_apk_sha256':app,'android_test_apk_sha256':test})
            if primary is None:raise
    n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test);write(out/'binding.json',{'identity':ident,'apk_sha256':app,'test_apk_sha256':test,'records':native_records(out,layout,ref,ident),'approval':REVIEW,'admission':False})

def native_records(out,layout,ref,ident):
    import uxm_full_calibration as f
    from uxm_admission import viewport
    from uxm_visual import image
    m=native_cases();specs=layouts(layout,ref,ident);roster(out,{'original.json','restored.json','first','second'}|({'binding.json'} if (out/'binding.json').exists() else set()));original=obj(out/'original.json');require(original==obj(out/'restored.json') and set(original)=={'size','rotation_state','viewport'} and f.valid_rotation_state(original['rotation_state']),'Neutral display restoration drift');w=original['viewport'];require(set(w)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and w['hardware_accelerated'] is True and type(w['rotation']) is int and w['rotation'] in range(4) and type(w['density']) in (int,float) and w['density']==2 and isinstance(original['size'],list) and len(original['size'])==2 and re.fullmatch(r'[1-9][0-9]*x[1-9][0-9]*',original['size'][0]) and (original['size'][1] is None or re.fullmatch(r'[1-9][0-9]*x[1-9][0-9]*',original['size'][1])) and w['source']==ident['source_sha'] and f.natural_size(w['screen_px'],w['rotation'])==(original['size'][1] or original['size'][0]),'Neutral restoration source/geometry drift');r={}
    for part in ('first','second'):roster(out/part,[k+e for k in m for e in ('.json','.png')])
    for k,c in m.items():
        r[k]={}
        for part in ('first','second'):
            g=out/part/(k+'.json');p=out/part/(k+'.png');j=obj(g);require(set(j)=={'source','density','rotation','insets_px','screen_px','hardware_accelerated','fixture','viewport','theme','bounds_px','route_spec_sha256'} and j['source']==ident['source_sha'] and j['fixture']=='neutral-route-v1' and j['route_spec_sha256']==specs[k] and j['theme']==c['theme'] and j['viewport']==c['viewport'] and j['hardware_accelerated'] is True and j['density']==2 and type(j['rotation']) is int and j['rotation']==f.expected_rotation(c['viewport']),'Neutral native witness identity drift '+k);require(viewport(j['screen_px'],j['density'],j['insets_px'],c['viewport'])==j['bounds_px'],'Neutral native viewport drift '+k);image(p,j['screen_px']);r[k][part]={'json':sha(g),'png':sha(p),'bounds_px':j['bounds_px']}
    return r

def compare(layout,ref,browser_path,native_path,baseline,ident):
    from PIL import Image
    from uxm_visual import image
    from visual import metrics
    b=browser_binding(browser_path,layout,ref,ident);nr=native_records(native_path,layout,ref,ident);nb=obj(native_path/'binding.json');base=obj(baseline/'receipt.json');require(all(base[k]==v for k,v in ident.items()) and nb=={'identity':ident,'apk_sha256':base['app_apk_sha256'],'test_apk_sha256':base['android_test_apk_sha256'],'records':nr,'approval':REVIEW,'admission':False},'Neutral APK/run binding drift');r={}
    for k,c in native_cases().items():
        spec=obj(layout/'first'/(k+'.json'));a=image(browser_path/'first'/(k+'.png'),c['viewport']);row={};native_images={}
        for part in ('first','second'):
            v=image(native_path/part/(k+'.png')).crop(tuple(nr[k][part]['bounds_px'])).resize(tuple(c['viewport']),Image.Resampling.BOX);native_images[part]=v;row[part]={name:metrics(a.crop(tuple(bx)),v.crop(tuple(bx))) for name,bx in spec['regions'].items()}
        r[k]={'native_repeat_observation':metrics(native_images['first'],native_images['second']),'region_bounds':spec['regions'],'observations':row,'candidate_envelope':{name:{'observed_min_ssim':min(row[p][name]['ssim'] for p in row),'observed_max_changed_pixel_ratio':max(row[p][name]['changed_pixel_ratio'] for p in row)} for name in spec['regions']}}
    return {'schema':'hooklab.uxm.neutral-route-calibration-report.v1','identity':ident,'browser':b,'native':nr,'apk_sha256':nb['apk_sha256'],'test_apk_sha256':nb['test_apk_sha256'],'cases':r,'approval':REVIEW,'admission':False,'raster_limits':None,'performance_budgets':None,'goldens':None}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('browser','native','compare','verify'));p.add_argument('--out',type=Path,required=True);p.add_argument('--layouts',type=Path,required=True);p.add_argument('--reference',type=Path,required=True);p.add_argument('--browser-path');p.add_argument('--browser',type=Path);p.add_argument('--native',type=Path);p.add_argument('--baseline',type=Path);a=p.parse_args()
    if a.mode=='browser':browser(a.out,a.layouts,a.reference,a.browser_path);return
    require(a.browser is not None,'Neutral browser evidence required')
    if a.mode=='native':native(a.out,a.layouts,a.reference,a.browser);return
    import native_smoke as n
    from rerun_artifacts import identity_for
    require(a.native is not None and a.baseline is not None,'Neutral native/baseline required');data=canonical(compare(a.layouts,a.reference,a.browser,a.native,a.baseline,identity_for(a.baseline,n.expected_identity())))+b'\n'
    if a.mode=='compare':
        with a.out.open('xb') as f:f.write(data)
    else:require(read(a.out)==data,'Neutral independent recomputation drift')
    print('UXM_NEUTRAL_ROUTE_'+a.mode.upper()+f'_PASS {len(native_cases())}; REVIEW_PENDING',flush=True)
if __name__=='__main__':main()
