# HF16 — Hosted UI timing stabilization

Owner-approved successor to the candidate maximum-of-three gate, not a release or physical-device performance certification. Frozen acquisition receipts and original reference caps remain unchanged. All adaptive, visual, functional, authorization, identity, fixture, and restoration assertions remain required. No change to CI24's manual execution policy.

## Evidence and decision

HF15 run 47701813622, source 22c41cced0bdc4b99b26288b75bbc1683e596f1d: M01 artifact SHA-256 `e8a73ab50ded0ccf940a756e562403def0946d0955f766a398b21848f04a9858`; M02 artifact SHA-256 `f50587de1102d8e311d927b1891797e5054bd2d2ebe7b29e3a40935389fd9034`. Cold search took 3647 ms (IME readiness alone 2461 ms); later searches took 469 and 516 ms. Median recreation was 464 ms against 400 ms; median hook detail was 703 ms against 650 ms. These observations motivate provisional emulator scheduling headroom, not a statistical estimate of production tail latency.

| Operation | Original reference (ms) | New median target (ms) | Absolute ceiling (ms) |
| --- | ---: | ---: | ---: |
| Apps opening | 800 | 1000 | 1600 |
| Subsequent search | 1000 | 1000 | 2000 |
| Apps recreation | 400 | 500 | 800 |
| Settings Back | 500 | 600 | 1000 |
| Hook detail | 650 | 800 | 1300 |

For all other M01–M05 candidate operations, median target = 120% of the immutable reference cap rounded upward to 50 ms; every sample must be no more than twice the original cap. Search retains the original 1000 ms median and 2000 ms subsequent-sample ceiling. Its first observed end-to-end search has a separate 6000 ms ceiling, based on observed 3647 ms plus conservative startup headroom. This is not proof of a truly cold system keyboard. No prewarming, retries, time subtraction, sample deletion or automatic acceptance of incomplete captures. M01 runs eight complete journeys (one first search plus seven subsequent searches); all eight observations count for other M01 tasks. M02–M05 use seven samples for each measured operation including process-restoration pairs. Both median and ceiling must pass. Evaluate real hosted results before further recalibration.

## Failure isolation and verification

Each acquisition runs against isolated protected app namespaces on the same guarded disposable emulator. Restore the exact original state on success and failure, compare state inventory, APKs, environment and display, and retain unresolved recovery transactions. Any failed stage prevents campaign acceptance; any unproven restoration also stops later stages. M03/M04/M05 structured failures retain only source-bound allowlisted terminal details, not raw UI output or private data. M03's underlying HF15 exception was not captured; dialog matching and evidence collection are candidate repairs pending emulator confirmation. M04 history dialog cancellation is scoped to the actual displayed dialog button, preserving cancellation/no-write assertions. No claim of hosted or device success before real evidence.
