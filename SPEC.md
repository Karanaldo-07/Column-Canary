# Column Canary v1

An operator reviews one shipment against a catalog and an independently recorded receiving count. The unit of review is a supplier SKU. The original supplier quantity stays visible through approval. Public examples use synthetic data. [Problem brief](PROBLEM_BRIEF.md)

## CSV contract

| Upload role | Exact header, in order | Value domain |
| --- | --- | --- |
| Supplier | `sku,qty` | Positive integer |
| Catalog | `sku,units_per_carton` | Positive integer |
| Receiving | `sku,received_units` | Nonnegative integer, including 0 |

Require one file per role and at least one supplier row. A header-only reference file is valid and supplies zero references. Read UTF-8 CSV with an optional BOM and standard CSV quoting. Trim surrounding whitespace from values, keep SKU case and leading zeros, and require a nonempty SKU. Numeric fields accept ASCII decimal digits within their stated domains.

Reject the whole submission for a missing file, invalid encoding or quoting, wrong header or field count, blank required field, invalid integer, or duplicate SKU within any one file after trimming. Validate extra reference rows too, then ignore them for output. A missing reference *row* is a review outcome. A present row with a blank value is a file error.

Return HTTP 400 for invalid input. Identify the upload role, record and field where available, and what to fix. For example, “catalog.csv, record 4: duplicate SKU A (first seen in record 2). Supply one pack size per SKU.” Count the header as record 1. Limit the entire multipart request to **4 MiB**, including overhead, via Flask’s request size limit. An oversized upload returns 413 with instructions to submit a smaller shipment. A failed upload leaves the current review intact.

## Reconciliation and approval

Plan a pure Python function `reconcile(supplier_rows, pack_by_sku, received_by_sku)`. Inputs have passed validation. Return one result per supplier row in input order. Each result carries SKU, supplier quantity, pack size, independent count, status, reason, and suggested units if applicable. The function performs no I/O and does not read session state or mutate its inputs.

Apply the first applicable rule in this table. Check reference presence explicitly so a count of zero survives lookup.

| Condition for the SKU | Result | Operator action |
| --- | --- | --- |
| Catalog row or receiving row absent | Unresolved | Identify each missing reference. |
| Both present and count equals qty | Matched | Accept qty as units. This rule also covers pack size 1. |
| Both present, count differs from qty, and count equals qty × pack size | Conversion suggested | Show all three facts, the multiplication, and an explicit approval control for the proposed unit total. |
| Both present and neither equality holds | Unresolved | Show the discrepancy and leave it open for investigation. |

A suggestion is pending until the operator explicitly approves that SKU for the current shipment. Approval is a separate server-side record. An unresolved row has no override. Enable normalized CSV export only if every supplier row is matched or has an approved, still-valid suggestion. Export one row per supplier SKU in its original order with header `sku,normalized_units`. Use the supplier quantity for matches and the server-calculated product for approved conversions. Never emit a partial CSV.

## Flask flow and isolation

| Request | Behavior |
| --- | --- |
| GET / | Render the Jinja upload form and two one-click sample buttons with plain CSS. |
| POST /upload | Validate the three role-labeled files, save the parsed inputs as one immutable shipment, then redirect to review. |
| POST /demo/<scenario> | Allow only `carton-switch` and `short-shipment`. Load the corresponding bundled CSV trio through the upload parser and open review in one click. |
| GET /review | Reconcile the current shipment and display evidence, approval state, and any reason export is blocked. |
| POST /approve | Accept a current shipment ID and SKU for explicit approval. Recompute the row from stored inputs. Record approval only for a current suggestion. Repeated approval is idempotent. |
| POST /export | Check shipment ownership and current ID, recompute every row, validate stored approvals against those suggestions, and enforce the export gate before returning a CSV attachment. Return 409 with the blocking reason if the shipment is incomplete or the form is stale. |

Use a private, server-side SQLite store and a signed Flask session cookie carrying a random session identifier. Scope every read and write to the session owner and its active shipment. Use a fresh opaque shipment ID on each successful upload or demo. Atomically replace the prior shipment and its approvals for that session. Perform ownership, current-ID and approval checks against a consistent transaction so a stale form cannot approve or export a replacement shipment. Keep parsed rows out of cookies and the public static directory. Discard raw file streams after parsing. Use CSRF tokens on POST forms. Foreign shipment IDs grant no access. Submitted quantities, statuses, or approval flags cannot authorize an export.

## Acceptance cases

Each single-SKU case below uses SKU A. A dash means the entire reference row is absent. Exercise the decision table in pytest and the HTTP behavior through Flask’s test client.

| Case | Qty / pack / counted | Expected review and export |
| --- | --- | --- |
| Clean | 120 / 12 / 120 | Matched. Immediate export contains `A,120`. |
| Carton-switch demo | 10 / 12 / 120 | Show 10 reported, 12 per carton, 120 independently counted. Suggest 120. Export returns 409 until explicit approval, then contains `A,120`. |
| Short-shipment demo | 10 / 12 / 96 | Show 96 counted against possible totals of 10 and 120. Unresolved. Approval refused and export blocked. |
| Missing catalog | 10 / — / 10 | Unresolved even with equal quantities. Identify missing pack size and block export. |
| Missing receiving or both | 10 / 12 / — or 10 / — / — | Identify all missing references and block export. |
| Zero count | 10 / 12 / 0 | Valid input. Show 0 counted, unresolved, export blocked. |
| Pack size one | 10 / 1 / 10 | Matched once. Export 10 without approval. |

- Duplicate A in each file role in turn, including a whitespace variant. Expect 400 naming the file, SKU and conflicting records. No new review is created.
- Try a wrong header, malformed quoted record, invalid UTF-8, blank SKU, fractional quantity, zero pack size, zero supplier quantity and negative count. Each returns 400 with the correction needed. Send a request over 4 MiB and expect 413.
- Combine a match, an approved conversion, and an unresolved row. Direct export returns 409 and no CSV. With only the first two rows, export both in supplier order.
- Submit an approval for a matched, unknown or unresolved SKU, or a forged normalized quantity on export. No such request can create a valid approval or change exported units.
- Run the demos with two independent clients. Approval in one client has no effect on the other. Replaying an old approval or export form after replacing a shipment fails. Each demo yields the same evidence as uploading its three files manually.

## Schema-only benchmark

Run both approaches on the same clean, carton-switch and short-shipment synthetic CSV trios. The baseline parses each file independently, verifies its header and column count, and checks that SKUs are nonempty strings and numeric fields parse as integers. It reports pass or fail per trio. It performs no SKU joins, arithmetic or approval checks. As a negative control, replace one qty with `ten` and require a baseline failure.

Record fixture, expected outcome, baseline result, reconciliation result and export eligibility side by side. All three well-formed trios should pass the baseline. Column Canary should respectively match, suggest 120 pending approval, and leave the shortage unresolved. These are planned expectations for synthetic data. Record observed results in the Test stage.

## Implementation sequence

1. Write the three synthetic CSV trios and strict parser. Return validated rows or actionable input errors.
2. Implement pure reconciliation and export eligibility. Exercise the acceptance table before connecting routes.
3. Wire Flask upload and demo routes to the same parser. Add isolated shipment storage, Jinja review, approval and normalized export.
4. Run pytest on parser, reconciliation and two-client flows. Compare the baseline on identical fixtures and run the suite through GitHub Actions.
