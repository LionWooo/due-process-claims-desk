"""The desk's reasoning rules, kept apart from the context layer.

Two ideas worth naming:

* **Facts** are read off a claim exactly once. Every agent works from the same
  facts, so a later stage cannot quietly disagree with an earlier one.
* **Guards** are how a person's sentence becomes something a machine can apply
  next time. A learning is stored as the human's words plus a small, readable
  scope. The trace shows both, so nobody has to guess which one decided.
"""

from __future__ import annotations

import datetime as dt
import re

TODAY = dt.date(2026, 12, 9)


def _d(value: str | None) -> dt.date | None:
    return dt.date.fromisoformat(value) if value else None


def months_later(start: dt.date, months: int) -> dt.date:
    year = start.year + (start.month - 1 + months) // 12
    month = (start.month - 1 + months) % 12 + 1
    day = min(start.day, [31, 29 if year % 4 == 0 and (year % 100 or year % 400 == 0) else 28,
                          31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])
    return dt.date(year, month, day)


def facts(claim: dict) -> dict:
    """Everything a decision may rely on, in one place."""
    delivered = _d(claim["delivered"])
    reported = _d(claim["reported"])
    fault_start = _d(claim.get("fault_start"))
    window_months = 12 if claim["category"] == "accessory" else 24
    expiry = months_later(delivered, window_months)
    observation = claim["observation"].lower()
    cause = claim["cause"]

    impact_point = ("impact point" in observation or "impact scuff" in observation) \
        and "no impact" not in observation
    seal_failed_first = ("seal had failed first" in observation
                         or "adhesive separated" in observation
                         or "seal failed before" in observation)
    cosmetic_only = claim["cause"] == "wear" or (
        "scratches" in observation and "only" in observation)
    third_party = claim["repair_by"] == "third_party" or "local shop" in observation
    refunded_order = claim.get("order_status") in ("refunded", "cancelled")
    proof = ("receipt" if claim["receipt"]
             else "serial" if claim["serial_match"] and not refunded_order
             else "none")
    late_days = (reported - fault_start).days if fault_start else None

    return {
        "delivered": delivered, "reported": reported, "fault_start": fault_start,
        "window_months": window_months, "expiry": expiry,
        "in_window": delivered <= TODAY <= expiry,
        "proof": proof, "receipt": claim["receipt"],
        "serial_match": claim["serial_match"], "refunded_order": refunded_order,
        "third_party": third_party, "impact_point": impact_point,
        "seal_failed_first": seal_failed_first, "cosmetic_only": cosmetic_only,
        "functional": claim["functional"], "cause": cause,
        "add_on": claim["add_on"], "photos": claim["photos"],
        "price": claim["price"], "band": claim["band"], "late_days": late_days,
        "repair_by": claim["repair_by"], "order_status": claim.get("order_status"),
        "over_2m": claim["price"] > 2_000_000,
    }


def remedy(price: int) -> str:
    if price >= 800_000:
        return "replacement"
    if price >= 300_000:
        return "repair first, refund if the part is not repairable"
    return "repair or replace, the customer's choice"


def clause_for(outcome: str, f: dict) -> list[str]:
    """Which clause the base rule leaned on. Used for the citation check."""
    if not f["in_window"]:
        return ["2.1"]
    if f["band"]:
        return ["2.6"]
    if f["proof"] == "none":
        return ["2.2"]
    if f["third_party"] and not f["functional"]:
        return ["2.7"]
    if f["cosmetic_only"]:
        return ["2.3"]
    if f["seal_failed_first"]:
        return ["2.5"]
    if f["cause"] in ("accidental", "liquid"):
        return ["2.9"] if f["add_on"] else ["2.4"]
    return ["2.3", "2.8"]


def base_decision(f: dict) -> dict:
    """The policy, applied without precedent.

    Four kinds of facts come back as escalate: the policy either sets no
    outcome for them (2.6) or asks for a judgment the desk's rule set does not
    make on its own. Those are the bands, and precedent is what fills them.
    """
    if not f["in_window"]:
        return {"outcome": "refuse", "clause": "2.1",
                "why": f"Delivered {f['delivered']} and covered for {f['window_months']} months, "
                       f"so the window closed on {f['expiry']}."}
    if f["band"]:
        return {"outcome": "escalate", "clause": "2.6",
                "why": f"These facts sit in band {f['band']}; the policy sets no outcome and "
                       f"precedent must decide."}
    if f["proof"] == "none":
        return {"outcome": "refuse", "clause": "2.2",
                "why": ("The serial matches an order that was refunded, which is not proof (2.2)."
                        if f["refunded_order"] else
                        "No receipt and no order record matches the serial.")}
    if f["third_party"] and not f["functional"]:
        return {"outcome": "refuse", "clause": "2.7",
                "why": "A third party repaired the affected part before the fault was reported."}
    if f["cosmetic_only"]:
        return {"outcome": "refuse", "clause": "2.3",
                "why": "The fault does not stop the device working; that is cosmetic wear."}
    if f["seal_failed_first"]:
        return {"outcome": "approve", "clause": "2.5",
                "why": "The seal failed before the liquid arrived, so the predominant cause is a defect.",
                "remedy": remedy(f["price"])}
    if f["cause"] in ("accidental", "liquid"):
        if f["add_on"] and f["functional"]:
            return {"outcome": "approve", "clause": "2.9",
                    "why": "AD-2 covers this liquid damage and the device still powers on.",
                    "remedy": remedy(f["price"]), "excess": 49_000}
        return {"outcome": "refuse", "clause": "2.4",
                "why": "Accidental damage is only covered with AD-2."}
    return {"outcome": "approve", "clause": "2.3",
            "why": "A defect inside the coverage window, with proof of purchase.",
            "remedy": remedy(f["price"])}


def guard_matches(guard: dict, f: dict, claim: dict) -> bool:
    for key, want in guard.items():
        if key == "late_days_max":
            if f["late_days"] is None or f["late_days"] > want:
                return False
        elif key == "late_days_min":
            if f["late_days"] is None or f["late_days"] < want:
                return False
        elif key == "observation_contains":
            if want.lower() not in claim["observation"].lower():
                return False
        else:
            got = f.get(key)
            if got != want:
                return False
    return True


def guard_text(guard: dict) -> str:
    bits = []
    for key, want in guard.items():
        bits.append({
            "repair_by": f"repair by {want}",
            "order_status": f"order {want}",
            "receipt": "no receipt" if want is False else "receipt held",
            "late_days_max": f"reported within {want} days",
            "late_days_min": f"reported after {want} days",
            "observation_contains": f"observation mentions '{want}'",
        }.get(key, f"{key} = {want}"))
    return "; ".join(bits)


SEED_GUARDS = {
    "C-0013": {"band": "B3", "guard": {"serial_match": True}},
    "C-0014": {"band": "B2", "guard": {"observation_contains": "hairline"}},
    "C-0015": {"band": "B1", "guard": {"late_days_max": 40}},
    "C-0016": {"band": "B4", "guard": {"observation_contains": "seal"}},
    "C-0012": {"band": "impact", "guard": {"observation_contains": "impact point"}},
    "C-0025": {"band": "B1", "guard": {"repair_by": "third_party"}},
    "C-0027": {"band": "B3", "guard": {"order_status": "refunded"}},
}


def query_for(claim: dict) -> str:
    """The problem signature the desk searches with.

    Two parts, on purpose: the band narrows the search to decisions that were
    written about this kind of question, and the facts pick among them. Built
    from the failure, not the customer's wording, so two customers describing
    the same fault land on the same precedent.
    """
    from .corpus import BAND_LABEL
    facts_part = f"{claim['product']} — {claim['symptom']} — {claim['observation']}"
    if claim["band"]:
        return f"band {claim['band']} {BAND_LABEL.get(claim['band'], '')} — {facts_part}"[:500]
    return f"{facts_part} — cause {claim['cause']} — {'works' if claim['functional'] else 'does not work'}"[:500]
