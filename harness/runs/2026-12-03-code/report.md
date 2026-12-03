# Code lens: 2026-12-03-code

| Kind | Found | Confirmed |
| :- | -: | -: |
| lost-on-the-way | 1 | 1 |
| missed-pattern | 0 | 0 |
| rule-twice | 0 | 0 |
| unlike-backend | 8 | 5 |
| wrong-outcome | 0 | 0 |
| all | 9 | 6 |

Suppressed: 3. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (1)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/enterich/tools/record_to_report.py:report_general_ledger` | REQ-001-PRS-F027 | The General Ledger checks `account` with a case- and accent-folding lookup, then sends the name as the agent gave it. ERPNext's report finds accounts with an exact Python dict lookup, so a name that passed Enterich's check is refused as not existing. | Test: an integration or e2e test calls `report_general_ledger` with the seeded bank account in another letter case (and with accents changed) and expects the same records, `closing` and `currency` as the exact name. It fails today with the 417 refusal. Change: keep the document `get_named` returns and set `filters\["account"] = \[doc\["name"]]`, the stored name. |

## Proposal (0)

