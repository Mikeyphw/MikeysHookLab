"""Prospective UX-M01 review acquisition. Frozen reference bytes never change.

Two independent browser runs exercise exact original cases plus shell extensions.
No result from this program admits a route, performance limit or native golden.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import statistics
from pathlib import Path
from qualification import canonical, require, strict_json
import uxm_contract as u
import uxm_reference as ref

ROOT=u.ROOT
FOLDER=ROOT/u.REL/'review-candidates/f07'
REVIEW='PENDING_REVIEW'
# Use the same software raster path in every independent browser acquisition.
RASTER_ARGS=('--no-sandbox','--disable-gpu','--disable-gpu-compositing','--disable-skia-runtime-opts','--disable-partial-raster','--disable-threaded-animation','--disable-threaded-scrolling','--run-all-compositor-stages-before-draw')

# Real input and real hit-testing, including offscreen actions. Never force-click.
HIT=r'''e => {
 const r=e.getBoundingClientRect(), x=(r.left+r.right)/2, y=(r.top+r.bottom)/2;
 const hit=document.elementFromPoint(x,y);
 return Boolean(hit && e.contains(hit) && x>=0 && x<innerWidth && y>=0 && y<innerHeight);
}'''
CHROME=r'''() => {
 const main=document.querySelector('.main').getBoundingClientRect(), nav=document.querySelector('#bottom'), nr=nav.getBoundingClientRect(), rail=document.querySelector('#rail');
 const mobile=getComputedStyle(nav).display!=='none';
 return {mobile, rail:getComputedStyle(rail).display!=='none', content:[main.x,main.y,main.right,main.bottom], nav:mobile?[nr.x,nr.y,nr.right,nr.bottom]:null, viewport:[innerWidth,innerHeight], overflow:document.documentElement.scrollWidth>innerWidth || document.querySelector('.main').scrollWidth>main.width+1};
}'''
COLLECT=ref.COLLECT.replace("'aria-expanded','aria-checked'", "'aria-expanded','aria-checked','aria-pressed'").replace("visible:r.bottom>0&&r.right>0&&r.top<innerHeight&&r.left<innerWidth", "visible:(()=>{let a=r;const main=e.closest('.main'), m=main?.getBoundingClientRect();const l=Math.max(0,a.left,m?.left??0),t=Math.max(0,a.top,m?.top??0),rr=Math.min(innerWidth,a.right,m?.right??innerWidth),bb=Math.min(innerHeight,a.bottom,m?.bottom??innerHeight);if(rr<=l||bb<=t)return false;const hit=document.elementFromPoint((l+rr)/2,(t+bb)/2);return Boolean(hit&& (e.contains(hit)||hit.contains(e)));})()")

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def jsonfile(p): return strict_json(p.read_bytes())
def write(p,obj): p.write_bytes(canonical(obj)+b'\n')

def performance_proposal():
    from uxm_calibration import OPS
    p=jsonfile(FOLDER/'performance-proposal.json');require(p['schema']=='hooklab.uxm.performance-proposal.v1' and p['approval']==REVIEW and p['enforced'] is False and p['unmeasured_routes']=='PENDING_MEASUREMENT','Performance approval drift');require(set(p['operations'])==set(OPS),'Performance proposal roster drift')
    for row in p['operations'].values():
        v=row['samples_ns'];require(type(v) is list and len(v)==6 and all(type(x) is int and x>0 for x in v),'Invalid proposed timing samples');require(row['max_ns']==max(v) and row['median_ns']==statistics.median(v) and row['proposed_cap_ns']==((max(v)*5+199999999)//200000000)*50000000,'Invalid proposed cap derivation')
    return p

def browser_cases():
    performance_proposal()
    original=[x for x in u.validate()['cases'] if x['owner']=='UX-M01']
    require(len(original)==11,'UX-M01 roster drift')
    extensions=jsonfile(FOLDER/'shell-cases.json')
    require(extensions['approval']==REVIEW and extensions['native_admission'] is False,'No extension approval')
    cases=original+extensions['cases']
    require(len({x['id'] for x in cases})==len(cases),'Duplicate prospective case')
    return cases

def verify_chrome(c):
    require(c['overflow'] is False and c['mobile'] != c['rail'],'Invalid responsive chrome')
    if c['mobile']:
        require(c['content'][3]<=c['nav'][1] and c['nav'][3]<=c['viewport'][1]+0.01,'Bottom navigation overlays content')

def verify_filter_state(data,case):
    states={x['action']:x['state'].get('aria-pressed') for x in data['components'] if (x['action'] or '').startswith('filter:')}
    if states:
        expected='filter:Installed'
        for step in case['steps']:
            if step['op']=='click':
                import re
                m=re.search(r'data-action="(filter:[A-Za-z -]+)"',step['selector'])
                if m:expected=m.group(1)
        require(len(states)==4 and states.get(expected)=='true' and list(states.values()).count('true')==1 and list(states.values()).count('false')==3,'Wrong selected filter or missing state')

def reachable(page):
    # Verify each shown action after real scrolling, then restore the scroll position.
    # Check the actual hit target rather than intersection of rectangles.
    selector='#content button[data-action], #content input, #content select, #top button[data-action], #bottom button[data-action], #rail button[data-action]'
    actions=page.locator(selector+':visible')  # CSS :visible belongs to final selector only; recheck each.
    result=[]
    original=page.locator('.main').evaluate('e=>e.scrollTop')
    for node in actions.all():
        if not node.is_visible() or not node.is_enabled(): continue
        node.evaluate("e=>e.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'})")
        require(node.evaluate(HIT),'Action cannot be reached: '+str(node.get_attribute('data-action') or node.get_attribute('id')))
        result.append(node.get_attribute('data-action') or node.get_attribute('data-change') or node.get_attribute('id') or node.get_attribute('aria-label'))
    page.locator('.main').evaluate('(e,y)=>e.scrollTop=y',original)
    require(all(type(v) is str and v for v in result),'Unidentified reachable action')
    return result

def capture(out, executable=None, neutral_out=None):
    from playwright.sync_api import sync_playwright, expect
    out.mkdir(parents=True,exist_ok=False);cases=browser_cases(); roster=[]
    if neutral_out is not None:neutral_out.mkdir(parents=True,exist_ok=False)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=executable,headless=True,args=list(RASTER_ARGS))
        for c in cases:
            w,h=c['viewport'];ctx=browser.new_context(viewport={'width':w,'height':h},device_scale_factor=1,locale='en-US',timezone_id='UTC',reduced_motion='reduce')
            ctx.route('**/*',lambda r:r.abort());page=ctx.new_page();page.set_default_timeout(5000);expect.set_options(timeout=3000)
            page.set_content((ROOT/u.REL/'hooklab-ux-interactive.html').read_text());page.add_style_tag(path=FOLDER/'scroll.css');page.add_script_tag(path=FOLDER/'scroll.js');page.evaluate('document.fonts.ready')
            if c.get('font_scale',1)!=1:
                # Scale every declared text size in the prospective environment;
                # no fake density or screenshot scaling.
                page.add_style_tag(content='body{zoom:'+str(c['font_scale'])+'}')
            ref.exercise(page,c)
            if page.locator('#toast').is_visible():page.locator('#toast').wait_for(state='hidden',timeout=5000)
            chrome=page.evaluate(CHROME);verify_chrome(chrome)
            hits=reachable(page);page.mouse.move(0,0);page.add_style_tag(content='*{caret-color:transparent!important}');page.evaluate('() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
            data=page.evaluate(COLLECT);verify_filter_state(data,c)
            # Exact original semantic roster except newly observed filter state.
            if c['id'] in u.validate()['semantics']:
                before=u.validate()['semantics'][c['id']]['components'];current=[]
                for x in data['components']:
                    row={k:x[k] for k in u.SEMANTIC_KEYS};row['state']={k:v for k,v in row['state'].items() if k!='aria-pressed'};current.append(row)
                require(before==current,'Prospective semantic drift '+c['id'])
            data.update(case=c['id'],journey_steps=len(c['steps']),reachable=hits,chrome=chrome,approval=REVIEW)
            write(out/(c['id']+'.json'),data)
            page.screenshot(path=out/(c['id']+'.png'),animations='disabled',caret='hide')
            if neutral_out is not None:
                from uxm_route_calibration import collect
                collect(page,c,data,neutral_out/(c['id']+'.json'))
            roster.append(c['id']);ctx.close();print('UXM_F07_BROWSER_PASS',c['id'],flush=True)
        browser.close()
    write(out/'roster.json',roster)

def records(folder):
    from uxm_visual import image
    cases=browser_cases();ids=[x['id'] for x in cases];require(jsonfile(folder/'roster.json')==ids,'Prospective roster mismatch')
    require({p.name for p in folder.iterdir()}=={'roster.json'}|{i+ext for i in ids for ext in ('.png','.json')},'Prospective artifact roster mismatch')
    result={}
    for c in cases:
        key=c['id'];p=folder/(key+'.json');j=jsonfile(p);require(j['case']==key and j['approval']==REVIEW and j['journey_steps']==len(c['steps']) and j['viewport']==c['viewport'],'Prospective case mismatch')
        verify_chrome(j['chrome']);verify_filter_state(j,c);require(j['reachable'],'Missing reachability proof');image(folder/(key+'.png'),c['viewport']);result[key]={'json':sha(p),'png':sha(folder/(key+'.png'))}
    return result

def verify_pair(out):
    a=records(out/'first');b=records(out/'second');require(a==b,'Independent browser evidence differs');return a

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('browser','verify'));p.add_argument('--out',type=Path,required=True);p.add_argument('--browser-path');p.add_argument('--neutral-layouts',type=Path);a=p.parse_args()
    if a.mode=='browser':
        a.out.mkdir(parents=True,exist_ok=False)
        if a.neutral_layouts is not None:a.neutral_layouts.mkdir(parents=True,exist_ok=False)
        capture(a.out/'first',a.browser_path,a.neutral_layouts/'first' if a.neutral_layouts else None);capture(a.out/'second',a.browser_path,a.neutral_layouts/'second' if a.neutral_layouts else None)
        ident={'engine':'LOCAL_BROWSER_OVERRIDE'} if a.browser_path else {**__import__('native_smoke').expected_identity(),'engine':'PINNED_PLAYWRIGHT'}
        write(a.out/'binding.json',{**ident,'reference_sha256':u.HTML_SHA,'extensions':{name:sha(FOLDER/name) for name in ('scroll.css','scroll.js','shell-cases.json','performance-proposal.json')},'approval':REVIEW,'records':verify_pair(a.out)})
    else:
        j=jsonfile(a.out/'binding.json');require(j['reference_sha256']==u.HTML_SHA and j['approval']==REVIEW and j['records']==verify_pair(a.out),'F07 binding mismatch')
        require(j['extensions']=={name:sha(FOLDER/name) for name in ('scroll.css','scroll.js','shell-cases.json','performance-proposal.json')},'F07 extension identity drift')
        if not a.browser_path:
            require(all(j.get(k)==v for k,v in __import__('native_smoke').expected_identity().items()) and j['engine']=='PINNED_PLAYWRIGHT','Hosted F07 identity drift')
    print('UXM_F07_BROWSER_REPEAT_PASS; REVIEW_PENDING',flush=True)
if __name__=='__main__':main()
