# Due Process

**A warranty claims desk whose decisions carry their own case file.**

Public repository: https://github.com/LionWooo/due-process-claims-desk — run `python3 serve.py` and open http://127.0.0.1:8100/web/ (offline, no key), or `make test && make e2e` to verify.

Built for **ContextCon: Remember Everything** (YugabyteDB / HackerEarth), theme 07 —
*Show Your Work*: anyone should be able to answer "why did the agent do that?" in two minutes.

Every decision in this repository was made by the five agents in `desk/`, and every
clause they quote, precedent they follow and trace they leave sits in a local
**Meko** datapack — Meko's knowledge base, its collective memory, its conversations
with reasoning and plan, and its artifacts.

---

## The problem, in one paragraph

A refused warranty claim is a letter a customer reads twice: once for the money, once
for the reason. A claims desk therefore cannot ship a decision without the record that
produced it — the clause, the evidence, the earlier case it followed, and the person who
changed it last time. Systems that paste the whole policy into every prompt are expensive
and still cannot answer "why this time?": they have no memory of what was decided before.

## What this build does

Five agents — **intake, policy, evidence, precedent, decision** — each write one Meko
conversation turn with their reasoning and their plan. The policy is retrieved from Meko's
knowledge base, one query per need. Precedents live in Meko's *collective memory*: when a
person decides a claim the policy is silent on, their sentence is promoted, and the next
similar claim is decided by it — with the sentence, the scope and the case cited in its
trace. The case file itself is a Meko artifact. When a claim stops for missing evidence,
the desk reads its own earlier trace back from Meko and resumes from the gap, keeping the
stages it already did.

## The three numbers worth reading

The same thirty claims, run three ways, same agents and same rules:

| | Whole policy pasted | Policy retrieved, no memory | Retrieved + collective memory |
| --- | --- | --- | --- |
| Claims closed | 24 | 24 | **30** |
| Closed correctly | 23 | 23 | **30** |
| Still with a person | 6 | 6 | **0** |
| Repeat claims decided consistently | 5/6 | 5/6 | **6/6** |
| Average tokens per claim | 10,122 | **1,342** | **1,356** |

Retrieval cuts the context bill by 87% and changes no decision. Shared memory is what
changes the decisions: six claims that were stuck at a person's desk get closed, and one
wrong approval is not repeated. Meko's own accounting for the memory arm: **86% of the
context tokens saved** over sending the whole knowledge base (86,000 sent, 512,000 saved,
30 searches).

## Run it

```sh
# 1. Meko, one binary, no account
curl -fsSL https://mekodata.ai/install.sh | sh
meko start

# 2. the three arms (each writes data/_arm_<name>.json)
python3 -m desk.bench baseline
python3 -m desk.bench retrieval
python3 -m desk.bench memory
python3 -m desk.bench finalize

# 3. the page and the report
python3 -m desk.export
python3 serve.py            # http://127.0.0.1:8100/web/

# checks
python3 tests/test_desk.py          # rules + the recorded run, no Meko needed
python3 tests/test_live_meko.py     # live against Meko (skips if none is running)
python3 e2e.py                      # 28 browser checks (needs Playwright)
```

Python standard library only for the desk. No model API key: the agents are deterministic
so the run is reproducible, and the trace format is model-agnostic.

## What is in the box

| Path | What it is |
| --- | --- |
| `desk/corpus.py` | the invented policy, 30 claims, the human rulings |
| `desk/policy.py` | facts, the base rules, the bands, guards |
| `desk/agents.py` | the five stages and what each one prompts for |
| `desk/pipeline.py` | Meko context (knowledge, memory, traces, artifacts) vs the pasted-policy control |
| `desk/run.py` | one run over the claim set, including the resume |
| `desk/bench.py` | the three arms and the scoreboard |
| `desk/export.py` | the page data, the audit report, the case files |
| `web/` | the page (no framework, no build step) |
| `data/report.md` | the audit report a person can read |
| `data/case-files/` | one case file per decision, the same text stored as a Meko artifact |
| `docs/TRACE-GUIDE.md` | the two-minute walkthrough of one decision |
| `docs/SUBMISSION.md` | the submission draft |

## What it does not claim

- The claims, policy, customers and reviewers are invented. Nothing here ran against a
  real claims book.
- Each claim's expected outcome was written by the author from the policy and the human
  rulings. The agents never see it. A perfect score means the retrieval and the guards
  reproduced that reading — not that the desk generalises.
- The scope attached to a human sentence is compiled by hand today (`SEED_GUARDS`). The page
  shows the sentence and the scope side by side so a reviewer can check one against the other.
- The desk reads structured intake observations, not photographs. Where a real desk would
  look at an image, this one reads the note and says so in the trace.

## Licence

Code MIT. The synthetic claims and policy CC BY 4.0. Meko is Apache 2.0, by Yugabyte.
