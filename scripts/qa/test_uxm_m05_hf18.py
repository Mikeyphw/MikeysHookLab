"""Compile the real M05 digest helper against the production checked-exception API."""
import hashlib
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEST = ROOT / 'app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmM05RemainingCandidateTest.java'


class HF18(unittest.TestCase):
    def test_checked_digest_exception_and_real_sha256(self):
        source = TEST.read_text(encoding='utf-8')
        helpers = re.findall(r'(?m)^    private static String digest\(JSONObject state\)[^\n]*$', source)
        self.assertEqual(len(helpers), 1)
        helper = helpers[0]
        # Compile exact source imports and method, not a rewritten signature or a
        # stubbed HookPack. Only JSONObject's string representation is simulated.
        imports = '\n'.join(line for line in source.splitlines() if line.startswith('import ') and line.split('.')[-1] in ('HookPack;', 'StandardCharsets;', 'GeneralSecurityException;'))
        self.assertIn('import com.mikeyphw.hooklab.runtime.pack.HookPack;', imports)
        self.assertIn('import java.nio.charset.StandardCharsets;', imports)
        sdk = sorted((ROOT / 'sdk/src/main/java/com/mikeyphw/hooklab/sdk').glob('*.java'))
        production = ROOT / 'runtime/src/main/java/com/mikeyphw/hooklab/runtime/pack/HookPack.java'
        self.assertTrue(sdk)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            classes = root / 'classes'
            classes.mkdir()
            java = root / 'DigestCheck.java'
            fixture = '{"state":"unchanged"}'
            expected = hashlib.sha256(fixture.encode('utf-8')).hexdigest()
            template = '''%s
public final class DigestCheck {
    private static final class JSONObject {
        public String toString() { return "{\\"state\\":\\"unchanged\\"}"; }
    }
%s
    public static void main(String[] args) throws Exception {
        if (!digest(new JSONObject()).equals("%s")) throw new AssertionError("digest mismatch");
    }
}
'''
            java.write_text(template % (imports, helper, expected), encoding='utf-8')
            subprocess.run(['javac', '--release', '17', '-Xlint:all', '-Werror', '-d', str(classes), *map(str, sdk), str(production), str(java)], check=True, timeout=40)
            subprocess.run(['java', '-cp', str(classes), 'DigestCheck'], check=True, timeout=20)
            # Reproduce HF17 exactly: deleting the throws clause must make javac
            # reject the helper for the same checked exception seen in hosted CI.
            broken = re.sub(r'\s*throws\s+GeneralSecurityException\b', '', helper)
            self.assertNotEqual(broken, helper)
            java.write_text(template % (imports, broken, expected), encoding='utf-8')
            result = subprocess.run(['javac', '-J-Duser.language=en', '-J-Duser.country=US', '--release', '17', '-cp', str(classes), '-d', str(classes), str(java)], check=False, capture_output=True, text=True, timeout=20)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('unreported exception GeneralSecurityException', result.stderr)


if __name__ == '__main__':
    unittest.main()
