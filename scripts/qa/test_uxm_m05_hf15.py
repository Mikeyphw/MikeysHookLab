"""HF15: actual SDK frame, failure witness, and independent fail-closed campaign."""
import io
import json
import subprocess
import tarfile
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import native_smoke as n
import uxm_candidate_campaign as campaign
import uxm_m03_candidate as m

IDENT={'source_sha':'a'*40,'run_id':'12','run_attempt':'1'}

class HF15(unittest.TestCase):
    def test_actual_sdk_rejects_old_frame_and_accepts_complete_fixture(self):
        root=m.c.ROOT
        sdk=root/'sdk/src/main/java/com/mikeyphw/hooklab/sdk'
        fixture=root/'app/src/androidTest/java/com/mikeyphw/hooklab/packs/M03FixtureState.java'
        with tempfile.TemporaryDirectory() as folder:
            java=Path(folder)/'FrameCheck.java'
            java.write_text('''package com.mikeyphw.hooklab.packs;
import com.mikeyphw.hooklab.sdk.*;
public class FrameCheck {
 public static void main(String[] args) {
  String generation="a".repeat(64);
  var valid=java.util.Map.of("builtin.generation",generation);
  if (!M03FixtureState.registryUpdate(generation,valid).equals(valid)) throw new AssertionError("registry metadata mismatch");
  for (var bad: java.util.List.of(java.util.Map.of("builtin.generation","b".repeat(64)),java.util.Map.of("builtin.generation",generation,"current","extra"),java.util.Map.of("current",generation))) {
   try { M03FixtureState.registryUpdate(generation,bad); throw new AssertionError("invalid registry metadata accepted"); }
   catch (IllegalArgumentException expected) { }
  }
  var document=ChatGptConfig.defaults().put("other",ChatGptConfig.defaultsOptions()).choose("other");
  var frame=M03FixtureState.imported(document);
  frame.remove(ModuleConfig.PREVIOUS);
  try { ChatGptConfig.read(frame); throw new AssertionError("incomplete frame accepted"); }
  catch (IllegalArgumentException expected) { }
  var complete=M03FixtureState.imported(document);
  var parsed=ChatGptConfig.read(complete);
  if (!parsed.current.canonical().equals(document.canonical()) || parsed.previous!=null) throw new AssertionError("frame mismatch");
  complete.put(ModuleConfig.GENERATION,"invalid");
  try { ChatGptConfig.read(complete); throw new AssertionError("bad digest accepted"); }
  catch (IllegalArgumentException expected) { }
 }
}''')
            subprocess.run(['javac','--release','17','-d',folder,*map(str,sdk.glob('*.java')),str(fixture),str(java)],check=True,timeout=40)
            subprocess.run(['java','-cp',folder,'com.mikeyphw.hooklab.packs.FrameCheck'],check=True,timeout=20)

    def test_failure_preserves_only_valid_checkpoint(self):
        method='m03CandidatePerformance'
        witness={'schema':'hooklab.qa.failure.v1','source':IDENT['source_sha'],'test':method,'phase':'M03_FAILED_READBACK','exception_classes':['java.lang.IllegalArgumentException'],'accessibility_checks':[],'source_frames':['com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture.failedReadback(UxmM03ConfigurationFixture.java:80)']}
        for valid in (True,False):
            with self.subTest(valid=valid), tempfile.TemporaryDirectory() as folder, patch.object(n,'adb'), patch.object(n,'clear_failure_checkpoint'), patch.object(n,'raw',return_value=json.dumps({**witness,'source':IDENT['source_sha'] if valid else 'x'*40}).encode()), patch.object(m.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'INSTRUMENTATION_STATUS_CODE: -2\nprivate-message\nINSTRUMENTATION_CODE: -1','')):
                with self.assertRaisesRegex(ValueError,'TEST_FAILED'):
                    m.acquire_instrumentation(Path(folder),IDENT,'b'*64,'c'*64,method,'perf.json','performance.json')
                row=m.c.obj(Path(folder)/'failure.json')
                self.assertEqual(row['cause_checkpoint'],witness if valid else None)
                self.assertEqual(row['status_codes'],[['STATUS_CODE',-2],['CODE',-1]])
                self.assertNotIn('private-message',json.dumps(row))

    def test_draft_restore_on_success_and_failure(self):
        path='files/configuration-drafts';backup='files/uxm-m03-candidate-saved-12-1'
        for saved in (True,False):
            for fail in (True,False):
                with self.subTest(saved=saved,fail=fail):
                    state={path:'original'} if saved else {}
                    def adb(*args,state=state):
                        if 'mv' in args:state[args[-1]]=state.pop(args[-2])
                        elif 'rm' in args:del state[args[-1]]
                    with patch.object(m,'exists',side_effect=lambda name,state=state:name in state),patch.object(n,'adb',side_effect=adb):
                        try:
                            with m.isolated_drafts(IDENT):
                                self.assertNotIn(path,state);state[path]='fixture'
                                if fail:raise ValueError('fixture failed')
                        except ValueError as e:
                            self.assertTrue(fail);self.assertEqual(str(e),'fixture failed')
                    self.assertEqual(state,{path:'original'} if saved else {});self.assertNotIn(backup,state)

    def test_existing_draft_transaction_refused_without_delete(self):
        with patch.object(m,'exists',return_value=True),patch.object(n,'adb') as adb:
            with self.assertRaisesRegex(ValueError,'Existing M03 draft transaction'), m.isolated_drafts(IDENT):
                self.fail('entered unsafe transaction')
            self.assertEqual(adb.call_count,1)

    def test_campaign_does_not_hide_failure_or_continue_unsafe(self):
        for scenario in ('success','safe','unsafe','precheck'):
            with self.subTest(scenario=scenario),tempfile.TemporaryDirectory() as folder:
                calls=[];recovered=[]
                def execute(argv,calls=calls,scenario=scenario):
                    calls.append(argv[0]);return int(scenario in ('safe','unsafe') and argv[0]=='uxm_m03_candidate.py')
                def observe(scenario=scenario,recovered=recovered):
                    if scenario=='precheck':raise ValueError('no proof')
                    return {'state':'changed' if scenario=='unsafe' and len(recovered)>=3 else 'original'}
                root=Path(folder)
                rc=campaign.run_campaign(root,'shared',IDENT,observe=observe,execute=execute,isolate=lambda _:nullcontext(),recover=lambda recovered=recovered:recovered.append(True))
                report=m.c.obj(root/'hooklab-uxm-candidate-campaign.json')
                self.assertEqual(rc,0 if scenario=='success' else 1)
                self.assertEqual(len(calls),{'success':7,'safe':7,'unsafe':3,'precheck':0}[scenario]);self.assertEqual(len(report['stages']),7);self.assertFalse(report['admission'])
                if scenario=='safe':self.assertEqual(report['stages'][2]['status'],'FAILED_NOT_ADMISSION');self.assertTrue(report['stages'][2]['continuation_state_verified'])
                if scenario=='unsafe':self.assertEqual(report['stages'][3]['status'],'NOT_RUN_UNSAFE_PREDECESSOR')

    def test_inventory_hashes_content_and_rejects_unsafe(self):
        def archive(data=b'a',kind=tarfile.REGTYPE,duplicate=False):
            raw=io.BytesIO()
            with tarfile.open(fileobj=raw,mode='w:') as out:
                item=tarfile.TarInfo('files/configuration-drafts/test');item.type=kind;item.size=len(data) if kind==tarfile.REGTYPE else 0
                out.addfile(item,io.BytesIO(data) if item.size else None)
                if duplicate:out.addfile(item,io.BytesIO(data))
            return raw.getvalue()
        self.assertNotEqual(campaign.archive_inventory(archive()),campaign.archive_inventory(archive(b'b')))
        for raw in (archive(kind=tarfile.SYMTYPE),archive(duplicate=True)):
            with self.assertRaises(ValueError):campaign.archive_inventory(raw)

if __name__=='__main__':unittest.main()
