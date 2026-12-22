# Submission — ContextCon: Remember Everything

**Theme:** 07 — Show Your Work (best auditability). *Cross-theme:* token efficiency, because the
same run is measured against a pasted-policy control.
**Project:** Due Process — a warranty claims desk whose decisions carry their own case file.
**Team:** solo.
**Repository (public):** https://github.com/LionWooo/due-process-claims-desk (branch `master`).
**Demo video:** `assets/due-process-demo-final.mp4` (88 s, English narration + captions; the silent `assets/due-process-demo.webm` is the raw walkthrough, narration in
`docs/DEMO-SCRIPT.md`). Upload as a public link before submitting.
**Live page:** `python3 serve.py` → `http://127.0.0.1:8100/web/` (offline, no key; run from a clone of the repository above).

---

## One line

**A denied warranty claim is a letter a customer reads twice — once for the money, once for
the reason.** Due Process makes the second reading possible: every decision arrives with the
clause it quoted, the evidence it checked, the earlier case it followed, the check it skipped,
and the person who changed it last time.

## The theme's test, and how this answers it

Theme 07 asks: *can a judge who has never seen the system explain one decision from its trace
in two minutes?* The build is arranged around that test, and the test is written out on a real
case in `docs/TRACE-GUIDE.md`. In short, on claim C-0027:

1. **What was decided and by whom** — refused, by reviewer:a.okafor (verdict line).
2. **Why, in a person's words** — the reviewer's sentence, quoted with its date.
3. **The rule** — §2.10, clickable; the case that started the precedent, clickable.
4. **The check that was skipped** — order status, flagged in amber, because a precedent
   covered proof for that band. The failure is on the record.
5. **The trace** — five stages, each with its reasoning, its retrieved context and distances,
   its plan and its token count.
6. **What would have changed it** — two counterfactuals.
7. **What it cost** — 1,499 tokens with the case file; the pasted-policy desk would have
   approved the claim the person had to reverse.

## What it does

Five agents — intake, policy, evidence, precedent, decision — run over a synthetic book of
**30 warranty claims**. Each stage writes one **Meko conversation turn** with `reasoning`,
`plan` and metadata. The policy is retrieved from Meko's **knowledge base**, one query per
legal need. Human decisions are promoted into Meko's **collective memory** and read back by
later claims. Each case file is a Meko **artifact**. A claim that stops for missing evidence
reads its own earlier trace back from Meko and **resumes** from the gap.

Four things in the dataset make it hard, and each is a place a memory layer can fail:

- **Bands** — facts the policy deliberately leaves open (late report 31–45 days, a cosmetic
  crack, no receipt but a serial match, liquid after a failed seal).
- **Reversals** — a person reverses the desk; their sentence has to change the next decision.
- **Repeats** — six claims repeat an earlier fault with a different customer.
- **A gap** — one claim stops on a timed-out order lookup and resumes from its trace.

## How Meko is used

| Meko surface | In the build |
| --- | --- |
| Datapack | one per run, holding policy, memory, 160 conversations |
| Knowledge base | six policy documents, uploaded as files, one query per need |
| Memory → collective memory | 4 precedents + 3 learnings, promoted, read by every agent |
| Conversations with reasoning + plan | one per claim per stage; the trace **is** the page |
| Artifacts | one case file per decision (`data/case-files/`) |
| `context_search` | precedent lookup and Meko's own token accounting |

A precedent is promoted so it outlives the agent that wrote it, and carries its scope in its
own text so the scope survives promotion:

```
Precedent C-0013 | band B3 | scope serial_match=true | decision approve | by reviewer:m.okafor 2026-12-06 | When there is no receipt but the serial matches a delivered order, treat the order record as proof of purchase (2.2).
```

## Results

Same agents, same 30 claims, three ways. Numbers from `data/eval.json`.

| | Whole policy pasted | Policy retrieved, no memory | Retrieved + collective memory |
| --- | --- | --- | --- |
| Claims closed | 24 | 24 | **30** |
| Closed correctly | 23 | 23 | **30** |
| Closed wrongly | 1 | 1 | **0** |
| Still with a person | 6 | 6 | **0** |
| Repeat claims decided consistently | 5/6 | 5/6 | **6/6** |
| Decisions citing a precedent or learning | 0 | 0 | **9** |
| Average tokens per claim | 10,122 | 1,342 | 1,356 |

- **Retrieval alone** cuts the context bill by 87% and changes no decision. That is the point
  of the control: cheaper context is not the same as memory.
- **Shared memory** closes the six claims the other arms left at a person's desk and prevents
  one wrong approval from being repeated. Three human learnings were each followed by the next
  similar claim; a fourth later claim correctly did not follow, because its scope did not match.
- **Meko's own accounting:** 86% of context tokens saved over sending the whole knowledge base
  (86,000 sent, 512,000 saved, 30 searches).
- **Resume:** the stopped claim reused 3 stages from its trace, added 3 turns, and closed.

## Evidence a judge can check

- `python3 tests/test_desk.py` → **38 checks**: every decision cites a clause that exists, no
  decision cites a later case, repeats agree, every learning changed a later decision, the
  stopped claim kept three stages.
- `python3 tests/test_live_meko.py` → **15 checks against a running Meko**: collective memory is
  readable from another agent's conversation, the decision turn carries reasoning and plan,
  an artifact round-trips byte for byte, the stopped claim resumed.
- `python3 e2e.py` → **28 browser checks** in headless Chromium: search, filters, the trace,
  the skipped check, the resume, the memory tab, the auditor, mobile, zero console errors.
- `data/report.md` → the audit report, generated from the trace data.
- `data/case-files/` → the same case files that were stored as Meko artifacts.

## Where each judging criterion is answered

| Criterion (weight) | The claim | Where the judge can check it in one click |
| --- | --- | --- |
| **Use of Meko (30%)** | All six surfaces are load-bearing: knowledge base (6 policy documents), conversations with `reasoning`+`plan` (one per stage), collective memory (4 precedents + 3 learnings promoted from human rulings), artifacts (30 case files), decision tracing (the page *is* the trace), `context_search` (policy + precedent, with Meko's own token accounting). Cross-agent sharing: `tests/test_live_meko.py` reads the memory from a second agent's conversation. | “How Meko is used” table above; auditor tab; `data/eval.json` → `meko` |
| **Impact & usefulness (25%)** | A refusal a customer can understand and a reviewer can audit; the skipped check and the reversal are on the record. | C-0027 walkthrough: §1–§3 of the page, `docs/TRACE-GUIDE.md` |
| **Technical execution (20%)** | 38 rule/guard checks, 15 live-Meko checks, 28 browser checks, zero console errors; the three-arm bench is reproducible with `make all`. | `make test && make live && make e2e` |
| **Innovation (15%)** | Memory that outlives the agent without losing its scope, plus an explicit guard that decides *when a memory applies* — and a fourth repeat claim correctly does **not** follow it. | `desk/policy.py` → `SEED_GUARDS`; C-0030 in the audit report |
| **Presentation (10%)** | A walkthrough cut to the theme's own two-minute test, with the timestamps written down. | `docs/TRACE-GUIDE.md` (0:00–2:00), `docs/DEMO-SCRIPT.md`, `assets/due-process-demo.webm` |

## What a person still does

Seven of the thirty decisions needed a person: four first-of-kind band claims, and three
reversals. Each left one sentence behind, and each sentence is what the next claim read.
The desk never promotes its own guess into collective memory; promotion only happens on a
human decision.

## What we would do next

1. **Retire a precedent.** A product change can make an old decision wrong. Design is in
   `docs/ARCHITECTURE.md`; the UI already shows what a later claim would need to see.
2. **Compile the guard with a reviewer in the loop** instead of in code, and measure how often
   two reviewers compile the same sentence differently.
3. **Run it on a real claims book** of a few hundred closed claims, with the audit report as
   the labelling instrument.
4. **Add a second desk** (travel insurance) on the same datapack shape, to test whether the
   trace format survives a different policy.

## How the work was made

The code, the synthetic dataset, the page and the text were written for this hackathon inside
the sprint window (7 Nov 2026 – 17 Jan 2027). AI coding assistance was used for scaffolding
and editing; every claim, policy clause and human ruling is invented by the author, and every
number in the submission is produced by `desk/bench.py` from a run on the author's machine.
No real claim, customer or company data appears anywhere in the repository.

## Limits, stated plainly

- Synthetic data. The expected outcome of each claim was written by the author from the policy
  and the rulings; the agents never see it, and a perfect score means the retrieval and agents
  reproduced that reading, not that the desk generalises.
- The scope attached to a human sentence is compiled by hand today (`desk/policy.py`,
  `SEED_GUARDS`); the page shows the sentence and the scope together so it can be checked.
- The desk reads structured intake observations, not photographs. Where a real desk would look
  at an image, this one reads the note and records that it did.
