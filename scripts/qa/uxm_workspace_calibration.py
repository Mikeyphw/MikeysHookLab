"""Independent UX-M02/M03 calibration observations, never native admissions.

Use the frozen journeys and separately versioned extension candidates. Render
neutral primitives through the existing F09 hardware canvas; verify every
original image and restore the exact display state on failure as well as success.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import statistics
import subprocess
from pathlib import Path

import uxm_contract as contract
import uxm_full_calibration as full
import uxm_reference as reference
import uxm_route_calibration as route
from qualification import canonical, require
from uxm_calibration import obj, read, roster, sha, write
from uxm_calibration import spec as calibration_spec

ROOT=contract.ROOT
DESIGN=ROOT/contract.REL
EXT=DESIGN/'review-candidates/extensions'
REVIEW=route.REVIEW
SUFFIXES=('.reference.json','.reference.png','.spec.json','.neutral.png')
REGIONS=route.REGIONS|{'workspace','tabs','profiles','preview','dialog','actions'}
# Retain the primitive encoding and clipping rules of the F09 renderer. New
# regions are captured directly from the measured DOM, not hand-chosen boxes.
OLD_REGIONS="content:'.main',navigation:'#rail,#bottom',header:'#top,.pagehead',controls:'.search,.filters',rows:'#content .row',empty:'.empty',metrics:'.metric',status:'.notice,.statusline'"
NEW_REGIONS="content:'.main,main',navigation:'#rail,#bottom',header:'#top,.pagehead,.modulehero,main h1',controls:'.search,.filters,input,select,button',rows:'#content .row',empty:'.empty',metrics:'.metric',status:'.notice,.statusline,output,[role=status],.error',workspace:'.workspace',tabs:'.tabs',profiles:'.profilebar',preview:'.preview',dialog:'dialog[open]',actions:'.actions,.dirtybar'"
require(route.LAYOUT.count(OLD_REGIONS)==1,'Frozen primitive collector interface drift')
LAYOUT=route.LAYOUT.replace(OLD_REGIONS,NEW_REGIONS).replace(
    "emit('fill',b,c,color(s.backgroundColor)",
    "if(e.matches('dialog[open]'))emit('fill',screen,screen,color(getComputedStyle(e,'::backdrop').backgroundColor),{radius:0});\n  emit('fill',b,c,color(s.backgroundColor)")


def historical_cases():
    data=contract.validate();_,ext,_=calibration_spec(); result={}
    for row in data['cases']:
        if row['owner'] in ('UX-M02','UX-M03'):
            key='workspace-'+row['id'];result[key]={**row,'id':key,'reference_id':row['id'],'kind':'frozen'}
    for row in ext['cases']:
        for state in ('negative','review'):
            key='workspace-extension-'+row['id']+'-'+state
            result[key]={**row,'id':key,'reference_id':row['id'],'state':state,'kind':'extension','theme':'dark'}
    require(len(result)==36 and sum(x['kind']=='frozen' for x in result.values())==24,'Workspace roster drift')
    return result


def cases():
    from phone_scope import phone_viewport
    result={k:v for k,v in historical_cases().items() if phone_viewport(v['viewport'])}
    require(len(result)==34 and sum(x['kind']=='frozen' for x in result.values())==22,'Phone workspace roster drift')
    return result


def reference_binding(c):
    return {'reference_id':c['reference_id'],'owner':c['owner'],'kind':c['kind'],'state':c.get('state'),
            'reference_sha256':contract.HTML_SHA if c['kind']=='frozen' else c['sha256'],'viewport':c['viewport'],'theme':c['theme']}


def validate_reference(c,data):
    require(set(data)=={'binding','geometry','approval','admission'} and data['binding']==reference_binding(c) and data['approval']==REVIEW and data['admission'] is False,'Workspace reference binding drift')
    g=data['geometry']
    if c['kind']=='frozen':
        contract.verify_browser_case(contract.validate(),g)
        require(g['case']==c['reference_id'],'Workspace frozen journey drift')
    else:
        require(g['viewport']==c['viewport'] and g['overflow'] is False and g['case']==c['reference_id'] and g['journey_steps']==2,'Extension geometry drift')
        rows=g['components'];require(type(rows) is list and rows,'Extension semantics missing')
        require(any(x['role']=='heading' and x['label']==c['title'] and x['visible'] for x in rows),'Extension heading missing')
        require(any(x['role']=='status' and x['label']==c[c['state']] and x['visible'] for x in rows),'Extension outcome missing')
        require({x['id'] for x in rows if x['role']=='button'}=={'negative#1','review#1'},'Extension action roster drift')
        for x in rows:require(len(x['bounds'])==4 and all(contract.number(v,-100000,100000) for v in x['bounds']) and min(x['bounds'][2:])>0,'Invalid extension geometry')
    return data


def validate_spec(s,c,h):
    require(type(s) is dict and set(s)=={'schema','case','viewport','theme','reference_geometry_sha256','ops','regions','approval','admission'},'Workspace spec fields')
    require(s['schema']==route.SCHEMA and s['case']==c['id'] and s['viewport']==c['viewport'] and s['theme']==c['theme'] and s['reference_geometry_sha256']==h and re.fullmatch('[0-9a-f]{64}',h) and s['approval']==REVIEW and s['admission'] is False,'Workspace spec identity/approval drift')
    screen=[0,0,*c['viewport']];r=s['regions'];ops=s['ops'];extension=c['kind']=='extension'
    mandatory={'full','content','header','controls'}|({'status'} if extension else {'navigation'})
    require(type(r) is dict and mandatory<=set(r)<=REGIONS and r['full']==screen and all(route.inside(screen,b) for b in r.values()),'Workspace region roster/geometry')
    require(('navigation' not in r) if extension else ('navigation' in r),'Workspace navigation binding drift')
    require(type(ops) is list and 0<len(ops)<=1024,'Workspace primitive roster')
    for op in ops:
        require(type(op) is dict,'Workspace primitive type');kind=op.get('kind');fields={'fill':{'radius'},'text':{'size','bold','chars'},'icon':set()}
        require(kind in fields and set(op)=={'kind','box','clip','color'}|fields[kind],'Workspace primitive fields')
        require(route.box(op['box']) and route.inside(screen,op['clip']) and route.box(route.cut(op['box'],op['clip'])) and re.fullmatch('#[0-9a-f]{8}',op['color']),'Workspace primitive geometry/color')
        if kind=='fill':require(contract.number(op['radius'],0,128),'Workspace radius')
        if kind=='text':require(contract.number(op['size'],8,72) and type(op['bold']) is bool and type(op['chars']) is int and 1<=op['chars']<=64,'Workspace neutral text')
    require(ops[0]=={'kind':'fill','box':screen,'clip':screen,'color':ops[0]['color'],'radius':0} and ops[0]['color'][1:3]=='ff','Workspace opaque background required')
    require(any(x['kind']=='text' for x in ops) and (extension or any(x['kind']=='icon' for x in ops)),'Workspace primitive coverage')
    return s


def browser_pass(out,driver,rows):
    from playwright.sync_api import expect
    out.mkdir(parents=True,exist_ok=False)
    for key,c in rows.items():
        w,h=c['viewport'];ctx=driver.new_context(viewport={'width':w,'height':h},device_scale_factor=1,locale='en-US',timezone_id='UTC',color_scheme='dark',reduced_motion='reduce')
        try:
            ctx.route('**/*',lambda r:r.abort());page=ctx.new_page();page.set_default_timeout(5500);expect.set_options(timeout=3000)
            if c['kind']=='frozen':
                page.set_content((DESIGN/'hooklab-ux-interactive.html').read_text());page.evaluate('document.fonts.ready');reference.exercise(page,c)
                if page.locator('#toast').is_visible():page.locator('#toast').wait_for(state='hidden',timeout=5000)
                steps=len(c['steps'])
            else:
                page.set_content((EXT/(c['reference_id']+'.html')).read_text());page.evaluate('document.fonts.ready');expect(page.get_by_role('heading')).to_have_text(c['title']);expect(page.get_by_role('status')).to_have_text('Review only; no change applied');page.locator('#'+c['state']).click();expect(page.get_by_role('status')).to_have_text(c[c['state']]);steps=2
            page.mouse.move(0,0);page.evaluate('() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');g=page.evaluate(reference.COLLECT);g.update(case=c['reference_id'],journey_steps=steps)
            data=validate_reference(c,{'binding':reference_binding(c),'geometry':g,'approval':REVIEW,'admission':False})
            write(out/(key+'.reference.json'),data);page.screenshot(path=out/(key+'.reference.png'),animations='disabled',caret='hide')
            hsh=sha(out/(key+'.reference.json'));s=validate_spec({'schema':route.SCHEMA,'case':key,'viewport':c['viewport'],'theme':c['theme'],'reference_geometry_sha256':hsh,**page.evaluate(LAYOUT),'approval':REVIEW,'admission':False},c,hsh)
            write(out/(key+'.spec.json'),s)
            page.set_content((route.FOLDER/'composition.html').read_text());page.evaluate('document.fonts.ready');require(page.evaluate('(s)=>window.renderNeutral(s)',s)==route.SCHEMA,'Workspace neutral renderer refused')
            page.screenshot(path=out/(key+'.neutral.png'),animations='disabled',caret='hide');print('UXM_WORKSPACE_BROWSER',out.name,key,flush=True)
        finally:ctx.close()


def browser_records(out):
    from uxm_visual import image
    rows=cases();expected={key+suffix for key in rows for suffix in SUFFIXES};records={}
    roster(out,('first','second','binding.json') if (out/'binding.json').exists() else ('first','second'))
    for part in ('first','second'):roster(out/part,expected)
    for key,c in rows.items():
        for part in ('first','second'):
            d=out/part;validate_reference(c,obj(d/(key+'.reference.json')));validate_spec(obj(d/(key+'.spec.json')),c,sha(d/(key+'.reference.json')))
            for suffix in ('.reference.png','.neutral.png'):image(d/(key+suffix),c['viewport'])
        hashes={suffix:sha(out/'first'/(key+suffix)) for suffix in SUFFIXES};require(hashes=={s:sha(out/'second'/(key+s)) for s in SUFFIXES},'Workspace browser repeat drift '+key);records[key]=hashes
    return records


def browser_binding(out,ident):
    return {'identity':ident,'engine':'PINNED_PLAYWRIGHT' if ident is not None else 'LOCAL_BROWSER_OVERRIDE','reference_sha256':contract.HTML_SHA,'extension_manifest_sha256':sha(EXT/'manifest.json'),'renderer_sha256':sha(route.FOLDER/'composition.html'),'collector_sha256':route.digest(LAYOUT.encode()),'records':browser_records(out),'approval':REVIEW,'admission':False}


def verify_browser(out,ident):
    b=browser_binding(out,ident);require(obj(out/'binding.json')==b,'Workspace browser binding drift');return b


def browser(out,executable=None):
    import native_smoke as n
    from playwright.sync_api import sync_playwright
    from uxm_f07 import RASTER_ARGS
    ident=None if executable else n.expected_identity();out.mkdir(parents=True,exist_ok=False);rows=cases()
    with sync_playwright() as p:
        driver=p.chromium.launch(executable_path=executable,headless=True,args=list(RASTER_ARGS))
        try:
            for part in ('first','second'):browser_pass(out/part,driver,rows)
        finally:driver.close()
    write(out/'binding.json',browser_binding(out,ident));print(f'UXM_WORKSPACE_BROWSER_REPEAT_PASS {len(rows)}; REVIEW_PENDING',flush=True)


def capture_case(out,browser_path,ident,app,test,key,c,current):
    import native_smoke as n
    raw=read(browser_path/'first'/(key+'.spec.json'));h=route.digest(raw)
    def send(name,data):
        subprocess.run(['adb','-s',n.SERIAL,'shell','-T','run-as',n.PKG,'sh','-c',"'cat > "+full.BASE+name+"'"],input=data,check=True,timeout=30);require(full.pull(name)==data,'Workspace input drift '+name)
    send('route-spec.json',raw);w,hg=c['viewport'];send('full-spec.json',canonical({'width':w,'height':hg,'theme':c['theme'],'screen_px':current['screen_px'],'insets_px':current['insets_px'],'rotation':current['rotation'],'route_spec_sha256':h}))
    for part in ('first','second'):
        full.set_rotation(full.locked_state(current['rotation']));n.adb('shell','run-as',n.PKG,'rm','-f',full.BASE+'full.json',full.BASE+'full.png');full.instrument('fullComposition',out,ident,app,test,'neutral:'+key,part,rotation=current['rotation']);(out/part/(key+'.json')).write_bytes(full.pull('full.json'));(out/part/(key+'.png')).write_bytes(full.pull('full.png'));print('UXM_WORKSPACE_NATIVE',key,part,flush=True)


def native_records(out,browser_path,ident):
    from uxm_admission import viewport
    from uxm_visual import image
    rows=cases();records={};roster(out,{'original.json','restored.json','first','second'}|({'binding.json'} if (out/'binding.json').exists() else set()));original=obj(out/'original.json')
    require(original==obj(out/'restored.json') and set(original)=={'size','rotation_state','viewport'} and full.valid_rotation_state(original['rotation_state']),'Workspace display restoration drift')
    w=original['viewport'];require(set(w)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and w['hardware_accelerated'] is True and type(w['rotation']) is int and w['rotation'] in range(4) and type(w['density']) in (int,float) and w['density']==2 and isinstance(original['size'],list) and len(original['size'])==2 and re.fullmatch(r'[1-9][0-9]*x[1-9][0-9]*',original['size'][0]) and (original['size'][1] is None or re.fullmatch(r'[1-9][0-9]*x[1-9][0-9]*',original['size'][1])) and w['source']==ident['source_sha'] and full.natural_size(w['screen_px'],w['rotation'])==(original['size'][1] or original['size'][0]),'Workspace restoration source/geometry drift')
    for part in ('first','second'):roster(out/part,[k+e for k in rows for e in ('.json','.png')])
    for key,c in rows.items():
        records[key]={};spec_hash=sha(browser_path/'first'/(key+'.spec.json'))
        for part in ('first','second'):
            g=out/part/(key+'.json');p=out/part/(key+'.png');j=obj(g);require(set(j)=={'source','density','rotation','insets_px','screen_px','hardware_accelerated','fixture','viewport','theme','bounds_px','route_spec_sha256'} and j['source']==ident['source_sha'] and j['fixture']=='neutral-route-v1' and j['route_spec_sha256']==spec_hash and j['theme']==c['theme'] and j['viewport']==c['viewport'] and j['hardware_accelerated'] is True and type(j['density']) in (int,float) and j['density']==2 and type(j['rotation']) is int and j['rotation']==full.expected_rotation(c['viewport']),'Workspace native witness identity drift '+key);require(viewport(j['screen_px'],j['density'],j['insets_px'],c['viewport'])==j['bounds_px'],'Workspace native viewport drift '+key);image(p,j['screen_px']);records[key][part]={'json':sha(g),'png':sha(p),'bounds_px':j['bounds_px']}
    return records


def capture_order(rows):
    # Keep identical phone sizes contiguous, including landscape.
    return sorted(rows.items(),key=lambda row:(-row[1]['viewport'][0], -row[1]['viewport'][1], row[0]))


def prepare_parallel():
    """Fresh isolated hosted worker using the exact transferred debug/test APKs."""
    import native_smoke as n
    n.expected_identity();n.guard();renderer=n.configure_renderer()
    require(not any(os.environ.get(k) for k in ('HOOKLAB_SIGNING_KEYSTORE_PATH','HOOKLAB_SIGNING_STORE_PASSWORD','HOOKLAB_SIGNING_KEY_ALIAS','HOOKLAB_SIGNING_KEY_PASSWORD')),'release credentials refused in workspace worker')
    for name in n.OWNED_PACKAGES:
        res=subprocess.run(['adb','-s',n.SERIAL,'shell','pm','path',name],capture_output=True,text=True,timeout=20,check=False)
        require(res.returncode in (0,1) and not res.stdout.strip() and not res.stderr.strip(),'preexisting or unobservable app refused')
    for name,pattern in ((n.PKG,'app/build/outputs/apk/debug/*.apk'),(n.PKG+'.test','app/build/outputs/apk/androidTest/debug/*.apk')):
        apk=n.one(pattern);n.install_apk(apk);n.installed_digest(name,n.digest(apk))
    n.adb('shell','wm','size','780x1688');n.adb('shell','wm','density','320');n.adb('shell','settings','put','system','font_scale','1.0');n.adb('shell','cmd','uimode','night','yes')
    for name in ('window_animation_scale','transition_animation_scale','animator_duration_scale'):n.adb('shell','settings','put','global',name,'0')
    require(full.display_size()[1]=='780x1688' and re.search(r'(?m)^Override density: 320$',n.txt('shell','wm','density')) and float(n.txt('shell','settings','get','system','font_scale'))==1.0,'Workspace display preparation drift')
    env=n.environment();require(all(env[k]==v for k,v in renderer.items()),'Workspace renderer drift')


def native(out,browser_path):
    import native_smoke as n
    from uxm_transport import boot_identity, ensure_same_boot
    n.guard();boot=boot_identity();ident=n.expected_identity();verify_browser(browser_path,ident);out.mkdir(parents=True,exist_ok=False);app=n.digest(n.one('app/build/outputs/apk/debug/*.apk'));test=n.digest(n.one('app/build/outputs/apk/androidTest/debug/*.apk'));n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test);original=full.display_snapshot(out,ident,app,test);write(out/'original.json',original);(out/'first').mkdir();(out/'second').mkdir();primary=None
    try:
        previous=None;current=None
        for key,c in capture_order(cases()):
            size=c['viewport']
            if size!=previous:current=full.configure_viewport(size,out,ident,app,test,'neutral:'+key);previous=size
            capture_case(out,browser_path,ident,app,test,key,c,current)
    except BaseException as failure:primary=failure;raise
    finally:
        try:
            interrupted=ensure_same_boot(boot)
            n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
            try:
                restored=full.restore_display(original,out,ident,app,test)
            except (ValueError,OSError,subprocess.SubprocessError):
                # Restoration commands may themselves lose transport. Retry only
                # exact idempotent restoration, not an acquisition or timing sample.
                if not ensure_same_boot(boot):raise
                n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
                restored=full.restore_display(original,out,ident,app,test)
                interrupted=True
            require(restored==original,'Workspace exact restoration drift')
            write(out/'restored.json',restored)
            if interrupted:
                # Even a successful recovery invalidates the interrupted capture.
                write(out/'transport-interruption.json',{**ident,'schema':'hooklab.uxm.workspace-transport.v1','status':'FAILED_NOT_APPROVAL','restored':True})
        except (ValueError,OSError,subprocess.SubprocessError):
            write(out/'restoration-failure.json',{**ident,'schema':'hooklab.uxm.workspace-restoration-failure.v1','status':'FAILED_NOT_APPROVAL','primary_failure':primary is not None,'app_apk_sha256':app,'android_test_apk_sha256':test})
            if primary is None:raise
        else:
            if interrupted and primary is None:raise ValueError('Workspace transport interrupted; evidence not admissible')
    n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test);write(out/'binding.json',{'identity':ident,'apk_sha256':app,'test_apk_sha256':test,'records':native_records(out,browser_path,ident),'approval':REVIEW,'admission':False})


def performance_records(folder,ident):
    from uxm_calibration import WORKSPACE_OPS
    j=obj(folder/'performance.json');require(set(j)=={'source','unit','real_activity','scope','installed_state_unchanged','before_state_sha256','after_state_sha256','samples'} and j['source']==ident['source_sha'] and j['unit']=='nanoseconds' and j['real_activity'] is True and j['scope']=='legacy-module-actions' and j['installed_state_unchanged'] is True and re.fullmatch('[0-9a-f]{64}',j['before_state_sha256']) and j['before_state_sha256']==j['after_state_sha256'] and set(j['samples'])==set(WORKSPACE_OPS),'Workspace performance identity/state drift')
    result={}
    for op in WORKSPACE_OPS:
        v=j['samples'][op];require(type(v) is list and len(v)==3 and all(type(x) is int and 0<x<=120_000_000_000 for x in v),'Invalid workspace performance observation');result[op]={'samples':v,'median':statistics.median(v),'max':max(v)}
    return result


def performance(out):
    import native_smoke as n
    from uxm_calibration import instrument
    n.guard();ident=n.expected_identity();env=n.environment();out.mkdir(parents=True,exist_ok=False);app=n.digest(n.one('app/build/outputs/apk/debug/*.apk'));test=n.digest(n.one('app/build/outputs/apk/androidTest/debug/*.apk'));n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    before=full.display_snapshot(out,ident,app,test);require(before['viewport']['screen_px']==[env['width_px'],env['height_px']],'Workspace performance display differs');n.adb('shell','run-as',n.PKG,'rm','-f',full.BASE+'workspace-performance.json');instrument('workspacePerformance',out,ident,app,test);(out/'performance.json').write_bytes(full.pull('workspace-performance.json'));after=full.display_snapshot(out,ident,app,test);require(before==after,'Workspace performance display state changed');n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    write(out/'binding.json',{'identity':ident,'environment':env,'app_apk_sha256':app,'test_apk_sha256':test,'display_before':before,'display_after':after,'performance_sha256':sha(out/'performance.json'),'observations':performance_records(out,ident),'approval':REVIEW,'budgets':None})


def verify_performance(folder,baseline,ident,baseline_ident=None):
    import native_smoke as n
    from rerun_artifacts import same_acquisition_scope
    baseline_ident=same_acquisition_scope(ident,ident if baseline_ident is None else baseline_ident)
    roster(folder,('performance.json','binding.json'));b=obj(folder/'binding.json');base=obj(baseline/'receipt.json');require(all(base[k]==v for k,v in (baseline_ident or ident).items()) and base['status']=='BASELINE_PASS_NOT_VISUAL_APPROVAL','Workspace performance baseline identity');env=obj(baseline/'environment.json');require(sha(baseline/'environment.json')==base['environment_sha256'],'Workspace environment hash drift');n.validate_environment(env);display=b['display_before'];require(display==b['display_after'] and set(display)=={'size','rotation_state','viewport'} and full.valid_rotation_state(display['rotation_state']),'Workspace performance display drift');v=display['viewport'];require(set(v)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and v['source']==ident['source_sha'] and v['hardware_accelerated'] is True and v['density']==2 and v['rotation']==0 and v['screen_px']==[env['width_px'],env['height_px']] and full.natural_size(v['screen_px'],v['rotation'])==(display['size'][1] or display['size'][0]),'Workspace performance display witness drift')
    require(b=={'identity':ident,'environment':env,'app_apk_sha256':base['app_apk_sha256'],'test_apk_sha256':base['android_test_apk_sha256'],'display_before':display,'display_after':display,'performance_sha256':sha(folder/'performance.json'),'observations':performance_records(folder,ident),'approval':REVIEW,'budgets':None},'Workspace performance binding drift');return b


def compare(browser_path,native_path,baseline,performance_path,ident,baseline_ident=None):
    from rerun_artifacts import same_acquisition_scope
    baseline_ident=same_acquisition_scope(ident,ident if baseline_ident is None else baseline_ident)
    from PIL import Image
    from uxm_visual import image
    from visual import metrics
    b=verify_browser(browser_path,ident);nr=native_records(native_path,browser_path,ident);nb=obj(native_path/'binding.json');base=obj(baseline/'receipt.json');require(all(base[k]==v for k,v in (baseline_ident or ident).items()) and nb=={'identity':ident,'apk_sha256':base['app_apk_sha256'],'test_apk_sha256':base['android_test_apk_sha256'],'records':nr,'approval':REVIEW,'admission':False},'Workspace APK/run binding drift');records={}
    for key,c in cases().items():
        s=obj(browser_path/'first'/(key+'.spec.json'));a=image(browser_path/'first'/(key+'.neutral.png'),c['viewport']);row={};native_images={}
        for part in ('first','second'):
            v=image(native_path/part/(key+'.png')).crop(tuple(nr[key][part]['bounds_px'])).resize(tuple(c['viewport']),Image.Resampling.BOX);native_images[part]=v;row[part]={name:metrics(a.crop(tuple(bx)),v.crop(tuple(bx))) for name,bx in s['regions'].items()}
        records[key]={'native_repeat_observation':metrics(native_images['first'],native_images['second']),'region_bounds':s['regions'],'observations':row,'candidate_envelope':{name:{'observed_min_ssim':min(row[p][name]['ssim'] for p in row),'observed_max_changed_pixel_ratio':max(row[p][name]['changed_pixel_ratio'] for p in row)} for name in s['regions']}}
    return {'schema':'hooklab.uxm.workspace-calibration-report.v1','identity':ident,'browser':b,'native':nr,'apk_sha256':nb['apk_sha256'],'test_apk_sha256':nb['test_apk_sha256'],'cases':records,'legacy_performance':verify_performance(performance_path,baseline,ident,baseline_ident),'approval':REVIEW,'admission':False,'raster_limits':None,'performance_budgets':None,'goldens':None}


LEGACY_PARTS={'browser','native','f07-browser','route-layouts','route-browser','full-browser','full-native','route-native','report.json','full-report.json','route-report.json'}
WORKSPACE_PARTS={'workspace-browser','workspace-native','workspace-performance'}


def merge_parts(legacy,workspace,baseline,out,ident):
    """Join disjoint verified acquisition evidence; retain each original identity."""
    from rerun_artifacts import identity_for
    legacy_ident=identity_for(legacy,ident);baseline_ident=identity_for(baseline,ident);workspace_ident=identity_for(workspace,ident)
    require(legacy_ident==baseline_ident,'Legacy/baseline acquisition mismatch')
    roster(legacy,LEGACY_PARTS);roster(workspace,WORKSPACE_PARTS)
    for part in (legacy,workspace,baseline):
        require(not part.is_symlink() and all(not x.is_symlink() for x in part.rglob('*')),'Calibration artifact symlink refused')
    # The legacy worker must pass independently before this job starts. The
    # final Android aggregate independently recomputes every legacy receipt.
    # Check run/attempt and APK identities here without a third legacy raster pass.
    base=obj(baseline/'receipt.json');require(all(base.get(k)==v for k,v in baseline_ident.items()) and base.get('status')=='BASELINE_PASS_NOT_VISUAL_APPROVAL','Workspace join baseline identity drift')
    for name in ('report.json','full-report.json','route-report.json'):
        report=obj(legacy/name);require(report.get('identity')==legacy_ident and report.get('apk_sha256')==base.get('app_apk_sha256') and report.get('test_apk_sha256')==base.get('android_test_apk_sha256') and report.get('admission') is False,'Legacy partition identity drift ' + name)
    report=compare(workspace/'workspace-browser',workspace/'workspace-native',baseline,workspace/'workspace-performance',workspace_ident,baseline_ident)
    require(not out.exists() and not out.is_symlink(),'Fresh combined calibration output required')
    out.mkdir(parents=True)
    try:
        for part in (legacy,workspace):
            for item in part.iterdir():
                require(not item.is_symlink() and all(not x.is_symlink() for x in item.rglob('*')),'Calibration artifact symlink refused')
                target=out/item.name;require(not target.exists(),'Calibration partition collision')
                if item.is_dir():shutil.copytree(item,target)
                else:shutil.copyfile(item,target)
        write(out/'workspace-report.json',report)
        require(read(out/'workspace-report.json')==canonical(compare(out/'workspace-browser',out/'workspace-native',baseline,out/'workspace-performance',workspace_ident,baseline_ident))+b'\n','Workspace independent recomputation drift')
        roster(out,LEGACY_PARTS|WORKSPACE_PARTS|{'workspace-report.json'})
    except BaseException:
        # No combined success artifact may survive a failed join. Original
        # immutable part artifacts are retained on GitHub for diagnostics.
        shutil.rmtree(out);raise


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('browser','verify-browser','native','performance','compare','verify','prepare','merge'));p.add_argument('--out',type=Path);p.add_argument('--browser-path');p.add_argument('--browser',type=Path);p.add_argument('--native',type=Path);p.add_argument('--baseline',type=Path);p.add_argument('--performance',type=Path);p.add_argument('--legacy',type=Path);p.add_argument('--workspace',type=Path);a=p.parse_args()
    if a.mode=='prepare':prepare_parallel();return
    require(a.out is not None,'Workspace output required')
    if a.mode=='merge':
        import native_smoke as n
        require(a.legacy is not None and a.workspace is not None and a.baseline is not None,'Calibration partition inputs required')
        merge_parts(a.legacy,a.workspace,a.baseline,a.out,n.expected_identity());return
    if a.mode=='browser':browser(a.out,a.browser_path);return
    import native_smoke as n
    if a.mode=='verify-browser':verify_browser(a.out,None if a.browser_path else n.expected_identity());return
    if a.mode=='performance':performance(a.out);return
    require(a.browser is not None,'Workspace browser evidence required')
    if a.mode=='native':native(a.out,a.browser);return
    from rerun_artifacts import identity_for
    ident=n.expected_identity()
    require(a.native is not None and a.baseline is not None and a.performance is not None,'Workspace native/baseline/performance required');data=canonical(compare(a.browser,a.native,a.baseline,a.performance,identity_for(a.native,ident),identity_for(a.baseline,ident)))+b'\n'
    if a.mode=='compare':
        with a.out.open('xb') as f:f.write(data)
    else:require(read(a.out)==data,'Workspace independent recomputation drift')
    print('UXM_WORKSPACE_'+a.mode.upper()+f'_PASS {len(cases())}; REVIEW_PENDING',flush=True)
if __name__=='__main__':main()
