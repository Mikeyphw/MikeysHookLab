"""APK ZIP regression checks for the current libxposed scope."""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_apk import (
    CATALOG_MEMBER,
    CATALOG_PATH,
    ENTRY,
    EXPECTED_PROPS,
    EXPECTED_SCOPE,
    PREFIX,
    REGISTRY_MEMBER,
    REGISTRY_PATH,
    verify,
)

DEFAULT_REGISTRY = REGISTRY_PATH.read_bytes()
DEFAULT_CATALOG = CATALOG_PATH.read_bytes()


class ApkScopeContractTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="hooklab-apk-scope-")
        self.addCleanup(self.directory.cleanup)
        self.apk = Path(self.directory.name) / "synthetic.apk"

    def packaged(self, *, scope=EXPECTED_SCOPE, entry=ENTRY, props=None,
                 legacy=False, dex=True, duplicate_scope=False, registry=DEFAULT_REGISTRY, catalog=DEFAULT_CATALOG):
        if props is None:
            props = EXPECTED_PROPS
        with zipfile.ZipFile(self.apk, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr(PREFIX + "java_init.list", entry + "\n")
            z.writestr(PREFIX + "module.prop",
                       "".join(f"{k}={v}\n" for k, v in props.items()))
            if scope is not None:
                z.writestr(PREFIX + "scope.list", scope)
                if duplicate_scope:
                    z.writestr(PREFIX + "scope.list", scope)
            if legacy:
                z.writestr("assets/xposed_init", "old module")
            if registry is not None:
                z.writestr(REGISTRY_MEMBER, registry)
            if catalog is not None:
                z.writestr(CATALOG_MEMBER, catalog)
            if dex:
                z.writestr("classes.dex", "synthetic test")
        return self.apk

    def reject(self, **kwargs):
        with self.assertRaises(AssertionError):
            verify(self.packaged(**kwargs))

    def test_valid_dynamic_scope(self):
        verify(self.packaged())

    def test_missing_scope_refused(self):
        self.reject(scope=None)

    def test_obtainx_injection_refused(self):
        self.reject(scope=EXPECTED_SCOPE + b"dev.bikram.obtainx\n")

    def test_reordered_scope_refused(self):
        self.reject(scope=b"".join(reversed(EXPECTED_SCOPE.splitlines(keepends=True))))

    def test_missing_chatgpt_refused(self):
        self.reject(scope=EXPECTED_SCOPE.replace(b"com.openai.chatgpt\n", b""))

    def test_retired_scope_injection_refused(self):
        self.reject(scope=EXPECTED_SCOPE + b"com.fugo.wowsolitaire\n")

    def test_duplicate_scope_refused(self):
        self.reject(scope=EXPECTED_SCOPE + b"com.looker.droidify\n")

    def test_duplicate_zip_member_refused(self):
        self.reject(duplicate_scope=True)

    def test_crlf_scope_refused(self):
        self.reject(scope=EXPECTED_SCOPE.replace(b"\n", b"\r\n"))

    def test_bom_scope_refused(self):
        self.reject(scope=b"\xef\xbb\xbf" + EXPECTED_SCOPE)

    def test_static_scope_refused(self):
        changed=dict(EXPECTED_PROPS)
        changed["staticScope"]="true"
        self.reject(props=changed)

    def test_old_api_refused(self):
        changed=dict(EXPECTED_PROPS)
        changed["targetApiVersion"]="82"
        self.reject(props=changed)

    def test_legacy_entry_refused(self):
        self.reject(legacy=True)

    def test_wrong_entry_refused(self):
        self.reject(entry="com.example.Untrusted")

    def test_registry_missing_refused(self):
        self.reject(registry=None)

    def test_registry_changed_refused(self):
        self.reject(registry=b"{}")

    def test_catalog_missing_refused(self):
        self.reject(catalog=None)

    def test_catalog_changed_refused(self):
        self.reject(catalog=b"{}")

    def test_missing_dex_refused(self):
        self.reject(dex=False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
