# How Due Process uses Meko

Meko is not a vector store bolted on at the end. It is the desk's memory, its knowledge,
its trace and its filing cabinet, and the design leans on each one.

| Meko surface | What the desk puts there | Where it shows |
| --- | --- | --- |
| **Datapack** | one per run; one per desk in production | `desk/pipeline.py` `bootstrap()` |
| **Knowledge base** | the six policy documents, uploaded as files | policy stage, one query per need |
| **Memory → collective memory** | a person's precedent or correction, promoted so every agent reads it | precedent stage; the Shared memory tab |
| **Conversations with reasoning and plan** | one conversation per claim per stage, one turn per stage, with `reasoning`, `plan`, `metadata` | the trace on every case; `conversation_get` in the tests |
| **Artifacts** | the case file for each decision | `data/case-files/`, and `artifact_put` in the run |
| **`context_search`** | the precedent lookup, and Meko's own token accounting | the Auditor tab, `eval.json` → `meko` |

## The flow of one claim

```
claim
  │
  ├─ intake      reads the claim, counts the window from delivery, names the band
  │              └─ Meko: conversation turn (reasoning, plan)
  ├─ policy      one knowledge-base query per need (window, proof, defect, …)
  │              └─ Meko: knowledge base → clause numbers and headings
  ├─ precedent   one context_search over collective memory, filtered to the band
  │              └─ Meko: promoted precedent + learning, with distance
  ├─ evidence    checks the attachments against what the clause needs
  │              └─ Meko: conversation turn; a skipped check is recorded
  └─ decision    guard → precedent → policy, in that order
                 └─ Meko: conversation turn + artifact (the case file)
```

Precedent is looked up **before** evidence on purpose: a precedent tells the desk which
checks are already settled. That is also where C-0027's failure comes from — the order-status
check was skipped because the precedent covered proof for that band. The trace says so, the
person caught it, and the correction became a learning.

## Why collective memory rather than plain memory

A precedent has to outlive the agent that wrote it and reach the agent that did not.
`memory_promote` moves it into the datapack's collective memory, where it is retrieved
through `context_search` alongside the knowledge base. The cost is that promotion drops
the structured metadata, so each precedent carries its own scope in its text:

```
Precedent C-0013 | band B3 | scope serial_match=true | decision approve | by reviewer:m.okafor 2026-12-06 | When there is no receipt but the serial matches a delivered order, treat the order record as proof of purchase (2.2).
```

That line is what the desk parses, what the page shows, and what a reviewer checks. The
format is documented in `desk/pipeline.py:parse_decision_text`.

## The control arm

The same agents run against `StuffedContext`, which pastes the whole policy into every
prompt, passes the whole conversation along and remembers nothing. Nothing else changes.
That isolates two effects that are usually reported together:

- retrieval alone cuts 10,122 → 1,342 tokens per claim and changes **no** decision;
- memory adds 14 tokens per claim on top of retrieval and closes the six claims the other
  arms left at a person's desk.

## What Meko measured

- `context_efficiency`: 86% saved — 86,000 tokens sent by `context_search` against 512,000
  that the whole knowledge base would have cost, over 30 searches.
- `context_size`: 30,721 tokens in the datapack — 24,000 in the knowledge base, 6,721 across
  160 conversations. Promoted memories are counted in the knowledge base, not in `memories`,
  which is why the memories count reads zero.
- `context_relevance` reads 12% relevant. That figure counts **every** result of every
  search, including the policy chunks that are in scope but not on point. The desk's own
  measure of "did the precedent change this decision" is in `eval.json` → `reused_precedent`
  (6) and `followed_learning` (3). Both are reported rather than the friendlier one.

## Failure modes the design accepts

- **Automation bias.** A precedent that covers a band can stop a check that the policy would
  have run. Mitigated by recording every skip and surfacing it in the audit view; not solved.
- **Precedent drift.** A product change can make an old precedent wrong. The retire action
  is designed (`docs/ARCHITECTURE.md`) but not built; today a new person's decision narrows
  the old one rather than deleting it.
- **Compiled guards.** Turning a sentence into a scope is a human step. The page shows both
  so the compilation can be reviewed, and the code says where it happens.
