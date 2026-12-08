# HookLab module repository separation

Target: `Mikeyphw/MikeysHookLabModules`; host authority: `Mikeyphw/MikeysHookLab`.
Start from the exact MFK01A merge (`78ecbd20ef235b486e49ad818d53dc1d792caa0f`,
Git tree `6ed325462110074b01e36bd42fcf167cdc803bad`). Preserve the original
repository history, pack selection, signed index/version history, trusted
publisher identity, configuration and rollback archives. Do not grant new
privileged capabilities or remove fallbacks before migration acceptance.

| Milestone | Scope |
|---|---|
| SEP01 | Reproducible fresh repository seed, exact source provenance, independent CI and Devtool command target. |
| SEP02 | Independently versioned and published SDK and reviewed host compatibility locks. |
| SEP03 | Merlin signed-pack build, hosted ART and manager acceptance; transfer source ownership. |
| SEP04 | ObtainX direct pack source migration and guarded fallback retirement. |
| SEP05 | ChatGPT direct pack source and UI/configuration migration. |
| SEP06 | MCC module/broker separation; privileged confirmation and root authority stay host-owned. |
| SEP07 | Transfer protected signed distribution and preserve historical index/version/revocation continuity. |
| SEP08 | Reviewed signed catalog updates, with Android visibility and LSPosed scope remaining explicit. |
| SEP09 | Remove only verified redundant host module implementations. |
| SEP10 | End-to-end migration, negative controls, device/release/rollback acceptance. |

## SEP01 seed export

From the qualified host checkout run `python3 -B scripts/qa/module_repository_seed.py --out ABSOLUTE_FRESH_PATH`.
It reads exact committed Git objects, not dirty worktree module files. The
fresh output is staged and atomically published without clobbering an existing
path. It includes the Merlin sources/evidence, original JVM fixtures with the
host dependency root redirected, module manifest, source/SDK lock, independent
CI and a Devtool command job. The SDK and host transaction fixture remain a
pinned source dependency, not duplicated production code. Real DEX compilation
uses hosted Android SDK tools; no local Gradle. Outputs are unsigned and not
installable. The initial repo requires authenticated owner creation and
publication; the exporter has no GitHub mutations or signing credentials.
Native required-CI policy must use the observed new workflow ID, not a guessed
ID. CI24, actual signed pack ART, device and release qualification remain
independent. No live registry, distribution, fallback or runtime behavior is
changed by this phase. Merlin remains in HookLab until SEP03 is accepted.
