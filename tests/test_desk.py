"""Checks on the rules and on the recorded run. No Meko needed.

    python3 tests/test_desk.py
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from desk import policy
from desk.corpus import CLAIMS, POLICY, SEED_HUMAN_DECISIONS

ok = 0
fail = []


def check(name, cond, detail=""):
    global ok
    if cond:
        ok += 1
        print("PASS " + name)
    else:
        fail.append(name)
        print("FAIL " + name + (("  — " + str(detail)) if detail else ""))


def sections():
    out = set()
    for doc in POLICY.values():
        for line in doc.splitlines():
            if line.startswith("## "):
                out.add(line.split()[1])
    return out


def main():
    secs = sections()

    # -- the window, counted from delivery, differs by category ----------
    acc = next(c for c in CLAIMS if c["category"] == "accessory")
    f = policy.facts(acc)
    check("an accessory gets 12 months", f["window_months"] == 12, f["window_months"])
    check("a device gets 24 months", policy.facts(CLAIMS[0])["window_months"] == 24)
    check("the window is counted from delivery",
          f["expiry"] == policy.months_later(dt.date.fromisoformat(acc["delivered"]), 12))

    # -- every expected outcome is reachable from the rules + memory -----
    for c in CLAIMS:
        facts_ = policy.facts(c)
        if c["band"]:
            check(f"{c['id']} band comes back to a person", policy.base_decision(facts_)["outcome"] == "escalate")

    # -- guards ----------------------------------------------------------
    g = {"repair_by": "third_party"}
    c25 = next(c for c in CLAIMS if c["id"] == "C-0025")
    c26 = next(c for c in CLAIMS if c["id"] == "C-0026")
    check("a guard matches the facts it names", policy.guard_matches(g, policy.facts(c25), c25))
    check("a guard rejects facts it does not name", not policy.guard_matches(g, policy.facts(c26) | {"repair_by": "none"}, c26))
    check("the impact guard reads the observation",
          policy.guard_matches({"observation_contains": "impact point"},
                               policy.facts(next(c for c in CLAIMS if c["id"] == "C-0022")),
                               next(c for c in CLAIMS if c["id"] == "C-0022")))
    check("the impact guard does not match a clean claim",
          not policy.guard_matches({"observation_contains": "impact point"},
                                   policy.facts(next(c for c in CLAIMS if c["id"] == "C-0017")),
                                   next(c for c in CLAIMS if c["id"] == "C-0017")))

    # -- the recorded run ------------------------------------------------
    with open(os.path.join(HERE, "data", "run.json")) as fh:
        run = json.load(fh)
    with open(os.path.join(HERE, "data", "eval.json")) as fh:
        ev = json.load(fh)
    cases = run["arms"]["memory"]["cases"]
    by_id = {c["id"]: c for c in cases}

    check("every claim has a case", len(cases) == len(CLAIMS), len(cases))
    check("every decided case has at least four trace turns",
          all(len(c["turns"]) + len((c.get("first_attempt") or {}).get("turns") or []) >= 4 for c in cases))
    check("every decision cites a clause that exists",
          all(c["clause"] in secs for c in cases), [c["clause"] for c in cases if c["clause"] not in secs])
    check("every cited precedent exists and comes earlier",
          all(by_id[(c["precedent"] or {})["case"]] for c in cases if (c.get("precedent") or {}).get("case")))
    order = {c["id"]: i for i, c in enumerate(cases)}
    check("no decision cites a later case",
          all(order[c["precedent"]["case"]] < order[c["id"]]
              for c in cases if (c.get("precedent") or {}).get("case")))
    check("the memory arm closes every claim", ev["arms"]["memory"]["decided"] == len(CLAIMS))
    check("the memory arm is right on every claim", ev["arms"]["memory"]["wrong"] == 0)
    check("retrieval alone does not change the decisions",
          ev["arms"]["retrieval"]["correct"] == ev["arms"]["baseline"]["correct"])
    check("retrieval cuts tokens by more than 80 percent",
          ev["arms"]["retrieval"]["avg_tokens"] < ev["arms"]["baseline"]["avg_tokens"] * 0.2,
          (ev["arms"]["retrieval"]["avg_tokens"], ev["arms"]["baseline"]["avg_tokens"]))
    check("repeat claims agree in the memory arm",
          ev["consistency"]["memory"]["agreed"] == ev["consistency"]["memory"]["total"])
    check("every learning changed at least one later decision",
          all(p["followed"] >= 1 for p in ev["propagation"] if p["later"]),
          [p for p in ev["propagation"] if p["later"] and not p["followed"]])

    resumed = next(c for c in cases if c.get("resume"))
    check("the stopped claim kept three stages", len(resumed["resume"]["stages_reused"]) == 3)
    check("the stopped claim shows both attempts",
          len(resumed["first_attempt"]["turns"]) == 5 and len(resumed["turns"]) == 3,
          (len(resumed["first_attempt"]["turns"]), len(resumed["turns"])))
    check("the stopped claim read its earlier turns back from Meko",
          len(resumed["first_attempt"]["read_back"]) == 3,
          len(resumed["first_attempt"]["read_back"]))
    check("the stopped claim added fewer turns than starting over would",
          resumed["resume"]["turns_added"] < 6)

    check("a human decision is behind every band's first case",
          all(next(c for c in cases if c["id"] == cid)["decided_by"] != "desk"
              for cid in SEED_HUMAN_DECISIONS))
    check("the three corrections a person made are recorded",
          len([c for c in cases if (c.get("human") or {}).get("kind") == "learning"]) == 3)

    with open(os.path.join(HERE, "data", "report.md")) as fh:
        report = fh.read()
    check("the audit report lists every claim", all(c["id"] in report for c in cases))
    check("the audit report states its limits", "Limits" in report and "synthetic" in report)

    print(f"\n{ok} passed, {len(fail)} failed")
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
