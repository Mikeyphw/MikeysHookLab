"""Exercise the committed successor layout policy with the real JDK, without Gradle.

The JUnit suite remains a required hosted gate. This local check also catches a
stale width table before an overlay is applied on the owner's host.
"""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JAVA = ROOT / 'app/src/main/java/com/mikeyphw/hooklab/ui'
JUNIT = ROOT / 'app/src/test/java/com/mikeyphw/hooklab/ui/Ui08QualityPolicyTest.java'
EXPECTED = [(320, 320), (360, 360), (600, 600), (759, 759), (760, 530),
            (761, 531), (839, 609), (840, 610), (1024, 794), (1129, 899),
            (1130, 900), (1131, 900), (1920, 900)]


class SuccessorLayoutTests(unittest.TestCase):
    def test_junit_width_oracle_matches_successor_design(self):
        source = JUNIT.read_text(encoding='utf-8')
        table, = re.findall(r'int\[\]\[\] cases=\{(.*?)\};', source, re.DOTALL)
        actual = [(int(w), int(c)) for w, c in re.findall(r'\{(\d+),(\d+)\}', table)]
        self.assertEqual(EXPECTED, actual)

    def test_real_java_policy_and_stale_expectation(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / 'LayoutFixture.java'
            cases = ','.join(f'{{{width},{content}}}' for width, content in EXPECTED)
            fixture.write_text('''import com.mikeyphw.hooklab.ui.Ui08QualityPolicy;
import com.mikeyphw.hooklab.ui.UiLayoutPolicy;
public final class LayoutFixture {
    public static void main(String[] args) {
        int[][] cases={''' + cases + '''};
        for(int[] row:cases) {
            int width=row[0], expected=row[1];
            if(args.length>0 && width==840) expected=752;
            if(Ui08QualityPolicy.contentWidth(width)!=expected)
                throw new AssertionError("content width at " + width);
            if(UiLayoutPolicy.useRail(width)!=(width>=760))
                throw new AssertionError("rail breakpoint at " + width);
            for(float scale:new float[]{1f,1.6f,2f}) {
                if(UiLayoutPolicy.contentWidthDp(width,scale)!=expected)
                    throw new AssertionError("scaled width at " + width);
                if(width>=760 && UiLayoutPolicy.railWidthDp(scale)!=230)
                    throw new AssertionError("rail width at " + width);
            }
        }
    }
}
''', encoding='utf-8')
            compile_result = subprocess.run([
                'javac', '--release', '17', '-Xlint:all', '-Werror', '-d', tmp,
                str(JAVA / 'Ui08QualityPolicy.java'), str(JAVA / 'UiLayoutPolicy.java'),
                str(fixture)], check=False, capture_output=True, text=True, timeout=30)
            self.assertEqual(compile_result.returncode, 0, compile_result.stdout + compile_result.stderr)
            cmd = ['java', '-cp', tmp, 'LayoutFixture']
            negative = subprocess.run(cmd + ['legacy'], check=False, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(negative.returncode, 0)
            self.assertIn('AssertionError: content width at 840', negative.stderr)
            positive = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=30)
            self.assertEqual(positive.returncode, 0, positive.stdout + positive.stderr)
            print('UXM03_LAYOUT_JAVAC_PASS widths=13 font_scales=3 legacy_752=REJECTED')


if __name__ == '__main__':
    unittest.main()
