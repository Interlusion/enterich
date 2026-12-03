# Retrospective: the code lens's sixth run, 2026-12-03

The first run with the kind `unlike-backend` ([ADR-008](../../../docs/arc42/adr/ADR-008-improvement-pipeline.md)), on the six records whose code takes data from ERPNext. The kind came from a read-only agent that proposed changes to the work list from the history of five runs; the operator took its first proposal and declined the other two for now. The surveys ran against the local end-to-end site, where the verifiers tried each claim.

## Outcome

| Found | Confirmed | Fixes | Proposals | Dropped | Refuted |
| -: | -: | -: | -: | -: | -: |
| 9 | 6 | 2 | 2 | 2 | 3 |

Eight of the nine came from the new kind; the four older kinds found one, a refusal text cut off, which was dropped.

- **Fixed:** the General Ledger sent an account as given, and ERPNext finds accounts by their exact name, so `1210 - example bank - ex` passed Enterich's lookup and was then refused as not existing. It now sends the stored name, a party's too (REQ-001-PRS-F027). The same class as the letter-case faults of the earlier runs and of the company name, one more place.
- **Declined:** the Cyrillic letters `Й` and `И`, which the database folds differently from Enterich's `folded`. A table of exceptions for a character set no deployment uses is more than the fault is worth.
- **Backlog:** `overdue` follows the last due date, ERPNext's status the earliest unpaid term, so an invoice with a late first instalment is left out without an error. A spec question. And a `reference_no` or `bill_no` with `<` or `>`, stored sanitised, so the duplicate check misses it.
- **Refuted:** three, as within the specs (item tax templates, a customer's payment terms, one of the two reports of the `overdue` fault).

## Cost

15 agents, 1.37M tokens, about 12.5 minutes; the fifth run had 12 agents and 1.04M. Per confirmed finding 228k, against 241k in the third run.

## What it showed

- **The new kind finds what the old ones couldn't.** None of the four older kinds asks for a result the backend would compute otherwise, so none found `overdue` or the General Ledger; the verifiers could prove both on the site. The comparison with the plain one-agent review is mixed: that review found the company-name case, which this run didn't, and this run found two the review didn't.
- **Claims were tried on the site.** The verifiers of the `overdue`, General Ledger, Cyrillic and `<`/`>` findings ran them against ERPNext, not the fake; the fake accepts what the real site refuses, which is the point of the kind.
- **Same fault, two verdicts.** `overdue` was found by two surveys, in two records. One verifier confirmed it as a proposal, the other refuted it with "the code matches the spec". Triage kept the confirmed one, so nothing was lost, but a duplicate is judged twice, and a refutation of one copy says nothing about the other.
- **A probe may leave data behind.** After the run the site held an invoice of the seeded customer that the seed doesn't create (`ACC-SINV-2026-00045`), and `test_general_ledger_of_a_party` fails there with an extra row until the site is made new. Probably a verifier's probe; one verifier says it rolled its own back. Probes should roll back.
- **A proposal for the work list pays once and costs a run to test.** The list agent's first proposal was worth a full run; its other two (rewording four asks, splitting `operations-core`) are still open.
