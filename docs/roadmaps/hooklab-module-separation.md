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

## SEP03 — Merlin external source authority

SEP02B was merged at Modules commit `7cf5b3bbca53fc2b0432aedc5207d1ca41bafd15`.
The exact postmerge unsigned candidate (run 50350083977) is independently
reviewed in `config/merlin-external-source.json`: repository ID, commit/tree,
source/evidence member hashes, reviewed SDK lock, candidate artifact identity,
manifest and DEX digest. Modules is now public; no cross-repository token,
private credential, or signing key is needed for source acquisition.

Both hosted pack routes use the same external Merlin builder. It reads only
the reviewed source blobs from the fixed repository, verifies the exact
commit/tree, regular-file roster, Git object hashes and SHA-256, and independently
acquires the public binary SDK against the pinned lock. It executes no external
build scripts. Only external Merlin Java classes are compiled into DEX with
the existing pinned Android SDK and D8; byte-for-byte parity with the reviewed
Modules candidate is mandatory. There is no historical host source fallback.
The separately pinned historical mirror remains for review and legacy fixtures
until SEP09; subsequent reviewed external source revisions need not change it.

The existing host authority signs the ordinary ephemeral-test archives and
qualifies real ART class loading, independent Go/Java verification, isolated
production store trust and import, invalid confirmation and absent-scope
refusals. The native visual route also installs the personal-channel emulator
fixture through the production store and checks the actual Merlin manager
version, with hooks remaining disabled. No real LSPosed target is invoked or
user-controlled signing authority changed. The protected release verifier
requires that the independently retrieved signed and unsigned payloads agree
with the external DEX lock. Existing personal release signing, version
continuity, scope and runtime selection remain host-owned.

Acceptance requires the exact hosted build and manager/ART gates to pass.
The Modules postmerge unsigned receipt is not host ART, device, or
production release acceptance. CI24 remains subject to the existing explicit
manual-full policy; do not report it as passed if deferred.

## SEP04 — ObtainX external source authority and reviewed selection

Modules PR #2 merged at commit `d592b4eb80741d4b08fbf5706dfde86f1361c47f`
(tree `ed7ba0d292dfa77e1b9f8e2bea7c55e346f78bb7`).
The exact successful main push run 50375065600 produced unsigned artifact
17261239495; its archive, receipt, manifest and DEX are bound in
`config/obtainx-external-source.json`. The projected historical sources are
independently pinned; the external implementation is the source authority.
The reviewed binary SDK remains v1.0.0.

Both hosted pack routes rebuild ObtainX from reviewed external Java blobs,
never from its historical host projection. The signed pack verification and
release input identities include the qualified external DEX and source lock.
Merlin uses the existing same mechanism. The external repository's build
scripts and signing authority are not imported into the host.

The two ObtainX hook IDs remain independently selectable after explicit
scope acknowledgement and current review. Pack selection retires the
built-in implementation for that ID; missing or removed selected packs
disable it rather than falling back silently. The other hook retains its
previous mode. Existing built-in selections are not automatically migrated;
publication/restart and user scope remain explicit, and physical removal of
historical implementations remains SEP09. Hosted ART tests exercise the
production selection and refusal paths, and visual instrumentation imports
the signed personal test pack and checks the real manager version without
activating hooks or changing persistent user scope.

Modules CI establishes unsigned build and module fixture qualification, not
host ART, actual LSPosed target execution or production signing acceptance.
Host qualification requires the exact PR's hosted gates; CI24 remains under
the existing explicit manual-full policy.

## SEP07 — Protected distribution relocation

SEP07 may precede SEP05/06: the qualified host pack roster is unchanged and
includes the host-built ChatGPT runtime/UI as well as external Merlin and
ObtainX. Privileged MCC remains host-owned. No claim of source transfer for
either remaining module is made. The host remains the signing and integration
qualification authority. The published destination is now
`Mikeyphw/MikeysHookLabModules` (repository ID 1489065096, main); its release
tags identify the destination commit while signed pack provenance and the
qualification receipt continue to identify the exact host commit/tree/run.

The same protected `hooklab-module-signing` environment and publisher key
are required. In that host environment configure
`HOOKLAB_MODULES_RELEASE_TOKEN`, a fine-grained credential scoped only to
MikeysHookLabModules Contents read/write. The host workflow token is read-only;
the target credential is not passed into compilation/verification children.
The old host publication route is superseded, not run in parallel. SDK
publication stays on the host. An exact fresh main host manual-full
qualification (including all 24 CI24 shards) remains required. No changes to
the signing fingerprint, physical qualification, review or scope policy.

If a legacy signed index exists, verify it using the same public key, carry
forward its highest revision, retained current/rollback signed pack and receipt
bytes, prior version identities and revocations, then sign a strictly newer
index for Modules. Only provider asset locators change for relocated versions.
Keep the legacy releases untouched. Check both repository heads and legacy
distribution inventory before the index is published; module assets are
read back first. Same-identity interrupted uploads resume; a divergent draft,
competing legacy revision or changed key fails closed. If no legacy index
exists, begin revision 1 without fabricating old release evidence.

In the manager, Repository > Source > Use official repository presents the
Modules destination for explicit review and persists the reviewed selection.
An existing selection is preserved until that review; old and new verified
indexes share a one-way continuity check, and an old source cannot install
after the new source is accepted for the same publisher. Testing artifacts
remain hosted by the host repository, independently of the stable source;
host-specific authenticated testing can still be selected explicitly.
Both Go and Java require host workflow identity and unchanged exact host
qualification receipts for Modules distribution. Other repositories retain
their original validation rules.

Acceptance: source and regression tests, real Go/Java signed fixture
relocation and interrupted publication, hosted host build/visual gates and
manual-full CI24; actual protected publication and device install/rollback
remain external checks. The release inventory at development start contained
only host SDK v1.0.0 and no signed module index on either repository.

### SEP07-HF01 — SDK testkit version reconciliation

The SEP07 host distribution index verifier is part of the SDK JVM testkit
source inventory. Hosted run 50395065962 correctly refused the unmodified
v1.0.0 fingerprint. Bump the distribution to v1.0.1 with the reviewed exact
input digest; the compile-time SDK sources, API 102 and SDK ABI 1 remain
unchanged. Existing published v1.0.0 archive and Merlin/ObtainX source/D8
locks remain immutable and valid. New SDK publication uses the existing
protected SDK workflow only after full exact-main CI24 qualification; no
automatic release or consumer repin is implied. The SDK test fixture now
derives archive name and conflict tag from the actual version contract,
and the fast regression exercises actual producer source admission and
stale-pin refusal without a Java toolchain.

## SEP08 — Signed catalog review and explicit host boundaries

The selected, user-reviewed repository is now the shared source of the
Repository and Modules update projections; existing legacy selection is
preserved. Both reads enforce SEP07 one-way publisher continuity even when
offline. No cache is treated as install authorization. A signed index from
the Modules repository uses the same pinned publisher and host qualification
contract as before; the signed format and release authority are unchanged.

Version history presents the exact repository, publisher, revision, catalog
digest, archive digest, provenance, revocation, signed hook IDs, target
packages and version bounds. Advertised modules outside the host catalog are
discoverable for review, but not installable. Changed/unsupported host target
rosters are visibly identified, not silently added to the host registry.
Known targets are compared to the independently reviewed APK policy and
PackageManager observations. Unknown/hidden packages are not assumed
installed or approved. Revoked local archives are identified for explicit
operator review; no signed metadata can silently activate, roll back, remove,
or reconfigure an installed pack.

Stable install confirmation identifies the exact catalog and target roster
for the batch. It obtains a fresh signature-verified index again, then
serializes the local transaction with a rechecked cache identity and freshness.
A changed revision, revoked candidate, changed host version, moved source,
ended review or changed store digest refuses the transaction. Scope and
publication remain separate existing explicit operations. The host's Android
visibility declarations and LSPosed scope roster are unchanged. A future
target outside that reviewed roster requires a reviewed host APK update; a
valid publisher signature alone must not expand host capabilities.

The JVM testkit inventory changes, so SDK distribution 1.0.2 pins the exact
new inputs without changing SDK ABI 1 or API 102. Prior binary SDK locks and
published artifacts are immutable; a new SDK release requires its ordinary
protected full CI24 publication route.

Acceptance includes real Java RSA verification, repository/cache continuity,
expired and superseded review refusal, revoked/unknown target controls, and
exact host manifest/scope parity. Hosted Android compile, visual and
integration gates and actual protected publication/device acceptance are
separate evidence. CI24 remains explicit manual-full.

## SEP05A — independently consumable manager UI ABI

The ChatGPT migration requires the manager-side `ModuleUiProvider` ABI in
addition to the Java runtime SDK. SDK distribution 1.1.0 adds the exact
host interface as the bounded, checksummed `ui-api/ModuleUiProvider.java`
archive member. Its source path and bytes are included in the independently
reviewed SDK input inventory. Retain its historical fully qualified class
name, method descriptors and default methods; the host APK remains the
sole runtime implementation of that interface.

The UI ABI uses Android platform types. Compile the exported interface
against the same pinned Android SDK and the verified SDK JAR in the
consumer, then compile the module-owned provider against those compile-only
inputs. Neither the interface classes, SDK/testkit nor Android platform
classes may enter the UI DEX. This avoids fabricated Android stubs in the
SDK release and preserves reproducible Java-only SDK publication. The
revised verifier supports historical v1.0.x archives with their original
strict inventory, and requires the UI ABI member for v1.1.0 and later.
SDK ABI 1 and hook API 102 are unchanged.

Publish SDK 1.1.0 only after a successful exact-main manual full CI24 run
and the existing protected SDK release workflow. The independently reviewed
immutable SDK lock and actual release bytes are a prerequisite to external
ChatGPT runtime/UI DEX qualification and SHA-bound host source cutover.
Until then the currently supported host projection and UI remain active;
this prerequisite does not claim SEP05 source transfer or hosted/device
qualification. Configuration schema 2 and all operator review, consent,
scope and Termux execution boundaries remain unchanged.

## SEP05 — external ChatGPT runtime and manager UI source

The independent Modules source at commit
`23675d32e5350cf3bd15e6459b1bdde5ee1524ca` (tree
`4c6bb6cfb0fa52afc53b1281e958dfba92ca51ac`) passed both its PR and
postmerge hosted builds with SDK 1.1.0. The host binds the reviewed
postmerge run 50680677383, attempt 1, artifact 17388187325, and verifies
the exact source inventory, immutable SDK, runtime DEX, UI DEX and
UI resources in `config/chatgpt-external-source.json`.

The hosted signing pipeline now obtains ChatGPT runtime and UI inputs
from that reviewed external source only. Historical host runtime and
UI sources remain checked compatibility mirrors, not pack build
fallbacks. The existing built-in runtime remains selectable under the
existing per-hook policy; configuration schema 2, host signing,
profile review, scope and Termux consent remain host-owned. The SDK
and manager UI ABI are compile-only dependencies and never enter the
module DEX. A mismatched SDK, source, runtime/UI DEX or resource refuses
the pack build or release verification.

Acceptance requires host signed pack, Java/Go verification, real ART
and manager UI tests, in addition to the already observed independent
Modules build. Device acceptance and production signing/publication
remain distinct from source cutover.

SEP05-HF01: the published host candidate's native signed-pack acquisition
failed with a public Modules API HTTP 403 before DEX generation. Use one
repository identity request per hosted build (read-only workflow token scoped
to that request; one credential-free identity retry only on access denial),
followed by isolated HTTPS Git object fetches at the locked
commits. Verify exact commit and tree, regular-file inventory, blob object
hashes and reviewed SHA-256 digests as before. No remote checkout, remote build
script, compiler credential inheritance, moving-branch fallback or changed
qualified DEX digest is permitted. The timing and final qualification gates
still require successful native evidence.

## SEP06 — MCC target presentation and host broker

MCC remains a host-linked integration, not a remotely installable pack.
The independently reviewed module owns only the presentation and positioning
of the existing manual button. The host owns scope and opt-in, lifecycle
hook registration, the fixed navigation broker, visible confirmation,
single-flight operation state and all storage/root authority. The module
receives a parameterless navigation callback and cannot submit privileged
operation parameters through that boundary. No legacy VIP, automatic refill
or banner integration is enabled.

The exact presentation source projection is verified before host compilation
and against the independent repository's locked commit/tree and Git blobs in
hosted source and stable release checks. The independent source is compiled
against Android SDK 37.0, not packaged as an installable MCC DEX. Source-only
projection verification is distinct from the hosted exact remote identity
check. No independent build script is executed in the host.

Independent Modules PR #4 passed run 50695970452 and merged at
`07d4c949e056ad54bc681b0930ef47e35338e0f1` (tree
`5cd3cc2d32a0eee191429862868b80f7c6147ae0`). The exact merged source
passed postmerge run 50696375289 and its reviewed Git source bytes match
the host's pinned projection. Hosted host Android, manual confirmation/refusal
instrumentation and physical-device acceptance remain distinct qualification
requirements.
