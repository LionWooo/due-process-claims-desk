"""End-to-end checks of the Due Process page in headless Chromium.

    python3 e2e.py [--shots-dir assets]

Requires the Debian libraries under /workspace/.libs on LD_LIBRARY_PATH, as
the other browser work in this workspace does.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8104
BASE = f"http://127.0.0.1:{PORT}/web/"

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (("  — " + str(detail)) if detail and not ok else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots-dir", default="assets")
    args = ap.parse_args()
    os.makedirs(args.shots_dir, exist_ok=True)

    data = json.load(open(os.path.join(HERE, "web", "data", "run.json")))
    cases = {c["id"]: c for c in data["cases"]}
    learning_case = next(c for c in data["cases"] if (c.get("precedent") or {}).get("kind") == "learning"
                         and not c.get("resume"))
    resume_case = next(c for c in data["cases"] if c.get("resume"))
    override_case = next(c for c in data["cases"] if (c.get("human") or {}).get("override"))
    skipped_case = next(c for c in data["cases"] if c.get("skipped_check"))

    server = subprocess.Popen([sys.executable, "serve.py", "--port", str(PORT)], cwd=HERE,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.2)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 940})
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(BASE, wait_until="networkidle")
            page.wait_for_selector(".claims li")

            check("page loads the recorded run", page.locator("#run-stamp").inner_text().startswith("run"))
            check("thirty claims are listed", page.locator(".claims li").count() == 30,
                  page.locator(".claims li").count())
            check("the rail counts 7 human decisions", page.locator("#stat-human").inner_text() == "7",
                  page.locator("#stat-human").inner_text())
            check("a default case is selected", page.locator(".case-head h1").count() == 1)

            # search
            page.fill("#search", "impact point")
            page.wait_for_timeout(250)
            n = page.locator(".claims li").count()
            check("search narrows the list", 0 < n < 30, n)
            page.fill("#search", "")
            page.wait_for_timeout(250)

            # filters
            page.click('#filters .chip[data-filter="band"]')
            page.wait_for_timeout(200)
            band_rows = page.locator(".claims li").count()
            check("band filter shows the band claims", band_rows == 12, band_rows)
            page.click('#filters .chip[data-filter="person"]')
            page.wait_for_timeout(200)
            person_rows = page.locator(".claims li").count()
            check("person filter shows human decisions", person_rows == 7, person_rows)
            page.click('#filters .chip[data-filter="all"]')
            page.wait_for_timeout(200)

            # the learning case
            page.click(f'.claims li[data-id="{learning_case["id"]}"]')
            page.wait_for_timeout(300)
            head = page.locator(".case-head").inner_text()
            check("selected claim renders", learning_case["id"] in head, head[:80])
            check("the verdict word is shown", learning_case["outcome"].upper() in head.upper())
            plain = page.locator("#sec-read ol.plain li").all_inner_texts()
            check("the two-minute read has its sentences", len(plain) >= 4, len(plain))
            check("the read names the precedent case",
                  any((learning_case["precedent"] or {}).get("case", "zz") in s for s in plain))
            check("the read says who changed the desk",
                  any((learning_case.get("precedent") or {}).get("by", "zz") in s for s in plain))
            stages = page.locator(".stages .stage").count()
            check("every stage of the trace is drawn", stages == len(learning_case["turns"]), stages)
            check("the decision stage is marked", page.locator(".stage.decision").count() == 1)
            page.locator(".stage details summary").first.click()
            page.wait_for_timeout(150)
            check("retrieved context expands", page.locator(".retrieved li").count() > 0)
            page.screenshot(path=os.path.join(args.shots_dir, "01-learning-case.png"), full_page=True)

            # the override case shows the human card
            page.click(f'.claims li[data-id="{override_case["id"]}"]')
            page.wait_for_timeout(300)
            body = page.locator("#detail").inner_text()
            check("the person is named on an overridden claim", "reviewer" in body)
            page.screenshot(path=os.path.join(args.shots_dir, "02-override.png"), full_page=True)

            # a skipped check is flagged on the case that skipped one
            page.click(f'.claims li[data-id="{skipped_case["id"]}"]')
            page.wait_for_timeout(300)
            check("the skipped check is flagged",
                  "skipped check" in page.locator("#detail").inner_text().lower())
            page.screenshot(path=os.path.join(args.shots_dir, "02b-skipped.png"), full_page=True)

            # the resume case
            page.click(f'.claims li[data-id="{resume_case["id"]}"]')
            page.wait_for_timeout(300)
            body = page.locator("#detail").inner_text()
            check("the resume banner explains the stop", "stopped once" in body.lower())
            check("the resume card counts reused stages", "Recovered" in body)
            page.screenshot(path=os.path.join(args.shots_dir, "03-resume.png"), full_page=True)

            # memory view
            page.click('#nav button[data-view="memory"]')
            page.wait_for_timeout(300)
            mems = page.locator(".mem").count()
            check("shared memory lists all seven", mems == 7, mems)
            page.screenshot(path=os.path.join(args.shots_dir, "04-memory.png"), full_page=True)
            page.locator(".mem [data-goto]").first.click()
            page.wait_for_timeout(300)
            check("a memory links to the claim that read it",
                  page.locator("#view-desk").is_visible())

            # auditor
            page.click('#nav button[data-view="audit"]')
            page.wait_for_timeout(300)
            audit = page.locator("#audit-body").inner_text().lower()
            check("the arm table is present", "retrieved + collective memory" in audit)
            check("consistency is reported", "repeat claims" in audit)
            check("the propagation cards are present", "where a person changed the desk" in audit)
            page.screenshot(path=os.path.join(args.shots_dir, "05-audit.png"), full_page=True)

            # method
            page.click('#nav button[data-view="method"]')
            page.wait_for_timeout(250)
            method = page.locator("#method-body").inner_text()
            check("the method page states the limits", "do not claim" in method)
            check("the method page names Meko", "Meko" in method)
            page.screenshot(path=os.path.join(args.shots_dir, "06-method.png"), full_page=True)

            # mobile
            page.set_viewport_size({"width": 390, "height": 844})
            page.click('#nav button[data-view="desk"]')
            page.wait_for_timeout(300)
            check("mobile keeps the list and the detail", page.locator(".claims li").count() == 30)
            page.screenshot(path=os.path.join(args.shots_dir, "07-mobile.png"), full_page=True)

            check("no console errors", not errors, errors[:3])
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=5)

    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n{passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
