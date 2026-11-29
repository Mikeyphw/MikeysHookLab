# UX-M00-F05 — Calibration Espresso Keyboard API Compilation Repair

Failed PR #42 head `02e18e225377cabcfab97904b7e01c097f957293`, run `46212040512` attempt 1: Javac rejects the void `Espresso.closeSoftKeyboard()` in the `ViewAction` argument list. Dependency readiness and final qualification then refuse acceptance. Preserve both failed attempts.

F05-P01: call the existing keyboard operation separately after the text replacement, preserving the empty-query/IME/focus predicate, frame commit and measured interval.

F05-P02: add a source regression guarding the Espresso API boundary; retain all existing test cases, three samples per ten actions, native failure capture, approved-design restrictions and hosted gates. No local Gradle. Hosted Android and fresh calibration remain pending until exact successor evidence is available.

F04 and the abandoned Ordenator attempts remain historical, including their immutable payloads and native RUN. The operator-specific v1.82/v1.85 supersession route is retired by explicit user instruction. F05 is a new source-bound Devtool launcher v3.2.1 package, not a replay of F04. Before new mutation, reconcile the original native state and prove there is no active or ambiguous prior execution. Native Devtool owns all validation, commit, delivery and CI. No live native recovery or hosted acceptance is asserted.
