# HF22 — M03 frame witness and diagnostic acquisition

Base: published PR #46 HF21 `87c5adc1c5e7d10327671847db7e0c5d0a0fd08e`, tree
`ea608df540c7062752d4bfe6449154701cd55d48`; run 47848891411, job 146741018801.
Observed failure M03_MEASURE_1 at UxmM03ConfigurationFixture.m03Frame line 74.
Exact failed predicate and operation not recorded by HF21. Focus restoration is
source-supported, not proven. M01, M02, M04, M05, WORKSPACE_NATIVE and
WORKSPACE_PERFORMANCE captured successfully; all seven continuation states verified.

| Promise | Source implementation | External acceptance |
| --- | --- | --- |
| P01 | M03FrameWitness requires two stable focused hardware root, target and observer observations | Hosted actual frame |
| P02 | Dialog title, exact root and replacement identity; genuine one-touch dispatch | Hosted actual dialog and popup |
| P03 | Register callback in the same main-thread observation and reject stale post-commit witness | Hosted refresh/recreation |
| P04 | Trial and operation phases plus allowlisted frame predicate diagnostics | Hosted exact failure export |
| P05 | Progressive ordered source-bound checkpoint; independently validate every completed prefix; no partial admission | Hosted real acquisition |
| P06 | Component durations for frame, dialog/action, popup, remainder, conserving end-to-end elapsed time | Hosted measurement and equivalence review |
| P07 | Preserve complete canonical draft, service writes, state, process-death, restoration and timing gates | Hosted real instrumentation |
| P08 | Actual Java witness against controlled API fixtures and Python refusal tests | Hosted Android types/runtime |

The progressive record contains no user text, secrets or raw stack messages.
It is cleared before each exact performance instrumentation invocation, written
atomically after each completed sample, and included in the source/APK-bound
candidate evidence only after all 70 ordered samples agree with the full timing
record. Failed acquisition can export a validated prefix in failure.json, but
never a successful binding. Components are `[frame, dialog, popup, remainder]`
(ns). Frame includes observation and commit; dialog includes actual interaction
and readiness, not just application processing; remainder includes all other
work. The full stopwatch is unchanged: no component is subtracted from admission.
Nested journey aggregates include intervening diagnostic checkpoint writes; this
is conservative and must be considered when reviewing fresh hosted timings.

No production changes, frozen predecessor evidence changes, timing limit changes,
CI24 changes, real touch replay, local Gradle or relaxed state assertions.
All previously identified expanded M03 comparisons remain provisional until
actual complete successor evidence exists; a source-only PASS is not runtime
or timing acceptance. The focused witness has a bounded 10-second deadline and
explicit refusal of stale/detached/focusless roots, dead observers and missing
frame callbacks. Scope excludes rewriting passing stages.
