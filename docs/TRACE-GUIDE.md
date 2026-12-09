# Explain one decision in two minutes

This is the test theme 07 sets, walked through on a real case from the recorded run.
Open `http://127.0.0.1:8100/web/` and click **C-0027**.

## 0:00 — What is in front of you

> AuraBook 14, 1,290,000 KRW, delivered 30 Sep 2025, reported 7 Dec 2026.
> The verdict line reads **REFUSED**, and next to it: *decided by reviewer:a.okafor*.

Twenty seconds in, a reader knows what was decided and that a person, not the desk,
had the last word. That is the first thing a refusal has to answer.

## 0:20 — Why, in the desk's own words

§1 sentence 2:

> The desk approved it. reviewer:a.okafor reversed that on 2026-12-08 and refused it:
> "The order was refunded in 2025, so the machine in their hands is not the one we sold."

The person's reason is quoted, not summarised. The date is there. A non-engineer can
repeat it.

## 0:40 — The rule it leans on

Sentence 3: *follows the human-approved decision on C-0013 (2.10); the policy is silent
on these facts.* The chip below it is clickable: §2.10 opens the clause, C-0013 opens the
case that started the precedent. Nothing in the answer is a dead end.

## 1:00 — The check that was skipped

Sentence 4:

> One check was skipped: order status. The trace records the skip, which is how the next
> person could find it.

This is the part most systems cannot say. The desk followed a precedent that covered proof
of purchase, so it did not re-open the order record — and the record said *refunded*. §3 of
the page shows the evidence table with the skip flagged in amber. The failure is on the
record, not buried.

## 1:20 — The trace, stage by stage

§2 lists the stages: intake (210 tokens), policy (638), precedent (245), evidence (166),
decision (216), then the person. Each stage carries its reasoning, the clauses it resolved,
the context it retrieved with distances, and its plan. Expanding intake shows the window
counted from delivery — 24 months from 30 Sep 2025 — which is how the reader knows the
refusal was not about time.

## 1:40 — What would have changed it

§7: *No receipt and no order record matching the serial would have refused it (2.2). Past
the coverage end date (2027-09-30) it would be refused (2.1).* A counterfactual is the
fastest way for a reader to check they understood the rule.

## 2:00 — What it cost, and what the other desk would have done

§8: 1,499 tokens with the case file, 11,065 without it — and the pasted-policy desk would
have **approved** the claim, the outcome the person had to reverse.

---

## The same test on a claim the desk decided alone

Open **C-0022**. The read is four sentences: what the claim is, that the desk refused it,
the person's correction from C-0012 that covers these facts, and the exact sentence of that
correction with the scope it was recorded under. The chips say §2.10 and *learning · C-0012*.
The Meko trace below shows the precedent search returning two decisions, the learning being
preferred because it is narrower, and the guard matching the observation. That is the whole
answer, and it is all on one screen.

## What a judge should try to break

1. Find a decision whose clause does not exist in the uploaded policy. (There is none: the
   tests check it against the six documents.)
2. Find a precedent cited before the case it came from. (The tests check the ordering.)
3. Find a repeat claim decided differently from the claim it repeats. (6/6 in the memory arm;
   the Auditor tab lists each pair.)
4. Find a claim a person changed where the next similar claim ignored the change. (All three
   learnings were followed; one later claim correctly did *not* follow, because its guard
   did not match — C-0030.)
