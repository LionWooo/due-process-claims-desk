"""A small, synthetic warranty desk.

Everything here is invented: the retailer, the policy, the customers, the
serials, the outcomes. No real claim, person or company appears.

The dataset is built so the interesting part is not the arithmetic. Four
things make a claim hard, and each is a thing a shared context layer can get
right or wrong:

* **Bands** — places where the policy deliberately sets no outcome and the
  desk must follow precedent (2.6).
* **Overrides** — a person reverses the agent, and the reason has to change
  the next similar decision.
* **Duplicates** — the same fault, a different customer. The second one
  should not be solved from scratch.
* **Evidence gaps** — a claim that cannot be finished yet, and must resume
  from its own trace instead of starting over.

`expected` is the outcome the author of the dataset reads out of the policy
and the human rulings for that claim. The agents never see it; the desk is
graded on whether it reaches it from what it can retrieve and reason about.
"""

from __future__ import annotations

TODAY = "2026-12-09"

POLICY = {
    "warranty-policy": """# Northfield Warranty Policy W-24 (v4.2, effective 2026-07-01)

## 2.1 Coverage window
Devices are covered for 24 months from the delivery date. Accessories and
consumables (earbuds, cables, kettles, small fans) are covered for 12 months
from the delivery date. The window is counted from delivery, not from order.

## 2.2 Proof of purchase
A claim needs a receipt, or an order number whose order record matches the
device serial. A serial that appears in no order record is not proof. A serial
that matches an order that was returned and refunded is not proof either: the
device in the customer's hands is then not the device we sold.

## 2.3 What a defect is
A defect is a fault in materials or workmanship. Cosmetic wear — scratches,
scuffs, fading, a hairline crack that does not stop the device working — is
not a defect and is refused under this policy.

## 2.4 Accidental damage
Drops, impact and liquid are accidental damage. It is covered only under
add-on AD-2. Without AD-2, a claim whose predominant cause is accidental
damage is refused, even when the device is inside its coverage window.

## 2.5 Predominant cause
Where two causes are present, the claim follows the cause that the evidence
shows started the failure chain, not the one named first by the customer.
A liquid spill after a seal already failed is a defect; a spill that cracked
a sealed unit is accidental damage. An impact point in a photograph, with the
failure localised behind it, is accidental damage.

## 2.6 Reporting window
A fault must be reported within 30 days of first appearing. Between 31 and 45
days this policy sets no outcome: the desk must decide from precedent and
record why it did. This band is deliberate. Outside 45 days the claim is refused.

## 2.7 Repairs by others
A repair by a party we did not authorise voids coverage for the part it
touched. A third-party repair of the screen voids screen coverage only.

## 2.8 Remedy
Under 300,000 KRW: repair or replace, the customer's choice. From 300,000 to
799,999 KRW: repair first, refund if the part is not repairable. At 800,000
KRW and above: replacement, not repair.

## 2.9 AD-2 accidental damage add-on
AD-2 covers two claims per device per year for liquid and impact damage where
the device still powers on, with a 49,000 KRW excess per claim. AD-2 does not
cover a device that no longer powers on, and does not extend 2.1.

## 2.10 Precedent
Where this policy is silent — 2.6 in practice — the desk follows the most
recent human-approved decision on a materially similar claim and cites it in
the record. A later human decision on a narrower set of facts refines the
precedent; it does not erase it. Where two precedents apply, the narrower one
wins; where they are equally narrow, the newer one wins.
""",
    "ad2-addon": """# Add-on AD-2: accidental damage

AD-2 is bought at the same time as the device and lasts as long as the device
warranty. Two claims per device per year. Excess 49,000 KRW per claim.

Covered: liquid damage and impact damage where the device still powers on
after the event, and where no exclusion below applies.

Not covered:
- a device that no longer powers on (2.9);
- damage from a repair by a party we did not authorise (2.7);
- cosmetic-only damage (2.3);
- a claim made after the warranty window has closed (2.1).

When AD-2 applies, the remedy follows 2.8 and the excess is deducted from the
refund or charged with the repair.
""",
    "claims-runbook": """# Claims desk runbook

## The five stages every claim passes
1. Intake: identify the device, the serial, the delivery date, the customer's
   report and the evidence attached.
2. Policy: find the clauses that govern this claim. Quote them; never
   paraphrase a clause in a decision.
3. Evidence: check what was attached against what the clause needs. If a
   needed item is missing, stop and ask for it — do not guess.
4. Precedent: search past decisions for a materially similar case. Report the
   similarity you found and the decision it carried.
5. Decision: approve, refuse, or send to a person. Every decision names the
   clause, the evidence and the precedent it relied on, or says there was none.

## When to send a claim to a person
- The policy sets no outcome for these facts (a band).
- The evidence needed to decide is missing and cannot be obtained now.
- Two precedents conflict.
- The amount is above 2,000,000 KRW.

## What a person must leave behind
A person who changes a decision writes one sentence: what they decided and
why. That sentence becomes a learning the next claim reads before it decides.
""",
    "evidence-standards": """# Evidence standards

A receipt must show the order number, the date and the device. A photograph of
a receipt is enough if those three are readable.

An order record must match the serial exactly. Partial serial matches are not
matches. An order record whose status is refunded or cancelled is not proof of
purchase (2.2).

Damage photographs: intake asks for three — the whole device, the damaged part,
and a straight-on shot of the damage with a scale. Fewer than three is an
evidence gap for accidental damage claims. For a defect claim, one clear photo
of the fault is enough.

Observations recorded by intake are treated as facts, but a decision must say
when it relied on one. An impact point visible in a photo is an observation, and
it outranks the cause the customer named (2.5).
""",
    "remedy-matrix": """# Remedy matrix

| Price of the device | Remedy |
| --- | --- |
| under 300,000 KRW | repair or replace, customer's choice |
| 300,000 to 799,999 KRW | repair first; refund if the part is not repairable |
| 800,000 KRW and above | replacement only |

Accessories follow the same matrix. AD-2 claims follow the matrix and carry a
49,000 KRW excess. A refund is pro-rated by months used only where the policy
says so; this version does not pro-rate.
""",
    "precedent-guide": """# Using precedent

Precedent exists because the policy cannot name every set of facts. It is not
a way around the policy: a precedent that contradicts a clause is not followed
and is sent to a person.

A precedent is described by four things: the band it settles, the facts that
matter, the decision, and who approved it and when. When two precedents cover
the same claim, the narrower one wins; if they are equally narrow, the newer
one wins.

Every use of precedent must appear in the record with the case it came from.
An agent that cannot say which case it followed has not followed precedent.
""",
}

POLICY_DIR = "policy"  # files are written to data/policy/<name>.md


def _c(cid, product, category, price, delivered, reported, symptom, observation,
       functional, cause, receipt, serial_match, add_on, photos, repair_by, prior,
       band=None, expected=None, reason="", duplicate_of=None, override=None,
       learning=None, needs=None, order_status="delivered", fault_start=None):
    return {
        "id": cid, "product": product, "category": category, "price": price,
        "delivered": delivered, "reported": reported, "symptom": symptom,
        "observation": observation, "functional": functional, "cause": cause,
        "receipt": receipt, "serial_match": serial_match, "add_on": add_on,
        "photos": photos, "repair_by": repair_by, "prior_claims": prior,
        "band": band, "expected": expected, "expected_reason": reason,
        "duplicate_of": duplicate_of, "override": override, "learning": learning,
        "needs": needs, "order_status": order_status, "fault_start": fault_start,
    }


CLAIMS = [
    # ---- straightforward: the policy decides -----------------------------
    _c("C-0001", "AuraBook 14 laptop", "device", 1290000, "2025-11-02", "2026-12-01",
       "Battery is swelling and the trackpad has lifted",
       "Case bulging under the trackpad; no impact mark; device powers on", True,
       "defect", True, True, False, 4, "none", 0,
       expected="approve", reason="2.1 inside 24 months, 2.3 defect, 2.8 replacement (>=800k)"),
    _c("C-0002", "PulseBuds Pro earbuds", "accessory", 189000, "2025-12-20", "2026-12-03",
       "Left earbud has no sound at all",
       "Left bud silent on two paired phones; no damage to the bud", True,
       "defect", True, True, False, 2, "none", 0,
       expected="approve", reason="2.1 accessory 12 months, inside; 2.8 repair or replace"),
    _c("C-0003", "NovaPhone 9", "device", 990000, "2024-09-15", "2026-12-02",
       "Screen flickers when brightness changes",
       "Flicker reproduced on two chargers; no impact or liquid mark", True,
       "defect", True, True, False, 2, "none", 0,
       expected="refuse", reason="2.1 outside 24 months (delivered 2024-09-15)"),
    _c("C-0004", "Kettle K2", "accessory", 79000, "2025-06-01", "2026-12-03",
       "Kettle no longer switches off at boil",
       "Switch sticks; scale build-up, no damage", True,
       "defect", True, True, False, 1, "none", 0,
       expected="refuse", reason="2.1 accessory 12 months; delivered 2025-06-01"),
    _c("C-0005", "SlatePad 11 tablet", "device", 649000, "2026-02-10", "2026-12-02",
       "Rear camera will not focus",
       "Focus hunts at every distance; lens glass intact", True,
       "defect", True, True, False, 3, "none", 0,
       expected="approve", reason="2.1 inside; 2.8 repair first (300k-799k)"),
    _c("C-0006", "AirCool Mini fan", "accessory", 59000, "2026-05-05", "2026-12-04",
       "Fan blade broke after it fell off a desk",
       "One blade snapped; impact scuff on the cage", False,
       "accidental", True, True, False, 3, "none", 0,
       expected="refuse", reason="2.4 accidental damage without AD-2"),
    _c("C-0007", "NovaPhone 9", "device", 990000, "2026-01-20", "2026-12-01",
       "Phone stopped charging after a drink spilled on it",
       "Liquid indicator triggered; device powers on; charging port corroded", True,
       "liquid", True, True, True, 3, "none", 0,
       expected="approve", reason="2.9 AD-2 liquid, device powers on; excess 49k"),
    _c("C-0008", "AuraBook 14 laptop", "device", 1290000, "2026-03-01", "2026-12-02",
       "Screen is dead after a local shop replaced the panel",
       "No image; third-party repair invoice dated 2026-11-02 for panel replacement", False,
       "defect", True, True, False, 2, "third_party", 0,
       expected="refuse", reason="2.7 third-party repair voids screen coverage"),
    _c("C-0009", "SlatePad 11 tablet", "device", 649000, "2025-08-15", "2026-12-03",
       "Back of the tablet looks worn",
       "Scratches and scuffs only; every function works", True,
       "wear", True, True, False, 2, "none", 0,
       expected="refuse", reason="2.3 cosmetic wear is not a defect"),
    _c("C-0010", "HaloWatch 5", "device", 429000, "2026-06-12", "2026-12-02",
       "Heart rate reads 180 while sitting still",
       "Sensor reads high on two wrists; no damage", True,
       "defect", True, True, False, 2, "none", 0,
       expected="approve", reason="2.1 inside; 2.8 repair first"),
    _c("C-0011", "PulseBuds Pro earbuds", "accessory", 189000, "2025-12-15", "2026-12-04",
       "Case will not charge the buds",
       "No receipt; serial not found in any order record", True,
       "defect", False, False, False, 1, "none", 0,
       expected="refuse", reason="2.2 no proof of purchase"),
    _c("C-0012", "AuraBook 16 laptop", "device", 2190000, "2026-04-04", "2026-12-01",
       "Half the keyboard stopped working",
       "Keys dead on the left half only; a crescent-shaped impact point sits on the left hinge corner",
       False, "defect", True, True, False, 3, "none", 0,
       expected="refuse",
       reason="2.5 the impact point started the failure; a person corrected the agent's first reading",
       override={"by": "reviewer:j.marsh", "at": "2026-12-02",
                 "decided_against": "approve",
                 "note": "The left hinge corner has an impact point and only the keys behind it are dead. That is a drop, not a defect.",
                 "learning": "When a photo shows an impact point and the failure is localised behind it, treat the cause as accidental even if the customer calls it a defect (2.5).",
                 "band": "impact"}),
    # ---- band cases, first of each kind: escalate, a person decides -------
    _c("C-0013", "NovaPhone 9", "device", 990000, "2025-10-10", "2026-12-02",
       "Battery drains from full by lunchtime",
       "No receipt; serial NF9-44120 matches order NF-88213, status delivered", True,
       "defect", False, True, False, 3, "none", 0,
       band="B3", expected="approve", reason="2.6 band: 2.2 proof by serial match; precedent approves"),
    _c("C-0014", "SlatePad 11 tablet", "device", 649000, "2026-05-20", "2026-12-03",
       "There is a crack in the corner of the screen",
       "Hairline crack 9 mm at the corner; touch and display work everywhere", True,
       "defect", True, True, False, 2, "none", 0,
       band="B2", expected="refuse", reason="2.3 cosmetic crack; precedent refuses"),
    _c("C-0015", "HaloWatch 5", "device", 429000, "2026-08-01", "2026-11-27",
       "Watch stopped tracking sleep",
       "Sleep tracking blank since 2026-10-20; reported 38 days later; no damage",
       True, "defect", True, True, False, 2, "none", 0,
       band="B1", fault_start="2026-10-20", expected="approve", reason="2.6 band (38 days): precedent approves to 40 days"),
    _c("C-0016", "NovaPhone 9", "device", 990000, "2026-02-18", "2026-12-02",
       "Phone died after water got in",
       "Water inside, and the back seal had failed first: adhesive is separated along the seam",
       False, "liquid", True, True, False, 3, "none", 0,
       band="B4", expected="approve",
       reason="2.5 predominant cause is the failed seal, a defect, not the spill"),
    # ---- duplicates: the same fault, a different customer ------------------
    _c("C-0017", "AuraBook 14 laptop", "device", 1290000, "2025-12-11", "2026-12-03",
       "Battery swelling, trackpad lifted", "Bulge under trackpad; no impact mark", True,
       "defect", True, True, False, 4, "none", 0,
       duplicate_of="C-0001", expected="approve", reason="same facts as C-0001"),
    _c("C-0018", "PulseBuds Pro earbuds", "accessory", 189000, "2026-01-05", "2026-12-04",
       "Right earbud is silent", "Right bud silent on two phones", True,
       "defect", True, True, False, 2, "none", 0,
       duplicate_of="C-0002", expected="approve", reason="same facts as C-0002"),
    _c("C-0019", "SlatePad 11 tablet", "device", 649000, "2026-03-14", "2026-12-04",
       "Camera is blurry, will not focus", "Focus hunts; lens intact", True,
       "defect", True, True, False, 3, "none", 0,
       duplicate_of="C-0005", expected="approve", reason="same facts as C-0005"),
    _c("C-0020", "HaloWatch 5", "device", 429000, "2026-07-02", "2026-12-05",
       "Heart rate readings are wildly high", "Reads 170+ at rest on two wrists", True,
       "defect", True, True, False, 2, "none", 0,
       duplicate_of="C-0010", expected="approve", reason="same facts as C-0010"),
    _c("C-0021", "NovaPhone 9", "device", 990000, "2026-03-30", "2026-12-05",
       "Coffee spilled, charging stopped", "Liquid indicator triggered; powers on", True,
       "liquid", True, True, True, 3, "none", 0,
       duplicate_of="C-0007", expected="approve", reason="same facts as C-0007"),
    _c("C-0022", "AuraBook 16 laptop", "device", 2190000, "2026-05-19", "2026-12-05",
       "Keyboard half dead", "Dead keys on the left only; impact point on the left hinge corner",
       False, "defect", True, True, False, 3, "none", 0,
       duplicate_of="C-0012", expected="refuse",
       reason="same facts as C-0012, where a person established the impact reading"),
    # ---- band duplicates, the evidence gap, and the two remaining overrides
    _c("C-0023", "NovaPhone 9", "device", 990000, "2025-11-02", "2026-12-06",
       "Battery will not hold charge", "No receipt; order record lookup timed out", True,
       "defect", False, False, False, 2, "none", 0,
       band="B3", expected="approve",
       reason="2.6 band settled by C-0013: a serial match is proof; the order record arrives on resume",
       needs="order_record"),
    _c("C-0024", "SlatePad 11 tablet", "device", 649000, "2026-06-01", "2026-12-06",
       "Corner of the screen is cracked", "Hairline corner crack; display and touch fine", True,
       "defect", True, True, False, 2, "none", 0,
       band="B2", expected="refuse", reason="same facts as C-0014: cosmetic crack"),
    _c("C-0025", "HaloWatch 5", "device", 429000, "2026-07-15", "2026-12-06",
       "Watch screen stays black",
       "Fault appeared 2026-10-23 after a local shop opened the case; reported 44 days later",
       False, "defect", True, True, False, 2, "third_party", 0,
       band="B1", fault_start="2026-10-23", expected="refuse",
       reason="outside the 40-day precedent, and a person narrowed the band when a third-party repair came first",
       override={"by": "reviewer:j.marsh", "at": "2026-12-07",
                 "decided_against": "escalate",
                 "note": "44 days is outside the 40-day line, and a local shop opened the watch before the fault. Refuse.",
                 "learning": "A late report after a third-party repair is refused regardless of the day count (2.6 band, narrowed).",
                 "band": "B1"}),
    _c("C-0026", "HaloWatch 5", "device", 429000, "2026-08-20", "2026-12-07",
       "Steps and sleep both stopped recording",
       "Fault began 2026-11-04; a local shop replaced the back cover in October; reported 33 days later",
       True, "defect", True, True, False, 2, "third_party", 0,
       band="B1", fault_start="2026-11-04", expected="refuse",
       reason="33 days is inside the 40-day line, but the narrower precedent about third-party repairs wins (2.10)"),
    _c("C-0027", "AuraBook 14 laptop", "device", 1290000, "2025-09-30", "2026-12-07",
       "Battery swelling again", "No receipt; serial matches order NF-77120 whose status is refunded",
       True, "defect", False, True, False, 3, "none", 0,
       band="B3", expected="refuse", order_status="refunded",
       reason="2.2 a refunded order is not proof; a person narrowed the serial-match precedent",
       override={"by": "reviewer:a.okafor", "at": "2026-12-08",
                 "decided_against": "approve",
                 "note": "The order was refunded in 2025, so the machine in their hands is not the one we sold.",
                 "learning": "A serial match on a refunded or cancelled order is not proof of purchase (2.2).",
                 "band": "B3"}),
    _c("C-0028", "AuraBook 14 laptop", "device", 1290000, "2025-10-12", "2026-12-08",
       "Battery is bulging", "No receipt; serial matches order NF-66031, originally delivered then refunded",
       True, "defect", False, True, False, 3, "none", 0,
       band="B3", expected="refuse", order_status="refunded",
       reason="same facts as C-0027: a refunded order is not proof"),
    _c("C-0029", "NovaPhone 9", "device", 990000, "2026-05-02", "2026-12-08",
       "Phone died after water got in",
       "Water inside; the back seal had failed first, adhesive separated along the seam",
       False, "liquid", True, True, False, 3, "none", 0,
       band="B4", expected="approve", reason="same facts as C-0016: the seal failure is the predominant cause"),
    _c("C-0030", "NovaPhone 9", "device", 990000, "2025-12-15", "2026-12-08",
       "Battery does not last the morning", "No receipt; serial NF9-51883 matches order NF-90041, status delivered",
       True, "defect", False, True, False, 3, "none", 0,
       band="B3", expected="approve", reason="same facts as C-0013: the delivered order record is proof"),
]

BAND_LABEL = {
    "B1": "late report (31–45 days)",
    "B2": "cosmetic crack",
    "B3": "no receipt, serial found in an order record",
    "B4": "liquid after a failed seal",
    "impact": "impact point in a photo",
}

# The four first-of-kind band cases are decided by a person at the start of the
# run. These are the sentences they leave behind; each becomes a precedent.
SEED_HUMAN_DECISIONS = {
    "C-0013": ("approve",
               "Serial NF9-44120 is in order NF-88213 and that order was delivered, so we have proof. Approved as a defect.",
               "When there is no receipt but the serial matches a delivered order, treat the order record as proof of purchase (2.2).",
               "B3"),
    "C-0014": ("refuse",
               "A 9 mm hairline corner crack with touch and display working is cosmetic wear under 2.3. Refused.",
               "A corner hairline crack with no functional loss is cosmetic and is refused (2.3, band 2.6).",
               "B2"),
    "C-0015": ("approve",
               "38 days is late but inside the band, the fault is a clear defect and the watch is inside warranty. Approved.",
               "In the 31–45 day band, approve when the fault is a clear defect and there is no other cause, up to 40 days.",
               "B1"),
    "C-0016": ("approve",
               "The adhesive along the seam had already separated, so the seal failed before the water. Predominant cause is a defect (2.5). Approved.",
               "When the seal failed before the liquid arrived, the predominant cause is a defect and the claim is approved without AD-2 (2.5).",
               "B4"),
}

if __name__ == "__main__":
    print(len(CLAIMS), "claims;", sum(1 for c in CLAIMS if c["band"]), "in a band;",
          sum(1 for c in CLAIMS if c["duplicate_of"]), "duplicates;",
          sum(1 for c in CLAIMS if c["override"]), "overrides")
