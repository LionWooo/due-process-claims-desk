"""Running the desk, twice: with shared memory and without it.

`MekoContext` is the real thing — policy clauses from Meko's knowledge base,
precedents and learnings from its memory, every stage a Meko conversation turn
with reasoning and plan, every case file a Meko artifact.

`StuffedContext` is the control arm: the whole policy pasted into every prompt,
the whole conversation passed along, and no memory at all. Same agents, same
claims, same rules. Only the context layer differs.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from . import agents, policy
from .corpus import BAND_LABEL, CLAIMS, POLICY, SEED_HUMAN_DECISIONS

SECTION_RE = re.compile(r"Section: .*?> (\d+\.\d+) ([^\n]*)")
DECISION_RE = re.compile(r"^(Precedent|Learning from) ([A-Z]-\d{4}) "
                         r"\| band ([A-Za-z0-9]+) \| scope (.*?) \| decision (\w+) "
                         r"\| by (\S+) ([\d-]+) \| (.*)$", re.S)


def parse_decision_text(text: str) -> dict | None:
    """A promoted precedent keeps its scope in its own text. Read it back."""
    first = " ".join(text.split())
    m = DECISION_RE.match(first)
    if not m:
        return None
    kind = "precedent" if m.group(1) == "Precedent" else "learning"
    scope = {}
    for bit in m.group(4).split(";"):
        if "=" not in bit:
            continue
        key, _, value = bit.partition("=")
        value = value.strip()
        scope[key.strip()] = (True if value == "true" else False if value == "false"
                              else int(value) if value.isdigit() else value)
    return {"kind": kind, "case": m.group(2), "band": m.group(3), "guard": scope,
            "decision": m.group(5), "by": m.group(6), "at": m.group(7),
            "learning": m.group(8)}


def full_policy_text() -> str:
    return "\n\n".join(POLICY[k] for k in POLICY)


def _sections() -> dict[str, str]:
    out = {}
    for doc in POLICY.values():
        current = None
        buf = []
        for line in doc.splitlines():
            m = re.match(r"## (\d+\.\d+) (.*)", line)
            if m:
                if current:
                    out[current] = "\n".join(buf).strip()
                current = m.group(1)
                buf = [line]
            elif current:
                buf.append(line)
        if current:
            out[current] = "\n".join(buf).strip()
    return out


SECTIONS = _sections()
STAGE_AGENT = {"intake": "desk-intake", "policy": "desk-policy", "evidence": "desk-evidence",
               "precedent": "desk-precedent", "adjudicate": "desk-adjudicator",
               "resume": "desk", "human": "reviewer"}
NEED_SECTION = {"window": "2.1", "proof": "2.2", "defect": "2.3", "accidental": "2.4",
                "predominant": "2.5", "reporting": "2.6", "third_party": "2.7",
                "remedy": "2.8", "ad2": "2.9"}


def _scope_text(guard: dict) -> str:
    if not guard:
        return "none"
    return "; ".join(f"{k}={str(v).lower() if isinstance(v, bool) else v}" for k, v in guard.items())


class Context:
    name = "context"
    threshold = 0.15

    def kb(self, query: str, need: str) -> list[dict]:
        raise NotImplementedError

    def memory(self, query: str, claim: dict) -> list[dict]:
        raise NotImplementedError

    def record(self, claim: dict, turn: dict, attempt: int) -> None:
        pass

    def commit_precedent(self, claim: dict, decision: str, note: str, learning: str,
                         by: str, at: str, band: str) -> None:
        pass

    def commit_learning(self, claim: dict, decision: str, note: str, learning: str,
                        by: str, at: str, band: str) -> None:
        pass

    def artifact(self, claim: dict, markdown: str) -> str | None:
        return None

    def history_text(self) -> str:
        return ""

    def overhead_tokens(self) -> int:
        return 0

    def note_tokens(self, extra: int) -> None:
        pass

    def finish_claim(self) -> None:
        pass

    def metrics(self) -> dict:
        return {}


@dataclass
class StuffedContext(Context):
    """The control: everything pasted, nothing remembered."""

    name = "stuffed"
    transcript: list[str] = field(default_factory=list)

    def kb(self, query: str, need: str) -> list[dict]:
        ref = NEED_SECTION.get(need)
        if not ref or ref not in SECTIONS:
            return []
        return [{"ref": ref, "heading": SECTIONS[ref].splitlines()[0].lstrip("# ").strip(),
                 "text": SECTIONS[ref], "score": 0.5, "stuffed": True}]

    def memory(self, query: str, claim: dict) -> list[dict]:
        return []

    def history_text(self) -> str:
        return " ".join(self.transcript)

    def overhead_tokens(self) -> int:
        return agents.estimate_tokens(full_policy_text())

    def record(self, claim: dict, turn: dict, attempt: int) -> None:
        self.transcript.append(f"{turn['title']}: {turn['output']}")

    def finish_claim(self) -> None:
        self.transcript = []


@dataclass
class MekoContext(Context):
    """Shared memory: Meko holds the policy, the precedents and the traces."""

    meko: Any
    name = "meko"
    threshold = 0.15
    use_memory: bool = True
    conversations: dict[str, dict[str, str]] = field(default_factory=dict)
    tokens_sent: int = 0
    tokens_saved: int = 0
    claim_id: str = ""

    def bootstrap(self, run_tag: str, policy_dir: str | None = None) -> str:
        import os
        policy_dir = policy_dir or os.path.join(os.getcwd(), "data", "policy")
        os.makedirs(policy_dir, exist_ok=True)
        import time as _t
        boot = self.meko.conversation("due-process bootstrap", "desk",
                                      f"{run_tag}-bootstrap-{int(_t.time())}")
        name = f"due-process {run_tag} {_t.strftime('%H%M%S')}"
        self.meko.new_datapack(name, "Northfield warranty desk", boot)
        self.policy_dir = policy_dir
        for name, doc in POLICY.items():
            path = os.path.join(policy_dir, f"{name}.md")
            with open(path, "w") as fh:
                fh.write(doc)
            up = self.meko.upload(boot, path)
            key = up.get("document_key")
            import time
            for _ in range(60):
                st = self.meko.document_status(boot, key)
                if st.get("state") in ("completed", "failed"):
                    break
                time.sleep(0.4)
        return boot

    def _conv(self, claim: dict, stage: str, attempt: int) -> str:
        key = f"{claim['id']}#{attempt}"
        if key not in self.conversations:
            self.conversations[key] = {}
        if stage not in self.conversations[key]:
            agent = STAGE_AGENT.get(stage, "desk-" + stage)
            self.conversations[key][stage] = self.meko.conversation(
                f"{claim['id']} {stage}", agent, f"due-process-{claim['id']}-{stage}-{attempt}",
                {"claim_id": claim["id"], "stage": stage, "attempt": attempt})
        return self.conversations[key][stage]

    def kb(self, query: str, need: str) -> list[dict]:
        conv = self.conversations.get("__kb__")
        if conv is None:
            conv = self.meko.conversation("knowledge lookups", "desk-policy", "due-process-kb")
            self.conversations["__kb__"] = conv
        got = self.meko.kb_search(conv, query, limit=3)
        out = []
        for r in got.get("results", []):
            text = r.get("chunk_text", "")
            m = SECTION_RE.search(text)
            ref = m.group(1) if m else None
            heading = m.group(2).strip() if m else ""
            out.append({"ref": ref, "heading": heading, "text": text,
                        "score": r.get("rerank_score") or 0.0})
        return out

    def memory(self, query: str, claim: dict) -> list[dict]:
        """Collective memory, through context_search.

        Precedents are promoted into the datapack's collective memory, so they
        come back in the knowledge-base bucket next to policy chunks. Each one
        carries its scope in its own text, which is what survives promotion and
        what the audit shows.
        """
        if not self.use_memory:
            return []
        conv = self.conversations.get("__kb__") or self._conv(claim, "precedent", 1)
        got = self.meko.search(conv, query, limit=14, force_source="knowledge_base")
        savings = got.get("token_savings") or {}
        self.tokens_sent += int(savings.get("knowledge_base", {}).get("tokens_sent") or 0)
        self.tokens_saved += int(savings.get("tokens_saved") or 0)
        out = []
        for r in (got.get("results") or {}).get("knowledge_base", []) or []:
            md = r.get("metadata_filters") or {}
            if md.get("source") != "memory":
                continue
            text = r.get("chunk_text", "")
            parsed = parse_decision_text(text)
            if not parsed:
                continue
            dist = float(r.get("distance") or 1.0)
            parsed.update({"id": r.get("id"), "text": text, "distance": round(dist, 3),
                           "score": round(max(0.0, 1.0 - dist), 3)})
            out.append(parsed)
        out.sort(key=lambda h: h["distance"])
        return out

    def record(self, claim: dict, turn: dict, attempt: int) -> None:
        conv = self._conv(claim, turn["stage"], attempt)
        meta = {"claim_id": claim["id"], "stage": turn["stage"], "attempt": attempt,
                "tokens_in": turn["tokens_in"], "citations": turn["citations"]}
        extra = turn.get("extra") or {}
        meta.update({k: v for k, v in extra.items()
                     if k in ("decision", "confidence", "status", "skipped")})
        if extra.get("chosen"):
            meta["chosen"] = extra["chosen"]
        self.meko.turn(conv, turn["agent"], input_text=turn["input"][:4000],
                       output=turn["output"][:4000], reasoning=turn["reasoning"][:4000],
                       plan=turn["plan"], metadata=meta,
                       seed=f"{claim['id']}-{turn['stage']}-{attempt}")

    def commit_precedent(self, claim: dict, decision: str, note: str, learning: str,
                         by: str, at: str, band: str) -> None:
        if not self.use_memory:
            return
        conv = self._conv(claim, "precedent", 1)
        guard = policy.SEED_GUARDS.get(claim["id"], {}).get("guard", {})
        text = (f"Precedent {claim['id']} | band {band} | scope {_scope_text(guard)} | "
                f"decision {decision} | by {by} {at} | {learning}")
        got = self.meko.remember(conv, "desk-precedent", text,
                                 {"kind": "precedent", "case": claim["id"], "decision": decision,
                                  "band": band, "guard": guard, "by": by, "at": at})
        mid = (got.get("results") or [{}])[0].get("id")
        if mid:
            self.meko.promote(conv, [mid])

    def commit_learning(self, claim: dict, decision: str, note: str, learning: str,
                        by: str, at: str, band: str) -> None:
        if not self.use_memory:
            return
        conv = self._conv(claim, "precedent", 1)
        guard = policy.SEED_GUARDS.get(claim["id"], {}).get("guard", {})
        text = (f"Learning from {claim['id']} | band {band} | scope {_scope_text(guard)} | "
                f"decision {decision} | by {by} {at} | {learning}")
        got = self.meko.remember(conv, "desk-precedent", text,
                                 {"kind": "learning", "case": claim["id"], "decision": decision,
                                  "band": band, "guard": guard, "by": by, "at": at})
        mid = (got.get("results") or [{}])[0].get("id")
        if mid:
            self.meko.promote(conv, [mid])

    def artifact(self, claim: dict, markdown: str) -> str | None:
        conv = self._conv(claim, "adjudicate", 1)
        got = self.meko.artifact(conv, f"case-file-{claim['id']}.md", markdown)
        return got.get("content_hash")

    def finish_claim(self) -> None:
        pass

    def metrics(self) -> dict:
        try:
            return self.meko.metrics(self.conversations.get("__kb__"))
        except Exception as exc:  # keep the run going if metrics fail
            return {"error": str(exc)}


def trace_text(claim: dict, turns: list[dict]) -> str:
    lines = [f"# Case file {claim['id']} — {claim['product']}", "",
             f"Claim: {claim['symptom']}", f"Observation: {claim['observation']}", ""]
    for t in turns:
        lines.append(f"## {t['title']} — {t['agent']}")
        lines.append(f"- In: {t['input']}")
        lines.append(f"- Reasoning: {t['reasoning']}")
        lines.append(f"- Out: {t['output']}")
        if t["citations"]:
            lines.append(f"- Clauses: {', '.join('§' + c for c in t['citations'])}")
        lines.append("")
    return "\n".join(lines)
