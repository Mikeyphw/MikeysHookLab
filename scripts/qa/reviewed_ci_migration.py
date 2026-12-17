"""Exact reviewed migration of active coordinator workflows, not historical acquisition evidence."""
import difflib
import hashlib
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
PREIMAGE="22313283adca67baf1f251184f1aa7f21ec5ee9b"
PINS={'android.yml': ('6306eaa2e16398ef0b7dc1a61c7fffd3e7e2a41a034e5cb7bb5b974e9e2bd17b', '5af50eeb1cc62a4ec5fbde9256cd8bae79d6ac9de6425e142305b049d587f3ad'), 'hooklab-native-ui.yml': ('0b311f0b9acb620d9b59fd1460b9642a477465fa53b832abf149bdc875d46036', '4d6c6b7cb5a41c364e8c36c81ac7d4cbf58fe0e0f20c135a9b1793f9021f4e54')}


QRE35_PREIMAGE="5633af05d9fc4901b07f6f94b9c790f0fc3a462e"
QRE35_PREIMAGE_PIN="3e12d67d16e5af87fd754050c5fbbcb426882689107d50894e656c10a3131851"
QRE35_DELTA_PIN="dad03b378311ec318b6cc0b57a6b087925f2dfdddb7c3ae4d893793fab507d8c"

def assert_reviewed_workflow(test, name, historical=None):
    path='.github/workflows/'+name
    old=subprocess.check_output(['git','show',PREIMAGE+':'+path],cwd=ROOT)
    preimage_pin,delta_pin=PINS[name]
    test.assertEqual(hashlib.sha256(old).hexdigest(),preimage_pin)
    if historical is not None:test.assertEqual(old,historical)
    current=(ROOT/path).read_bytes()
    if name=='android.yml':
        intermediate=subprocess.check_output(['git','show',QRE35_PREIMAGE+':'+path],cwd=ROOT)
        test.assertEqual(hashlib.sha256(intermediate).hexdigest(),QRE35_PREIMAGE_PIN)
    else:intermediate=current
    fixture=json.loads((ROOT/'scripts/qa/fixtures'/('ci-recovery-'+name+'.json')).read_text())
    test.assertEqual(set(fixture),{'schema','workflow','unified_diff'})
    test.assertEqual(fixture['schema'],'hooklab.reviewed-workflow-delta.v1')
    test.assertEqual(fixture['workflow'],name)
    fixture=fixture['unified_diff'].encode()
    test.assertEqual(hashlib.sha256(fixture).hexdigest(),delta_pin)
    actual=''.join(difflib.unified_diff(old.decode().splitlines(True),intermediate.decode().splitlines(True),fromfile='before',tofile='after')).encode()
    test.assertEqual(actual,fixture)
    if name=='android.yml':
        qre35=json.loads((ROOT/'scripts/qa/fixtures/qre35-android.yml.json').read_text())
        test.assertEqual(set(qre35),{'schema','workflow','unified_diff'})
        test.assertEqual(qre35['schema'],'hooklab.reviewed-workflow-delta.v1')
        test.assertEqual(qre35['workflow'],name)
        patch=qre35['unified_diff'].encode()
        test.assertEqual(hashlib.sha256(patch).hexdigest(),QRE35_DELTA_PIN)
        actual=''.join(difflib.unified_diff(intermediate.decode().splitlines(True),current.decode().splitlines(True),fromfile='before',tofile='after')).encode()
        test.assertEqual(actual,patch)
    return old
