"""Local exact-byte interop fixtures, not hosted or physical acceptance."""
import copy
import hashlib
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import zipfile

# The native whole-module runner imports by qualified path; discovery adds this
# directory automatically. Keep the same local fixture imports in both modes.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import module_release as release
from module_sources import ROSTER, manifest, settings_schema
from qualification import CASES, REPO, canonical
from test_mod02_pack import fixture_dex

ROOT=pathlib.Path(__file__).resolve().parents[2]

def digest(b):return hashlib.sha256(b).hexdigest()

class DistributionChecks(unittest.TestCase):
    def test_release_plan(self):
        a={m:'a'*64 for m in ROSTER};first=release.release_plan(a,None);self.assertEqual(set(first),set(ROSTER))
        rows=[{'manifest':{'module_id':m,'version':v['version']},'input_sha256':v['input_sha256'],'sha256':'b'*64} for m,v in first.items()]
        old={'modules':rows,'revoked':[]};self.assertEqual(release.release_plan(a,old),{})
        self.assertEqual(set(release.release_plan({**a,'chatgpt':'c'*64},old)),{'chatgpt'})
        self.assertEqual(set(release.release_plan({m:'c'*64 for m in a},old)),set(ROSTER))
        self.assertEqual(set(release.release_plan(a,{**old,'revoked':['b'*64]})),set(ROSTER))

    def test_signed_index_and_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);inputs=p/'inputs';inputs.mkdir();classes=p/'classes';classes.mkdir();cli=p/'hooklabctl';key=p/'key.pem';private=p/'private.der';public=p/'public.der'
            def run(*args,ok=True,cwd=ROOT):
                r=subprocess.run(list(map(str,args)),cwd=cwd,capture_output=True,text=True,check=False,timeout=120);self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr);return r.stdout
            run('openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:3072','-out',key)
            run('openssl','pkcs8','-topk8','-nocrypt','-in',key,'-outform','DER','-out',private);private.chmod(0o600)
            run('openssl','pkey','-in',key,'-pubout','-outform','DER','-out',public)
            run('go','build','-o',cli,'./cmd/hooklabctl',cwd=ROOT/'tools/hooklabctl')
            sources=sorted(ROOT.glob('sdk/src/main/java/**/*.java'))+sorted(ROOT.glob('runtime/src/main/java/**/*.java'))+[ROOT/'scripts/qa/Mod04DistributionChecks.java',ROOT/'scripts/qa/Mod02PackChecks.java',ROOT/'app/src/main/java/com/mikeyphw/hooklab/packs/distribution/GithubRepository.java']+[ROOT/'app/src/main/java/com/mikeyphw/hooklab'/x for x in ('core/TweakSpec.java','core/TweakCompatibility.java','core/HookGroupCatalog.java','ui/FrameworkSnapshot.java','ui/UnifiedCatalog.java','ui/CatalogUpdates.java','packs/RepositoryPresentation.java')]
            run('javac','--release','17','-Xlint:all','-Werror','-d',classes,*sources)
            gates={g:{'verdict':'PASS','job_result':'success'} for g in ('source','android','ci24','terminal','design','visual','adaptive','go')};gates['functional']={'verdict':'NOT_APPLICABLE','job_result':'skipped'}
            q={'schema':'hooklab.qualification.receipt.v1','repository':REPO,'source_sha':'a'*40,'source_tree':'b'*40,'run_id':'123','run_attempt':'1','overall':'PASS_TARGETED_HOSTED','plan_sha256':'e'*64,'visual_partition':'workspace-v1','adaptive_profile':'phone-v1','gates':gates,'adaptive_cases':sorted(CASES),'physical_device_qualified':False,'release_qualified':False,'visual_approved':False}
            qb=canonical(q);qh=digest(qb);(inputs/(qh+'.json')).write_bytes(qb)
            from phone_scope import ALL_CASES
            profiles=p/'profiles';profiles.mkdir()
            unmarked={k:v for k,v in q.items() if k!='adaptive_profile'}
            cases=sorted(CASES)
            receipts={'phone':q,'legacy':{**unmarked,'adaptive_cases':sorted(ALL_CASES)},
                      'unmarked':unmarked,'missing':{**q,'adaptive_cases':cases[1:]},
                      'wide':{**q,'adaptive_cases':sorted(ALL_CASES)},
                      'unknown':{**q,'adaptive_profile':'unknown'},'null':{**q,'adaptive_profile':None},
                      'duplicate':{**q,'adaptive_cases':cases[1:]+[cases[1]]}}
            for name,receipt in receipts.items():(profiles/(name+'.json')).write_bytes(canonical(receipt))
            run('java','-cp',f'{classes}:{ROOT/"runtime/src/main/resources"}','Mod04DistributionChecks','profiles',profiles,REPO)
            def row(module,version,asset):
                m=manifest(module,version=version);pr={'schema':'hooklab.pack.provenance.v1','source_sha':'a'*40,'source_tree':'b'*40,'run_id':123,'run_attempt':1,'settings_schema':settings_schema(module),'channel':'personal'}
                mf=p/'manifest.json';mf.write_bytes(canonical(m));pf=p/'provenance.json';pf.write_bytes(canonical(pr));dex=p/'classes.dex';dex.write_bytes(fixture_dex(('L'+m['entrypoint'].replace('.','/')+';').encode()));pack=p/(str(asset)+'.hookpack')
                run(cli,'module','pack',mf,pf,dex,private,pack);b=pack.read_bytes();h=digest(b);(inputs/(h+'.hookpack')).write_bytes(b)
                return {'manifest':m,'provenance':pr,'tag':f'hooklab-module-{module}-v{version}','asset_id':asset,'sha256':h,'size':len(b),'qualification_asset_id':asset+100,'qualification_sha256':qh,'qualification_size':len(qb),'workflow_id':425729236,'input_sha256':'c'*64,'changelog':'Local fixture'}
            a=row('chatgpt','1.2.0',1);b=row('obtainx','1.2.0',2);c=row('chatgpt','1.2.1',3)
            base={'schema':'hooklab.distribution.index.v1','repository':REPO,'revision':1,'issued_at':1000,'expires_at':2000,'modules':[a,b],'revoked':[]}
            def sign(name,obj,ok=True):
                f=p/(name+'.json');raw=p/(name+'-payload.json');raw.write_bytes(canonical(obj));run(cli,'index','sign',raw,private,inputs,f,ok=ok);return f
            i=sign('first',base);j=sign('second',{**base,'revision':2,'modules':[a,b,c]});removed=sign('removed',{**base,'revision':3,'modules':[a,b]});equiv=sign('equiv',{**base,'revision':2,'modules':[a,b,c],'issued_at':1001});missing=sign('missing',{**base,'revision':3,'modules':[a,c]})
            sign('duplicate',{**base,'modules':[a,a]},False);sign('wrong-hash',{**base,'modules':[{**a,'sha256':'d'*64}]},False)
            run(cli,'index','verify',i,public);run('java','-cp',f'{classes}:{ROOT/"runtime/src/main/resources"}','Mod04DistributionChecks','fixture',i,public,REPO,inputs,j,removed,equiv,missing,p/'store')
            bad=p/'tamper.json';x=json.loads(i.read_bytes());x['signature']=('B' if x['signature'][0]=='A' else 'A')+x['signature'][1:];bad.write_bytes(canonical(x));run(cli,'index','verify',bad,public,ok=False)
            print('MOD04_GO_JAVA_INDEX_AND_TRANSACTION_PASS local synthetic payloads')

            # Exercise the production release coordinator through a remote boundary
            # that cannot publish outside this process, including interrupted resume.
            personal=p/'personal';personal.mkdir();signed=p/'signed';signed.mkdir();(signed/'publisher-test.der').write_bytes(public.read_bytes())
            ident={'source_sha':'a'*40,'source_tree':'b'*40,'run_id':123,'run_attempt':1}
            for m in sorted(ROSTER):
                d=personal/m;d.mkdir();md=manifest(m);(d/'manifest.json').write_bytes(canonical(md));(d/'classes.dex').write_bytes(fixture_dex(('L'+md['entrypoint'].replace('.','/')+';').encode()))
                prov={'schema':'hooklab.pack.provenance.v1',**ident,'settings_schema':settings_schema(m),'channel':'personal'};(d/'provenance.json').write_bytes(canonical(prov));tp=d/'test.json';tp.write_bytes(canonical({**prov,'channel':'test'}));args=[]
                if m in ('chatgpt',):
                    (d/'ui.dex').write_bytes(fixture_dex(('Lcom/mikeyphw/hooklab/moduleui/'+m+'/Provider;').encode()));(d/'ui-resources.json').write_bytes((ROOT/'modules'/m/'ui/resources.json').read_bytes());args=['--ui-dex',d/'ui.dex','--ui-resources',d/'ui-resources.json']
                run(cli,'module','pack',d/'manifest.json',tp,d/'classes.dex',private,signed/(m+'.hookpack'),*args);tp.unlink()
            (signed/'receipt.json').write_bytes(canonical({'schema':'hooklab.mod02.hosted.v1',**ident,'status':'SIGNED_TEST_PACKS_VERIFIED_NOT_ACTIVATED','files':{f.name:digest(f.read_bytes()) for f in signed.iterdir()}}))
            class Remote:
                def __init__(self,source=None,offset=100):self.rows=[];self.data={};self.events=[];self.fail=True;self.source=source or ident['source_sha'];self.offset=offset
                def releases(self):return copy.deepcopy(self.rows)
                def tag(self,tag):
                    for row in self.rows:
                        if row['tag_name']==tag and not row['draft']:return {'object':{'type':'commit','sha':self.source,'url':'fixture'}}
                def asset(self,aid,size,sha):
                    b=self.data[aid];assert len(b)==size and digest(b)==sha;return b
                def mutate(self,path,body,method='POST'):
                    if method=='POST':
                        row={**body,'id':len(self.rows)+1,'assets':[]};self.rows.append(row);return copy.deepcopy(row)
                    row=self.rows[int(path.rsplit('/',1)[1])-1];assert row['draft'];row['draft']=False;self.events.append(row['tag_name']);return copy.deepcopy(row)
                def upload(self,rid,name,path):
                    if name=='hooklab-index.json' and self.fail:self.fail=False;raise ValueError('injected index upload interruption')
                    b=path.read_bytes();aid=len(self.data)+self.offset;self.data[aid]=b;row={'id':aid,'name':name,'state':'uploaded','size':len(b),'digest':'sha256:'+digest(b)};self.rows[rid-1]['assets'].append(row);return copy.deepcopy(row)
                def json(self,path):return {'object':{'sha':self.source}}
            remote=Remote();qual=inputs/(qh+'.json')
            def publish(name):
                work=p/name;work.mkdir();release.sign_and_publish(remote,ident,personal,qual,classes,work,cli,private,public)
            with self.assertRaisesRegex(ValueError,'injected index upload'):publish('release-first')
            self.assertEqual(len(remote.events),len(ROSTER));self.assertTrue(all('module-' in e for e in remote.events));self.assertTrue(remote.rows[-1]['draft'])
            publish('release-resume');self.assertEqual(len(remote.events),len(ROSTER)+1);self.assertEqual(remote.events[-1],'hooklab-index-r1');self.assertEqual(len(remote.data),2*len(ROSTER)+1)
            publish('release-noop');self.assertEqual(len(remote.events),len(ROSTER)+1);self.assertEqual(len(remote.data),2*len(ROSTER)+1)
            # SEP07: transfer a real signed historical index and immutable assets
            # through two isolated repository providers. Reuse its exact signer.
            destination='f'*40;target=Remote(destination,10000)
            def transfer(name):
                work=p/name;work.mkdir();release.sign_and_publish(target,ident,personal,qual,classes,work,cli,private,public,legacy=remote,destination=destination)
            with self.assertRaisesRegex(ValueError,'injected index upload'):transfer('transfer-interrupt')
            self.assertEqual(len(target.events),len(ROSTER));self.assertTrue(target.rows[-1]['draft'])
            transfer('transfer-resume')
            self.assertEqual(target.events[-1],'hooklab-index-r2')
            before_events=target.events[:];transfer('transfer-noop');self.assertEqual(target.events,before_events)
            self.assertEqual(remote.events[-1],'hooklab-index-r1')
            oldfile=p/'old-index.json';newfile=p/'new-index.json'
            oldfile.write_bytes(remote.data[remote.rows[-1]['assets'][0]['id']])
            newfile.write_bytes(target.data[target.rows[-1]['assets'][0]['id']])
            old=json.loads(run(cli,'index','inspect',oldfile,public));new=json.loads(run(cli,'index','inspect',newfile,public))
            self.assertEqual(new['repository'],release.MODULE_REPO);self.assertEqual(new['revision'],old['revision']+1)
            self.assertEqual(new['revoked'],old['revoked'])
            for oldrow,newrow in zip(old['modules'],new['modules']):
                self.assertNotEqual(oldrow['asset_id'],newrow['asset_id']);self.assertNotEqual(oldrow['qualification_asset_id'],newrow['qualification_asset_id'])
                self.assertEqual({k:v for k,v in oldrow.items() if k not in ('asset_id','qualification_asset_id')},{k:v for k,v in newrow.items() if k not in ('asset_id','qualification_asset_id')})
                self.assertEqual(remote.data[oldrow['asset_id']],target.data[newrow['asset_id']]);self.assertEqual(remote.data[oldrow['qualification_asset_id']],target.data[newrow['qualification_asset_id']])
            # Verify old/new index signatures, cache transition and reverse-refusal
            # using actual Java production cache and repository classes.
            def verify_transition(candidate,prior,repo,prior_repo,ok=True):
                run('java','-cp',f'{classes}:{ROOT/"runtime/src/main/resources"}','Mod04DistributionChecks','transition',candidate,public,repo,prior,prior_repo,ok=ok)
            verify_transition(newfile,oldfile,release.MODULE_REPO,REPO)
            verify_transition(oldfile,newfile,REPO,release.MODULE_REPO,False)
            # Existing synthetic signed fixtures contain host qualification receipts.
            # The Modules index MUST retain those exact host receipts and workflow ID.
            relocation={**base,'repository':release.MODULE_REPO,'revision':2,'modules':[{**a,'asset_id':10001,'qualification_asset_id':10002},{**b,'asset_id':10003,'qualification_asset_id':10004}]}
            migrated=sign('migrated',relocation)
            verify_transition(migrated,i,release.MODULE_REPO,REPO)
            revoked_old=sign('revoked-old',{**base,'revoked':[a['sha256']]})
            verify_transition(migrated,revoked_old,release.MODULE_REPO,REPO,False)
            equivocated=sign('moved-same-revision',{**relocation,'revision':1})
            verify_transition(equivocated,i,release.MODULE_REPO,REPO,False)
            sign('wrong-host-workflow',{**relocation,'modules':[{**relocation['modules'][0],'workflow_id':1},relocation['modules'][1]]},False)
            run('java','-cp',f'{classes}:{ROOT/"runtime/src/main/resources"}','Mod04DistributionChecks','relocation-cache',i,public,REPO,migrated,release.MODULE_REPO,p/'migration-cache',inputs)
            # No legacy signed index exists on today's live repositories; exercise
            # the first-index route too, without inventing a historical receipt.
            empty_legacy=Remote();empty_legacy.fail=False;fresh_target=Remote(destination,20000);fresh_target.fail=False
            fresh_work=p/'fresh-target';fresh_work.mkdir()
            release.sign_and_publish(fresh_target,ident,personal,qual,classes,fresh_work,cli,private,public,legacy=empty_legacy,destination=destination)
            self.assertEqual(fresh_target.events[-1],'hooklab-index-r1')
            self.assertEqual(empty_legacy.events,[])
            # Exact provider job and artifact responses for testing-lane admission.
            fixtures=p/'testing';fixtures.mkdir();routes={}
            def add(path,obj):
                f=fixtures/str(len(routes));f.write_bytes(obj if isinstance(obj,bytes) else canonical(obj));routes[path]=f.name
            def zipped(files):
                b=io.BytesIO()
                with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
                    for n,data in files.items():z.writestr(n,data)
                return b.getvalue()
            repo={'id':42,'full_name':REPO};add('/actions/runs/123',{'id':123,'run_attempt':1,'workflow_id':425729236,'path':'.github/workflows/android.yml','head_sha':'a'*40,'head_repository':repo,'repository':repo,'status':'completed','conclusion':'success'})
            jobs=['HookLab / impact plan','HookLab / targeted qualification','HookLab / source contracts','Android build, unit tests and lint','HookLab / terminal contract','HookLab / Go qualification','design / Frozen browser reference and semantic gate','visual / Real Activity native visual candidate gate','visual / Workspace calibration on isolated API36 emulator','visual / Exact visual calibration partition aggregate','adaptive_priority / Extended UI / exact matrix aggregate','ci24 / Summarize all 24 shards (fail closed)','adaptive / Extended UI / exact matrix aggregate']+['ci24 / JVM / shard '+str(i)+'/24' for i in range(1,25)]+[('adaptive_priority' if c in ('api36-compact','api36-landscape') else 'adaptive')+' / Adaptive UI / '+c for c in sorted(CASES)]
            skipped=['functional','ci24 / Standalone dependency preparation','adaptive / Extended UI / exact shared APK build','adaptive_priority / Extended UI / exact shared APK build'];all_jobs=[{'name':n,'run_id':123,'run_attempt':1,'head_sha':'a'*40,'status':'completed','conclusion':'skipped' if n in skipped else 'success'} for n in jobs+skipped]
            for start in range(0,len(all_jobs),5):add('/actions/runs/123/attempts/1/jobs?per_page=5&page='+str(start//5+1),{'jobs':all_jobs[start:start+5],'total_count':len(all_jobs)})
            add('/git/commits/'+'a'*40,{'sha':'a'*40,'tree':{'sha':'b'*40}})
            archives=[('hooklab-qualification-123-1',zipped({'plan.json':canonical({'source_sha':'a'*40,'source_tree':'b'*40,'plan_sha256':'e'*64,'visual_partition':'workspace-v1','adaptive_profile':'phone-v1'}),'receipt.json':qb})),('hooklab-mod02-test-packs-123-1',zipped({f.name:f.read_bytes() for f in signed.iterdir()}))];inventory=[]
            for aid,(name,data) in enumerate(archives,101):
                inventory.append({'id':aid,'name':name,'size_in_bytes':len(data),'digest':'sha256:'+digest(data),'expired':False,'expires_at':'2099-01-01T00:00:00Z','workflow_run':{'id':123,'head_sha':'a'*40,'repository_id':42,'head_repository_id':42}});add('/actions/artifacts/'+str(aid)+'/zip',data)
            add('/actions/runs/123/artifacts?per_page=10&page=1',{'artifacts':inventory});(fixtures/'routes.json').write_bytes(canonical(routes))
            run('java','-cp',f'{classes}:{ROOT/"runtime/src/main/resources"}','Mod04DistributionChecks','testing',fixtures,public,REPO)
            print('MOD04_PROTECTED_RELEASE_RESUME_AND_TESTING_LANE_PASS local synthetic provider')
