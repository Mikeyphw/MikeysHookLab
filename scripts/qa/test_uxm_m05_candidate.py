"""Local verification of immutable acquired evidence and fail-closed candidate comparison."""
import copy
import difflib
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# Native forward validation imports this module from the repository root.
qa_path=str(Path(__file__).resolve().parent)
if qa_path not in sys.path:sys.path.insert(0,qa_path)
import uxm_calibration as c
import uxm_m05_candidate as m
import uxm_m05_legacy as legacy
from qualification import git


class NativeSourceTokenDeltaTests(unittest.TestCase):
    def test_only_reviewed_native_token_delta_is_admitted(self):
        from reviewed_ci_migration import assert_native_token_delta, SEP05_HF01_NATIVE_PREIMAGE
        path='.github/workflows/hooklab-native-ui.yml'
        before=git(c.ROOT,'show',SEP05_HF01_NATIVE_PREIMAGE+':'+path,raw=True)
        current=(c.ROOT/path).read_bytes()
        assert_native_token_delta(self,before,current)
        for changed in (
            before,
            current.replace(b'HOOKLAB_MODULES_READ_TOKEN',b'GH_TOKEN'),
            current.replace(b'contents: read',b'contents: write'),
            current.replace(b'if-no-files-found: error',b'if-no-files-found: warn',1),
            current.replace(b'        run: python3 -B scripts/qa/mod02_hosted_packs.py build',b'        if: false\n        run: python3 -B scripts/qa/mod02_hosted_packs.py build'),
        ):
            self.assertNotEqual(current,changed)
            with self.assertRaises(AssertionError):
                assert_native_token_delta(self,before,changed)
        with self.assertRaises(AssertionError):
            assert_native_token_delta(self,before+b'\n',current)


class CandidateM05Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = m.predecessor(c.ROOT)

    def test_frozen_acquisition_and_exact_additive_workflow(self):
        b = self.original
        self.assertEqual(len(b['samples']), 23)
        self.assertEqual(sum(len(x) for x in b['samples'].values()), 69)
        self.assertFalse(b['admission'])
        self.assertEqual(len(b['unmeasured']), 8)
        path = '.github/workflows/hooklab-native-ui.yml'
        old = git(c.ROOT, 'show', m.ACQUISITION+':'+path, raw=True).decode()
        new = git(c.ROOT, 'show', 'ed163d5eade448a7476bdc48796bf312f386b5db:'+path, raw=True).decode()
        self.assertEqual(hashlib.sha256(new.encode()).hexdigest(), 'ed9e2151d3fcc4db02623f6eb86af124d34519cb27206c8d865b7c2fd0188124')
        reviewed = git(c.ROOT, 'show', '30ce124f7f6075d1a3e44e2b301bfad63e01999d:'+path, raw=True)
        self.assertEqual(hashlib.sha256(reviewed).hexdigest(), '61ee7b19089cc4ab8fd8c1117d2a261e440e0adbd36a9c8dca8d35b4733933cd')
        from reviewed_ci_migration import assert_reviewed_workflow
        current=assert_reviewed_workflow(self, "hooklab-native-ui.yml")
        self.assertEqual(hashlib.sha256(current).hexdigest(), '0b311f0b9acb620d9b59fd1460b9642a477465fa53b832abf149bdc875d46036')
        delta = list(difflib.unified_diff(reviewed.decode().splitlines(True), current.decode().splitlines(True)))
        self.assertFalse(any(line.startswith('-') and not line.startswith('---') for line in delta))
        self.assertEqual(sum(line.startswith('+') and not line.startswith('+++') for line in delta), 16)
        patch = ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), fromfile='before', tofile='after')).encode()
        expected = (c.ROOT/'scripts/qa/fixtures/m05-native-timing-workflow.patch').read_bytes()
        self.assertEqual(hashlib.sha256(expected).hexdigest(), '4d30abd14c8a263d5fcb6f62beef6b050f39e66a37bc402670073a4c7636a503')
        self.assertEqual(patch, expected)
        self.assertFalse(any(x.startswith(b'-') and not x.startswith(b'---') for x in patch.splitlines()))
        self.assertEqual(new.count('uxm_m05_candidate.py capture'), 2)
        self.assertEqual(new.count('uxm_m05_candidate.py verify'), 3)
        from test_uxm_m05_hf02 import assert_geometry_only_extension
        assert_geometry_only_extension(self, c.ROOT, m.ACQUISITION)
        for path in ('scripts/qa/fixtures/UxmM05RemainingBaselineTest.java',legacy.PROPOSAL):
            self.assertEqual((c.ROOT/path).read_bytes(),git(c.ROOT,'show',m.ACQUISITION+':'+path,raw=True))
        self.assertEqual(set(m.PATHS),{'files/hookpacks','files/repository-cache','shared_prefs'})

    def test_current_fixture_digest_uses_actual_jvm_pack_and_diagnostics(self):
        # Derive the observed fixture inputs from production implementations, not a
        # second hard-coded digest. The Android test compares every preference map.
        root=c.ROOT
        with tempfile.TemporaryDirectory() as folder:
            classes=Path(folder)/'classes';classes.mkdir()
            java=Path(folder)/'M05StateCheck.java'
            java.write_text('''import com.mikeyphw.hooklab.diagnostics.DiagnosticTimeline;
import com.mikeyphw.hooklab.runtime.pack.PackStore;
import java.io.*;
import java.nio.file.*;
public class M05StateCheck {
 public static void main(String[] args) throws Exception {
  var timeline=new DiagnosticTimeline();
  var result=timeline.importStream(Files.newInputStream(Path.of(args[0])),"LSPOSED_MODULE");
  if(result.accepted!=3)throw new AssertionError("fixture roster");
  System.out.println(new PackStore(Path.of(args[1])).state().reviewDigest());
  for(var event:timeline.filtered(null))System.out.println(event.id());
  System.out.println(timeline.dropped());
 }
}''')
            fixture=Path(folder)/'fixture';fixture.write_bytes(legacy.FIXTURE)
            sources=sorted(root.glob('sdk/src/main/java/**/*.java'))+sorted(root.glob('runtime/src/main/java/**/*.java'))+[root/'app/src/main/java/com/mikeyphw/hooklab/diagnostics/DiagnosticTimeline.java',java]
            subprocess.run(['javac','--release','17','-Xlint:all','-Werror','-d',str(classes),*map(str,sources)],check=True,timeout=40)
            output=subprocess.check_output(['java','-cp',str(classes)+':'+str(root/'runtime/src/main/resources'),'M05StateCheck',str(fixture),str(Path(folder)/'packs')],text=True,timeout=30).splitlines()
        self.assertEqual(len(output),5)
        state={name:{} for name in ('appearance','distribution_choices','termux_bridge','termux_replay','hooklab.dx02.capture')}
        state.update(events=output[1:4],dropped=int(output[4]),pack=output[0],mcc='IDLE',mcc_generation=0)
        preinit,initialized=m.candidate_state_digests(self.original)
        def digest():
            return hashlib.sha256(json.dumps(state,separators=(',',':')).encode()).hexdigest()
        self.assertEqual(digest(),preinit)
        state['appearance']={'uxm.catalog.modules.query':'','uxm.catalog.modules.scroll':0,'uxm.catalog.v1':True}
        self.assertEqual(digest(),initialized)

    def test_exact_roster_caps_and_refusal(self):
        original = self.original
        ident = {**original['acquisition_identity'], 'source_sha':'a'*40}
        preinit,initialized=m.candidate_state_digests(original)
        from unittest.mock import patch
        frozen_modes={**dict.fromkeys(m.PACK_HOOKS,'builtin'),'merlin.soundid.new_species':'disabled'}
        with patch.object(m,'reviewed_pack_modes',return_value=frozen_modes):
            self.assertEqual(m.candidate_state_digests(original),('05c014c00f664f2d0a003f99f27bd98e63963ac5ce9e15d0306104d9ddbc55ac','abe32b08a41b27da9ef0215732b0599cd3d3fb31d24ebdf9497e3f7da9abf61a'))
        row = {'source':ident['source_sha'], 'unit':'nanoseconds', 'scope':'candidate-m05-offline-disposable',
               'before_state_sha256':initialized, 'after_state_sha256':initialized,
               'preinit_state_sha256':preinit, 'trial_state_sha256':[initialized]*7,
               'fixture_sha256':original['fixture_sha256'], 'samples':{op:[1]*7 for op in legacy.OPS},
               **{k:True for k in m.FLAGS}}
        self.assertTrue(all(v['pass'] for v in m.compare(row, ident, original).values()))
        for k, bad in [('source','b'*40), ('privileged_actions_cancelled',False), ('after_state_sha256','e'*64),
                       ('fixture_sha256',{}), ('samples',{}), ('trial_state_sha256',[initialized]*6), ('preinit_state_sha256','e'*64), ('trial_state_sha256',[initialized]*6+['e'*64]), ('framework_disconnected',False)]:
            with self.subTest(field=k), self.assertRaises(ValueError):
                m.compare({**row,k:bad},ident,original)
        with self.assertRaises(ValueError):
            m.compare({**row,'before_state_sha256':'e'*64,'after_state_sha256':'e'*64},ident,original)
        op=legacy.OPS[0]; cap=original['prospective_caps_ns'][op]
        self.assertFalse(m.compare({**row,'samples':{**row['samples'],op:[1]*6+[2*cap+1]}},ident,original)[op]['pass'])
        for bad in ([1,2],[1,2,False],[0,1,2]):
            with self.assertRaises(ValueError):
                m.compare({**row,'samples':{**row['samples'],op:bad}},ident,original)
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory); c.write(out/'performance.json',row)
            display=copy.deepcopy(original['display_before']);display['viewport']['source']=ident['source_sha']
            app,test='b'*64,'c'*64
            binding=m.binding(out,ident,original['environment'],app,test,display,display)
            c.write(out/'binding.json',binding);self.assertEqual(m.verify(out,ident,app,test),binding)
            wrong=copy.deepcopy(display);wrong['viewport']['insets_px'][0]+=1
            with self.assertRaisesRegex(ValueError,'predecessor viewport mismatch'):
                m.binding(out,ident,original['environment'],app,test,wrong,wrong)
            c.write(out/'binding.json',{**binding,'admission':True})
            with self.assertRaises(ValueError): m.verify(out,ident,app,test)


if __name__ == '__main__':
    unittest.main()
