# UX-M05 HF24 — standalone Settings verifier dependency closure

Run 47877268074, attempt 1, source 30ce124f7f6075d1a3e44e2b301bfad63e01999d:
all seven acquisitions and all five individual timing verifiers passed. The
Settings comparison job failed before comparison with `ModuleNotFoundError:
No module named 'PIL'`. Its Python 3.12 job did not install the visual review
module's transitive dependencies, although the other calibration jobs did.

- P01: Install the same Pillow 11.3.0 and NumPy 2.3.5 pins as the calibration aggregate.
- P02: Fail closed before downloading evidence if versions or real imports are unavailable.
- P03: Test standalone step ordering, exact pins, missing dependencies and version rejection.
- P04: Inspect other isolated job dependency boundaries; preserve the existing read-only
  stdlib evidence review and predecessor derivations. Do not add unrelated installs.
- P05: Preserve the exact comparison command, source/attempt binding, all timing thresholds,
  frozen evidence, runtime source, output receipt and required aggregation gates.

Historical HF23 artifact replay is diagnostic, never fresh HF24 hosted acceptance.
