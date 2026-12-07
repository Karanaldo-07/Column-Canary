# Column Canary problem brief

## Operator workflow

For one shipment, the receiving operator uploads `supplier.csv` (`sku,qty`), `catalog.csv` (`sku,units_per_carton`), and `received.csv` (`sku,received_units`). The receiving count is recorded independently in individual units. The operator reviews the comparison by SKU, approves a suggested quantity when the evidence supports it, or leaves a discrepancy open for investigation.

## What a schema check misses

The `qty` column can keep its name and integer type when a supplier switches from reporting individual units to reporting cartons. A schema check can accept `qty=10` under either interpretation. It has no evidence about what the 10 represents.

## Evidence for a suggested correction

Compare the supplier quantity directly with the independent count. If they match, the row reconciles as supplied. If they differ, compare the independent count with `qty × units_per_carton` using the catalog for that SKU. In the flagship example, the supplier reports **10**, the catalog gives **12 units per carton**, and receiving independently counts **120 units**. The carton interpretation accounts for the full observed count, so Column Canary shows all three facts and proposes **120 units** for operator approval. If neither interpretation matches, keep the discrepancy open. The comparison alone cannot establish the cause of a mismatch.

## Draft synthetic examples

Each file has one data row under the headers above. The cells below show the literal CSV data rows for each scenario.

| Scenario | `supplier.csv` | `catalog.csv` | `received.csv` | Expected operator view |
| --- | --- | --- | --- | --- |
| Clean shipment | `CANARY-001,120` | `CANARY-001,12` | `CANARY-001,120` | The reported 120 matches the counted 120. No correction is suggested. |
| Carton switch | `CANARY-001,10` | `CANARY-001,12` | `CANARY-001,120` | Show 10 reported, 12 units per carton, and 120 units counted. Propose 120 units for approval. |
| Genuine short shipment | `CANARY-001,10` | `CANARY-001,12` | `CANARY-001,96` | In the synthetic setup, 10 cartons were expected and 8 arrived. The inputs reconcile to neither 10 nor 120 units. Leave the row unresolved with no correction suggestion. |

## Assumptions to validate with operators

- All three files refer to the same shipment and use the same SKU identifiers. The draft examples assume one row per SKU in each file.
- The catalog carton size reflects the supplier’s packaging at shipment time. The carton-switch hypothesis assumes whole cartons with one pack size per SKU.
- The receiving count is independently recorded in individual units and covers the completed receiving event, including any separately counted parts of the shipment.
- The operator has enough context to assess an exact carton match and authority to approve the suggested quantity. Confirm what evidence they would inspect before approving it and how they handle unresolved rows.
