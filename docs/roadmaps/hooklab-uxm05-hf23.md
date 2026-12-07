# UXM05 HF23 — shared frame witness and equivalent timing budgets

Base: published PR 46 `3584c5fe76650486dfa41e0b892842db4b712128`, tree `68acbabd14c04362d87f012290bb590d1313a087`. HF22 CI run 47863022638 attempt 1, calibration job 146791911574. M03 artifact 16081883758, ZIP SHA-256 `ff6cd2575854dd0e0eddc4ff57558d0c981778c3352cefb0b1ca624e4f9fa922`. All 70 progressive rows reconciled; 7 distinct stage/restore pairs; complete M03 functional acquisition. Source receipt is separate from Android/hosted/device/release admission.

| Promise | Implementation | Qualification |
| --- | --- | --- |
| P01 Shared frame witness | `ActivityFrameWitness`, M03 compatibility adapter; scenario or unique resumed owner, same-observation registration, exact post-commit revalidation and cleanup | controlled API execution + hosted pending |
| P02 M02 scope and route | actual scope-label view, named removal dialog, selected workspace and hook-specific Activity/setting; unchanged single dispatch and scope/write assertions | targeted regression + hosted pending |
| P03 Other affected frames | M01 timed destination revalidated at frame registration and callback; workspace selected control and heading bound together; visual frame path shares witness | targeted regression + hosted pending |
| P04 Three successor timing policies | `uxm_timing_policy.m03_journey` and M03 binding use approved operation-specific budgets only | all historical samples and boundary/refusal controls |
| P05 Preservation | frozen baseline cap rederived and checked for every operation; other eight M03 operations and all other module policies remain unchanged | actual frozen verifier, preservation controls |
| P06 Diagnostics | exact 42 added M02 trial-specific phases, bounded readiness enum, existing six phases retained; no private payload | allowlist and invalid-input regression |
| P07 SDK/preflight/attempt audit | pinned emulator-runner installation failed before any instrumented activity; exact attempt names/roster prohibit mixing. No speculative infrastructure or workflow changes. Fresh complete run on this source is required; no admission for failed acquisition | exact workflow contract checks, observed job log |
| P08 Regression/evidence integrity | shared-witness simulated APIs, wrong owner/changed destination/dead observer/no frame, exact bounds and all seven samples, full source qualification | JVM fixture, Python regressions; hosted pending |

## Timing policy (owner approved, provisional hosted full journeys)

| Operation | Frozen cap ms | HF22 median/max ms | HF23 median/max ms |
| --- | ---: | ---: | ---: |
| chatgpt-override-set | 1500 | 2629.085 / 3016.977 | 3200 / 4000 |
| chatgpt-override-inherit | 1550 | 2676.174 / 2813.411 | 3200 / 4000 |
| chatgpt-configuration-conflict-resolution-reload | 1600 | 2238.838 / 2478.152 | 2700 / 3200 |

Overrides previously used an inline spinner, now include management dialog, popup, dismissal and durable draft verification. Conflict reload compares a neutral reference to production readback and review. Seven samples per operation, original values and original cap retained, no sample deletion, subtraction or replay. Policy is provisional, not equivalent predecessor-performance proof or physical latency standard. Other eight M03 policies unchanged. Existing progressive ledger remains diagnostic-only; complete sample, identity, restoration and state binding required before acceptance.

## Frame-path and infrastructure review

M02 HF22 immediate focus assertion at `FrameworkFixtureTest:177` followed text-only readiness. New scope witness retains text/enablement and exact frame binding, with 10s overall readiness deadline. M02 cross-Activity route resolution filters the requested module/hook and refuses ambiguous matches. M01 retains its existing search phases and full interval; the frame observes the same semantic destination. Workspace preserves title, selected tab, enabled button and matching heading. M04/M05 focused-root witnesses have not exhibited this immediate-assertion pattern and remain unchanged, as do NativeBaselineTest screenshot sampling and all frozen probes/assets. Their observations are not newly qualified by this patch. No production UI, app state, fixture transport or CI workflow changes. No new automatic SDK retries; CI attempt names include run ID and attempt, so partial reruns cannot be assumed compatible. The API36-360 failure was an SDK ZIP installation fault before boot; a fresh complete run is preferred to mixed-attempt reuse. Exact hosted acquisition remains fail-closed.

CI24 remains manual; no real framework, device or release acceptance; no local Gradle.
