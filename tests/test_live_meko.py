"""Live checks against a running Meko server.

    meko start
    python3 tests/test_live_meko.py

Skips (exit 0) when no Meko is reachable, so the offline checks still run in CI.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from desk import run
from desk.corpus import CLAIMS
from desk.meko import Meko, MekoError
from desk.pipeline import MekoContext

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


def reachable(url: str) -> bool:
    try:
        urllib.request.urlopen(url.replace("://", "://").rstrip("/") + "/api/v1/datapacks", timeout=3)
    except Exception:
        return False
    return True


def main():
    try:
        meko = Meko()
        meko.initialize()
    except (MekoError, OSError, Exception) as exc:  # noqa: BLE001
        print(f"SKIP no Meko server ({exc})")
        return 0

    ctx = MekoContext(meko=meko)
    claims = [c for c in CLAIMS if c["id"] in ("C-0013", "C-0030", "C-0023")]
    arm = run.run_arm(ctx, claims, "live-test", policy_dir=os.path.join(HERE, "data", "policy"))
    by_id = {c["id"]: c for c in arm["cases"]}

    check("the datapack was created", bool(meko.datapack_id))
    check("the run used Meko for every stage", len(meko.calls) > 40, len(meko.calls))

    seed = by_id["C-0013"]
    check("the first band claim went to a person", seed["decided_by"] != "desk", seed["decided_by"])

    later = by_id["C-0030"]
    check("the later claim followed the precedent", (later.get("precedent") or {}).get("case") == "C-0013",
          later.get("precedent"))
    check("the later claim was decided by the desk", later["decided_by"] == "desk")

    # the precedent is in collective memory, readable from another agent's conversation
    other = meko.conversation("another agent", "desk-auditor", "live-test-auditor")
    got = meko.search(other, "band B3 no receipt serial matches delivered order", limit=10,
                      force_source="knowledge_base")
    texts = " ".join(r.get("chunk_text", "") for r in (got.get("results") or {}).get("knowledge_base", []))
    check("collective memory is readable from another agent", "Precedent C-0013" in texts)
    check("context_search reports its own token accounting", "token_savings" in got)

    # the trace is in Meko, with reasoning and plan
    conv = ctx.conversations["C-0013#1"]["adjudicate"]
    trace = meko.conversation_trace(conv, "desk-adjudicator")
    msgs = trace.get("messages", [])
    check("the decision turn is stored in Meko", len(msgs) >= 1)
    check("the turn carries reasoning and a plan",
          bool(msgs and msgs[0].get("reasoning")) and bool(msgs and msgs[0].get("plan")))

    # the case file is an artifact, and it reads back byte for byte
    art = meko.artifact(conv, "check.md", "# Case file\nline two\n")
    back = meko.artifact_read(conv, art["content_hash"])
    import base64
    check("an artifact round-trips through Meko",
          base64.b64decode(back.get("content_base64", "")).decode() == "# Case file\nline two\n")

    # the stopped claim resumed from its own trace
    resumed = by_id["C-0023"]
    check("the stopped claim resumed", bool(resumed.get("resume")))
    check("it reused three stages", len(resumed["resume"]["stages_reused"]) == 3,
          resumed["resume"]["stages_reused"])
    check("it closed", resumed["status"] == "decided" and resumed["outcome"] == "approve")

    metrics = meko.metrics(other)
    check("Meko measured the searches", (metrics.get("searches") or 0) > 0, metrics.get("searches"))
    check("the datapack holds the conversations", metrics["context_size"]["conversations"]["count"] > 5,
          metrics["context_size"]["conversations"]["count"])

    print(f"\n{ok} passed, {len(fail)} failed")
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
