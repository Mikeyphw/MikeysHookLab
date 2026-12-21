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

QRE35_HF01_PREIMAGE="147e2a4bd5216b41560e649eaf0203cdb1f63b2c"
QRE35_HF01_PREIMAGE_PIN="9f7d5a162779b58e61fc7dffd415199b2ecad41fd91d364162bdd521336fc9ee"
QRE35_HF01_DELTA_PIN="212629ff69b69cb8d4d532bb5c5512ac3e0ffbffc8bfaebfb47fb6ec7f220819"

QRE35_VISUAL_PREIMAGE="89041aac8def0380f58790027c64d4005c64bb9f"
QRE35_VISUAL_PREIMAGE_PIN="5bd38914ebd53488228c0e29424adfe7693ae6ddd3cc38e696ef10f9245b28fd"
QRE35_VISUAL_DELTA_PIN="b52bcfcdccdcea72a6cb320b2dc2c374991dbb970cd1ae2a7be17a0893d4ef5b"

SEP05_HF01_NATIVE_PREIMAGE="6353592d770f7ac2762edda45880f752f66fb577"
SEP05_HF01_NATIVE_PREIMAGE_PIN="63c6337e262e284854d0126ad2a85afce776dd9636cc773ef90f2d0e1860aa5f"
SEP05_HF01_NATIVE_DELTA_PIN="7ee1ff2b9574ab4b92b56c709b14099480178626ae43c8c147b8d626592b5dc4"


SEP06_ANDROID_PREIMAGE="f1b0752f0b9dd0f421ba874a16637254f1efd9cb"
SEP06_ANDROID_PREIMAGE_PIN="5876ded215614b1c9eaf8b01fe26aa0a4232d62d6987ea3c4320551bf9584dd5"


def assert_mcc_source_delta(test, before, current):
    """Admit precisely the independent MCC source check; preserve all other gates."""
    test.assertEqual(hashlib.sha256(before).hexdigest(),SEP06_ANDROID_PREIMAGE_PIN)
    marker=b'      - name: Validate source contract\n        run: python3 -B scripts/check_contract.py\n'
    addition=(b'      - name: Verify reviewed independent MCC presentation source\n'
              b'        env:\n          GH_TOKEN: ${{ github.token }}\n'
              b'        run: python3 -B scripts/qa/mcc_external.py --remote\n')
    test.assertEqual(before.count(marker),1)
    test.assertEqual(current,before.replace(marker,marker+addition))


def assert_native_token_delta(test, before, current):
    """Admit only the reviewed step-scoped acquisition token addition."""
    name='hooklab-native-ui.yml'
    test.assertEqual(hashlib.sha256(before).hexdigest(),SEP05_HF01_NATIVE_PREIMAGE_PIN)
    fixture=json.loads((ROOT/'scripts/qa/fixtures'/('sep05-hf01-'+name+'.json')).read_text())
    test.assertEqual(set(fixture),{'schema','workflow','unified_diff'})
    test.assertEqual(fixture['schema'],'hooklab.reviewed-workflow-delta.v1')
    test.assertEqual(fixture['workflow'],name)
    patch=fixture['unified_diff'].encode()
    test.assertEqual(hashlib.sha256(patch).hexdigest(),SEP05_HF01_NATIVE_DELTA_PIN)
    actual=''.join(difflib.unified_diff(before.decode().splitlines(True),current.decode().splitlines(True),fromfile='before',tofile='after')).encode()
    test.assertEqual(actual,patch)
    # Independent semantic guard: no other steps, permissions or gates change.
    marker=b'      - name: Build independently signed migration test packs (hosted D8 only)\n'
    test.assertEqual(before.count(marker),1)
    test.assertEqual(current,before.replace(marker,marker+b'        env:\n          HOOKLAB_MODULES_READ_TOKEN: ${{ github.token }}\n'))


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
    else:
        intermediate=subprocess.check_output(['git','show',SEP05_HF01_NATIVE_PREIMAGE+':'+path],cwd=ROOT)
        test.assertEqual(hashlib.sha256(intermediate).hexdigest(),SEP05_HF01_NATIVE_PREIMAGE_PIN)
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
        enrolled=subprocess.check_output(['git','show',QRE35_HF01_PREIMAGE+':'+path],cwd=ROOT)
        test.assertEqual(hashlib.sha256(enrolled).hexdigest(),QRE35_HF01_PREIMAGE_PIN)
        actual=''.join(difflib.unified_diff(intermediate.decode().splitlines(True),enrolled.decode().splitlines(True),fromfile='before',tofile='after')).encode()
        test.assertEqual(actual,patch)
        hf01=json.loads((ROOT/'scripts/qa/fixtures/qre35-hf01-android.yml.json').read_text())
        test.assertEqual(set(hf01),{'schema','workflow','unified_diff'})
        test.assertEqual(hf01['schema'],'hooklab.reviewed-workflow-delta.v1')
        test.assertEqual(hf01['workflow'],name)
        patch=hf01['unified_diff'].encode()
        test.assertEqual(hashlib.sha256(patch).hexdigest(),QRE35_HF01_DELTA_PIN)
        prior=subprocess.check_output(['git','show',QRE35_VISUAL_PREIMAGE+':'+path],cwd=ROOT)
        test.assertEqual(hashlib.sha256(prior).hexdigest(),QRE35_VISUAL_PREIMAGE_PIN)
        actual=''.join(difflib.unified_diff(enrolled.decode().splitlines(True),prior.decode().splitlines(True),fromfile='before',tofile='after')).encode()
        test.assertEqual(actual,patch)
        visual=json.loads((ROOT/'scripts/qa/fixtures/qre35-visual-history-android.yml.json').read_text())
        test.assertEqual(set(visual),{'schema','workflow','unified_diff'})
        test.assertEqual(visual['schema'],'hooklab.reviewed-workflow-delta.v1')
        test.assertEqual(visual['workflow'],name)
        patch=visual['unified_diff'].encode()
        test.assertEqual(hashlib.sha256(patch).hexdigest(),QRE35_VISUAL_DELTA_PIN)
        before_mcc=subprocess.check_output(['git','show',SEP06_ANDROID_PREIMAGE+':'+path],cwd=ROOT)
        actual=''.join(difflib.unified_diff(prior.decode().splitlines(True),before_mcc.decode().splitlines(True),fromfile='before',tofile='after')).encode()
        test.assertEqual(actual,patch)
        assert_mcc_source_delta(test,before_mcc,current)
    else:
        assert_native_token_delta(test,intermediate,current)
    return old
