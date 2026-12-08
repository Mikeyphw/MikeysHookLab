# Merlin FieldKit — roadmap

Native HookLab external pack, independent of existing modules. No Tasker integration. No model, APK, or proprietary audio redistribution. Exact target `com.labs.merlinbirdid.app` version code 4030276; version 4.3 base APK requires ABI and density splits on device. New versions are refused until independently audited.

| Batch | Milestone | Scope | State |
|---|---|---|---|
| A | MFK00 | APK evidence, pack identity, catalog, compatibility, migration | A01 implemented; hosted and device pending |
| A | MFK01 | Sound ID+: newly detected species notice | A01 implemented; hosted and device pending |
| A | MFK01 | Session limits, persistence, timestamps, confidence, pinning/highlights and richer notifications | Planned, semantics to verify |
| B | MFK02 | Acoustic analysis | Planned |
| B | MFK03 | Recording/session management | Planned |
| C | MFK04 | Identification filters | Planned |
| C | MFK05 | Observation manager | Planned |
| C | MFK06 | Location profiles | Planned |
| D | MFK07 | Offline/storage tools | Planned |
| D | MFK08 | Photo ID+ | Planned |
| D | MFK09 | Interface customization | Planned |
| E | MFK10 | Native recording controls | Planned |
| E | MFK11 | Privacy and field utilities | Planned |
| F | MFK12 | Performance and compatibility | Planned |
| F | MFK13 | Qualification and publication | Planned |

The evidence in `modules/merlin/evidence/merlin-4030276.json` is static evidence, not a device receipt. Merlin already manages screen-awake flags, so do not replace that behavior. The A01 integration uses the reviewed EXT01 catalogue and direct-source route, with no built-in executable fallback. Initial notice observes the exact live recording render method, establishes a baseline, deduplicates identities per observed session and rate-limits a foreground-only count. It never changes host results, records extra audio, exports data or emits bird identity to logs. It requires an explicitly trusted signed pack, a published selection, framework scope and independent hook opt-in. Unknown version codes, processes, reflective contracts and untrusted pack signatures fail closed. The retained APK digest is static analysis provenance, not a runtime target-APK digest attestation. Existing module selections are preserved; old remote snapshots are retention-only until explicitly republished.

Qualification: source-level tests and signed synthetic fixture checks do not prove real Merlin rendering or lifecycle behavior. Hosted Android compile, DEX generation, ART loading, CI/CI24, real-device acceptance and publication remain independent gates.

### MFK-A01-HF01 — pack qualification boundary

Pure source/test changes in a reviewed external-only runtime pack use source contracts, Android compilation/unit checks, Go signing interoperability and the real signed-DEX functional pack route. Exact additive pack/hook admission also retains CI24 and verifies the existing scope and manifest queries. Unknown paths, shared SDK/runtime changes, UI/configuration providers, removals, policy/workflow changes and existing registration edits conservatively select full qualification. The first classifier rollout itself requires the full gate; hosted ART/manager/device and release acceptance are distinct from local source checks.
