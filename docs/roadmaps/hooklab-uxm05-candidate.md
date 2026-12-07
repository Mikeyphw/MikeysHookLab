# UX-M05 remaining native surfaces — candidate review

Source-bound predecessor: `77e8cc7e81b24f466ce080a7fa9d490c13b3b03c`.
Acquisition run 47472328761 attempt 2; archive SHA-256 `e83e663ec6afcc275891570891c7f1d29af69c7522b81b03435724dc33e11a42`.
The exact 23-operation / 69-sample baseline is frozen; the candidate comparison independently recomputes every cap. No native visual, reference-extension, physical or release approval is claimed. The 16 proposals remain PENDING_REVIEW.

## Candidate route mapping

| Extension | Existing real entrypoint | Intended behavior / proposed states |
|---|---|---|
| diagnostic-timeline | `diagnosticsTimelinePage` | Timeline/Health/Capture tabs; Import-only notice; Import, Filters, Copy, Export action group; Bounded event rows and pagination; states: empty, populated, filtered, retention-count, unknown-clock |
| diagnostic-health | `hookHealthPanel` | Framework/evidence separation notice; Global unattributed counts; Stable hook rows; Report with setup, evidence, capture, redacted copy/export; states: disconnected, unknown, reported-error, safety-review |
| diagnostic-capture | `capturePage` | Capture explanation; Target and source selection; Session state and elapsed time; Explicit import, markers, stop/cancel, summary/export; states: idle, active, interrupted, expired, stopped, cancelled |
| diagnostic-event-report | `eventReport` | Event code and source qualifier; Redacted provenance; Stable event identity; Copy and export review; states: available, stale, preview, cancelled |
| diagnostic-filter-import-export | `showDiagnosticFilters` | Scrollable filter sheet; Search, package, hook, group, source, severity and time fields; Apply, clear, cancel; Three import sources; redaction preview before export; states: empty, keyboard, invalid-time, picker-pending, cancelled, redaction-review |
| scope-permissions | `scopePage` | Framework access summary; Per-package scope state and actions; Explicit request/removal review; Setup help and restart guidance; states: disconnected, unknown, pending, approved, needs-approval, denied |
| MCC | `onCreate` | Manual-only heading and warning; Inspect, root-platform review, write-to-9 review; Live operation status; Cancel or explicit confirmation; states: idle, confirm, pending, result, failure |
| Termux-bridge | `onCreate` | Settings or authenticated review header; Interpreter and working directory; Direct opt-in warning only in settings; Permission readiness and explicit command review; No source restoration or implicit dispatch; states: settings, unavailable, permission-denied, authenticated-preview, confirm, receipt, stale |
| privacy | `privacyPage` | Collection and retention; Redacted copy/export; Framework logs distinction; Diagnostics link; states: information |
| help | `helpPage` | Setup and scope guidance; Hooks, MCC and Diagnostics links; Privacy and explicit scope link; states: information, return-origin |
| about | `aboutPage` | Installed version and signer; Repository and source identity; Framework compatibility; Privacy, help and diagnostics; states: verified-identity, unknown-identity, disconnected |
| recovery | `confirmDistribution` | Installed archive and selected version; Publisher/signature and history; Review of safe mode, selection, publication and rollback; Explicit confirmation and stale-state rejection; states: empty, review, cancelled, busy, stale-review, failure |
| dynamic-theme | `settings` | Appearance section; Theme row and Material You setting; Platform availability and AMOLED exclusion; states: supported, unsupported, disabled-in-amoled |
| amoled | `settings` | Theme chooser; Dedicated black palette; Dynamic colors disabled; Same routes and action bounds; states: selected, cancelled |
| large-font | `heading` | Wrapped headings and rows; Stack actions without clipping; Scroll reachable controls; Preserve identity and focus; states: font-1.0, font-1.6, font-2.0 |
| keyboard | `filterInput` | Labeled fields and live editing; IME-safe content and action placement; Retained focus and explicit apply/cancel; states: ime-visible, ime-dismissed, focus-restored |

## Performance caps (prospective, milliseconds)

| Operation | Maximum |
|---|---:|
| about-open | 550 |
| capture-open | 600 |
| capture-target-review | 750 |
| event-copy-review | 900 |
| event-export-review | 750 |
| event-open | 550 |
| filter-apply | 700 |
| filter-clear | 700 |
| filter-edit | 700 |
| filter-open | 1300 |
| health-open | 650 |
| help-open | 550 |
| import-review | 1650 |
| mcc-open | 1150 |
| mcc-write-review | 600 |
| privacy-open | 500 |
| recovery-open | 800 |
| safe-mode-review | 650 |
| scope-open | 600 |
| settings-open | 700 |
| termux-settings-open | 800 |
| theme-review | 1650 |
| timeline-open | 750 |

## Evidence and limits

- UX-M05-P01: retain native shell and existing review routes; shared remaining-surface UI, adaptive MCC/Termux/recovery content, diagnostic rows, headings and operation labels.
- UX-M05-P02: existing 48 dp policy and all ten matrix cases retained; actual candidate measurements and wider reference/native review are hosted/external. No landscape exemption or changed threshold.
- UX-M05-P03: retained diagnostic row identity, immutable health selection, capture elapsed status and pending import controls; existing authority, cancellation and worker paths preserved.
- Acquisition proof compares the historical acquisition commit, not the successor implementation. Prior M04 workflow patch is checked against its exact published commit. The new M05 workflow patch is independently compared against the immediate predecessor. Root-confirmation source guard checks the new dialog helper and exact positive-only authority.
- Eight operations remain unmeasured: actual-framework-scope-write, actual-root-inspection-or-write, authenticated-termux-preview-dispatch, external-saf-picker-and-document-io, actual-publication-restart-safe-mode, active-capture-lifecycle, dynamic-amoled-theme-transitions, large-font-adaptive-variants. No cap or approval invented for them.
- Preserve original reference HTML and token bytes. This review is an engineering mapping, not an independently approved extension or golden.

## Acceptance

Hosted timing instrumentation, Android build/unit/lint, actual UI journeys, independent reference review, final cumulative adaptive/visual gates and physical/release qualification remain separate.
