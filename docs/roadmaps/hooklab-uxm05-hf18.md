# UX-M05 HF18 — checked-exception compilation repair

Base: `6e3bd11a8643661ec2480e83097f6e40d477fd21`, tree `e7cebc7c638f455a7451edf3ad6b8d58f29d2cdd`, hosted run 47736665904.

| Promise | Implementation | Hosted acceptance |
| --- | --- | --- |
| HF18-P01 | Restore the checked `GeneralSecurityException` contract of the M05 instrumentation digest helper. Existing callers already propagate `Exception`. | Pending |
| HF18-P02 | Compile the exact helper against production `HookPack` and SDK with javac; check SHA-256 output and reject the historical omitted-throws mutation. This is a focused JVM regression, not Android instrumentation compilation. | Pending |
| HF18-P03 | Preserve HF17 timing, Binder, dialog, state, adaptive/visual and manual CI24 policy. No workflow or production code changes. | Pending |

The targeted qualification refusal in run 47736665904 is downstream of the Android compilation failure, not an independent adaptive runtime result. HF17 runtime acceptance must be reacquired on the new exact head. Physical-device and release acceptance remain separate.
