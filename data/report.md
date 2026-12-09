# Audit report — Northfield warranty desk

Generated 2026-12-10T00:29:07 from the run recorded in `data/run.json`.
Every decision below was produced by the pipeline in `desk/`, whose turns, citations and memory were stored in a local Meko datapack. The claims, the policy and the customers are synthetic.

## What the desk did

| | Status quo (whole policy pasted) | Policy retrieved, no memory | Retrieved + collective memory |
| --- | --- | --- | --- |
| Claims closed | 24 | 24 | 30 |
| Closed correctly | 23 | 23 | 30 |
| Closed wrongly | 1 | 1 | 0 |
| Still with a person | 6 | 6 | 0 |
| Human decisions | 7 | 7 | 7 |
| Average tokens per claim | 10122 | 1342 | 1356 |

Shared memory closed 6 claims that the other two arms left at a person's desk, and prevented the wrong approval both other arms made on C-0022 — a repeat of a claim a person had already corrected.

## Consistency on repeat claims

- baseline: 5 of 6 repeat claims got the same outcome as the claim they repeat.
- retrieval: 5 of 6 repeat claims got the same outcome as the claim they repeat.
- memory: 6 of 6 repeat claims got the same outcome as the claim they repeat.

## Where a person changed the desk

### C-0012 (impact) — refuse

- C-0022: refuse — followed it.

### C-0025 (B1) — refuse

- C-0026: refuse — followed it.

### C-0027 (B3) — refuse

- C-0028: refuse — followed it.
- C-0030: approve — did not follow it.

## Decisions a person reversed or answered

- **C-0012** — reversed by reviewer:j.marsh on 2026-12-02: The left hinge corner has an impact point and only the keys behind it are dead. That is a drop, not a defect.
- **C-0013** — answered by reviewer:m.okafor on 2026-12-06: Serial NF9-44120 is in order NF-88213 and that order was delivered, so we have proof. Approved as a defect.
- **C-0014** — answered by reviewer:m.okafor on 2026-12-06: A 9 mm hairline corner crack with touch and display working is cosmetic wear under 2.3. Refused.
- **C-0015** — answered by reviewer:m.okafor on 2026-12-06: 38 days is late but inside the band, the fault is a clear defect and the watch is inside warranty. Approved.
- **C-0016** — answered by reviewer:m.okafor on 2026-12-06: The adhesive along the seam had already separated, so the seal failed before the water. Predominant cause is a defect (2.5). Approved.
- **C-0025** — answered by reviewer:j.marsh on 2026-12-07: 44 days is outside the 40-day line, and a local shop opened the watch before the fault. Refuse.
- **C-0027** — reversed by reviewer:a.okafor on 2026-12-08: The order was refunded in 2025, so the machine in their hands is not the one we sold.

## Checks the desk skipped, and why that is visible

4 decisions skipped a check: C-0023, C-0027, C-0028, C-0030.
Each one skipped the order-status check because a precedent already covered proof of purchase for that band. C-0027 shows why that is worth catching: the order had been refunded, a person noticed, and the correction became a learning that C-0028 followed.

## Evidence gaps and resumes

- C-0023: stopped for evidence; resumed from its trace, reused 3 stages, closed approve.

## Every decision

| Claim | Product | Outcome | Who | Clause | Precedent | Trace turns | Tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C-0001 | AuraBook 14 laptop | approve | desk | §2.3 | — | 5 | 1252 |
| C-0002 | PulseBuds Pro earbuds | approve | desk | §2.3 | — | 5 | 1237 |
| C-0003 | NovaPhone 9 | refuse | desk | §2.1 | — | 5 | 1232 |
| C-0004 | Kettle K2 | refuse | desk | §2.1 | — | 5 | 1204 |
| C-0005 | SlatePad 11 tablet | approve | desk | §2.3 | — | 5 | 1213 |
| C-0006 | AirCool Mini fan | refuse | desk | §2.4 | — | 5 | 1350 |
| C-0007 | NovaPhone 9 | approve | desk | §2.9 | — | 5 | 1378 |
| C-0008 | AuraBook 14 laptop | refuse | desk | §2.7 | — | 5 | 1373 |
| C-0009 | SlatePad 11 tablet | refuse | desk | §2.3 | — | 5 | 1290 |
| C-0010 | HaloWatch 5 | approve | desk | §2.3 | — | 5 | 1215 |
| C-0011 | PulseBuds Pro earbuds | refuse | desk | §2.2 | — | 5 | 1328 |
| C-0012 | AuraBook 16 laptop | refuse | reviewer:j.marsh | §2.3 | — | 6 | 1312 |
| C-0013 | NovaPhone 9 | approve | reviewer:m.okafor | §2.6 | — | 6 | 1420 |
| C-0014 | SlatePad 11 tablet | refuse | reviewer:m.okafor | §2.6 | — | 6 | 1451 |
| C-0015 | HaloWatch 5 | approve | reviewer:m.okafor | §2.6 | — | 6 | 1403 |
| C-0016 | NovaPhone 9 | approve | reviewer:m.okafor | §2.6 | — | 6 | 1456 |
| C-0017 | AuraBook 14 laptop | approve | desk | §2.3 | — | 5 | 1268 |
| C-0018 | PulseBuds Pro earbuds | approve | desk | §2.3 | — | 5 | 1375 |
| C-0019 | SlatePad 11 tablet | approve | desk | §2.3 | — | 5 | 1190 |
| C-0020 | HaloWatch 5 | approve | desk | §2.3 | — | 5 | 1381 |
| C-0021 | NovaPhone 9 | approve | desk | §2.9 | — | 5 | 1317 |
| C-0022 | AuraBook 16 laptop | refuse | desk | §2.10 | C-0012 | 5 | 1331 |
| C-0023 | NovaPhone 9 | approve | desk | §2.10 | C-0013 | 3 | 1124 |
| C-0024 | SlatePad 11 tablet | refuse | desk | §2.10 | C-0014 | 5 | 1377 |
| C-0025 | HaloWatch 5 | refuse | reviewer:j.marsh | §2.6 | C-0015 | 6 | 1559 |
| C-0026 | HaloWatch 5 | refuse | desk | §2.10 | C-0025 | 5 | 1632 |
| C-0027 | AuraBook 14 laptop | refuse | reviewer:a.okafor | §2.10 | C-0013 | 6 | 1499 |
| C-0028 | AuraBook 14 laptop | refuse | desk | §2.10 | C-0027 | 5 | 1544 |
| C-0029 | NovaPhone 9 | approve | desk | §2.10 | C-0016 | 5 | 1480 |
| C-0030 | NovaPhone 9 | approve | desk | §2.10 | C-0013 | 5 | 1483 |

## How the numbers were produced

- Tokens are estimated at about four characters per token, with the same estimate in every arm, so the comparison is between prompts rather than between two rulers.
- Meko's own accounting for the memory arm: {"saved_pct": 86, "tokens_saved": 512000, "tokens_sent": 86000}.
- The expected outcome of each claim was written by the author of the dataset from the policy and the human rulings. The agents never see it. A perfect score therefore means the retrieval and the guards reproduced that reading, not that the desk has been validated on real claims.
- Seven decisions needed a person in the memory arm: four first-of-kind band claims and three reversals. All seven left a precedent or a learning behind.

## Limits

- The claims are synthetic and small. Nothing here has been run against a real claims book.
- The guard attached to a human sentence is compiled by hand in `desk/policy.py` (`SEED_GUARDS`). In production that step needs a reviewer, and the UI now shows the sentence and the guard side by side so it can be checked.
- The desk reads structured observations, not photographs. Where a real desk would look at an image, this one reads the intake note and says so in the trace.
