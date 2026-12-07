# UX-M05-HF05 — full matrix and visual qualification repair

Base: published PR 46 HF04 `de7a56f47a585e786cb854199307a03c90ee3f9b`, tree `3b231b11b12d5b10a3c864ee33e7f3a9ac3af46a`.

Hosted run 47588945298 passed Android compilation, unit tests, lint, priority landscape/compact and CI24 (24 shards and summary). All four predecessor acquisitions passed. Full adaptive 8/10 passed. Repair scope:

- API29 compact (job 145893339879): separate actual MCC activity readiness, review, negative action and idle readback checkpoints. Retain no privileged write and return assertions. Runtime root cause is not conclusively established.
- API36-390 (job 145893339883): use the existing Home Diagnostics shortcut identified by stable resource ID, not retired primary navigation. Keep real background process kill, changed PID and interrupted capture verification.
- Native visual (job 145893890439): source-bound M05 palette schema for redesigned group-detail and MCC; exact theme colors and existing warning resource remain mandatory. No new reference approval or screenshot acceptance; retain historic schema checks.
- Workspace calibration (job 145893890469): eliminate redundant Apps catalog label and icon work and unrelated repository-update rerenders. Preserve search, package availability and invalidation semantics and 800 ms cap. Actual timing acceptance requires hosted measurements.

M02–M05 frozen predecessor data, baseline approval boundaries and CI matrix remain intact. Exact new Android build, adaptive, visual, performance, CI24, device and release acceptance remain separate from local source qualification.
