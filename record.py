"""Record the silent walk-through used for the submission video.

    python3 record.py
Writes assets/due-process-demo.webm (about 90 seconds, 1280x800) and the still
frames the submission refers to.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8107
BASE = f"http://127.0.0.1:{PORT}/web/"
OUT = os.path.join(HERE, "assets")


def main() -> int:
    data = json.load(open(os.path.join(HERE, "web", "data", "run.json")))
    learning = next(c for c in data["cases"] if (c.get("precedent") or {}).get("kind") == "learning"
                    and not c.get("resume"))
    override = next(c for c in data["cases"] if (c.get("human") or {}).get("override")
                    and c.get("skipped_check"))
    resume = next(c for c in data["cases"] if c.get("resume"))

    os.makedirs(OUT, exist_ok=True)
    server = subprocess.Popen([sys.executable, "serve.py", "--port", str(PORT)], cwd=HERE,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.2)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1280, "height": 800},
                                      record_video_dir=os.path.join(OUT, "_video"),
                                      record_video_size={"width": 1280, "height": 800})
            page = ctx.new_page()
            page.goto(BASE, wait_until="networkidle")
            page.wait_for_timeout(2600)

            # 1. the desk, opened on the first claim
            page.click(f'.claims li[data-id="C-0001"]')
            page.wait_for_timeout(2600)

            # 2. a claim a person reversed, where a check was skipped
            page.click(f'.claims li[data-id="{override["id"]}"]')
            page.wait_for_timeout(3200)
            page.screenshot(path=os.path.join(OUT, "10-override.png"))
            page.mouse.wheel(0, 900)
            page.wait_for_timeout(2400)
            page.mouse.wheel(0, 900)
            page.wait_for_timeout(2000)
            page.mouse.wheel(0, 900)
            page.wait_for_timeout(2400)
            page.screenshot(path=os.path.join(OUT, "11-override-trace.png"))

            # 3. a claim decided by a learning, with the two-minute read
            page.click(f'.claims li[data-id="{learning["id"]}"]')
            page.wait_for_timeout(3600)
            page.screenshot(path=os.path.join(OUT, "12-learning.png"))
            page.locator(".stage details summary").nth(2).click()
            page.wait_for_timeout(2600)
            page.mouse.wheel(0, 700)
            page.wait_for_timeout(2600)

            # 4. shared memory
            page.click('#nav button[data-view="memory"]')
            page.wait_for_timeout(3400)
            page.screenshot(path=os.path.join(OUT, "13-memory.png"))
            page.mouse.wheel(0, 700)
            page.wait_for_timeout(2400)

            # 5. the claim that stopped and resumed
            page.click('#nav button[data-view="desk"]')
            page.wait_for_timeout(800)
            page.click(f'.claims li[data-id="{resume["id"]}"]')
            page.wait_for_timeout(3000)
            page.locator("#detail details summary").first.click()
            page.wait_for_timeout(2800)
            page.screenshot(path=os.path.join(OUT, "14-resume.png"))
            page.mouse.wheel(0, 600)
            page.wait_for_timeout(2400)

            # 6. the auditor
            page.click('#nav button[data-view="audit"]')
            page.wait_for_timeout(3600)
            page.screenshot(path=os.path.join(OUT, "15-audit.png"))
            page.mouse.wheel(0, 800)
            page.wait_for_timeout(2800)

            # 7. method, long enough to read the limits
            page.click('#nav button[data-view="method"]')
            page.wait_for_timeout(3000)
            page.mouse.wheel(0, 600)
            page.wait_for_timeout(3200)
            page.screenshot(path=os.path.join(OUT, "16-method.png"))

            video = page.video
            ctx.close()
            path = video.path()
            target = os.path.join(OUT, "due-process-demo.webm")
            os.replace(path, target)
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=5)

    size = os.path.getsize(target) // 1024
    print(f"wrote {target} ({size} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
