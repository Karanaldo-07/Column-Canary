| Case | Reuse | Expected | Baseline | Column Canary | Export |
| --- | --- | --- | --- | --- | --- |
| Clean demo data | Build fixture | clean | pass | matched | ready |
| Carton-switch demo | Build fixture | conversion 120 | pass | suggested 120 | after approval |
| Short-shipment demo | Build fixture | manual | pass | unresolved | blocked |
| Pack size one | Build decision test | clean | pass | matched | ready |
| Missing catalog | Build decision test | manual | pass | unresolved | blocked |
| Nothing received | Build decision test | manual | pass | unresolved | blocked |
| Clean partial carton | New | clean | pass | matched | ready |
| Second carton switch | New | conversion 24 | pass | suggested 24 | after approval |
| Overdelivery matching carton product | New label, reused numbers | manual | pass | suggested 120 | after approval |
| Malformed quantity control | New control from SPEC.md | reject | fail | rejected | blocked |

Cases: 10 total, 9 semantic cases, 1 malformed control.
Baseline: {'missed': 6, 'false_alarms': 0, 'incorrect_suggestions': 0, 'supported': 0}
Column Canary: {'missed': 0, 'false_alarms': 0, 'incorrect_suggestions': 1, 'supported': 2}
