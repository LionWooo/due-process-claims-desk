"""The five stages of the desk.

Each stage is a pure function of the claim, the facts read off it, and what
the context layer gives back. That is what makes the comparison in
docs/ARCHITECTURE.md fair: the agents are identical in both arms, and the
only thing that changes is where their context comes from.
"""

from __future__ import annotations

import json

from . import policy
from .corpus import BAND_LABEL

NEEDS = [
    ("window", "coverage window months from delivery device accessory"),
    ("proof", "proof of purchase receipt order number serial match"),
    ("defect", "what counts as a defect cosmetic wear"),
    ("accidental", "accidental damage drop impact liquid add-on"),
    ("predominant", "predominant cause two causes failure chain"),
    ("reporting", "reporting window 30 days 31 to 45 days band"),
    ("third_party", "repair by a party we did not authorise voids coverage"),
    ("remedy", "remedy repair replace refund price thresholds"),
    ("ad2", "AD-2 add-on liquid impact powers on excess"),
]


def estimate_tokens(text: str) -> int:
    """About four characters per token. The same estimate is used in both arms,
    so the comparison is between the two prompts, not between two rulers."""
    return max(1, (len(text) + 3) // 4)


INSTRUCTIONS = {
    "intake": "You read one warranty claim. State the device, the price, the delivery date, "
              "the reporting date, the coverage window, the proof of purchase and any band. "
              "Do not decide anything.",
    "policy": "You find the clauses that govern this claim. Quote the clause numbers; never "
              "paraphrase a clause in a decision.",
    "evidence": "You check what the customer attached against what the clause needs. If a "
                "needed item is missing, say so and stop.",
    "precedent": "You search past decisions for a materially similar claim. Report the "
                 "similarity you found, the decision it carried, and who approved it.",
    "adjudicate": "You decide. Name the clause, the evidence and the precedent you relied on, "
                  "or say there was none. Give the remedy. Say what would have changed it.",
}


def _prompt(stage: str, claim: dict, retrieved: list[dict], prior: str = "") -> str:
    parts = [INSTRUCTIONS.get(stage, "")]
    parts.append(json.dumps({k: claim[k] for k in ("id", "product", "category", "price",
                                                   "delivered", "reported", "symptom",
                                                   "observation", "cause", "receipt",
                                                   "serial_match", "add_on", "photos",
                                                   "repair_by", "band")}, ensure_ascii=False))
    if retrieved:
        parts.append("\n".join(h.get("text") or h.get("raw_text", "") for h in retrieved)[:12000])
    if prior:
        parts.append(prior)
    return "\n\n".join(parts)


def _tok(stage: str, claim: dict, retrieved: list[dict], output: str, prior: str = "") -> int:
    return estimate_tokens(_prompt(stage, claim, retrieved, prior) + "\n" + output)


def _fmt(n: int) -> str:
    return f"{n:,}"


def stage_intake(claim: dict, f: dict, ctx) -> dict:
    summary = (f"{claim['id']} · {claim['product']} · {_fmt(claim['price'])} KRW · "
               f"delivered {claim['delivered']} · reported {claim['reported']} · "
               f"{'accessory' if claim['category'] == 'accessory' else 'device'} · "
               f"{claim['photos']} photo(s) · {'AD-2' if claim['add_on'] else 'no add-on'}")
    bits = []
    bits.append(f"The device is covered for {f['window_months']} months, so the window "
                f"{'is open' if f['in_window'] else 'closed'} (expiry {f['expiry']}).")
    bits.append({"receipt": "The receipt is attached.",
                 "serial": "No receipt, but the serial matches an order record.",
                 "none": "There is no receipt and no order record matches the serial."}[f["proof"]])
    if f["band"]:
        bits.append(f"The facts match band {f['band']} "
                    f"({BAND_LABEL.get(f['band'], f['band'])}): the policy sets no outcome "
                    f"here, so precedent must decide.")
    if f["late_days"] is not None:
        bits.append(f"The fault first appeared on {f['fault_start']} and was reported "
                    f"{f['late_days']} days later.")
    if not f["functional"]:
        bits.append("The customer says the device does not work as it should.")
    out = "Claim read and structured."
    reasoning = " ".join(bits)
    plan = ["read the claim", "count the coverage window from delivery",
            "establish proof of purchase", "flag a band or an evidence gap"]
    retrieved = []
    tokens = _tok("intake", claim, [], reasoning)
    return {"stage": "intake", "agent": "desk-intake", "title": "Intake",
            "input": f"{claim['symptom']} · {claim['observation']}",
            "output": summary, "reasoning": reasoning, "plan": plan,
            "citations": ["2.1", "2.2"], "retrieved": retrieved, "tokens_in": tokens}


def stage_policy(claim: dict, f: dict, ctx) -> dict:
    hits, citations, lines = [], [], []
    wanted = ["window"]
    if f["proof"] != "receipt":
        wanted.append("proof")
    if f["band"] == "B2" or f["cosmetic_only"]:
        wanted.append("defect")
    if f["cause"] in ("accidental", "liquid") or f["band"] == "B4":
        wanted += ["accidental", "predominant"]
    if f["band"] == "B1" or f["late_days"] is not None:
        wanted.append("reporting")
    if f["third_party"]:
        wanted.append("third_party")
    wanted += ["remedy", "ad2"]

    seen = set()
    for need in wanted:
        query = dict(NEEDS)[need]
        for hit in ctx.kb(query, need):
            ref = hit.get("ref")
            if ref and ref not in seen:
                seen.add(ref)
                hits.append(hit)
                citations.append(ref)
                lines.append(f"§{ref} — {hit.get('heading','')} ({hit.get('score',0):.2f})")

    reasoning = ("Retrieved the clauses that govern this claim: " +
                 (", ".join("§" + c for c in citations) if citations else "none") +
                 ". The decision will quote them rather than paraphrase.")
    out = "; ".join(lines) if lines else "No clause retrieved."
    tokens = _tok("policy", claim, hits, out + reasoning, ctx.history_text())
    return {"stage": "policy", "agent": "desk-policy", "title": "Policy",
            "input": f"needs: {', '.join(wanted)}", "output": out,
            "reasoning": reasoning,
            "plan": ["build one query per need", "search the policy", "keep the clause numbers"],
            "citations": citations, "retrieved": hits, "tokens_in": tokens}


def stage_evidence(claim: dict, f: dict, ctx, decided_by_precedent: bool) -> dict:
    checks, gaps, notes = [], [], []
    checks.append({"check": "proof of purchase", "value": f["proof"],
                   "ok": f["proof"] != "none"})
    if claim["needs"] == "order_record":
        gaps.append("order record: the lookup timed out, so the serial cannot be checked")
    checks.append({"check": "photos", "value": claim["photos"],
                   "ok": claim["photos"] >= (3 if claim["cause"] in ("accidental", "liquid") else 1)})
    if claim["photos"] < 3 and claim["cause"] in ("accidental", "liquid"):
        gaps.append("damage photographs: fewer than the three the standards ask for")
    checks.append({"check": "prior repairs", "value": claim["repair_by"],
                   "ok": claim["repair_by"] != "third_party"})

    skipped = None
    if f["band"] == "B3" and decided_by_precedent:
        skipped = "order status"
        notes.append("The serial matched, and a precedent covers proof for this band, so the "
                     "order record was not re-opened.")

    if gaps:
        out = "Evidence is not enough to decide: " + "; ".join(gaps) + "."
        outcome = "gap"
    else:
        out = "Evidence is enough: " + "; ".join(f"{c['check']} = {c['value']}" for c in checks) + "."
        outcome = "ok"
    reasoning = " ".join(notes + [out])
    if skipped:
        reasoning += " (Skipped check: order status.)"
    tokens = _tok("evidence", claim, [], out + reasoning, ctx.history_text())
    return {"stage": "evidence", "agent": "desk-evidence", "title": "Evidence",
            "input": f"{claim['photos']} photos, receipt={claim['receipt']}, "
                     f"serial_match={claim['serial_match']}, repair={claim['repair_by']}",
            "output": out, "reasoning": reasoning,
            "plan": ["list what the clause needs", "check what is attached", "stop on a gap"],
            "citations": ["2.2"], "retrieved": [], "tokens_in": tokens,
            "extra": {"status": outcome, "gaps": gaps, "checks": checks, "skipped": skipped}}


def stage_precedent(claim: dict, f: dict, ctx) -> dict:
    hits = ctx.memory(policy.query_for(claim), claim)
    applicable, chosen = [], None
    for hit in hits:
        score = hit.get("score", 0)
        band = hit.get("band") or (hit.get("meta") or {}).get("band")
        if score < ctx.threshold:
            continue
        if band not in (claim.get("band"), "impact"):
            continue
        applicable.append({"case": hit.get("case"), "kind": hit.get("kind"),
                           "decision": hit.get("decision"), "score": round(score, 3),
                           "distance": hit.get("distance"), "band": band,
                           "guard": hit.get("guard") or (hit.get("meta") or {}).get("guard"),
                           "by": hit.get("by"), "at": hit.get("at"),
                           "text": (hit.get("learning") or hit.get("text", ""))[:240]})
    learnings = [a for a in applicable if a["kind"] == "learning"
                 and a.get("guard") and policy.guard_matches(a["guard"], f, claim)]
    precedents = [a for a in applicable if a["kind"] == "precedent"]
    if learnings:
        chosen = learnings[0]
        chosen["why"] = "a learning from a person is narrower than the precedent it refines"
    elif precedents:
        chosen = precedents[0]
        chosen["why"] = "most similar human-approved decision in this band"
    out = ("No materially similar decision found." if not chosen else
           f"{chosen['kind']} from {chosen['case']}: {chosen['decision']} "
           f"(similarity {chosen['score']:.2f})")
    reasoning = (f"Searched collective memory with the problem signature. {len(applicable)} "
                 f"decision(s) cover this band above the {ctx.threshold:.2f} line. " +
                 ("Chose the narrowest one. " if chosen else "Nothing applied, so the policy or a person must decide. "))
    tokens = _tok("precedent", claim, hits[:6], out + reasoning, ctx.history_text())
    return {"stage": "precedent", "agent": "desk-precedent", "title": "Precedent",
            "input": policy.query_for(claim), "output": out, "reasoning": reasoning,
            "plan": ["search collective memory", "keep only this band", "prefer the narrower decision"],
            "citations": ["2.10"] if chosen else [], "retrieved": hits[:6],
            "tokens_in": tokens, "extra": {"applicable": applicable, "chosen": chosen}}


def stage_adjudicate(claim: dict, f: dict, ctx, precedent: dict, evidence: dict) -> dict:
    guard_hit = None
    for item in precedent.get("applicable", []):
        if item["kind"] == "learning" and item.get("guard") and \
                policy.guard_matches(item["guard"], f, claim):
            guard_hit = item
            break

    if guard_hit:
        decision = {"outcome": guard_hit["decision"], "clause": "2.10",
                    "why": f"A person's decision on {guard_hit['case']} covers these facts "
                           f"({policy.guard_text(guard_hit['guard'])}), and the narrower "
                           f"precedent wins (2.10)."}
    elif precedent.get("chosen"):
        chosen = precedent["chosen"]
        if chosen["kind"] == "precedent":
            scope_ok = True
            if chosen.get("guard"):
                scope_ok = policy.guard_matches(chosen["guard"], f, claim)
            decision = ({"outcome": chosen["decision"], "clause": "2.10",
                         "why": f"Follows the human-approved decision on {chosen['case']} "
                                f"(2.10); the policy is silent on these facts."}
                        if scope_ok else
                        {"outcome": "escalate", "clause": "2.6",
                         "why": f"The closest precedent ({chosen['case']}) does not cover these "
                                f"facts; it needs a person."})
        else:
            decision = {"outcome": "escalate", "clause": "2.6",
                        "why": "A similar case exists but the facts differ; a person should decide."}
    else:
        decision = policy.base_decision(f)

    if evidence.get("extra", {}).get("status") == "gap":
        decision = {"outcome": "incomplete", "clause": "2.2",
                    "why": "The evidence needed to decide is missing; the claim waits for it."}

    if decision["outcome"] == "approve":
        decision["remedy"] = policy.remedy(f["price"])
        if f["cause"] in ("liquid", "accidental") and f["add_on"]:
            decision["excess"] = 49_000

    confidence = 0.9 if decision["clause"] in ("2.1", "2.2", "2.3", "2.4", "2.7", "2.9") else 0.78
    if decision["outcome"] in ("escalate", "incomplete"):
        confidence = 0.4
    if guard_hit:
        confidence = 0.86

    what_if = _what_if(claim, f, decision)
    out = f"{decision['outcome'].upper()} — {decision['why']}"
    if decision.get("remedy"):
        out += f" Remedy: {decision['remedy']}"
    reasoning = (decision["why"] + " " +
                 ("The learning from a person was applied before the wider precedent."
                  if guard_hit else "No learning with a matching guard."))
    tokens = _tok("adjudicate", claim, [], out + reasoning, ctx.history_text())
    return {"stage": "adjudicate", "agent": "desk-adjudicator", "title": "Decision",
            "input": precedent.get("output", ""), "output": out, "reasoning": reasoning,
            "plan": ["apply a learning with a matching guard", "else the narrowest precedent",
                     "else the policy"],
            "citations": [decision["clause"]], "retrieved": [],
            "tokens_in": tokens,
            "extra": {"decision": decision, "confidence": round(confidence, 2),
                      "guard": guard_hit, "what_if": what_if}}


def _what_if(claim: dict, f: dict, decision: dict) -> list[str]:
    out = []
    if f["proof"] == "receipt":
        out.append("No receipt and no order record matching the serial would have refused it (2.2).")
    if f["in_window"]:
        out.append(f"Past the coverage end date ({f['expiry']}) it would be refused (2.1).")
    if decision["outcome"] == "approve" and not f["add_on"]:
        out.append("An impact point in a photo, or liquid as the predominant cause, would refuse it (2.4, 2.5).")
    if f["band"]:
        out.append("Outside this band the policy decides without precedent, and the outcome could differ (2.6).")
    return out[:3]


def human_turn(claim: dict, decision: str, note: str, by: str, at: str) -> dict:
    return {"stage": "human", "agent": "reviewer", "title": "A person decided",
            "input": f"agent proposed {decision}",
            "output": f"{decision.upper()} — {note}",
            "reasoning": note, "plan": ["read the trace", "decide", "leave one sentence behind"],
            "citations": [], "retrieved": [], "tokens_in": estimate_tokens(note),
            "extra": {"by": by, "at": at, "decision": decision}}
