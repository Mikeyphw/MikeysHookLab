"""Fast exact SDK input admission without JDK or provider writes."""
import subprocess
import tempfile
import unittest
from pathlib import Path
import sdk_distribution as sdk

class SdkInputPinTests(unittest.TestCase):
    def test_exact_producer_pin_and_historical_consumer_locks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def git(*args):return subprocess.check_output(['git','-C',str(root),*args]).decode().strip()
            git('init','-q','-b','main')
            git('remote','add','origin','https://github.com/'+sdk.REPO+'.git')
            paths=[sdk.ROOT/sdk.VERSION_FILE,sdk.ROOT/sdk.UI_SOURCE]
            for prefix in (sdk.SDK_PREFIX,sdk.RUNTIME_PREFIX,sdk.RESOURCES):
                paths.extend(p for p in (sdk.ROOT/prefix).rglob('*') if p.is_file())
            for source in paths:
                path=root/source.relative_to(sdk.ROOT);path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(source.read_bytes())
            def commit(message):
                git('add','.');git('-c','user.name=SDK pin test','-c','user.email=test@example.invalid','commit','-qm',message)
                return git('rev-parse','HEAD'),git('rev-parse','HEAD^{tree}')
            head,tree=commit('Reviewed pin')
            _,version,hashes=sdk.inputs(root,head,tree)
            self.assertEqual(version['inputs_sha256'],sdk.digest(sdk.canonical(hashes)))
            self.assertEqual(hashes[sdk.UI_SOURCE],sdk.digest((root/sdk.UI_SOURCE).read_bytes()))
            self.assertEqual((version['sdk_version'],version['api']),(1,102))
            # Prior immutable SDK inputs must not be silently relabelled as 1.0.0.
            # Consumer locks intentionally continue to bind their reviewed v1.0.0 artifacts.
            import merlin_external
            for module in merlin_external.EXTERNAL_MODULES:
                lock=merlin_external.load_lock(module=module)
                self.assertEqual(lock['receipt']['sdk_version'],version['sdk_version'])
                self.assertEqual(lock['receipt']['api'],version['api'])
            file=root/sdk.VERSION_FILE
            historical_pin='07bdccad8c177a7a9959f91ccfc7d02d48805227a98791b3a17b3529f6a1461a'
            self.assertNotEqual(version['inputs_sha256'],historical_pin)
            self.assertNotEqual(version['version'],'1.0.0')
            stale={**version,'inputs_sha256':historical_pin}
            file.write_bytes(sdk.canonical(stale));head,tree=commit('Stale pin')
            with self.assertRaisesRegex(ValueError,'SDK version input pin drift'):
                sdk.inputs(root,head,tree)

if __name__=='__main__':unittest.main()
