"""Source-bound *candidate* journeys; not native admission or approved goldens.

Use real route IDs, fixture readback and actual app package identity. The frozen
reference and approved admission ledger are never rewritten by this acquisition.
"""
from qualification import require
import uxm_contract as u
from uxm_admission import native_step
REVIEW_SHA='506ff6da74459925980577bce5bf92985b29e0eacbc524c1c6860a096b27a9aa'


def expect(identity, **predicates):
    return {'op':'expect','id':identity+'#1',**predicates}


def nav(name, title):
    return [{'op':'click','id':'nav:'+name+'#1','action':'nav:'+name,'destination':'h1:'+title+'#1'},
            expect('h1:'+title,text=title),expect('nav:'+name,selected=True)]


def fill(value):
    return {'op':'text','id':'search#1','value':value}


def filter_steps(name):
    return [{'op':'click','id':'filter:'+name+'#1','action':'filter:'+name,'destination':'search#1'},
            expect('filter:'+name,selected=True)]


def specs(contract,root=u.ROOT):
    """Return exact prospective roster only on the migrated catalog source."""
    marker=root/'app/src/main/java/com/mikeyphw/hooklab/ui/UnifiedCatalog.java'
    if not marker.is_file() or 'cases' not in contract:return {}
    path=u.REL+'calibration/m01-technical-review.json'
    require(u.digest(u.read(root,path))==REVIEW_SHA,'M01 technical review drift')
    review=u.load(root,path)
    require(review['native_admission'] is False and review['visual_approved'] is False,'Candidate review must not claim approval')
    frozen={r['id']:r for r in contract['cases'] if r['owner']=='UX-M01'}
    # Use the real package ID; do not substitute prototype app aliases in evidence.
    base=nav('modules','Modules')
    base+=[{'op':'await','id':'module:chatgpt#1','contains':'Update available'}]
    apps=nav('apps','Apps')+[expect('app:com.openai.chatgpt',visible=True)]
    cases={
        'home':('catalog-readback-debug',nav('home','Home'),'h1:Home#1'),
        'modules':('catalog-signed-readback-debug',base,'h1:Modules#1'),
        'modules-search':('catalog-signed-readback-debug',base+[fill('Word Master'),expect('module:wordmaster',visible=True),expect('module:chatgpt',count=0),expect('search',focused=True)],'h1:Modules#1'),
        'modules-empty':('catalog-signed-readback-debug',base+[fill('no-matching-module'),expect('empty',text='No modules match this filter.'),expect('module:chatgpt',count=0)],'h1:Modules#1'),
        'modules-updates':('catalog-signed-readback-debug',base+filter_steps('Updates')+[expect('module:chatgpt',visible=True),expect('module:wordmaster',count=0)],'h1:Modules#1'),
        'modules-attention':('catalog-signed-readback-debug',base+filter_steps('Needs attention')+[expect('module:wordmaster',visible=True)],'h1:Modules#1'),
        'modules-enabled':('catalog-signed-readback-debug',base+filter_steps('Enabled')+[expect('module:chatgpt',visible=True)],'h1:Modules#1'),
        'apps':('catalog-readback-debug',apps,'h1:Apps#1'),
        'apps-empty':('catalog-readback-debug',apps+[fill('no-matching-app'),expect('empty',text='No matching apps'),expect('app:com.openai.chatgpt',count=0)],'h1:Apps#1'),
        'modules-compact':('catalog-signed-readback-debug',base,'h1:Modules#1'),
        'modules-360':('catalog-signed-readback-debug',base,'h1:Modules#1'),
    }
    require(set(cases)==set(frozen)==set(review['cases']),'M01 case roster drift')
    result={}
    for key,row in frozen.items():
        fixture,steps,capture=cases[key]
        measured=review['cases'][key]
        require(measured['viewport']==row['viewport'] and measured['theme']==row['theme'],'M01 review viewport drift')
        for step in steps:native_step(step)
        result[key]={'fixture':fixture,'steps':steps,'viewport':row['viewport'],'theme':row['theme'],
                     'capture_root':capture,'region_bounds':{name:r['bounds'] for name,r in measured['regions'].items()}}
    return result


def pending_specs(contract,root=u.ROOT):
    return {k:v for k,v in specs(contract,root).items() if k not in contract['activation']['native_cases']}
