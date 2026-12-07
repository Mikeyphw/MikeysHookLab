# UX-M05 HF20 — navigation, M04 latency, and bounded emulator recovery

Base: PR #46 head `a32be2eb9813abb9240d930d10a78c3e2204be78`, tree `0561e2e09dfaaa58607eb60fd9a766f4e6b3a53a`. Hosted run 47747956708, workspace job 146398569462.

- P01/P02: M03 lifecycle navigates by tagged, scrollable, stable controls and independently checks selected tab and content heading; workspace performance uses the same scroll-ready action. Existing M02 framework fixture and M04 About scroll/geometry gates retained. Configuration buttons use the shared readiness adapter. A failed touch is never replayed and yields an enum-only dispatch checkpoint.
- P03: credential dialog initially focuses its form, not the secret input, and suppresses implicit IME opening; explicit input, protected window, credential zeroization and empty-field witness are preserved. M04 destination acquisition combines redundant readiness and frame registration while retaining two stable view observations, the real hardware frame, focus and full measured journey.
- P04: distribution review replacement shows the new dialog before dismissing the preceding one; preserves all confirmation callbacks, stale-state guards, and independently scrollable complete review text. No new action is dispatched on failure.
- P05/P06: bounded exact emulator boot-identity recovery before display restoration and campaign rollback, with installed APK digest verification. Transport interruption invalidates the acquisition even if restoration succeeds; no repeated capture or timing sample, no restart, no state-loss waiver. Original display and private-state readbacks remain mandatory; foreign devices, rebooted guests, exhausted transport and stranded transactions fail closed.
- P07: targeted transport lifecycle, refusal, exact restore, navigation and sanitized diagnostics regressions. Full Android runtime/timing and emulator acceptance remain hosted; these changes do not establish timing compliance before hosted measurement.

Preserve the existing M01/M02/M05 behavior, all timing limits, visual predicates, signing/release policy and manual CI24. Source and hosted qualification remain separate.
