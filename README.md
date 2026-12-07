# Column Canary

Column Canary catches supplier CSVs whose quantity column still passes schema checks after the supplier switches from reporting units to reporting cartons.

## Quick start

Release **v0.1.0**. Extract the source ZIP and open a terminal in its `column-canary-0.1.0` folder. For a source checkout, run the same commands from the project root. Use Python 3.10 or newer.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest
.\.venv\Scripts\python.exe -m flask --app app run
```

### macOS and Linux

```sh
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt pytest
./.venv/bin/python -m flask --app app run
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Both sample buttons load synthetic data in one click.

## Judge walkthrough

1. **10 reported, 120 counted.** Open **Carton switch demo**. For `CANARY-001`, the review shows a supplier quantity of 10, a catalog pack size of 12, and an independent count of 120 units. The app suggests 120 because 10 × 12 = 120.
2. In this sample the supplier reported cartons. Select **Approve 120 units**, then **Export normalized CSV**. The download contains the header `sku,normalized_units` and the row `CANARY-001,120`.
3. On the same review page, open **Short shipment demo**. It replaces the active review. This time receiving counted 96 units. The row stays unresolved, the page asks for manual review, and export is disabled.

## Upload your own synthetic shipment

The upload form takes three UTF-8 CSVs for one shipment, with these exact headers. The total request limit is 4 MiB.

| File | Header | Example row |
| --- | --- | --- |
| Supplier | `sku,qty` | `CANARY-001,10` |
| Catalog | `sku,units_per_carton` | `CANARY-001,12` |
| Receiving | `sku,received_units` | `CANARY-001,120` |

Supplier quantities and pack sizes must be positive integers. An independent receiving count of zero is valid. Malformed rows and duplicate SKUs within a file are rejected.

With both references present, a count equal to the supplier quantity is matched as units. If the quantities differ and the count equals supplier quantity × pack size, the app suggests that product for explicit approval. Confirm the supplier used cartons before approving. A real overdelivery can produce the same arithmetic.

A missing reference or a count that fits neither interpretation leaves the row unresolved. Check the source records, follow up on genuine shortages, and upload corrected files if you find a recording error. Export becomes available once every supplier row is matched or has an approved conversion.

## Tests and benchmark

Run these from the project directory in a second terminal.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe benchmark.py
```

On macOS and Linux, use the virtual environment's executable at `./.venv/bin/python`.

```sh
./.venv/bin/python -m pytest -q
./.venv/bin/python benchmark.py
```

The full suite passed **41 tests**. The benchmark used **10 independently labeled synthetic shipments**, including three clean cases, six discrepancies, and one malformed control. Six cases reused Build fixtures or decision scenarios. Both methods rejected the malformed control.

On pushes and pull requests, GitHub Actions runs pytest and shows the benchmark on the run summary. The same report is downloadable as `column-canary-benchmark`. The seeded regression checks require the short shipment to stay unresolved with export blocked. [CI workflow](.github/workflows/ci.yml)

| Method | Missed discrepancies (of 6) | False alarms on clean cases (of 3) | Correct conversion suggestions (of 2) | Incorrect suggestions |
| --- | ---: | ---: | ---: | ---: |
| Header-and-type checks | 6 | 0 | 0 | 0 |
| Column Canary | 0 | 0 | 2 | 1 |

The incorrect suggestion came from a true overdelivery whose receiving count also matched the carton calculation. The suggestion still required approval. [Benchmark cases and code](benchmark.py) · [Test and review evidence](EVIDENCE.md#test)
