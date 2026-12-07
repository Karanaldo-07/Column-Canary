"""Compare header-and-type checks with reconciliation on labeled synthetic cases."""

import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path

from reconciliation import normalized_rows, reconcile
from shipment_csv import CSVError, read_table


HEADERS = {"supplier": "qty", "catalog": "units_per_carton", "received": "received_units"}
SAMPLES = Path(__file__).resolve().parent / "samples"


@dataclass(frozen=True)
class Case:
    name: str
    inputs: dict[str, bytes]
    truth: str
    expected_units: int | None
    origin: str


def bundled(name):
    return {role: (SAMPLES / name / f"{role}.csv").read_bytes() for role in HEADERS}


def trio(qty, pack, count):
    return {
        role: f"sku,{header}\n{f'A,{value}' if value is not None else ''}".encode()
        for (role, header), value in zip(HEADERS.items(), (qty, pack, count))
    }


def cases():
    # Scenario facts and labels are authored separately from both detectors.
    # For the coincidental match, a unit-denominated order of 10 actually
    # received 120 individual units, including 110 over-delivered units.
    # For the second switch, the supplier record represents four full
    # cartons of six, and receiving independently recorded all 24 units.
    return [
        Case("Clean demo data", bundled("clean"), "clean", None, "Build fixture"),
        Case("Carton-switch demo", bundled("carton-switch"), "conversion", 120, "Build fixture"),
        Case("Short-shipment demo", bundled("short-shipment"), "manual", None, "Build fixture"),
        Case("Pack size one", trio(10, 1, 10), "clean", None, "Build decision test"),
        Case("Missing catalog", trio(10, None, 10), "manual", None, "Build decision test"),
        Case("Nothing received", trio(10, 12, 0), "manual", None, "Build decision test"),
        Case("Clean partial carton", trio(7, 12, 7), "clean", None, "New"),
        Case("Second carton switch", trio(4, 6, 24), "conversion", 24, "New"),
        Case("Overdelivery matching carton product", trio(10, 12, 120), "manual", None, "New label, reused numbers"),
        Case("Malformed quantity control", trio("ten", 12, 120), "reject", None, "New control from SPEC.md"),
    ]


def schema_passes(inputs):
    """Check each file independently. Header-only reference files can pass."""
    try:
        for role, column in HEADERS.items():
            rows = csv.reader(io.StringIO(inputs[role].decode("utf-8-sig")), strict=True)
            if next(rows, None) != ["sku", column]:
                return False
            for row in rows:
                if len(row) != 2 or not row[0].strip() or not re.fullmatch(r"[+-]?[0-9]+", row[1].strip()):
                    return False
    except (UnicodeDecodeError, csv.Error):
        return False
    return True


def canary(inputs):
    try:
        tables = {role: read_table(data, role) for role, data in inputs.items()}
    except CSVError:
        return "rejected", None, "blocked"
    rows = reconcile(tables["supplier"].items(), tables["catalog"], tables["received"])
    row, = rows
    if normalized_rows(rows, {}) is not None:
        return row.status, None, "ready"
    if row.suggested_units is not None:
        approved = normalized_rows(rows, {row.sku: row.suggested_units})
        return row.status, row.suggested_units, "after approval" if approved else "blocked"
    return row.status, None, "blocked"


def main():
    dataset = cases()
    summary = {method: dict(missed=0, false_alarms=0, incorrect_suggestions=0, supported=0)
               for method in ("Baseline", "Column Canary")}
    print("| Case | Reuse | Expected | Baseline | Column Canary | Export |")
    print("| --- | --- | --- | --- | --- | --- |")
    for case in dataset:
        baseline = schema_passes(case.inputs)
        status, suggestion, export = canary(case.inputs)
        expected = case.truth if case.expected_units is None else f"conversion {case.expected_units}"
        actual = status if suggestion is None else f"{status} {suggestion}"
        print(f"| {case.name} | {case.origin} | {expected} | {'pass' if baseline else 'fail'} | {actual} | {export} |")
        if case.truth == "reject":
            continue
        for method, flagged, units in (
            ("Baseline", not baseline, None),
            ("Column Canary", status != "matched", suggestion),
        ):
            scores = summary[method]
            scores["missed"] += case.truth in {"conversion", "manual"} and not flagged
            scores["false_alarms"] += case.truth == "clean" and flagged
            scores["incorrect_suggestions"] += units is not None and units != case.expected_units
            scores["supported"] += units is not None and units == case.expected_units
    print(f"\nCases: {len(dataset)} total, {sum(case.truth != 'reject' for case in dataset)} semantic cases, "
          f"{sum(case.truth == 'reject' for case in dataset)} malformed control.")
    for method, scores in summary.items():
        print(f"{method}: {scores}")


if __name__ == "__main__":
    main()
