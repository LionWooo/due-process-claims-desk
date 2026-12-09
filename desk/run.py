"""One run of the desk over the whole claim set.

The runner owns the sequence a real desk uses: intake, policy, precedent,
evidence, decision — precedent before evidence on purpose, because a precedent
tells the desk which checks are already settled. That ordering is also where
the C-0027 failure comes from, and the trace says so.
"""

from __future__ import annotations

import datetime as dt
import json

from . import agents, policy
from .corpus import BAND_LABEL, CLAIMS, SEED_HUMAN_DECISIONS
from .pipeline import Context, MekoContext, StuffedContext, trace_text


def _human_for(claim: dict, agent_outcome: str):
    """Who, if anyone, has to touch this claim, and what they decide."""
    if claim["id"] in SEED_HUMAN_DECISIONS and agent_outcome == "escalate":
        decision, note, learning, band = SEED_HUMAN_DECISIONS[claim["id"]]
        return {"decision": decision, "note": note, "learning": learning, "band": band,
                "by": "reviewer:m.okafor", "at": "2026-12-06", "kind": "precedent",
                "decided_against": "escalate"}
    ov = claim.get("override")
    if ov and agent_outcome != claim["expected"]:
        return {"decision": claim["expected"], "note": ov["note"], "learning": ov["learning"],
                "band": ov["band"], "by": ov["by"], "at": ov["at"], "kind": "learning",
                "decided_against": agent_outcome}
    return None


def run_claim(ctx: Context, claim: dict, attempt: int = 1, supplied: dict | None = None,
              recovered: dict | None = None) -> dict:
    f = policy.facts(claim)
    if supplied and "order_record" in supplied:
        f["serial_match"] = True
        f["proof"] = "serial"
        f["refunded_order"] = False
        claim = dict(claim, needs=None)

    turns: list[dict] = []
    ctx.finish_claim()

    def add(turn):
        turn["tokens_in"] += ctx.overhead_tokens()
        turns.append(turn)
        ctx.record(claim, turn, attempt)

    if recovered:
        add({"stage": "resume", "agent": "desk", "title": "Resume from trace",
             "input": f"attempt {attempt} after an evidence gap",
             "output": f"Recovered {len(recovered['stages'])} stages from the trace of attempt "
                       f"{attempt - 1}: " + ", ".join(recovered["stages"]) + ".",
             "reasoning": "The earlier turns hold the citations and the precedent that was chosen, "
                          "so the desk continues from there instead of starting again.",
             "plan": ["read the earlier trace", "keep the citations", "continue at the gap"],
             "citations": recovered.get("citations", []), "retrieved": [],
             "tokens_in": agents.estimate_tokens(json.dumps(recovered))})

    if recovered and recovered.get("turns"):
        # the earlier stages are kept, not re-run: they were read back from Meko
        prec = {"stage": "precedent", "agent": "desk-precedent", "title": "Precedent (recovered)",
                "input": "kept from the earlier trace", "output": "kept: " +
                ((recovered.get("chosen") or {}).get("case") or "no decision"),
                "reasoning": "The precedent search was not repeated. Its result was read back from the "
                             "trace of the earlier attempt, with the citations it had already resolved.",
                "plan": ["reuse the earlier search"], "citations": ["2.10"] if recovered.get("chosen") else [],
                "retrieved": [], "tokens_in": 0,
                "extra": {"chosen": recovered.get("chosen"), "applicable": recovered.get("applicable", [])}}
    else:
        add(agents.stage_intake(claim, f, ctx))
        add(agents.stage_policy(claim, f, ctx))
        prec = agents.stage_precedent(claim, f, ctx)
        add(prec)

    decided_by_precedent = bool(prec["extra"].get("chosen"))
    ev = agents.stage_evidence(claim, f, ctx, decided_by_precedent)
    add(ev)

    dec = agents.stage_adjudicate(claim, f, ctx, prec["extra"], ev)
    add(dec)

    outcome = dec["extra"]["decision"]["outcome"]
    agent_outcome = outcome
    human = _human_for(claim, outcome)
    if human:
        ht = agents.human_turn(claim, human["decision"], human["note"], human["by"], human["at"])
        human["override"] = (agent_outcome not in ("escalate", "incomplete")
                             and human["decision"] != agent_outcome)
        human["answered_escalation"] = agent_outcome in ("escalate", "incomplete")
        ht["extra"].update({"override": human["override"],
                            "answered_escalation": human["answered_escalation"],
                            "band": human["band"]})
        add(ht)
        if human["kind"] == "precedent":
            ctx.commit_precedent(claim, human["decision"], human["note"], human["learning"],
                                 human["by"], human["at"], human["band"])
        else:
            ctx.commit_learning(claim, human["decision"], human["note"], human["learning"],
                                human["by"], human["at"], human["band"])
        outcome = human["decision"]
        decided_by = human["by"]

    else:
        decided_by = "desk"

    if outcome != "approve":
        dec["extra"]["decision"]["remedy"] = None
        dec["extra"]["decision"]["excess"] = None

    case = {
        "id": claim["id"], "product": claim["product"], "category": claim["category"],
        "price": claim["price"], "delivered": claim["delivered"], "reported": claim["reported"],
        "symptom": claim["symptom"], "observation": claim["observation"],
        "band": claim["band"], "band_label": BAND_LABEL.get(claim["band"], "") if claim["band"] else None,
        "expected": claim["expected"], "expected_reason": claim["expected_reason"],
        "duplicate_of": claim["duplicate_of"], "attempt": attempt,
        "outcome": outcome, "decided_by": decided_by,
        "agent_outcome": dec["extra"]["decision"]["outcome"],
        "human": human, "confidence": dec["extra"]["confidence"],
        "why": dec["extra"]["decision"]["why"], "clause": dec["extra"]["decision"]["clause"],
        "remedy": dec["extra"]["decision"].get("remedy"),
        "excess": dec["extra"]["decision"].get("excess"),
        "what_if": dec["extra"]["what_if"],
        "precedent": prec["extra"].get("chosen"),
        "citations": sorted(set([dec["extra"]["decision"]["clause"]] +
                                ([ "2.10"] if dec["extra"].get("chosen") else []))),
        "considered": sorted({c for t in turns for c in t["citations"]}),
        "tokens": sum(t["tokens_in"] for t in turns),
        "turns": turns,
        "status": "waiting" if outcome in ("escalate", "incomplete") else "decided",
        "skipped_check": ev["extra"].get("skipped"),
        "gaps": ev["extra"].get("gaps", []),
        "correct": outcome == claim["expected"],
        "reused": bool(prec["extra"].get("chosen")) and claim["id"] not in SEED_HUMAN_DECISIONS,
    }
    case["trace_markdown"] = trace_text(claim, turns)
    if case["status"] == "decided":
        ctx.artifact(claim, case["trace_markdown"])
    return case


def run_arm(ctx: Context, claims: list[dict], run_tag: str, policy_dir: str | None = None) -> dict:
    if isinstance(ctx, MekoContext):
        ctx.bootstrap(run_tag, policy_dir)
    cases, waiting = [], []
    for claim in claims:
        case = run_claim(ctx, claim)
        cases.append(case)
        if case["status"] == "waiting":
            waiting.append(case)

    resumed = []
    for case in list(waiting):
        claim = next(c for c in claims if c["id"] == case["id"])
        recovered = _recover(ctx, claim)
        after = run_claim(ctx, claim, attempt=2, supplied={"order_record": True},
                          recovered=recovered)
        after["first_attempt"] = {"turns": case["turns"],
                                  "read_back": recovered.get("turns") or [],
                                  "gaps": case["gaps"], "status": case["status"],
                                  "outcome": case["agent_outcome"]}
        after["resume"] = {
            "stages_reused": recovered["stages"],
            "reused_tokens": recovered["tokens"],
            "outcome": after["outcome"],
            "turns_added": len(after["turns"]),
            "recovery_cost": recovered["tokens"],
        }
        cases = [after if c is case else c for c in cases]
        resumed.append({"claim": claim["id"], "reused": recovered["stages"],
                        "outcome": after["outcome"], "turns_added": len(after["turns"])})

    total = sum(1 for c in cases if c["status"] == "decided")
    correct = sum(1 for c in cases if c["status"] == "decided" and c["correct"])
    human = sum(1 for c in cases if c["status"] == "decided" and c["decided_by"] != "desk")
    by_agent = total - human
    return {
        "arm": ctx.name,
        "cases": cases,
        "resumed": resumed,
        "summary": {
            "decisions": total,
            "correct": correct,
            "accuracy": round(correct / total, 3) if total else 0,
            "human_decisions": human,
            "agent_decisions": by_agent,
            "human_share": round(human / total, 3) if total else 0,
            "citations_resolved": sum(1 for c in cases if c["status"] == "decided" and c["citations"]),
            "avg_tokens": round(sum(c["tokens"] for c in cases) / max(1, len(cases))),
            "total_tokens": sum(c["tokens"] for c in cases),
        },
        "metrics": ctx.metrics(),
    }


def _recover(ctx: Context, claim: dict) -> dict:
    """Read attempt 1's trace and keep what it established."""
    if not isinstance(ctx, MekoContext):
        return {"stages": [], "citations": [], "chosen": None, "applicable": [], "tokens": 0}
    stages, citations, chosen, applicable, turns = [], [], None, [], []
    for stage in ("intake", "policy", "precedent"):
        conv = ctx.conversations.get(f"{claim['id']}#1", {}).get(stage)
        if not conv:
            continue
        agent = "desk-" + stage
        try:
            tr = ctx.meko.conversation_trace(conv, agent)
        except Exception:
            continue
        for m in tr.get("messages", []):
            meta = m.get("metadata") or {}
            stages.append(stage)
            citations += meta.get("citations", [])
            turns.append({"stage": stage, "agent": m.get("agent_id", agent),
                          "title": stage.capitalize(), "input": m.get("input", ""),
                          "output": m.get("output", ""), "reasoning": m.get("reasoning", ""),
                          "plan": m.get("plan") or [], "citations": meta.get("citations", []),
                          "retrieved": [], "tokens_in": meta.get("tokens_in", 0)})
            break
    # the precedent that was chosen is in the precedent turn's metadata
    conv = ctx.conversations.get(f"{claim['id']}#1", {}).get("precedent")
    if conv:
        try:
            tr = ctx.meko.conversation_trace(conv, "desk-precedent")
            for m in tr.get("messages", []):
                got = (m.get("metadata") or {}).get("chosen")
                if got:
                    chosen = dict(got)
                    chosen["why"] = "recovered from the earlier trace"
                    applicable = [chosen]
                    break
        except Exception:
            pass
    tokens = 0
    convs = ctx.conversations.get(f"{claim['id']}#1", {})
    for stage, conv in convs.items():
        try:
            tr = ctx.meko.conversation_trace(conv, "desk-" + stage)
            tokens += 60  # the cost of reading one trace back, in tokens, per stage
        except Exception:
            pass
    return {"stages": sorted(set(stages)), "citations": sorted(set(citations)),
            "chosen": chosen, "applicable": applicable, "tokens": tokens, "turns": turns}
