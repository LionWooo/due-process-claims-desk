# Demo script

Two versions: 2:00 for the submission video, 5:00 for a live walkthrough. The recorded
silent walkthrough is `assets/due-process-demo.webm`; the narration below fits it.

## 2:00 — submission video

| Time | Screen | Say |
| --- | --- | --- |
| 0:00–0:12 | The Desk, list of claims | "Thirty warranty claims. Same agents, three ways of giving them context. This is the one with shared memory." |
| 0:12–0:30 | C-0027 open, verdict line | "This claim is refused, and the line under it says who refused it: reviewer:a.okafor. Our test is whether a person who has never seen the system can explain that in two minutes." |
| 0:30–0:50 | §1, sentence 2 | "The desk had approved it. The reviewer reversed it in one sentence — the order was refunded, so the machine in their hands is not the one we sold." |
| 0:50–1:10 | §1 chips, §3 amber box | "The rule is 2.10, the precedent is C-0013, and here is the check the desk skipped: the order status. A precedent covered proof for this band, so the desk did not re-open the order. The trace says so. That is how the next person found it." |
| 1:10–1:30 | §2 trace, expand a stage | "Every stage is a Meko conversation turn with its reasoning, its plan, the clauses it resolved, and what it retrieved — with distances. Nothing on this page is a summary written afterwards." |
| 1:30–1:45 | C-0022 | "This claim the desk decided alone. It follows a correction a person made on C-0012, and the scope it was recorded under matches these facts. The learning is narrower than the precedent, so it wins." |
| 1:45–2:00 | Auditor → memory → resume | "Twelve claims came back to a person without memory; seven with it. Six claims closed, and one wrong approval stopped at the second case. That is what the shared memory did." |

## 5:00 — live walkthrough

1. **0:00 The claim** — open C-0027, read the verdict line and the facts.
2. **0:30 The two-minute read** — read §1 out loud. It is written to be read out loud.
3. **1:00 The trace** — expand intake: the window is counted from delivery. Expand policy:
   the clauses are numbered and quoted. Expand precedent: two decisions, and why the narrower.
4. **2:00 The skip** — §3. Say plainly: the desk skipped the order-status check because a
   precedent covered proof. A person caught it. This is the failure mode the build is honest about.
5. **2:30 The memory** — Shared memory tab. Seven sentences, each with a scope and the claims
   that read them. Click one; it opens the claim.
6. **3:15 The resume** — open C-0023. It stopped on an order-record timeout. The resume card
   shows the three stages it read back and the three turns it added. Starting over would have
   cost ten times the tokens.
7. **4:00 The auditor** — the three arms side by side. Retrieval cut tokens by 87% and changed
   no decision; memory closed six claims and fixed one wrong approval.
8. **4:40 The limits** — Method tab. Synthetic data, expected outcomes authored from the policy,
   guards compiled by hand. Say what is not proven.

## If something breaks on stage

Say what failed and where it is recorded. The page is a recorded run, not a live model, so the
usual failure is the local server: `python3 serve.py` and the URL again. The tests are the
argument: 38 offline, 15 live against Meko, 28 in the browser.
