# Column Canary evidence log

## Understand

- **Codex capability.** Workspace inspection with PowerShell, `rg`, and Git, followed by drafting the problem brief and synthetic examples.
- **Actual model.** Pending your confirmation. The exact model identifier was unavailable in this chat.
- **Reasoning effort.** Pending your confirmation. The active reasoning setting was unavailable in this chat.
- **Your decisions.** Scope v1 to one shipment at a time with synthetic public fixtures. Require operator approval for the evidence-backed suggestion of 120 units, leave genuine short shipments unresolved, and make both cases available as built-in judge samples.
- **Decision for real-world validation.** Confirm whether shipment identity, carton size, and count independence can be verified from the operator’s sources, and what the operator needs to review before approving a correction.
- **Observed result.** The starting workspace was empty, and Git reported that it was outside a repository. The brief captures the workflow, the schema-only failure mode, the assumptions, and draft rows for all three synthetic scenarios. [Problem brief and draft scenarios](PROBLEM_BRIEF.md)

## Plan

- **Codex capability.** Read the Understand artifacts and translated the workflow into an ordered decision table, Flask flow, acceptance matrix and contributor instructions. [Specification](SPEC.md) · [Contributor instructions](AGENTS.md)
- **Actual model.** `gpt-6.2-astra`.
- **Actual reasoning effort.** Pending your confirmation. High effort is useful for checking rule precedence and authorization across approval and export. Lower effort is sufficient for routine scaffolding once those contracts are fixed.
- **Your decisions.** Require independent evidence and explicit conversion approval. Reject malformed inputs and duplicate SKUs, allow a zero receiving count, and gate export on every supplier row.
- **Planning choices for review.** Treat either missing reference as unresolved even when the count equals qty. Use a 4 MiB total request limit, session-owned SQLite shipments, and normalized output headed `sku,normalized_units`. [Decision rules and flow](SPEC.md#reconciliation-and-approval)
- **Stage result.** The plan defines expected outputs for both one-click demos, acceptance cases, a schema-only comparison and a four-step implementation sequence. Execution evidence belongs to the later build and test stages. [Acceptance cases](SPEC.md#acceptance-cases) · [Benchmark](SPEC.md#schema-only-benchmark)

## Build

- **Codex capability.** Implemented the Python and Flask flow, exercised the real form routes against a local HTTP server, and ran pytest for reconciliation, CSV validation, and session isolation.
- **Actual model.** `gpt-6.2-sol`.
- **Actual reasoning effort.** Pending your confirmation. The active effort setting was unavailable.
- **Your decisions.** Use one review screen with per-SKU evidence. Require explicit approval for supported conversions and keep unresolved shipments out of the export.
- **Implementation choices.** Put both one-click demo buttons on the upload and review screens. Store parsed shipments and approvals in a private SQLite database. The development server keeps an ephemeral session signing key unless `COLUMN_CANARY_SECRET_KEY` is set.
- **Files changed.** Added the Flask app, pure reconciliation, and CSV parser. [app.py](app.py) · [reconciliation.py](reconciliation.py) · [shipment_csv.py](shipment_csv.py)
- **Files changed.** Added Jinja templates, plain CSS, three synthetic CSV trios, Python dependency and ignore files, and a pytest smoke suite. [Templates](templates/) · [Styles](static/style.css) · [Samples](samples/) · [Requirements](requirements.txt) · [Ignore rules](.gitignore) · [Smoke tests](tests/test_build.py)
- **Observed carton switch.** Starting at the upload page, the sample button redirected to review. CANARY-001 showed 10 reported, 12 units per carton, and 120 independently counted. Export returned HTTP 409 before approval. Approving 120 units changed the status to Conversion approved, and export returned HTTP 200 with `sku,normalized_units` and `CANARY-001,120`. [Sample](samples/carton-switch/) · [Review template](templates/review.html)
- **Observed short shipment.** Switching samples from review showed 10 reported, 12 units per carton, and 96 independently counted. The row displayed Manual review needed, offered no approval action, and direct export returned HTTP 409. [Sample](samples/short-shipment/)
- **Observed upload and checks.** The clean multipart upload matched immediately. An oversized multipart upload returned HTTP 413 and preserved the existing review. `python -m pytest -q` passed 12 checks. The local smoke check exercised rendered forms over HTTP. Browser rendering and the schema-only benchmark were outside this check. [Clean sample](samples/clean/) · [Smoke tests](tests/test_build.py)

## Test

- **Codex capability.** Expanded pytest coverage, exercised Flask upload and review routes, and compared the app’s pure reconciliation rules with a standalone header-and-type baseline. [Tests](tests/test_build.py) · [Benchmark and labels](benchmark.py)
- **Actual model.** `gpt-6.2-sol`.
- **Actual reasoning effort.** Pending your confirmation. The active effort setting was unavailable.
- **Your decisions.** Measure discrepancies and incorrect conversion suggestions against independently authored labels. Require the carton-switch demo to export 120 units only after approval and keep the short shipment unresolved.
- **Commands and results.** `python -m pytest -q` first passed 34 checks. After strengthening demo and stale-form assertions and adding manual-upload parity, the same command passed **36 checks in 2.54 s**. It verified malformed input, duplicate SKUs in every role, zero counts, missing references, invalid approvals, session isolation, export order, and both demo outcomes. `python benchmark.py` ran the 10 labeled cases below. No implementation failures were observed in the pytest runs. [Tests](tests/test_build.py) · [Benchmark](benchmark.py)

### Synthetic benchmark

Each case is one shipment with one supplier SKU. The expected outcomes were assigned from the scenario facts before scoring either method. The three bundled shipment trios and the pack-size-one, missing-catalog, and zero-received scenarios were used during Build. The partial-carton clean case and second carton switch are new. The overdelivery uses the same numbers as the flagship demo with a different shipment history. The malformed control changes the supplier quantity to `ten`.

| Case | Expected | Schema-only | Column Canary | Column Canary export |
| --- | --- | --- | --- | --- |
| Clean fixture | Clean | Pass | Matched | Ready |
| Carton-switch demo | Convert to 120 | Pass | Suggested 120 | After approval |
| Short-shipment demo | Manual review | Pass | Unresolved | Blocked |
| Pack size one | Clean | Pass | Matched | Ready |
| Missing catalog | Manual review | Pass | Unresolved | Blocked |
| Nothing received | Manual review | Pass | Unresolved | Blocked |
| Clean partial carton | Clean | Pass | Matched | Ready |
| Second carton switch | Convert to 24 | Pass | Suggested 24 | After approval |
| Overdelivery matching carton product | Manual review | Pass | Suggested 120 | After approval |
| Malformed quantity control | Reject | Fail | Rejected | Blocked |

The semantic metrics cover nine well-formed shipments, comprising six discrepancies and three clean cases. A miss is an unflagged discrepancy. A false alarm is a flag on a clean case. Incorrect suggestions include any proposed conversion on a manual-review case and any wrong quantity on a supported case. Both methods rejected the malformed control, which was scored separately.

| Method | Missed discrepancies (of 6) | False alarms (of 3) | Supported conversions correctly suggested (of 2) | Incorrect suggestions |
| --- | ---: | ---: | ---: | ---: |
| Schema-only | 6 | 0 | 0 | 0 |
| Column Canary | 0 | 0 | 2 | 1 |

The incorrect suggestion occurred when 10 units were ordered and 120 units arrived, a true overdelivery. Its input values also satisfy the specified carton heuristic. Both supported conversions had the correct quantity. The overdelivery exposes a limitation of the specified rule with these inputs. The approval step still requires an operator decision. The synthetic benchmark measures these cases only. [Source and scenario labels](benchmark.py) · [Decision rules](SPEC.md#reconciliation-and-approval)

## Review

- **Capability and metadata.** Reviewed the parser, reconciliation rules, Flask transactions and templates against SPEC.md before editing. Used pytest, the labeled benchmark and keyboard-only navigation in headless Edge. Actual model was `gpt-6.2-astra`. Actual reasoning effort is pending your confirmation. [Specification](SPEC.md)
- **Quantity finding and decision.** The carton switch and a genuine overdelivery both supplied 10, 12 and 120. Either can yield a suggestion of 120 and, if approved, the same CSV. Retained the owner's explicit approval rule and made its evidence requirement visible at the button. The operator is asked to confirm that the supplier reported cartons and to leave the row pending when uncertain. The button also references that instruction through its accessible description. A mistaken approval can still export a semantically incorrect quantity. [Benchmark cases](benchmark.py) · [Review screen](templates/review.html)
- **Recovery findings and fixes.** A malformed first data record could point the operator to header record 1. The parser now identifies record 2. Selecting Current review in an empty session previously returned silently to the upload page. It now explains how to start. For confirmed shortages the screen now directs operators to keep the discrepancy open, and for missing references it asks for the missing SKU record. It also states that opening a sample replaces the active shipment and approvals. [Parser](shipment_csv.py) · [Routes](app.py) · [Upload page](templates/index.html) · [Review screen](templates/review.html)
- **Approval, export and isolation.** The routes recompute decisions from the session-owned shipment. Export checks every row against the stored approvals. Extended the two-client test to verify that a foreign export returns 409 and that replacing the second client's shipment with an upload leaves the first client's approved export intact. Stale forms, mixed unresolved shipments, duplicate SKUs and client-supplied quantities are covered by the suite. [Routes](app.py) · [Export rule](reconciliation.py) · [Tests](tests/test_build.py)
- **Keyboard observation.** Before and after the changes, Tab and Enter reached the carton demo, row approval, enabled export and short-shipment demo. The downloaded CSV contained `CANARY-001,120`. The shortage displayed manual review guidance with export disabled. The upload link returned to the file form. The final browser run also checked the approval button's linked instruction. [Review controls](templates/review.html) · [Focus styling](static/style.css)
- **Verification.** Before the fixes, `python -m pytest -q -k 'review_guidance or invalid_upload_keeps_current_review' --tb=line` reproduced two failures. After the fixes, `python -m pytest -q -k 'review_guidance or invalid_upload_keeps_current_review or demo or export'` passed 25 tests. The full `python -m pytest -q` passed all 37 in 2.59 s. `python benchmark.py` continued to report six discrepancies flagged, zero clean-row false alarms, two correct conversions and one incorrect suggestion on the overdelivery case. [Regression tests](tests/test_build.py) · [Benchmark](benchmark.py)
## Document

- **Capability and metadata.** Wrote and checked a first-run judge guide against the Flask app, fixtures, tests, and measured benchmark output. Actual model was `gpt-6.2-sol`. Actual reasoning effort is pending your confirmation. [Judge guide](README.md)
- **Your decision.** Lead the walkthrough with the 10-versus-120 discrepancy, then show the approved export and the unresolved shortage. [Walkthrough](README.md#judge-walkthrough) · [Demo inputs](samples/)
- **Command verification.** `python -m pip install -r requirements.txt pytest` exited successfully with Flask 3.0.3 and pytest 8.4.2 already installed under Python 3.10.1. `python -m flask --app app run` started the app at port 5000. `python -m pytest -q` passed 37 tests in 2.60 s. `python benchmark.py` reproduced the 10-case table and the incorrect overdelivery suggestion. [Dependencies](requirements.txt) · [App](app.py) · [Tests](tests/test_build.py) · [Benchmark](benchmark.py)

## Ship

- **Capability and metadata.** Packaged v0.1.0 as a local source ZIP and tested a fresh extraction with the README. Actual model was `gpt-6.2-sol`. Actual reasoning effort is pending your confirmation. [Release ZIP](https://github.com/Karanaldo-07/Column-Canary/releases/download/v0.1.0/column-canary-0.1.0.zip) · [Quick start](README.md#quick-start)
- **Release decision.** Prepared one platform-neutral source ZIP with PowerShell and macOS/Linux commands for your chosen GitHub repository after CI. Windows PowerShell was tested directly. The fresh extracted source served as the clean-copy check because the workspace has no Git repository.
- **Setup and startup.** In the extracted copy, `python -m venv .venv` created an isolated environment and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest` installed Flask 3.1.3 and pytest 9.2.0. `.\.venv\Scripts\python.exe -m flask --app app run` started at port 5000. The HTTP smoke run used the same Flask command with `--port 5093`. The POSIX startup command is `./.venv/bin/python -m flask --app app run`. [Dependencies](requirements.txt) · [App](app.py)
- **Observed smoke test.** The carton-switch demo displayed 10 reported, 12 per carton and 120 counted. Export returned 409 before approval and returned the CSV row `CANARY-001,120` after approval. The short-shipment demo displayed 96 counted, stayed unresolved, showed a disabled export control and returned 409 on a direct export request. [Samples](samples/) · [Review screen](templates/review.html)
- **Clean-copy benchmark and suite.** `.\.venv\Scripts\python.exe -m pytest -q` passed all 37 tests in 2.63 s. `.\.venv\Scripts\python.exe benchmark.py` reproduced all 10 cases. The baseline missed six discrepancies and Column Canary missed zero. Both had zero clean-row false alarms. Column Canary correctly suggested both supported conversions and incorrectly suggested a conversion for the overdelivery case. [Tests](tests/test_build.py) · [Benchmark](benchmark.py)

## Automate

- **Capability and metadata.** Authored and parsed the GitHub Actions workflow, added benchmark contract tests, simulated a regression in memory, and verified the extracted release. Actual model was `gpt-6.2-sol`. Actual reasoning effort is pending your confirmation. [Workflow](.github/workflows/ci.yml) · [Regression tests](tests/test_benchmark.py)
- **Your decision.** Run the suite on pushes and pull requests and require the seeded shortage to stay unresolved with export blocked. The workflow posts the case table to the run summary and uploads `column-canary-benchmark`, even when pytest fails after dependency installation. The independently labeled overdelivery limitation remains visible in the report. [Workflow](.github/workflows/ci.yml) · [Local benchmark report](evidence/benchmark-report.md)
- **Observed local commands.** `python -m pip install -r requirements.txt pytest` exited successfully. `python -m pytest -q` passed 41 tests in 2.66 s. `python benchmark.py` reproduced all 10 cases, with six baseline misses, zero Column Canary misses, zero clean-row false alarms and one incorrect overdelivery suggestion. A targeted pytest run with an in-memory simulated suggestion of 96 units for the seeded shortage failed as expected. [Report](evidence/benchmark-report.md) · [Benchmark](benchmark.py)
- **Final release check.** Rebuilt v0.1.0 to include the workflow and regression tests. A fresh Windows extraction used the isolated environment created during Ship and passed 41 tests in 2.25 s. The benchmark reproduced all 10 cases. Over local HTTP, the carton switch exported `CANARY-001,120` only after approval, and the shortage stayed unresolved and returned 409 on attempted export. [Release ZIP](https://github.com/Karanaldo-07/Column-Canary/releases/download/v0.1.0/column-canary-0.1.0.zip) · [Quick start](README.md#quick-start)

### Submission readiness

| Item | Status |
| --- | --- |
| Public repository and hosted CI | Pending owner-selected repository and first push. No hosted run or artifact URL was observed. |
| Commit history | Pending. `git status --short` reported that the workspace is outside a Git repository. The eight entries here are contemporaneous stage evidence. |
| Contributor instructions | Present. [AGENTS.md](AGENTS.md) |
| Tests and CI | 41 tests passed locally. Workflow is packaged. [Tests](tests/) · [CI](.github/workflows/ci.yml) |
| Evidence pack | All eight stages recorded. Model and effort gaps are listed below. [README](README.md) · [Benchmark report](evidence/benchmark-report.md) |
| Runnable release | v0.1.0 verified on Windows. [Release ZIP](https://github.com/Karanaldo-07/Column-Canary/releases/download/v0.1.0/column-canary-0.1.0.zip) |

## Evidence pending your confirmation

- Exact model used for [Understand](#understand).
- Actual reasoning effort for [Understand](#understand), [Plan](#plan), [Build](#build), [Test](#test), [Review](#review), [Document](#document), [Ship](#ship), and [Automate](#automate).
- Published artifacts are tracked in the [public repository](https://github.com/Karanaldo-07/Column-Canary), [Git history](https://github.com/Karanaldo-07/Column-Canary/commits/main/), [CI runs](https://github.com/Karanaldo-07/Column-Canary/actions/workflows/ci.yml), and [v0.1.0 release](https://github.com/Karanaldo-07/Column-Canary/releases/tag/v0.1.0).
