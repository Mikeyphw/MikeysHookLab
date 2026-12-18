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

## SEP02A — versioned compile/test SDK distribution

The SDK distribution version is independent of HookLab APK versions, pack
versions and the integer binary ABI. `sdk/distribution.json` declares
1.0.0 (SDK ABI 1, hook API 102) and pins the exact Java SDK, runtime JVM
qualification fixture and reviewed registry/catalog inputs. A changed input
inventory requires an explicit distribution version review and new pin; an
already published tag cannot be replaced. No SDK, app or runtime production
source or admission rule changes in this phase. UI provider ABI extraction is
part of SEP05, not implicitly granted by this compile/test package.

`scripts/qa/sdk_distribution.py build` requires an exact clean canonical
checkout and JDK 21. Two independent compilations target Java 17; archives
normalize entry order, mode and timestamp. `hooklab-sdk-v1.0.0.zip` contains
`hooklab-sdk.jar` (compile-only), `hooklab-jvm-testkit.jar` (synthetic JVM
tests only), reviewed registry/catalog JSON and a source/file-bound manifest.
Only module-owned classes enter the eventual pack DEX. Neither JAR, the
registry, nor testkit is an installable pack or a source of runtime policy.
The external `sdk-lock.json` independently pins exact version, ABI, hook API,
host commit/tree, input inventory and archive bytes. `verify` and `materialize`
require this reviewed lock; materialization is bounded, verifies the complete
archive, and atomically refuses existing destinations. Do not fetch a lock and
trust it merely because it accompanies a downloaded archive.

The explicit `HookLab SDK distribution` main workflow first verifies a fresh
full manually dispatched exact-main HookLab Android CI run, including every
CI24 shard, independent dependency/shard/summary XML evidence and the final
qualification gate. It tests the real Merlin entrypoint and transaction logic
against the binary SDK/testkit, then rebuilds and verifies the exact SDK. The
protected `hooklab-sdk-release` environment performs a separate recheck/build
before publication. Configure the environment's required owner reviewer before
first use. No APK or module signing key is accessed. Release assets are uploaded
into an exact draft, checked by independent provider readback, and made visible
only after revalidating the main source and qualification evidence. Interrupted
same-identity draft uploads resume; conflicting version, tag, asset, source,
run or attempt refuses. The existing signed module index is untouched.

SEP02B (consumer cutover) depends on the first actual published SDK release.
Review its exact source, archive and lock digest, then commit that lock and the
binary consumer route to MikeysHookLabModules. Until then, the working SEP01
source dependency remains unchanged. The new SDK distribution producer and
binary fixture are locally testable; hosted publication and independent
consumer DEX/ART acceptance are separate. No removal of existing Merlin source
or fallback is authorized before SEP03 acceptance.


### SEP02A-HF03 — adoption foundation and adaptive isolation

The separate native postmerge policy binds the unchanged `HookLab Android CI`
workflow ID 425729236 to its explicit `main` push route. It does not add,
remove, or spoof a required check. Run QRE10 read-only adoption against the
exact clean merged source with authenticated branch-protection and effective
rules readback. Fresh-only shadow gates, a separately reviewed source reuse
policy, the v2 CI24 receiver policy and composite release qualification require
subsequent reviewed enrollment. This prerequisite does not activate reuse or
admit historical SDK qualification. The existing SDK publisher is unchanged.

Manual run 48384411519 failed `api29-compact` during the original `pm path`
preparation check; all 24 JVM jobs were successful but the overall run failed.
The exact failure output did not distinguish an installed APK from a Package
Manager/ADB error. Adaptive jobs now request a fresh no-snapshot, wiped-data
hosted AVD and require two successful empty owner-user package inventory samples
on the same guarded boot, including retained package records. Only explicitly
classified pre-dispatch transport failures may retry read-only preparation.
Unexpected output, preexisting packages, boot/user drift and incomplete readiness
refuse. There is no automatic uninstall, app data clear, acquisition retry or
change to APK digests, UI assertions or aggregate qualification. Hosted emulator
acceptance remains independent of local fixture tests.

### SEP02A-HF03C1 — CI24 capsule input acquisition (review only)

The QRE08 producer requires an actual immutable `linux/amd64` OCI image and
reviewed exact toolchain probes. A hosted readiness receipt alone is not a
portable dependency inventory. `HookLab CI24 capsule input review` is a manual
main-only, read-only Actions workflow that uses the existing authenticated JVM
preparation route, stages the exact verified dependency bytes and measured
JDK/SDK, resolves the base image digest, builds without network, and runs a
real selected JVM case in the native restricted Docker execution shape. It
uploads the image archive, measured input inventory, readiness receipt, probe
bytes and real smoke JUnit ZIP only after successful acquisition. The upload
is a candidate for independent review, not registry publication, enrollment,
CI24 qualification, or SDK release evidence.

The consumer adapter accepts the native explicit case roster, rejects invalid
or missing cases, uses isolated offline Gradle and returns only exact passing
unit XML for Devtool to verify. It refuses ordinary host execution before
Gradle. The projected source lacks Git metadata; this route is JVM-test-only,
not a substitute for source-bound APK/version/signing or release artifacts.
The initial reviewed policy must conservatively bind every build/test input;
any narrower reuse policy needs separately proven impact closure.

Do not activate QRE08 with guessed image or probe digests. Review the acquired
bytes and actual isolation smoke, independently publish an approved immutable
registry image, and bind its exact registry digest, image ID, measured probes
and full source/input closure to a fresh-only native campaign. Native v2
policy enrollment and subsequent reuse activation require prior review.
The legacy full CI24 and SDK publisher remain unchanged until that campaign
and composite qualification policy have independently passed.
