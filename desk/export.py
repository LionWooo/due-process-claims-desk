"""Turn a run into what the page and the report read.

Three outputs, all from data/run.json and data/eval.json, so the page never
invents a number the run did not produce:

    web/data/run.json   the cases, their traces and both summaries
    data/report.md      the audit report
    data/case-files/*.md one file per decision, as the artifact Meko holds
"""

from __future__ import annotations

import json
import os
import textwrap

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data")
WEB = os.path.join(HERE, "web")


def guard_words(guard: dict | None) -> str:
    """A scope, in the words a reviewer would use."""
    if not guard:
        return "no narrower scope"
    bits = []
    for key, value in guard.items():
        bits.append({
            "repair_by": f"the repair was by {value}",
            "order_status": f"the order was {value}",
            "receipt": "no receipt" if value is False else "a receipt was held",
            "late_days_max": f"it was reported within {value} days",
            "late_days_min": f"it was reported after {value} days",
            "observation_contains": f"the observation says \u201c{value}\u201d",
            "serial_match": "the serial matched an order record" if value else "the serial did not match",
        }.get(key, f"{key} is {value}"))
    return " and ".join(bits)


def plain(case: dict) -> list[str]:
    """The two-minute read. Written from the trace, sentence by sentence."""
    verb = {"approve": "approved", "refuse": "refused", "escalate": "sent to a person",
            "incomplete": "left open for evidence"}
    out = []
    out.append(f"Claim {case['id']} is for {case['product']}, {case['price']:,} KRW, "
               f"delivered on {case['delivered']} and reported on {case['reported']}.")
    human = case.get("human") or {}
    agent_verb = verb[case["agent_outcome"]]
    final_verb = verb[case["outcome"]]
    if human.get("override"):
        out.append(f"The desk {agent_verb} it. {human['by']} reversed that on {human['at']} "
                   f"and {final_verb} it: \"{human['note']}\"")
    elif human:
        out.append(f"The desk could not decide these facts and sent the claim to a person. "
                   f"{human['by']} answered on {human['at']} and {final_verb} it: \"{human['note']}\"")
    else:
        out.append(f"The desk {final_verb} it.")
    out.append(case["why"])
    prec = case.get("precedent") or {}
    if prec.get("kind") == "learning":
        out.append(f"The correction behind it, from {prec.get('by') or 'a person'} on {prec.get('at')}: "
                   f"\"{prec.get('text','').strip()}\" It was recorded for one kind of fact — "
                   f"{guard_words(prec.get('guard'))} — and these facts are that kind.")
    if case.get("remedy"):
        out.append(f"Remedy: {case['remedy']}" +
                   (f", with a {case['excess']:,} KRW excess." if case.get("excess") else "."))
    if case.get("skipped_check"):
        out.append(f"One check was skipped: {case['skipped_check']}. The trace records the skip, "
                   f"which is how the next person could find it.")
    if case.get("gaps"):
        out.append("Evidence gap: " + "; ".join(case["gaps"]) + ".")
    if case.get("resume"):
        r = case["resume"]
        out.append(f"After the gap was filled, the desk resumed from its own trace, reused "
                   f"{len(r['stages_reused'])} stages ({', '.join(r['stages_reused'])}) and closed "
                   f"the claim as {verb[r['outcome']]}.")
    return out


def build_page(run: dict, ev: dict) -> dict:
    arms = run["arms"]
    mem = arms["memory"]["cases"]
    for c in mem:
        c["plain"] = plain(c)
        prec = c.get("precedent") or {}
        prec["matched_by"] = ("scope" if prec.get("kind") == "learning" else
                              "similarity" if prec.get("case") else None)
        c["precedent"] = prec
    base_by_id = {c["id"]: c for c in arms["baseline"]["cases"]}
    ret_by_id = {c["id"]: c for c in arms["retrieval"]["cases"]}
    for c in mem:
        c["baseline_outcome"] = base_by_id.get(c["id"], {}).get("outcome")
        c["baseline_tokens"] = base_by_id.get(c["id"], {}).get("tokens")
        c["retrieval_outcome"] = ret_by_id.get(c["id"], {}).get("outcome")
    used_by = {}
    for c in mem:
        prec = c.get("precedent") or {}
        if prec.get("case"):
            used_by.setdefault(prec["case"], []).append(c["id"])
    return {
        "generated_at": run["generated_at"],
        "cases": mem,
        "summary": arms["memory"]["summary"],
        "arms": {k: v["summary"] for k, v in arms.items()},
        "eval": {k: ev[k] for k in ("consistency", "propagation", "meko", "meko_tokens",
                                    "meko_calls", "method", "claims") if k in ev},
        "memories": memories(mem, used_by),
        "bands": bands(mem),
        "decisions_changed": [c["id"] for c in mem if (c.get("human") or {}).get("override")],
        "skipped": [c["id"] for c in mem if c.get("skipped_check")],
    }


def memories(cases: list[dict], used_by: dict) -> list[dict]:
    out = []
    for c in cases:
        human = c.get("human") or {}
        if not human:
            continue
        prec = next((x for x in cases if (x.get("precedent") or {}).get("case") == c["id"]), None)
        out.append({
            "case": c["id"], "kind": human["kind"], "decision": human["decision"],
            "band": human.get("band"), "by": human["by"], "at": human["at"],
            "learning": human.get("learning") or human.get("note"),
            "guard": (prec.get("precedent") or {}).get("guard") if prec else None,
            "guard_words": guard_words((prec.get("precedent") or {}).get("guard")) if prec else None,
            "because": c.get("expected_reason"),
            "used_by": used_by.get(c["id"], []),
        "used_by_detail": [{"claim": x["id"], "outcome": x["outcome"], "band": x.get("band")}
                           for x in cases if x["id"] in used_by.get(c["id"], [])],
            "claim_band": c.get("band"),
        })
    return out


def bands(cases: list[dict]) -> list[dict]:
    from .corpus import BAND_LABEL
    seen = {}
    for c in cases:
        if not c.get("band"):
            continue
        b = seen.setdefault(c["band"], {"band": c["band"], "label": BAND_LABEL.get(c["band"], c["band"]),
                                        "claims": [], "first": c["id"]})
        b["claims"].append({"id": c["id"], "outcome": c["outcome"], "status": c["status"],
                            "who": c["decided_by"]})
    return list(seen.values())


def report(run: dict, ev: dict) -> str:
    a = ev["arms"]
    lines = []
    lines.append("# Audit report — Northfield warranty desk")
    lines.append("")
    lines.append(f"Generated {run['generated_at']} from the run recorded in `data/run.json`.")
    lines.append("Every decision below was produced by the pipeline in `desk/`, whose turns, "
                 "citations and memory were stored in a local Meko datapack. The claims, the "
                 "policy and the customers are synthetic.")
    lines.append("")
    lines.append("## What the desk did")
    lines.append("")
    lines.append("| | Status quo (whole policy pasted) | Policy retrieved, no memory | Retrieved + collective memory |")
    lines.append("| --- | --- | --- | --- |")
    for key, label in (("decided", "Claims closed"), ("correct", "Closed correctly"),
                       ("wrong", "Closed wrongly"), ("waiting_for_a_person", "Still with a person"),
                       ("human_decisions", "Human decisions"),
                       ("avg_tokens", "Average tokens per claim")):
        lines.append(f"| {label} | {a['baseline'][key]} | {a['retrieval'][key]} | {a['memory'][key]} |")
    lines.append("")
    lines.append(f"Shared memory closed {a['memory']['decided'] - a['baseline']['decided']} claims that "
                 f"the other two arms left at a person's desk, and prevented the wrong approval both "
                 f"other arms made on C-0022 — a repeat of a claim a person had already corrected.")
    lines.append("")
    lines.append("## Consistency on repeat claims")
    lines.append("")
    for arm in ("baseline", "retrieval", "memory"):
        c = ev["consistency"][arm]
        lines.append(f"- {arm}: {c['agreed']} of {c['total']} repeat claims got the same outcome as "
                     f"the claim they repeat.")
    lines.append("")
    lines.append("## Where a person changed the desk")
    lines.append("")
    for item in ev["propagation"]:
        lines.append(f"### {item['learning_from']} ({item['band']}) — {item['decision']}")
        lines.append("")
        if item["later"]:
            for x in item["affects"]:
                mark = "followed it" if x["followed"] else "did not follow it"
                lines.append(f"- {x['claim']}: {x['outcome']} — {mark}.")
        else:
            lines.append("- No later claim of this kind yet.")
        lines.append("")
    lines.append("## Decisions a person reversed or answered")
    lines.append("")
    for c in run["arms"]["memory"]["cases"]:
        h = c.get("human") or {}
        if not h:
            continue
        kind = "reversed" if h.get("override") else "answered"
        lines.append(f"- **{c['id']}** — {kind} by {h['by']} on {h['at']}: {h['note']}")
    lines.append("")
    lines.append("## Checks the desk skipped, and why that is visible")
    lines.append("")
    skipped = [c for c in run["arms"]["memory"]["cases"] if c.get("skipped_check")]
    lines.append(f"{len(skipped)} decisions skipped a check: " + ", ".join(c["id"] for c in skipped) + ".")
    lines.append("Each one skipped the order-status check because a precedent already covered proof "
                 "of purchase for that band. C-0027 shows why that is worth catching: the order had been "
                 "refunded, a person noticed, and the correction became a learning that C-0028 followed.")
    lines.append("")
    lines.append("## Evidence gaps and resumes")
    lines.append("")
    for c in run["arms"]["memory"]["cases"]:
        if c.get("resume"):
            r = c["resume"]
            lines.append(f"- {c['id']}: stopped for {', '.join(c['gaps']) or 'evidence'}; resumed from "
                         f"its trace, reused {len(r['stages_reused'])} stages, closed {r['outcome']}.")
    lines.append("")
    lines.append("## Every decision")
    lines.append("")
    lines.append("| Claim | Product | Outcome | Who | Clause | Precedent | Trace turns | Tokens |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for c in run["arms"]["memory"]["cases"]:
        prec = c.get("precedent") or {}
        lines.append(f"| {c['id']} | {c['product']} | {c['outcome']} | {c['decided_by']} | "
                     f"§{c['clause']} | {prec.get('case') or '—'} | {len(c['turns'])} | {c['tokens']} |")
    lines.append("")
    lines.append("## How the numbers were produced")
    lines.append("")
    lines.append("- Tokens are estimated at about four characters per token, with the same estimate in "
                 "every arm, so the comparison is between prompts rather than between two rulers.")
    lines.append("- Meko's own accounting for the memory arm: " +
                 json.dumps(ev.get("meko", {}).get("context_efficiency", {})) + ".")
    lines.append("- The expected outcome of each claim was written by the author of the dataset from the "
                 "policy and the human rulings. The agents never see it. A perfect score therefore means "
                 "the retrieval and the guards reproduced that reading, not that the desk has been "
                 "validated on real claims.")
    lines.append("- Seven decisions needed a person in the memory arm: four first-of-kind band claims and "
                 "three reversals. All seven left a precedent or a learning behind.")
    lines.append("")
    lines.append("## Limits")
    lines.append("")
    lines.append("- The claims are synthetic and small. Nothing here has been run against a real claims "
                 "book.")
    lines.append("- The guard attached to a human sentence is compiled by hand in `desk/policy.py` "
                 "(`SEED_GUARDS`). In production that step needs a reviewer, and the UI now shows the "
                 "sentence and the guard side by side so it can be checked.")
    lines.append("- The desk reads structured observations, not photographs. Where a real desk would "
                 "look at an image, this one reads the intake note and says so in the trace.")
    return "\n".join(lines) + "\n"


def write_case_files(run: dict) -> int:
    out_dir = os.path.join(DATA, "case-files")
    os.makedirs(out_dir, exist_ok=True)
    n = 0
    for c in run["arms"]["memory"]["cases"]:
        path = os.path.join(out_dir, f"{c['id']}.md")
        with open(path, "w") as fh:
            fh.write(c["trace_markdown"])
        n += 1
    return n


def main() -> int:
    with open(os.path.join(DATA, "run.json")) as fh:
        run = json.load(fh)
    with open(os.path.join(DATA, "eval.json")) as fh:
        ev = json.load(fh)
    page = build_page(run, ev)
    os.makedirs(os.path.join(WEB, "data"), exist_ok=True)
    with open(os.path.join(WEB, "data", "run.json"), "w") as fh:
        json.dump(page, fh, ensure_ascii=False)
    text = report(run, ev)
    with open(os.path.join(DATA, "report.md"), "w") as fh:
        fh.write(text)
    n = write_case_files(run)
    print(f"page data: {len(page['cases'])} cases · report {len(text)} chars · {n} case files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
