"""Run the three arms, check the claims the desk makes, and write what the app reads.

    python3 -m desk.bench baseline     # no Meko needed
    python3 -m desk.bench retrieval    # Meko, policy retrieved, no memory
    python3 -m desk.bench memory       # Meko, policy and collective memory
    python3 -m desk.bench finalize     # merges the three into data/run.json

Splitting it this way keeps each step inside a short command, and lets a
judge re-run one arm without redoing the others.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys

from .corpus import CLAIMS
from .pipeline import MekoContext, StuffedContext

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data")


def summarise(arm: dict) -> dict:
    cases = [c for c in arm["cases"] if c["status"] == "decided"]
    waiting = [c for c in arm["cases"] if c["status"] != "decided"]
    correct = sum(1 for c in cases if c["correct"])
    human = sum(1 for c in cases if c["decided_by"] != "desk")
    return {
        "claims": len(arm["cases"]),
        "decided": len(cases),
        "waiting_for_a_person": len(waiting),
        "correct": correct,
        "wrong": len(cases) - correct,
        "accuracy": round(correct / len(cases), 3) if cases else 0,
        "human_decisions": human,
        "agent_decisions": len(cases) - human,
        "avg_tokens": round(sum(c["tokens"] for c in arm["cases"]) / max(1, len(arm["cases"]))),
        "total_tokens": sum(c["tokens"] for c in arm["cases"]),
        "citations": sum(len(c["citations"]) for c in arm["cases"]),
        "traced_decisions": sum(1 for c in arm["cases"]
                                if len(c["turns"]) + len((c.get("first_attempt") or {}).get("turns") or []) >= 5),
        "reused_precedent": sum(1 for c in arm["cases"]
                                if (c.get("precedent") or {}).get("kind") == "precedent"),
        "followed_learning": sum(1 for c in arm["cases"]
                                 if (c.get("precedent") or {}).get("kind") == "learning"),
    }


def consistency(cases: list[dict]) -> dict:
    pairs = []
    for c in cases:
        if not c["duplicate_of"]:
            continue
        original = next((x for x in cases if x["id"] == c["duplicate_of"]), None)
        same = bool(original and original["status"] == "decided"
                    and c["status"] == "decided" and original["outcome"] == c["outcome"])
        pairs.append({"claim": c["id"], "original": c["duplicate_of"],
                      "same_outcome": same, "outcome": c["outcome"],
                      "original_outcome": original["outcome"] if original else None})
    return {"pairs": pairs, "agreed": sum(1 for p in pairs if p["same_outcome"]),
            "total": len(pairs)}


def propagation(cases: list[dict]) -> list[dict]:
    out = []
    order = {c["id"]: i for i, c in enumerate(cases)}
    for c in cases:
        human = c.get("human") or {}
        if human.get("kind") != "learning":
            continue
        later = []
        for other in cases:
            if order[other["id"]] <= order[c["id"]] or other["status"] != "decided":
                continue
            if other.get("band") == human.get("band") or (
                    human.get("band") == "impact" and other.get("skipped_check") is None
                    and (other.get("precedent") or {}).get("kind") == "learning"
                    and (other.get("precedent") or {}).get("case") == c["id"]):
                later.append({"claim": other["id"], "outcome": other["outcome"],
                              "followed": (other.get("precedent") or {}).get("case") == c["id"],
                              "cited_learning": (other.get("precedent") or {}).get("case") == c["id"]})
        out.append({"learning_from": c["id"], "band": human.get("band"),
                    "decision": c["outcome"], "affects": later,
                    "followed": sum(1 for x in later if x["followed"]),
                    "later": len(later)})
    return out


def write_arm(name: str, arm: dict) -> dict:
    os.makedirs(DATA, exist_ok=True)
    arm["summary"] = summarise(arm)
    with open(os.path.join(DATA, f"_arm_{name}.json"), "w") as fh:
        json.dump(arm, fh, ensure_ascii=False)
    print(json.dumps({name: arm["summary"]}, indent=1))
    return arm


def run_baseline() -> dict:
    from . import run
    ctx = StuffedContext()
    return write_arm("baseline", run.run_arm(ctx, CLAIMS, "baseline"))


def run_retrieval() -> dict:
    from . import run
    from .meko import Meko
    ctx = MekoContext(meko=Meko(), use_memory=False)
    arm = run.run_arm(ctx, CLAIMS, "retrieval", policy_dir=os.path.join(DATA, "policy"))
    arm["metrics"] = ctx.metrics()
    return write_arm("retrieval", arm)


def run_memory() -> dict:
    from . import run
    from .meko import Meko
    ctx = MekoContext(meko=Meko())
    arm = run.run_arm(ctx, CLAIMS, "memory", policy_dir=os.path.join(DATA, "policy"))
    arm["metrics"] = ctx.metrics()
    arm["meko_calls"] = len(ctx.meko.calls)
    arm["meko_tokens_sent"] = ctx.tokens_sent
    arm["meko_tokens_saved"] = ctx.tokens_saved
    return write_arm("memory", arm)


def finalize() -> dict:
    arms = {}
    for name in ("baseline", "retrieval", "memory"):
        path = os.path.join(DATA, f"_arm_{name}.json")
        if not os.path.exists(path):
            print(f"missing {path}: run `python3 -m desk.bench {name}` first")
            return 1
        with open(path) as fh:
            arms[name] = json.load(fh)
        arms[name]["summary"] = summarise(arms[name])

    mem_cases = arms["memory"]["cases"]
    eval_ = {
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "claims": len(CLAIMS),
        "arms": {name: arms[name]["summary"] for name in arms},
        "consistency": {name: consistency(arms[name]["cases"]) for name in arms},
        "propagation": propagation(mem_cases),
        "resumed": {name: arms[name].get("resumed", []) for name in arms},
        "meko": arms["memory"].get("metrics"),
        "meko_calls": arms["memory"].get("meko_calls"),
        "meko_tokens": {"sent": arms["memory"].get("meko_tokens_sent"),
                        "saved": arms["memory"].get("meko_tokens_saved")},
        "method": {
            "token_estimate": "about four characters per token, the same estimate in every arm",
            "expected_outcomes": "written by the author of the dataset from the policy and from the "
                                 "human rulings; the agents never see them",
        },
    }
    with open(os.path.join(DATA, "run.json"), "w") as fh:
        json.dump({"generated_at": eval_["generated_at"], "claims": CLAIMS,
                   "arms": {name: {"cases": arms[name]["cases"],
                                   "summary": arms[name]["summary"]} for name in arms}},
                  fh, ensure_ascii=False)
    with open(os.path.join(DATA, "eval.json"), "w") as fh:
        json.dump(eval_, fh, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in eval_.items() if k in ("arms", "consistency", "propagation")}, indent=1))
    return 0


COMMANDS = {"baseline": run_baseline, "retrieval": run_retrieval, "memory": run_memory,
            "finalize": finalize}

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "finalize"
    if cmd not in COMMANDS:
        print("usage: python3 -m desk.bench " + "|".join(COMMANDS))
        raise SystemExit(2)
    out = COMMANDS[cmd]()
    raise SystemExit(0 if not isinstance(out, int) else out)
