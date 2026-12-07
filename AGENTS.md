# Working on Column Canary

- Work in the stage requested by the owner. Use Python, Flask, Jinja, plain CSS, pytest and GitHub Actions. Keep the public fixtures synthetic and each review scoped to one shipment.
- Follow the CSV contract, ordered decision table, and acceptance cases in [SPEC.md](SPEC.md). Preserve supplier row order and treat a zero count as present. Missing reference rows produce unresolved results. Malformed or duplicate rows reject the submission.
- Keep reconciliation pure and shared by uploads and demos. Review, approval and export must derive decisions from server-held inputs. Require explicit, shipment-scoped approval per conversion and enforce the all-rows export gate on the server.
- Use high reasoning effort when available for rule precedence, missing versus zero values, stale approvals and the all-rows gate. An error in any of these decisions could authorize an incorrect export. Lower effort is sufficient for routine scaffolding such as directory setup, form labels and CSS once the contracts are fixed.
- During implementation, exercise the decision table with pytest and use Flask test clients for uploads, approvals, export and isolation. Run the schema-only benchmark against the same synthetic fixtures used by reconciliation.
- At each stage boundary, append the capability used, actual model and reasoning effort when visible, owner decisions, and links to files, commits or observed results in [EVIDENCE.md](EVIDENCE.md). Mark unavailable settings pending owner confirmation. Record intended effort separately from actual settings.
