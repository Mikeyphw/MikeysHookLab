"""Inspect actual packaged modern-libxposed APK metadata; fail closed."""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

PREFIX = "META-INF/xposed/"
EXPECTED_PROPS = {
    "minApiVersion": "102",
    "targetApiVersion": "102",
    "staticScope": "false",
    "exceptionMode": "protective",
    "autoHotReload": "false",
}
REGISTRY_MEMBER = "META-INF/hooklab/builtin-registry.json"
REGISTRY_PATH = Path(__file__).resolve().parents[1] / "runtime/src/main/resources" / REGISTRY_MEMBER
CATALOG_MEMBER = "META-INF/hooklab/pack-catalog.json"
CATALOG_PATH = REGISTRY_PATH.with_name("pack-catalog.json")

def reviewed_scope(registry_path=REGISTRY_PATH):
    rows = json.loads(registry_path.read_bytes())["hooks"]
    packages = list(dict.fromkeys(row["package"] for row in rows))
    assert "dev.bikram.obtainx" not in packages and "com.termux" not in packages
    assert packages[:4] == ["br.art.code.meucronogramacapilar", "com.machiav3lli.fdroid", "com.looker.droidify", "com.openai.chatgpt"], "legacy scope drift"
    return packages

EXPECTED_SCOPE = ("\n".join(reviewed_scope()) + "\n").encode("ascii")
ENTRY = "com.mikeyphw.hooklab.hook.HookLabModule"


def verify(apk: Path) -> None:
    with zipfile.ZipFile(apk) as z:
        names = z.namelist()
        assert len(names) == len(set(names)), "Duplicate APK ZIP members"
        assert z.testzip() is None, "APK CRC failure"
        assert z.read(PREFIX + "java_init.list").decode("utf-8").strip() == ENTRY, "Module entry mismatch"
        props = dict(line.split("=", 1) for line in z.read(PREFIX + "module.prop").decode("utf-8").splitlines())
        assert props == EXPECTED_PROPS, "Modern libxposed API102 properties mismatch"
        # Current exact recommended scope; still not static approval.
        # Byte-for-byte comparison rejects extras, duplicates, reordering, CRLF,
        # Unicode tricks, and accidentally scoped ObtainX itself.
        assert names.count(PREFIX + "scope.list") == 1, "Expected one modern scope.list"
        assert z.read(PREFIX + "scope.list") == EXPECTED_SCOPE, "Unexpected recommended scope"
        assert "assets/xposed_init" not in names, "Legacy Xposed entry forbidden"
        assert "classes.dex" in names, "DEX missing"
        assert REGISTRY_MEMBER in names and z.read(REGISTRY_MEMBER) == REGISTRY_PATH.read_bytes(), "Immutable registry missing or changed"
        assert CATALOG_MEMBER in names and z.read(CATALOG_MEMBER) == CATALOG_PATH.read_bytes(), "Immutable pack catalog missing or changed"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 -B scripts/check_apk.py PATH_TO_APK")
    verify(Path(sys.argv[1]))
    print("HOOKLAB_APK_METADATA_PASS")
