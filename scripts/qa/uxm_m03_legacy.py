"""Acquire original UX-M03 legacy configuration journey timings on the pinned, test-only predecessor.
No production migration, native golden approval, or physical LSPosed authorization.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import native_smoke as n
import uxm_calibration as c
import uxm_full_calibration as full
from qualification import git, require
from uxm_m01_legacy import BASE, TREE, performance_proposal

METHOD = c.TEST + 'm03LegacyEditorPerformance'
OPS = tuple(module + '-' + operation for module in ('chatgpt', 'wordmaster') for operation in ('profile-create', 'profile-activate', 'override-set', 'override-inherit', 'review-dispatch', 'profile-remove', 'profile-management', 'configuration-review-and-save'))
# The original app lacks conflict-resolution and durable process-death restoration.
# A synthetic framework can measure existing save transport only; never admit new routes.
UNMEASURED = ('configuration-conflict-resolution', 'draft-process-death-restoration')
SCHEMA = 'hooklab.uxm.m03-legacy-editor.v3'
MODULES = ('chatgpt','wordmaster')
CONFLICT_OPS = tuple(m+'-configuration-conflict-resolution-'+a for m in MODULES for a in ('keep','reload'))
REFERENCE_FILES = ('reference-conflict.json',)+tuple(f'reference-{phase}-{m}-{i}.json' for m in MODULES for i in range(1,4) for phase in ('stage','restore'))

def nonce(identity,module,i):
    return f"{identity['run_id']}-{identity['run_attempt']}-{module}-{i}"

def reference_digest(module):
    if module=='chatgpt':
        hook='chatgpt.codeblock.termux.handoff';default={'show_run':True,'layout_diagnostics':True,'tap_interval_ms':500};quiet={'show_run':False,'layout_diagnostics':False,'tap_interval_ms':1200}
    else:
        require(module=='wordmaster','Unknown reference module');hook='wordmaster.night.filter';default={'custom':False,'opacity':100,'tone':'navy'};quiet={'custom':True,'opacity':80,'tone':'warm'}
    doc={'schema':'hooklab.module.configuration.v1','module':module,'hook':hook,'active':'quiet','overrides':{},'profiles':{'default':default,'quiet':quiet}}
    return hashlib.sha256(json.dumps(doc,separators=(',',':')).encode()).hexdigest()

def reference_binding(out,identity,source,state):
    common={'source':source['probe_sha'],'reference_only':True,'before_state_sha256':state,'after_state_sha256':state}
    def exact(row,expected,extra):
        require(set(row)==set(expected)|set(extra) and all(type(row[k]) is type(v) and row[k]==v for k,v in expected.items()),'M03 reference state/identity drift')
    conflict=c.obj(out/'reference-conflict.json');exact(conflict,{**common,'unit':'nanoseconds'},('samples',))
    require(set(conflict['samples'])==set(CONFLICT_OPS),'M03 reference conflict roster drift')
    samples=dict(conflict['samples']);pids=[]
    for module in MODULES:
        timings=[]
        for i in range(1,4):
            stage=c.obj(out/f'reference-stage-{module}-{i}.json');restore=c.obj(out/f'reference-restore-{module}-{i}.json')
            expected={**common,'module':module,'nonce':nonce(identity,module,i),'document_sha256':reference_digest(module),'editing':'quiet'}
            exact(stage,expected,('pid',));exact(restore,expected,('previous_pid','restored_pid','nanoseconds'))
            a,b=stage['pid'],restore['restored_pid'];require(type(a) is int and type(b) is int and a>0 and b>0 and a!=b and type(restore['previous_pid']) is int and restore['previous_pid']==a,'M03 reference process identity drift')
            pids.extend((a,b));timings.append(restore['nanoseconds'])
        samples[module+'-draft-process-death-restoration']=timings
    require(len(set(pids))==len(pids),'M03 reference process replay')
    return {'method':'NEUTRAL_PREIMPLEMENTATION_PENDING_REVIEW','files':{name:c.sha(out/name) for name in REFERENCE_FILES},'samples':samples,'prospective_caps_ns':{op:performance_proposal(values) for op,values in samples.items()},'reviewed':False,'production_admission':False}

FIXTURES = (
    ('app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmPlatformCalibrationTest.java',
     '0cd1964d4224cd4129fe9fded94760d3b87fd191149555518b3a87e980854e5a',
     'm03-legacy-platform.java.inc', b'    @Test public void realActivityPerformance()throws Exception{'),
    ('app/src/androidTest/java/com/mikeyphw/hooklab/packs/ChatGptProfileFixture.java',
     '1a666cdd5f0e0a2b3e8abc8140d273915e8943434fcecd11c8a5cbba6c543961',
     'm03-legacy-editor.java.inc', b'    public static void exercise(ActivityScenario<PackManagerActivity> scenario){'))


HISTORICAL_FIXTURE_COMMIT = '13da16b1b47ef46e265dc06685cde6855b73559f'
HISTORICAL_FIXTURE_HASHES = {'m03-legacy-platform.java.inc': '90e5c087f1b0bf99dad8b02ae09765e705403134bb2872b2a33596da90aadf82', 'm03-legacy-editor.java.inc': '5a2ab45d967cceea789e2b692494553cf1536b9b6ed03578748ecd90e654723d'}

def historical_fixture(root, fixture):
    data=git(root,"show",HISTORICAL_FIXTURE_COMMIT+":scripts/qa/fixtures/"+fixture,raw=True)
    require(hashlib.sha256(data).hexdigest()==HISTORICAL_FIXTURE_HASHES[fixture],"M03 historical fixture drift")
    return data

def derive(root):
    require(git(root,'rev-parse',BASE+'^{tree}')==TREE,'M03 predecessor tree drift')
    git(root,'merge-base','--is-ancestor',BASE,'HEAD')
    replacements={}
    for path,sha,fixture,anchor in FIXTURES:
        old=git(root,'show',BASE+':'+path,raw=True)
        require(hashlib.sha256(old).hexdigest()==sha and old.count(anchor)==1,'M03 original fixture drift '+path)
        snippet=historical_fixture(root,fixture)
        require(bool(snippet) and snippet.endswith(b'\n') and snippet not in old,'M03 fixture insertion drift')
        replacements[path]=old.replace(anchor,snippet+anchor,1)
    with tempfile.TemporaryDirectory() as temp:
        env={**os.environ,'GIT_INDEX_FILE':str(Path(temp)/'index'),'GIT_NO_REPLACE_OBJECTS':'1','GIT_CONFIG_NOSYSTEM':'1',
             'GIT_AUTHOR_NAME':'HookLab QA','GIT_AUTHOR_EMAIL':'qa@hooklab.invalid','GIT_COMMITTER_NAME':'HookLab QA','GIT_COMMITTER_EMAIL':'qa@hooklab.invalid',
             'GIT_AUTHOR_DATE':'2026-12-01T00:00:00Z','GIT_COMMITTER_DATE':'2026-12-01T00:00:00Z'}
        def run(*args,data=None):
            p=subprocess.run(['git','-C',str(root),*args],input=data,check=False,capture_output=True,timeout=60,env=env)
            require(p.returncode==0,'M03 predecessor derivation failed: '+args[0]);return p.stdout.decode().strip()
        run('read-tree',BASE)
        for path,content in replacements.items():
            blob=run('hash-object','-w','--stdin',data=content);run('update-index','--cacheinfo','100644',blob,path)
        tree=run('write-tree');commit=run('-c','commit.gpgsign=false','commit-tree',tree,'-p',BASE,data=b'M03 test-only predecessor editor component timing probe\n')
    require(set(git(root,'diff','--name-only',BASE,commit).splitlines())==set(replacements) and git(root,'rev-parse',commit+'^')==BASE,'M03 production predecessor drift')
    require(all(git(root,'show',commit+':'+p,raw=True)==v for p,v in replacements.items()),'M03 derived test bytes drift')
    return {'base_sha':BASE,'base_tree':TREE,'probe_sha':commit,'probe_tree':tree,'probe_files':{p:hashlib.sha256(v).hexdigest() for p,v in replacements.items()}}


def binding(out, identity, source, env, app, test, before, after):
    n.validate_environment(env)
    require(before==after and set(before)=={'size','rotation_state','viewport'} and full.valid_rotation_state(before['rotation_state']),'M03 display restoration drift')
    v=before['viewport']
    require(set(v)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and v['source']==source['probe_sha'] and v['hardware_accelerated'] is True and v['density']==2 and v['rotation']==0 and v['screen_px']==[env['width_px'],env['height_px']] and full.natural_size(v['screen_px'],v['rotation'])==(before['size'][1] or before['size'][0]),'M03 viewport drift')
    require(all(re.fullmatch('[0-9a-f]{64}',h) for h in (app,test)),'M03 APK hash drift')
    row=c.obj(out/'performance.json')
    require(set(row)=={'source','unit','real_activity','scope','synthetic_framework_only','independent_fixture_server_readback','cancel_no_write','installed_state_unchanged','appearance_unchanged','before_state_sha256','after_state_sha256','samples'} and row['source']==source['probe_sha'] and row['unit']=='nanoseconds' and row['real_activity'] is True and row['scope']=='legacy-m03-synthetic-service' and row['synthetic_framework_only'] is True and row['independent_fixture_server_readback'] is True and row['cancel_no_write'] is True and row['installed_state_unchanged'] is True and row['appearance_unchanged'] is True and re.fullmatch('[0-9a-f]{64}',row['before_state_sha256']) and row['before_state_sha256']==row['after_state_sha256'] and set(row['samples'])==set(OPS),'M03 measurement/state drift')
    caps={op:performance_proposal(row['samples'][op]) for op in OPS}
    return {'schema':SCHEMA,'acquisition_identity':identity,'predecessor':source,'environment':env,'app_apk_sha256':app,'test_apk_sha256':test,'display_before':before,'display_after':after,'performance_sha256':c.sha(out/'performance.json'),'samples':row['samples'],'synthetic_service_prospective_caps_ns':caps,'new_actions_without_predecessor':list(UNMEASURED),'neutral_reference':reference_binding(out,identity,source,row['before_state_sha256']),'admission':False,'physical_framework_qualified':False}


def verify(root,out,identity):
    c.roster(out,('performance.json','binding.json',*REFERENCE_FILES));b=c.obj(out/'binding.json')
    require(b==binding(out,identity,derive(root),b['environment'],b['app_apk_sha256'],b['test_apk_sha256'],b['display_before'],b['display_after']),'M03 binding drift')
    return b


def main():
    p=argparse.ArgumentParser(description="Verify immutable historical M03 evidence only")
    p.add_argument('mode',choices=('verify',));p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    verify(c.ROOT,a.out,n.expected_identity());print('M03_PREDECESSOR_AND_NEUTRAL_REFERENCE_REHASHED_NOT_ADMISSION',flush=True)

if __name__=='__main__':main()
