"""Real SDK/JVM consumers and immutable publication controls, no Gradle or remote writes."""
from __future__ import annotations

import copy
import io
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parent))
import sdk_distribution as sdk
import sdk_release as publisher
import module_repository_seed as seed
import test_merlin_pack


def call(*args, **kw):
    return subprocess.run([str(x) for x in args], check=True, timeout=90, capture_output=True, **kw).stdout


class SdkDistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory(prefix='hooklab-sdk-test-')
        cls.addClassCleanup(tmp.cleanup)
        cls.work=Path(tmp.name)
        # Native validation happens before commit. Create a separate fixture Git
        # repository from the actual working source inputs, not the parent HEAD.
        cls.host=cls.work/'host'
        cls.host.mkdir()
        call('git','init','-q','-b','main',cls.host)
        call('git','-C',cls.host,'config','user.name','SDK fixture')
        call('git','-C',cls.host,'config','user.email','fixture@example.invalid')
        call('git','-C',cls.host,'remote','add','origin','https://github.com/'+sdk.REPO+'.git')
        paths=[Path(sdk.VERSION_FILE),Path(sdk.UI_SOURCE)]
        for prefix in (sdk.SDK_PREFIX,sdk.RUNTIME_PREFIX,sdk.RESOURCES):
            paths.extend(p.relative_to(sdk.ROOT) for p in (sdk.ROOT/prefix).rglob('*') if p.is_file())
        for path in paths:
            target=cls.host/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((sdk.ROOT/path).read_bytes())
        call('git','-C',cls.host,'add','.')
        call('git','-C',cls.host,'commit','-qm','SDK source fixture')
        cls.commit=call('git','-C',cls.host,'rev-parse','HEAD').decode().strip()
        cls.tree=call('git','-C',cls.host,'rev-parse','HEAD^{tree}').decode().strip()
        cls.version=sdk.strict((cls.host/sdk.VERSION_FILE).read_bytes())['version']
        cls.archive=cls.work/('hooklab-sdk-v'+cls.version+'.zip')
        cls.lock_path=cls.work/'sdk-lock.json'
        cls.lock=sdk.build(cls.host,cls.archive,cls.lock_path)
        cls.raw=cls.archive.read_bytes()
        cls.members=sdk.verify_bytes(cls.raw,cls.lock)

    def test_reproducible_binary_contract(self):
        raw,manifest=sdk.build_bytes(self.host,self.commit,self.tree)
        self.assertEqual(raw,self.raw)
        self.assertEqual(sdk.lock_for(raw,manifest),self.lock)
        self.assertEqual(set(self.members),sdk.member_inventory(self.version))
        self.assertEqual(self.members[sdk.UI_MEMBER],(sdk.ROOT/sdk.UI_SOURCE).read_bytes())
        self.assertEqual(manifest['java_release'],17)
        self.assertEqual(manifest['sdk_version'],1)
        self.assertEqual(manifest['api'],102)
        self.assertEqual(manifest['version'],self.version)
        self.assertEqual(self.archive.name,'hooklab-sdk-v'+manifest['version']+'.zip')
        self.assertNotEqual(self.members[sdk.JARS[0]],self.members[sdk.JARS[1]])
        self.assertTrue(all(p.startswith('com/mikeyphw/hooklab/sdk/') for p in sdk.jar_classes(self.members[sdk.JARS[0]],'com/mikeyphw/hooklab/sdk/')))

    def test_binary_only_real_merlin_fixture(self):
        # Use the same standalone source export as SEP01, without importing SDK
        # or runtime source trees into the consumer. Compile/link against JARs.
        with tempfile.TemporaryDirectory(dir=self.work) as tmp:
            base=Path(tmp);consumer=base/'consumer';consumer.mkdir()
            # The exact MFK01A sources are preserved in current host as well as
            # the standalone repository. Export reads the independently pinned
            # source tree and validates its manifest and reviewed hook roster.
            seed_host=base/'seed-host'
            call('git','clone','-q','--no-hardlinks','--no-checkout',sdk.ROOT,seed_host)
            call('git','-C',seed_host,'remote','set-url','origin','https://github.com/'+sdk.REPO+'.git')
            call('git','-C',seed_host,'checkout','--detach','-q',seed.BASE)
            consumer.rmdir();seed.export(seed_host,consumer)
            self.assertFalse((consumer/'sdk').exists());self.assertFalse((consumer/'runtime').exists())
            binary=base/'binary'
            sdk.materialize(self.archive,self.lock_path,binary)
            test_merlin_pack.MerlinPackTests('test_real_entrypoint_and_transaction').run_hook_fixture(consumer,binary)

    def test_wrong_lock_refused(self):
        for key,value in {'archive_sha256':'0'*64,'archive_size':len(self.raw)+1,'source_sha':'0'*40,
                          'source_tree':'0'*40,'sdk_version':2,'api':103,'version':'2.0.0','repository':'foreign/repo'}.items():
            with self.subTest(key=key),self.assertRaises(ValueError):sdk.verify_bytes(self.raw,dict(self.lock,**{key:value}))

    def test_tampered_archive_refused(self):
        with self.assertRaises(ValueError):sdk.verify_bytes(self.raw+b'\0',self.lock)
        data=dict(self.members);data[sdk.JARS[0]]=data[sdk.JARS[0]]+b'x'
        raw=sdk.zip_bytes(data)
        with self.assertRaises(ValueError):sdk.verify_bytes(raw,dict(self.lock,archive_size=len(raw),archive_sha256=sdk.digest(raw)))

    def test_duplicate_traversal_extra_and_missing_refused(self):
        for change in ('extra','missing','traversal','duplicate'):
            with self.subTest(change=change):
                data=dict(self.members)
                if change=='extra':data['extra.txt']=b'x'
                elif change=='missing':data.pop(sdk.JARS[1])
                elif change=='traversal':data['../unsafe']=b'x'
                raw=sdk.zip_bytes(data)
                if change=='duplicate':
                    stream=io.BytesIO(raw)
                    with self.assertWarns(UserWarning),zipfile.ZipFile(stream,'a') as z:z.writestr(sdk.MANIFEST,data[sdk.MANIFEST])
                    raw=stream.getvalue()
                with self.assertRaises(ValueError):sdk.verify_bytes(raw,dict(self.lock,archive_size=len(raw),archive_sha256=sdk.digest(raw)))

    def test_ui_api_is_source_bound_and_required(self):
        data=dict(self.members)
        for replacement in (None,b'tampered interface'):
            altered=dict(data)
            if replacement is None:altered.pop(sdk.UI_MEMBER)
            else:altered[sdk.UI_MEMBER]=replacement
            manifest=sdk.strict(data[sdk.MANIFEST])
            manifest['files']={n:{'sha256':sdk.digest(b),'size':len(b)} for n,b in altered.items() if n!=sdk.MANIFEST}
            altered[sdk.MANIFEST]=sdk.canonical(manifest)
            raw=sdk.zip_bytes(altered)
            with self.assertRaises(ValueError):sdk.verify_bytes(raw,sdk.lock_for(raw,manifest))

    def test_wrong_jar_namespace_refused(self):
        data=dict(self.members);classes=sdk.jar_classes(data[sdk.JARS[0]],'com/mikeyphw/hooklab/sdk/')
        classes['com/mikeyphw/hooklab/runtime/Injected.class']=next(iter(classes.values()))
        data[sdk.JARS[0]]=sdk.zip_bytes(classes)
        manifest=sdk.strict(data[sdk.MANIFEST]);manifest['files'][sdk.JARS[0]]={'sha256':sdk.digest(data[sdk.JARS[0]]),'size':len(data[sdk.JARS[0]])};data[sdk.MANIFEST]=sdk.canonical(manifest)
        raw=sdk.zip_bytes(data)
        with self.assertRaises(ValueError):sdk.verify_bytes(raw,sdk.lock_for(raw,manifest))

    def test_dirty_source_and_version_drift(self):
        file=self.host/sdk.VERSION_FILE;original=file.read_bytes()
        try:
            file.write_bytes(original+b' ')
            with self.assertRaises(ValueError):sdk.inputs(self.host,self.commit,self.tree)
            value=sdk.strict(original);value['inputs_sha256']='0'*64;file.write_bytes(sdk.canonical(value))
            call('git','-C',self.host,'add',sdk.VERSION_FILE);call('git','-C',self.host,'commit','-qm','bad version pin')
            commit=call('git','-C',self.host,'rev-parse','HEAD').decode().strip();tree=call('git','-C',self.host,'rev-parse','HEAD^{tree}').decode().strip()
            with self.assertRaisesRegex(ValueError,'version input pin drift'):sdk.inputs(self.host,commit,tree)
        finally:call('git','-C',self.host,'checkout','--detach','-q',self.commit)

    def test_existing_artifact_untouched(self):
        with self.assertRaises(ValueError):sdk.build(self.host,self.archive,self.lock_path)
        self.assertEqual(self.archive.read_bytes(),self.raw)

    @mock.patch.object(publisher,'verify_ci24',return_value='a'*64)
    def test_immutable_publish_and_replay(self, verify_ci24):
        api=FakeApi(self.commit,self.tree)
        result=publisher.publish(api,self.archive,self.lock_path,100)
        self.assertEqual(result['status'],'SDK_DISTRIBUTION_PUBLISHED_VERIFIED')
        self.assertEqual(api.writes,4)
        self.assertEqual(publisher.publish(api,self.archive,self.lock_path,100),result)
        self.assertEqual(api.writes,4)

    @mock.patch.object(publisher,'verify_ci24',return_value='a'*64)
    def test_resume_existing_draft_after_interrupted_upload(self, verify_ci24):
        api=FakeApi(self.commit,self.tree);api.interrupt_upload=True
        with self.assertRaises(OSError):publisher.publish(api,self.archive,self.lock_path,100)
        self.assertEqual(api.writes,2)
        self.assertTrue(api.rows[0]['draft'])
        api.interrupt_upload=False
        result=publisher.publish(api,self.archive,self.lock_path,100)
        self.assertEqual(result['status'],'SDK_DISTRIBUTION_PUBLISHED_VERIFIED')
        self.assertEqual(api.writes,4)

    def test_wrong_run_and_deferred_ci24_refused_without_writes(self):
        for change in ('event','head_sha','missing-shard','job-attempt','repo','main','run-race'):
            with self.subTest(change=change):
                api=FakeApi(self.commit,self.tree);api.change=change
                with self.assertRaises(ValueError):publisher.publish(api,self.archive,self.lock_path,100)
                self.assertEqual(api.writes,0)

    @mock.patch.object(publisher,'verify_ci24',return_value='a'*64)
    def test_conflicting_version_and_unowned_tag_refused(self, verify_ci24):
        for change in ('unowned-tag','bad-body','bad-asset'):
            with self.subTest(change=change):
                api=FakeApi(self.commit,self.tree)
                if change=='unowned-tag':api.tags['hooklab-sdk-v'+self.version]=self.commit
                else:
                    publisher.publish(api,self.archive,self.lock_path,100)
                    if change=='bad-body':api.rows[0]['body']='unowned release'
                    else:api.contents[10]=b'wrong published bytes'
                before=api.writes
                with self.assertRaises(ValueError):publisher.publish(api,self.archive,self.lock_path,100)
                self.assertEqual(api.writes,before)

    def test_extraction_refuses_existing_and_bad_lock(self):
        with tempfile.TemporaryDirectory(dir=self.work) as tmp:
            base=Path(tmp);out=base/'existing';out.mkdir();marker=out/'keep';marker.write_text('preserved')
            with self.assertRaises(ValueError):sdk.materialize(self.archive,self.lock_path,out)
            self.assertEqual(marker.read_text(),'preserved')
            bad=base/'bad-lock.json';bad.write_bytes(sdk.canonical(dict(self.lock,archive_sha256='0'*64)))
            with self.assertRaises(ValueError):sdk.materialize(self.archive,bad,base/'new')
            self.assertFalse((base/'new').exists())

    def test_ci24_is_verified_before_first_write_and_before_publication(self):
        api=FakeApi(self.commit,self.tree)
        with mock.patch.object(publisher,'verify_ci24',side_effect=ValueError('missing shard evidence')):
            with self.assertRaises(ValueError):publisher.publish(api,self.archive,self.lock_path,100)
        self.assertEqual(api.writes,0)
        with mock.patch.object(publisher,'verify_ci24',side_effect=['a'*64,'b'*64]):
            with self.assertRaises(ValueError):publisher.publish(api,self.archive,self.lock_path,100)
        self.assertTrue(api.rows[0]['draft']);self.assertEqual(api.writes,3)
        with mock.patch.object(publisher,'verify_ci24',return_value='a'*64):publisher.publish(api,self.archive,self.lock_path,100)
        self.assertEqual(api.writes,4)

    def test_hosted_guard_and_workflow(self):
        with mock.patch.dict(os.environ,{},clear=True),self.assertRaises(ValueError):publisher.hosted_identity()
        wf=(sdk.ROOT/'.github/workflows/sdk-release.yml').read_text()
        self.assertIn('workflow_dispatch:',wf);self.assertNotIn('push:',wf)
        self.assertIn('environment: hooklab-sdk-release',wf)
        self.assertIn('needs: verify',wf);self.assertNotIn('secrets.',wf)
        self.assertNotIn('gradlew',wf)


class ReleaseEvidenceTests(unittest.TestCase):
    """Exercise production provider admission and real CI24 archive/XML replay."""

    def setUp(self):
        import ci24
        import dependency_prep as dp
        import xml.etree.ElementTree as ET
        tmp=tempfile.TemporaryDirectory(prefix='hooklab-sdk-evidence-')
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'source';self.root.mkdir()
        call('git','init','-q',self.root)
        # Full manual qualification derives its real policy and includes Go.
        # Keep the source fixture small while exposing the same planner inputs.
        policy=self.root/publisher.release.q.POLICY
        policy.parent.mkdir(parents=True)
        policy.write_bytes((sdk.ROOT/publisher.release.q.POLICY).read_bytes())
        go=self.root/'tools/hooklabctl/go.mod'
        go.parent.mkdir(parents=True)
        go.write_text('module fixture\n')
        for i in range(24):
            path=self.root/f'app/src/test/java/example/T{i:02}Test.java'
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(f'package example; public class T{i:02}Test {{ @Test public void works() {{}} }}')
        call('git','-C',self.root,'add','.')
        call('git','-C',self.root,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','Evidence fixture')
        self.commit=call('git','-C',self.root,'rev-parse','HEAD').decode().strip()
        self.tree=call('git','-C',self.root,'rev-parse','HEAD^{tree}').decode().strip()
        self.api=FakeApi(self.commit,self.tree)
        self.ident=publisher.verify_main(self.api,100,self.commit,self.tree)
        ident={'repository':sdk.REPO,'source_sha':self.commit,'source_tree':self.tree,'run_id':'100','run_attempt':'1'}
        self.dest=Path(tmp.name)/'evidence'
        ready=self.dest/'hooklab-dependencies-100-1'/'ready.json';h='a'*64
        ci24.dump(ready,{'schema':dp.SCHEMA,**ident,'graph_sha256':dp.graph_digest(self.root),
                         'resolution_sha256':dp.resolution_digest(self.root),'profile':'jvm','tasks':dp.JVM_TASKS,
                         'offline_result':'PASS','elapsed_seconds':0,'reused_ready':False,'locks':['app.lockfile'],
                         'mirror':{'primary':dp.POLICY['primary_fingerprint'],'signer':dp.POLICY['signing_fingerprint'],'files':[]},
                         'files':{'modules/a':h,'wrapper/a':h,'repository/.hooklab-attestation.json':h,'locks/app.lockfile':h}})
        classes=ci24.inventory(self.root);dh=ci24.digest(ready);shards=[]
        for i in range(1,25):
            folder=self.dest/f'hooklab-ci24-100-1-shard-{i}';j=folder/'junit';j.mkdir(parents=True)
            assigned=ci24.assignment(classes,i)
            for fq,record in assigned.items():
                e=ET.Element('testsuite',{'tests':str(len(record['methods'])),'failures':'0','errors':'0','skipped':'0'})
                for m in record['methods']:ET.SubElement(e,'testcase',{'classname':fq,'name':m})
                ET.ElementTree(e).write(j/('TEST-'+fq+'.xml'))
            hashes,cases=ci24.parse_xml(j,assigned)
            ci24.dump(folder/'receipt.json',{'schema':ci24.SCHEMA,**ident,'dependency_receipt_sha256':dh,'shard':i,'shards':24,
                       'classes':assigned,'status':'PASS','gradle_exit':0,'release_qualified':False,'physical_device_qualified':False,
                       'junit_sha256':hashes,'tests':cases,'test_count':len(cases)})
            shards.append(ci24.verify_shard(folder,assigned,ident,i,dh))
        ci24.dump(self.dest/'hooklab-ci24-100-1-summary'/'CI24_SUMMARY.json',
                  {'schema':ci24.SUMMARY,**ident,'dependency_receipt_sha256':dh,'overall':'PASS_CI24_VERIFIED','shard_count':24,
                   'class_count':24,'test_count':24,'shards':shards,'release_qualified':False,
                   'physical_device_qualified':False,'emulator_ui_qualified':False})
        self.package()

    def package(self):
        self.api.artifacts=[];self.api.blobs={}
        for i,folder in enumerate(sorted(self.dest.iterdir()),1):
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,'w') as z:
                for path in sorted(folder.rglob('*')):
                    if path.is_file():z.write(path,path.relative_to(folder).as_posix())
            raw=buf.getvalue();self.api.blobs[i]=raw
            self.api.artifacts.append({'name':folder.name,'id':i,'size_in_bytes':len(raw),'digest':'sha256:'+sdk.digest(raw),
                'expired':False,'created_at':'2026-01-01T00:30:00Z','expires_at':'2099-01-01T00:00:00Z',
                'workflow_run':{'id':100,'head_sha':self.commit,'repository_id':publisher.REPOSITORY_ID,
                                'head_repository_id':publisher.REPOSITORY_ID}})

    def test_ci24_exact_artifact_scope(self):
        digest=publisher.verify_ci24(self.api,self.ident,self.root)
        self.assertRegex(digest,r'^[a-f0-9]{64}$')
        self.assertEqual(publisher.verify_ci24(self.api,self.ident,self.root),digest)
        self.assertEqual(len(self.api.blobs),26)

    def test_bad_provider_evidence_refused(self):
        for change in ('missing','duplicate','expired','wrong-head','wrong-producer-time','job-attempt','job-duplicate','run-race','inventory-race','bad-digest'):
            with self.subTest(change=change):
                self.package();self.api.change=None;self.api.read_count=0;self.api.artifact_reads=0
                row=self.api.artifacts[0]
                if change=='missing':self.api.artifacts.pop()
                elif change=='duplicate':self.api.artifacts.append(copy.deepcopy(row))
                elif change=='expired':row['expired']=True
                elif change=='wrong-head':row['workflow_run']['head_sha']='0'*40
                elif change=='wrong-producer-time':row['created_at']='2025-01-01T00:00:00Z'
                elif change=='bad-digest':row['digest']='sha256:'+'0'*64
                else:self.api.change=change
                with self.assertRaises(ValueError):publisher.verify_ci24(self.api,self.ident,self.root)

    def test_archive_rehashed_but_xml_invalid(self):
        path=next(self.dest.glob('*/junit/*.xml'))
        path.write_bytes(path.read_bytes()+b' ')
        self.package()
        with self.assertRaises(ValueError):publisher.verify_ci24(self.api,self.ident,self.root)


    def test_module_publisher_producer_binding(self):
        # Keep the real CI24 evidence from setUp; this test crosses the
        # production plan, provider, archive, aggregate and XML boundaries.
        # Only native signature/DEX checks and compiler execution are mocked.
        module=publisher.release
        plan=module.q.plan(self.root,self.commit,'','workflow_dispatch',100,1)
        jobs={k:'success' if v['required'] else 'skipped' for k,v in plan['gates'].items()}
        receipt=module.q.aggregate(plan,plan,jobs)
        folders={
            'hooklab-qualification-100-1':{'plan.json':sdk.canonical(plan),'receipt.json':sdk.canonical(receipt),
                                         **{name:b'{}' for name in module.tr.VISUAL_RECEIPTS}},
            'hooklab-mod02-art-100-1':{'mod02-art.json':b'{}'},
            'hooklab-mod02-test-packs-100-1':{'receipt.json':b'{}','publisher-test.der':b'fixture',
                                              **{m+'.hookpack':b'fixture' for m in module.ROSTER}},
            'hooklab-mod02-personal-signing-inputs-100-1':{'receipt.json':b'{}',
               **{m+'/'+n:b'fixture' for m in module.ROSTER for n in ('manifest.json','provenance.json','classes.dex')},
               **{m+'/'+n:b'fixture' for m in module.ui_modules() for n in ('ui.dex','ui-resources.json')}}}
        for folder,entries in folders.items():
            for name,raw in entries.items():
                path=self.dest/folder/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
        priority,remaining=module.q.split_adaptive_cases(plan['adaptive_cases'])
        self.api.extra_jobs=[
            'design / Frozen browser reference and semantic gate',
            'visual / Real Activity native visual candidate gate',
            'visual / Workspace calibration on isolated API36 emulator',
            'visual / Exact visual calibration partition aggregate',
            'visual / Exact predecessor and candidate Settings timing comparison',
            'adaptive / Extended UI / exact matrix aggregate',
            'adaptive_priority / Extended UI / exact matrix aggregate',
            *('adaptive / Adaptive UI / '+case for case in remaining),
            *('adaptive_priority / Adaptive UI / '+case for case in priority),
            'functional','ci24 / Standalone dependency preparation',
            'adaptive / Extended UI / exact shared APK build',
            'adaptive_priority / Extended UI / exact shared APK build']
        self.api.skipped_jobs={'functional','ci24 / Standalone dependency preparation',
                               'adaptive / Extended UI / exact shared APK build',
                               'adaptive_priority / Extended UI / exact shared APK build'}
        xml=next(self.dest.glob('*/junit/*.xml'));original=xml.read_bytes()
        visual=self.dest/'hooklab-qualification-100-1'/'uxm-workspace-calibration-receipt.json'
        refusals={
            'wrong-producer-time':'artifact producer identity or interval mismatch',
            'inventory-race':'module qualification changed during verification',
            'missing-shard-artifact':'missing prior artifacts',
            'missing-shard':'artifact producer identity or interval mismatch',
            'skipped-shard':'artifact producer identity or interval mismatch',
            'invalid-shard-xml':'JUnit evidence drift',
            'missing-visual-receipt':'missing or partial evidence member roster',
            'event':'fresh exact main qualification required',
            'repo':'fresh exact main qualification required',
            'job-attempt':'artifact producer identity or interval mismatch'}
        for change in (None,*refusals):
            with self.subTest(change=change),tempfile.TemporaryDirectory() as work:
                self.api.change=None;self.api.artifact_reads=0;self.api.read_count=0
                self.api.skipped_jobs.discard('ci24 / JVM / shard 24/24')
                if change=='skipped-shard':self.api.skipped_jobs.add('ci24 / JVM / shard 24/24')
                # Repackage tampered but correctly provider-hashed inputs: an
                # archive's SHA-256 alone must not establish qualification.
                xml.write_bytes(original+b' ' if change=='invalid-shard-xml' else original)
                if change=='missing-visual-receipt':visual.unlink()
                else:visual.write_bytes(b'{}')
                self.package()
                if change=='wrong-producer-time':
                    next(a for a in self.api.artifacts if 'mod02-art' in a['name'])['created_at']='2025-01-01T00:00:00Z'
                elif change=='missing-shard-artifact':
                    self.api.artifacts=[a for a in self.api.artifacts if a['name']!='hooklab-ci24-100-1-shard-24']
                elif change in ('inventory-race','missing-shard','event','repo','job-attempt'):
                    self.api.change=change
                with mock.patch.object(module,'verify_artifacts') as verify,mock.patch.object(module,'run'):
                    if change:
                        with self.assertRaisesRegex(ValueError,refusals[change]):module.verified_run(self.api,100,self.root,Path(work),Path('fixture'))
                        if change=='inventory-race':verify.assert_called_once()
                        else:verify.assert_not_called()
                    else:
                        result=module.verified_run(self.api,100,self.root,Path(work),Path('fixture'))
                        self.assertEqual(result[0]['source_sha'],self.commit)
                        self.assertEqual(result[2].read_bytes(),sdk.canonical(receipt))
                        verify.assert_called_once()


class ReleaseTagTests(unittest.TestCase):
    def test_only_missing_tag_is_absence(self):
        import urllib.error
        current=sdk.strict((sdk.ROOT/sdk.VERSION_FILE).read_bytes())['version']
        for cls,tag in ((publisher.Api,'hooklab-sdk-v1.0.0'),(publisher.Api,'hooklab-sdk-v'+current),(publisher.release.Api,'hooklab-module-merlin-v1.0.0')):
            api=cls('fixture')
            for code in (404,403,500):
                with self.subTest(cls=cls,code=code),mock.patch.object(api.opener,'open',
                        side_effect=urllib.error.HTTPError('https://api.github.com',code,'fixture',{},None)),mock.patch.object(publisher.tr.time,'sleep'):
                    if code==404:self.assertIsNone(api.tag(tag))
                    else:
                        with self.assertRaises(publisher.tr.ProviderError):api.tag(tag)


class FakeApi:
    def __init__(self,commit,tree):
        self.commit=commit;self.tree=tree;self.rows=[];self.contents={};self.tags={};self.writes=0
        self.change=None;self.read_count=0;self.interrupt_upload=False
        self.artifacts=[];self.blobs={};self.artifact_reads=0;self.extra_jobs=[];self.skipped_jobs=set()
        self.repo={'id':publisher.REPOSITORY_ID,'full_name':sdk.REPO}

    def json(self,path):
        prefix=publisher.PREFIX
        if path==prefix+'/actions/runs/100':
            self.read_count+=1
            run={'id':100,'workflow_id':publisher.tr.WORKFLOW_ID,'head_sha':self.commit,'head_branch':'main','event':'workflow_dispatch','status':'completed','conclusion':'success','path':publisher.tr.WORKFLOW,'run_attempt':1,'repository':self.repo,'head_repository':self.repo}
            if self.change=='event':run['event']='push'
            if self.change=='head_sha':run['head_sha']='0'*40
            if self.change=='repo':run['repository']={'id':99,'full_name':sdk.REPO}
            if self.change=='run-race' and self.read_count>1:run['run_attempt']=2
            return copy.deepcopy(run)
        if path==prefix+'/actions/runs/100/attempts/1/jobs?per_page=100':
            jobs=[{'name':n,'id':i+1,'run_id':100,'run_attempt':1,'head_sha':self.commit,'status':'completed','conclusion':'skipped' if n in self.skipped_jobs else 'success',
                   'started_at':'2026-01-01T00:00:00Z','completed_at':'2026-01-01T01:00:00Z'} for i,n in enumerate(sorted(publisher.REQUIRED|set(self.extra_jobs)))]
            if self.change=='missing-shard':jobs=[j for j in jobs if j['name']!='ci24 / JVM / shard 24/24']
            if self.change=='job-attempt':
                next(j for j in jobs if j['name']=='ci24 / JVM / shard 1/24')['run_attempt']=2
            if self.change=='job-duplicate':jobs.append(copy.deepcopy(jobs[0]))
            return {'total_count':len(jobs),'jobs':jobs}
        if path==prefix+'/actions/runs/100/artifacts?per_page=100':
            self.artifact_reads+=1;rows=copy.deepcopy(self.artifacts)
            if self.change=='inventory-race' and self.artifact_reads>1:rows[0]['id']+=1000
            return {'total_count':len(rows),'artifacts':rows}
        if path==prefix+'/git/ref/heads/main':return {'object':{'sha':'0'*40 if self.change=='main' else self.commit}}
        if path==prefix+'/git/commits/'+self.commit:return {'sha':self.commit,'tree':{'sha':self.tree}}
        raise AssertionError(path)

    def artifact(self,aid,size):
        raw=self.blobs[aid];sdk.require(len(raw)==size,'artifact length mismatch');return raw

    def releases(self):return copy.deepcopy(self.rows)

    def tag(self,tag):
        return {'object':{'type':'commit','sha':self.tags[tag],'url':'fixture'}} if tag in self.tags else None

    def mutate(self,path,body,method='POST'):
        self.writes+=1
        if method=='POST':
            assert path==publisher.PREFIX+'/releases'
            row=dict(body,id=1,assets=[]);self.rows.append(row);return copy.deepcopy(row)
        assert path==publisher.PREFIX+'/releases/1' and method=='PATCH'
        self.rows[0].update(body);self.tags[self.rows[0]['tag_name']]=self.commit;return copy.deepcopy(self.rows[0])

    def upload(self,release_id,name,path):
        raw=path.read_bytes();aid=len(self.contents)+10
        self.writes+=1;self.contents[aid]=raw
        row={'id':aid,'name':name,'size':len(raw),'digest':'sha256:'+sdk.digest(raw),'state':'uploaded'}
        self.rows[0]['assets'].append(row)
        if self.interrupt_upload:raise OSError('response lost after upload')
        return copy.deepcopy(row)

    def asset(self,aid,size,sha):
        raw=self.contents[aid];sdk.require(len(raw)==size and sdk.digest(raw)==sha,'asset readback mismatch');return raw


if __name__=='__main__':unittest.main()
