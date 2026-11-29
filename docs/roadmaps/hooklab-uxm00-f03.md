# UX-M00-F03 — Calibration catalog fixture isolation and failure evidence

PR #42 run 46204507441 attempt 1 failed inside realActivityPerformance. The host discarded its exact assertion; the native baseline has a proven persisted By app setting and the calibration test did not isolate it. This repair explicitly isolates the catalog fixture before each timed launch, observes real destination/IME/focus readiness and uses the actual group action. Three samples for each of ten operations still require a committed hardware frame. No timings are fabricated and no thresholds are approved.

The host clears stale failure evidence before each instrumentation method, records only bounded status codes and source-bound whitelisted phase/cause data on failure, and retains completed swatches separately. Strict exact instrumentation terminal and all legacy visual/CI/CI24 gates are unchanged. Fresh hosted acceptance remains pending.
