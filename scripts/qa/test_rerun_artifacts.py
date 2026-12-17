"""Deterministic hosted-recovery controls; no network, emulator or Gradle."""
import copy
import datetime as dt
import io
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

qa_path=str(Path(__file__).resolve().parent)
if qa_path not in sys.path:sys.path.insert(0,qa_path)
import native_smoke as n
import qualification as q
import rerun_artifacts as r
import tree_reuse as t

IDENT={'schema':'hooklab.native.smoke.v1','source_sha':'a'*40,'source_tree':'b'*40,'repository':q.REPO,'run_id':'42','run_attempt':'2'}
PRODUCER='Android build, unit tests and lint'
TEMPLATE='hooklab-matrix-apks-42-{attempt}'
START='2026-12-01T01:00:00Z'
END='2026-12-01T01:05:00Z'


def zip_bytes(name='apk-build.json',data=b'fixture'):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:z.writestr(name,data)
    return buf.getvalue()


class Provider:
    def __init__(self):
        self.raw=zip_bytes()
        self.runs={i:{'id':42,'run_attempt':i,'workflow_id':t.WORKFLOW_ID,'path':t.WORKFLOW,'head_sha':'a'*40,'repository':{'id':7,'full_name':q.REPO},'head_repository':{'id':7},'status':'completed' if i==1 else 'in_progress'} for i in (1,2)}
        self.jobs={i:[{'id':100+i,'name':PRODUCER,'run_id':42,'run_attempt':i,'head_sha':'a'*40,'status':'completed','conclusion':'success','started_at':START,'completed_at':END}] for i in (1,2)}
        self.rows=[{'id':99,'name':TEMPLATE.replace('{attempt}','1'),'size_in_bytes':len(self.raw),'digest':'sha256:'+q.sha(self.raw),'expired':False,'created_at':'2026-12-01T01:04:59Z','expires_at':(dt.datetime.now(dt.UTC)+dt.timedelta(days=7)).isoformat(),'workflow_run':{'id':42,'head_sha':'a'*40,'repository_id':7,'head_repository_id':7}}]
        self.downloads=[]
    def json(self,path):
        end=path.split('/actions/runs/42',1)[1]
        if not end:return copy.deepcopy(self.runs[2])
        if end.startswith('/artifacts?'):
            return {'total_count':len(self.rows),'artifacts':copy.deepcopy(self.rows)}
        parts=end.split('/');attempt=int(parts[2])
        if len(parts)==3:return copy.deepcopy(self.runs[attempt])
        return {'total_count':len(self.jobs[attempt]),'jobs':copy.deepcopy(self.jobs[attempt])}
    def artifact(self,aid,size):
        self.downloads.append((aid,size));return self.raw


class RerunTests(unittest.TestCase):
    def test_inherited_job_identity_and_digest(self):
        api=Provider()
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'payload';proof=r.fetch(api,IDENT,TEMPLATE,PRODUCER,out)
            self.assertEqual(proof['attempt'],'1');self.assertEqual(proof['job_id'],101);self.assertEqual(proof['sha256'],q.sha(api.raw));self.assertEqual((out/'apk-build.json').read_bytes(),b'fixture');self.assertEqual(len(api.downloads),1)
    def test_fresh_success_never_falls_back(self):
        api=Provider();api.jobs[2][0].update(started_at='2026-12-01T02:00:00Z',completed_at='2026-12-01T02:05:00Z')
        with self.assertRaisesRegex(ValueError,'exact artifact'):r.resolve(api,IDENT,TEMPLATE,PRODUCER)
        api.rows[0].update(name=TEMPLATE.replace('{attempt}','2'),created_at='2026-12-01T02:04:00Z')
        proof=r.resolve(api,IDENT,TEMPLATE,PRODUCER)
        self.assertEqual(proof['attempt'],'2');self.assertEqual(proof['job_id'],102)
    def test_failed_producer_no_fallback(self):
        api=Provider();api.jobs[2][0]['conclusion']='failure'
        with self.assertRaisesRegex(ValueError,'producer not successful'):r.resolve(api,IDENT,TEMPLATE,PRODUCER)
    def test_wrong_source_expiry_digest_and_interval(self):
        for field,value in [('expired',True),('digest','sha256:'+'z'*64),('created_at','2026-12-01T01:06:00Z'),('workflow_run',{'id':42,'head_sha':'c'*40,'repository_id':7,'head_repository_id':7})]:
            with self.subTest(field=field):
                api=Provider();api.rows[0][field]=value
                with self.assertRaises(ValueError):r.resolve(api,IDENT,TEMPLATE,PRODUCER)
    def test_tampering_and_archive_escape_leave_no_output(self):
        for raw,correct in [(zip_bytes('apk-build.json',b'tampered'),False),(zip_bytes('../escape',b'x'),True)]:
            with self.subTest(correct=correct),tempfile.TemporaryDirectory() as d:
                api=Provider();api.raw=raw
                if correct:api.rows[0].update(digest='sha256:'+q.sha(raw),size_in_bytes=len(raw))
                out=Path(d)/'payload'
                with self.assertRaises(ValueError):r.fetch(api,IDENT,TEMPLATE,PRODUCER,out)
                self.assertFalse(out.exists());self.assertFalse((Path(d)/'escape').exists())
    def test_exact_provenance_does_not_relabel_capture(self):
        api=Provider()
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_TEMP':d}):
            out=Path(d)/'payload';proof=r.fetch(api,IDENT,TEMPLATE,PRODUCER,out);r.record_provenance(out,IDENT,proof)
            self.assertEqual(r.identity_for(out/'apk-build.json',IDENT),{**IDENT,'run_attempt':'1'})
            self.assertEqual(r.identity_for(Path(d)/'new-capture',IDENT),IDENT)
            with self.assertRaises(ValueError):r.identity_for(out,{**IDENT,'source_sha':'c'*40})
            with self.assertRaises(ValueError):r.same_acquisition_scope(IDENT,{**IDENT,'source_tree':'c'*40})
    def test_combined_calibration_keeps_original_bytes_and_identity(self):
        from uxm_workspace_calibration import LEGACY_PARTS, WORKSPACE_PARTS
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_TEMP':d}):
            root=Path(d);legacy=root/'legacy';workspace=root/'workspace';out=root/'combined'
            for folder in (legacy,workspace,out):folder.mkdir()
            for original,names,attempt in ((legacy,LEGACY_PARTS,'1'),(workspace,WORKSPACE_PARTS,'2')):
                for name in names:
                    (original/name).write_bytes(name.encode());(out/name).write_bytes(name.encode())
                r.record_provenance(original,IDENT,{'attempt':attempt,'sha256':'a'*64,'id':int(attempt),'job_id':100+int(attempt)})
            (out/'workspace-report.json').write_text('{}')
            r.bind_combined(out,legacy,workspace,IDENT)
            self.assertEqual(r.identity_for(out/'report.json',IDENT)['run_attempt'],'1')
            self.assertEqual(r.identity_for(out/'workspace-native',IDENT)['run_attempt'],'2')
            # Use a new combined destination so no provenance row can mask tampering.
            import shutil
            other=root/'tampered';shutil.copytree(out,other);(other/'report.json').write_text('wrong')
            with self.assertRaisesRegex(ValueError,'bytes differ'):r.bind_combined(other,legacy,workspace,IDENT)
    def test_invalid_origin_job_id_refused(self):
        api=Provider();api.jobs[1][0]['id']=None
        with self.assertRaisesRegex(ValueError,'historical producer identity'):r.resolve(api,IDENT,TEMPLATE,PRODUCER)
    def test_diagnostics_never_print_untrusted_detail(self):
        self.assertEqual(r.failure_code(ValueError('unrecognized artifact storage')),'ARCHIVE_STORAGE')
        self.assertEqual(r.failure_code(ValueError('producer not successful private-url')),'PRODUCER_STATUS')
        self.assertEqual(r.failure_code(ValueError('private-token')),'OTHER')
        self.assertEqual(r.failure_code(OSError('private-url')),'OTHER')
    def test_ambiguous_artifact_refused(self):
        api=Provider();api.rows.append({**api.rows[0],'id':100})
        with self.assertRaisesRegex(ValueError,'ambiguous'):r.resolve(api,IDENT,TEMPLATE,PRODUCER)


class EmulatorTests(unittest.TestCase):
    def result(self,stdout='',stderr='',rc=0):return subprocess.CompletedProcess([],rc,stdout,stderr)
    def test_readiness_requires_two_stable_service_observations(self):
        device=self.result('List of devices attached\nemulator-5554\tdevice\n')
        offline=self.result('List of devices attached\nemulator-5554\toffline\n')
        good=[self.result(v) for v in ('1','29','1','01234567-89ab-cdef-0123-456789abcdef','package:/system/framework/framework-res.apk','null')]
        with patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_OS':'Linux'}),patch.object(n.subprocess,'run',side_effect=[offline,device,*good,device,*good]) as adb:
            self.assertEqual(n.await_hosted_emulator(29,sleep=lambda _:None),(29,'01234567-89ab-cdef-0123-456789abcdef'))
            self.assertEqual(adb.call_count,15)
    def test_wrong_device_is_not_polled_or_mutated(self):
        with patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_OS':'Linux'}),patch.object(n.subprocess,'run',return_value=self.result('List of devices attached\nphysical\tdevice\n')) as adb:
            with self.assertRaisesRegex(ValueError,'inventory'):n.await_hosted_emulator(29,sleep=lambda _:None)
            self.assertEqual(adb.call_count,1)
    def test_install_retry_requires_exact_boot_and_predispatch(self):
        witness=(29,'01234567-89ab-cdef-0123-456789abcdef')
        with patch.object(n,'_guard_witness',witness),patch.object(n,'await_hosted_emulator',return_value=witness) as ready,patch.object(n.subprocess,'run',side_effect=[self.result(stderr='adb: device offline',rc=1),self.result('Success')]) as adb:
            n.install_apk(Path('fixture.apk'));self.assertEqual(adb.call_count,2);ready.assert_called_once_with(29)
        with patch.object(n,'_guard_witness',witness),patch.object(n,'await_hosted_emulator',return_value=(29,'different')),patch.object(n.subprocess,'run',return_value=self.result(stderr='adb: device offline',rc=1)) as adb:
            with self.assertRaisesRegex(ValueError,'identity changed'):n.install_apk(Path('fixture.apk'))
            self.assertEqual(adb.call_count,1)
    def test_ambiguous_install_never_replayed(self):
        for failure in (self.result('Success','adb: device offline',1),self.result('','Failure [INSTALL_FAILED_INVALID_APK: private]',1),self.result('','connection reset',1)):
            with self.subTest(failure=failure),patch.object(n,'await_hosted_emulator') as ready,patch.object(n.subprocess,'run',return_value=failure) as adb:
                with self.assertRaises(ValueError):n.install_apk(Path('fixture.apk'))
                self.assertEqual(adb.call_count,1);ready.assert_not_called()


if __name__=='__main__':unittest.main()

