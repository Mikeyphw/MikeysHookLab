"""Independent historical visual/timing admission; no emulator or credentials."""
import contextlib
import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import adaptive_matrix as adaptive
import qualification as q
import visual_history as v


def dump(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(q.canonical(data)+b'\n')


class VisualHistoryTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.dest=self.root/'evidence';self.dest.mkdir()
        self.plan={'source_sha':'a'*40,'source_tree':'b'*40,'repository':q.REPO,
                   'run_id':'17','run_attempt':'1','visual_partition':'workspace-v1'}
        self.ident=v.identity(self.plan)
        self.native=self.dest/'hooklab-native-baseline-1';self.native.mkdir()
        apk=self.folder('matrix-apks');apk.mkdir()
        for file in adaptive.APK_FILES.values():
            with zipfile.ZipFile(apk/file,'w') as archive:
                archive.writestr('AndroidManifest.xml','manifest');archive.writestr('classes.dex',file)
        build={**adaptive.apk_identity(self.plan),'apks':{k:adaptive.apk_file(apk/f) for k,f in adaptive.APK_FILES.items()}}
        dump(apk/'apk-build.json',build)
        dump(self.native/'receipt.json',{**self.ident,'app_apk_sha256':build['apks']['app']['sha256'],
                                      'android_test_apk_sha256':build['apks']['test']['sha256']})
        legacy=self.folder('uxm-calibration-legacy');workspace=self.folder('uxm-calibration-workspace');combined=self.folder('uxm-calibration')
        for part,names in ((legacy,v.LEGACY_PARTS),(workspace,v.WORKSPACE_PARTS)):
            for name in names:
                relative=Path(name) if name.endswith('.json') else Path(name)/'fixture.json'
                for base in (part,combined):dump(base/relative,{'part':name})
        dump(combined/'workspace-report.json',{'report':'workspace'})
        ref=self.folder('native-reference')
        for part in ('first','second'):dump(ref/part/'manifest.json',{'reference':'fixture'})
        dump(ref/'reference-binding.json',{'fixture':True})
        dump(self.folder('uxm-evidence')/'report/receipt.json',{'report':'uxm'})
        self.evidence={k:v.read(self.folder(stem)/relative) for k,(stem,relative) in v.REPORTS.items()}
        dump(self.folder('uxm-candidate-campaign')/'hooklab-uxm-candidate-campaign.json',{
            'schema':'hooklab.uxm.candidate-campaign.v2','identity':self.ident,'mode':'shared',
            'status':'CAPTURED_NOT_APPROVAL','admission':False,
            'stages':[{'stage':stage,'status':'CAPTURED_NOT_APPROVAL','exit_code':0,'continuation_state_verified':True} for stage in v.STAGES]})
        dump(self.folder('m01-settings-comparison')/'m01-settings-comparison.json',{'timing':'fixture'})
    def folder(self, stem):return self.dest/f'hooklab-{stem}-17-1'
    def check(self):v.verify_bindings(self.plan,self.dest,self.evidence)
    def test_producer_roster_exact(self):
        rows=v.producers(self.plan);self.assertEqual(len(rows),16)
        self.assertEqual(rows[self.folder('m01-settings-comparison').name],v.SETTINGS)
        self.assertEqual(rows[self.folder('matrix-apks').name],v.ANDROID)
        for i in range(1,6):self.assertEqual(rows[self.folder(f'uxm-m{i:02}-candidate-performance').name],v.WORKSPACE)
        with self.assertRaises(ValueError):v.producers({**self.plan,'visual_partition':'unknown'})
    def test_bindings(self):self.check()
    def test_combined_partition_missing_or_changed(self):
        p=self.folder('uxm-calibration')/'workspace-native/fixture.json'
        dump(p,{'tampered':True})
        with self.assertRaisesRegex(ValueError,'partition bytes drift'):self.check()
        p.unlink()
        with self.assertRaises(ValueError):self.check()
    def test_browser_and_aggregate_mismatch(self):
        p=self.folder('native-reference')/'second/manifest.json';dump(p,{'tampered':True})
        with self.assertRaisesRegex(ValueError,'browser repeat'):self.check()
        dump(p,{'reference':'fixture'});self.evidence['uxm-receipt.json']={'forged':True}
        with self.assertRaisesRegex(ValueError,'aggregate receipt'):self.check()
    def test_apk_and_candidate_campaign_drift(self):
        p=self.native/'receipt.json';before=v.read(p);dump(p,{**before,'app_apk_sha256':'0'*64})
        with self.assertRaisesRegex(ValueError,'APK binding'):self.check()
        dump(p,before);p=self.folder('uxm-candidate-campaign')/'hooklab-uxm-candidate-campaign.json';d=v.read(p);d['stages'][0]['exit_code']=1;dump(p,d)
        with self.assertRaisesRegex(ValueError,'campaign receipt'):self.check()
    def test_read_only_replay_exact_settings_and_no_token(self):
        @contextlib.contextmanager
        def checkout(root,plan,target):
            target.mkdir();yield target
        calls=[]
        def execute(argv,**kwargs):
            calls.append((argv,kwargs))
            if argv[2].endswith('uxm_m01_legacy.py'):dump(Path(argv[-1]),{'timing':'fixture'})
            return subprocess.CompletedProcess(argv,0)
        version=lambda name:{'Pillow':'11.3.0','numpy':'2.3.5'}[name]
        with patch.object(v,'prior_checkout',checkout),patch.object(v.subprocess,'run',side_effect=execute),patch('importlib.metadata.version',side_effect=version),patch.dict(v.os.environ,{'GH_TOKEN':'not forwarded','GITHUB_TOKEN':'not forwarded','PYTHONPATH':'untrusted'}):
            v.verify(self.root,self.plan,self.dest,self.evidence)
        self.assertEqual(len(calls),13)
        for argv,kw in calls:
            self.assertEqual(kw['env']['SOURCE_SHA'],self.plan['source_sha'])
            self.assertEqual(kw['env']['GITHUB_RUN_ID'],'17')
            self.assertNotIn('GH_TOKEN',kw['env']);self.assertNotIn('GITHUB_TOKEN',kw['env']);self.assertNotIn('PYTHONPATH',kw['env'])
            self.assertEqual(argv[2],str(Path(kw['cwd'])/'scripts/qa'/Path(argv[2]).name))
        # Every native and timing validator is required; no fallback to a
        # passing provider conclusion after a failed byte-level replay.
        with patch.object(v,'prior_checkout',checkout),patch.object(v.subprocess,'run',return_value=subprocess.CompletedProcess([],2)),patch('importlib.metadata.version',side_effect=version):
            with self.assertRaisesRegex(ValueError,'VISUAL_REPLAY_LEGACY_VISUAL'):v.verify(self.root,self.plan,self.dest,self.evidence)
    def test_recomputed_report_must_match_independent_aggregate(self):
        @contextlib.contextmanager
        def checkout(root,plan,target):
            target.mkdir();yield target
        def execute(argv,**kwargs):
            if argv[2].endswith('uxm_visual.py'):
                dump(Path(argv[-1])/'receipt.json',{'forged':True})
            if argv[2].endswith('uxm_m01_legacy.py'):
                dump(Path(argv[-1]),{'timing':'fixture'})
            return subprocess.CompletedProcess(argv,0)
        version=lambda name:{'Pillow':'11.3.0','numpy':'2.3.5'}[name]
        with patch.object(v,'prior_checkout',checkout),patch.object(v.subprocess,'run',side_effect=execute),patch('importlib.metadata.version',side_effect=version):
            with self.assertRaisesRegex(ValueError,'recomputed aggregate receipt drift'):
                v.verify(self.root,self.plan,self.dest,self.evidence)
    def test_prior_worktree_is_exact_and_removed(self):
        root=self.root/'repo';root.mkdir();q.git(root,'init','-q');q.git(root,'config','user.name','Fixture');q.git(root,'config','user.email','fixture@example.invalid')
        (root/'file').write_text('content');q.git(root,'add','file');q.git(root,'commit','-qm','fixture')
        plan={**self.plan,'source_sha':q.git(root,'rev-parse','HEAD'),'source_tree':q.git(root,'rev-parse','HEAD^{tree}')}
        target=self.root/'prior'
        with v.prior_checkout(root,plan,target) as checkout:
            self.assertEqual(q.git(checkout,'rev-parse','HEAD'),plan['source_sha'])
        self.assertFalse(target.exists())
        with self.assertRaisesRegex(ValueError,'tree drift'):
            with v.prior_checkout(root,{**plan,'source_tree':'0'*40},target):pass


if __name__=='__main__':unittest.main()
