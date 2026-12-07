# UX-M05 HF19 — deterministic transitions after HF18

Base `5b99303ab2706edc5a58c44488c7148e068da3fc`, tree `e443b5e27fd9d29837169742a5ce83be5bb3e17a`, CI run 47740932116, workspace job 146376425520.

HF18 Android compilation, all seven adaptive configurations, M01/M02/M05 acquisition and timing, native workspace imagery and the separate native visual gate passed. M03 failed at USE_LATEST, M04 at VERSION_HISTORY_CANCEL, legacy workspace at WORKSPACE_3_CHATGPT_LOGS_READY. All seven restoration checks passed. Missing roster and downstream aggregate refusals were consequences, not independent defects.

| Promise | Implementation | Hosted acceptance |
| --- | --- | --- |
| P01 | Shared two-observation dialog action readiness (same control, window and visible rectangle; 90% visibility; one Espresso click; no retry after dispatch). | Pending |
| P02 | Conflict reload, use latest, cancel and confirm require the intended dialog titles; review bodies remain complete and scrollable. Existing readback and revision guards retained. | Pending |
| P03 | Long distribution review text bounded independently of native buttons; stable actionable cancellation, no state change or bypass. | Pending |
| P04 | Workspace tabs selected via existing semantic tags; destination binds actual selected tab, tagged heading, title, focused hardware root and committed frame. | Pending |
| P05 | Fixed operation/condition enum diagnostics with exact test/source/phase binding, no raw UI text. Legacy evidence remains valid. | Pending |
| P06 | JVM positive/negative readiness and layout tests, sanitized transport negatives and source integration checks. | Pending hosted instrumentation |

All timing limits, visual assertions, production confirmation callbacks, state preservation, manual CI24 and release/device qualification remain unchanged. Exact runtime predicates for the prior failures were not exported; the repairs are source-supported hypotheses until hosted execution verifies them. No Android/Gradle execution locally.
