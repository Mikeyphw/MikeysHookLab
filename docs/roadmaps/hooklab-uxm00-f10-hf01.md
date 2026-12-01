# UX-M00-F10-HF01 — Exact tablet viewport convergence and parallel calibration

Uncounted hotfix to UX-M00-F10, PR #45, preimage `5fce26673daf836e7195e244a89295c7372d1cbf`, tree `ad6b250b216040313d1db58bc260ac5f944c5dad`. Preserve F10's 39 workspace specimens, both native/browser passes, 36 legacy performance observations, all existing adaptive cases, CI24 classes/shards and final independent verification. No activation, golden, raster threshold or performance budget approval.

## Failure and critical path

Run 46554645763 attempt 1 (35m26s; visual job 22m58s) failed on neutral:workspace-chatgpt-tablet. Content target 840×1000 dp at density 2. The three observed screen/inset combinations were 1680×2141 with top/bottom 114/48, 1680×2162 with 115/64, and 1680×2179 with 116/64. The final observed height was one pixel short. The exact viewport guard was correct; its correction budget was exhausted. The next calculated size is 1680×2180. Actual success requires a fresh hosted witness. Downstream required aggregate failed because visual failed, not because of another independent defect. All 24 CI24 shards and ten adaptive cases passed.

## Promises

1. Bounded six-correction measured viewport convergence, retaining exact geometry and failure/restoration evidence. No failed-instrumentation retry and no tolerance increase. Replay the recorded inset progression and refuse nonconvergence.
2. Place the tablet first and group identical viewports to reduce reconfigurations without removing specimens. Parallelize workspace acquisition and legacy visual work on isolated hosted runners; use exact same-attempt shared APKs and verify renderer and environment. Preserve standalone acquisition.
3. Require both visual partitions, their exact APK/run/source identities and independent recomputation before publishing the canonical calibration artifact. Refuse incomplete, extra, symlinked or drifted evidence. Retain original part artifacts and final full independent verification.
4. Update prior-tree reuse and signed testing-distribution job roster consumers to admit only the correct complete source-bound partition. Preserve previous supported rosters; enforce bounded pagination and failure refusal.

A reduction in elapsed time is expected from overlap, not guaranteed. Extra runner setup can increase billed runner minutes. No weakening or speculative skipping of required checks. Hosted acquisition, actual time savings and all acceptance gates are pending.
