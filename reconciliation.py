from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Result:
    sku: str
    qty: int
    pack: int | None
    counted: int | None
    status: str
    reason: str
    suggested_units: int | None


def reconcile(supplier_rows, pack_by_sku, received_by_sku):
    """Return evidence and decisions in supplier order."""
    results = []
    for sku, qty in supplier_rows:
        pack = pack_by_sku.get(sku)
        counted = received_by_sku.get(sku)
        missing = []
        if pack is None:
            missing.append("catalog pack size")
        if counted is None:
            missing.append("independent receiving count")

        suggestion = None
        if missing:
            status, reason = "unresolved", f"Missing {' and '.join(missing)}."
        elif counted == qty:
            status, reason = "matched", "The supplier quantity equals the independent count."
        elif counted == qty * pack:
            status = "suggested"
            reason = f"{qty} × {pack} = {counted} units, matching the independent count."
            suggestion = counted
        else:
            status = "unresolved"
            carton_units = Decimal(qty * pack)
            reason = f"Counted {counted} units. The supplier quantity gives {qty} units or {carton_units:f} units if counted in cartons."
        results.append(Result(sku, qty, pack, counted, status, reason, suggestion))
    return results


def normalized_rows(results, approvals):
    """Return a complete export or None when a row still needs review."""
    rows = []
    for result in results:
        if result.status == "matched":
            rows.append((result.sku, result.qty))
        elif result.status == "suggested" and approvals.get(result.sku) == result.suggested_units:
            rows.append((result.sku, result.suggested_units))
        else:
            return None
    return rows
