"""Production smoke test for YatraIQ 5.1 (Vercel + Render).

Verifies the live public website with a real browser: home headline, guided demo
inject, hosted OCR from an empty textarea, confirmation gate, ripple graph,
RescueKit, live Sarvam assistant with evidence panel, and a revocable share link.
Writes a redacted log to docs/evidence/production-smoke.log (no secrets).
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "https://yatra-iq-5-0-7i6p-dusky.vercel.app"
API = "https://yatraiq-5-0.onrender.com"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "evidence" / "production-smoke.log"

lines: list[str] = []


def out(msg: str) -> None:
    print(msg, flush=True)
    lines.append(msg)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def api(method: str, path: str, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read().decode())


def main() -> int:
    out(f"== Production browser verification {datetime.now(timezone.utc).isoformat()} ==")
    api("GET", "/api/health")
    try:
        api("GET", "/api/journeys/not-a-demo")
        out("non-demo journey guard: UNEXPECTED_ALLOWED")
    except urllib.error.HTTPError as e:
        out(f"non-demo journey guard: {e.code}")
    ocr = api("GET", "/api/ocr/status")
    out(f"backend ocr status: mode={ocr.get('mode')} browser_fallback={ocr.get('browser_ocr_fallback')}")
    ai = api("GET", "/api/ai/status")
    out(
        "backend ai: mode={} sarvam_configured={} strands_pkg={} strands_active={} tools={}".format(
            ai.get("mode"), ai.get("sarvam", {}).get("configured"), ai.get("strands_package_installed"),
            ai.get("strands_active"), len(ai.get("strands_tools", [])),
        )
    )
    api("POST", "/api/demo/reset", {})
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        errs: list[str] = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))

        pg.goto(BASE, wait_until="domcontentloaded", timeout=90000)
        pg.wait_for_selector("h1", timeout=45000)
        out("home h1: " + " ".join(pg.locator("h1").first.inner_text().split())[:120])
        out(f"CTA count: {pg.get_by_role('link', name='Launch Winter Rescue Demo').count()}")

        pg.goto(BASE + "/demo", wait_until="domcontentloaded", timeout=90000)
        pg.get_by_role("button", name="Load Demo Journey").click()
        pg.wait_for_selector("text=Revision:", timeout=60000)
        pg.get_by_role("button", name="Go to step 2").click()
        pg.get_by_role("button", name="Inject Conflict & Recalculate").click()
        pg.wait_for_function("() => document.body.innerText.includes('Rev 2')", timeout=60000)
        out("demo inject: OK (Rev 2)")

        before = api("GET", "/api/journeys/demo-in-winter-rail?include_weather=false")
        rev_before = before["journey"]["revision"]

        pg.goto(BASE + "/capture", wait_until="domcontentloaded", timeout=90000)
        pg.wait_for_selector("input[type=file]", state="attached", timeout=45000)
        pg.wait_for_function("() => document.querySelector('textarea') !== null", timeout=30000)
        initial = pg.locator("textarea").first.input_value()
        out(f"capture textarea initially empty: {initial == ''}")
        t0 = time.time()
        pg.set_input_files("input[type=file]", str(ROOT / "fixtures" / "sample_train_announcement.png"))
        pg.wait_for_function(
            r"() => { const t = document.querySelector('textarea'); return t && t.value && t.value.length > 10 && /12419|CNB|PF\s*9|DELAYED/i.test(t.value); }",
            timeout=180000,
        )
        ocr_text = pg.locator("textarea").first.input_value()
        pg.wait_for_function(
            "() => Array.from(document.querySelectorAll('input')).some(i => /12419/.test(i.value))",
            timeout=60000,
        )
        out(f"hosted OCR: OK in {round(time.time() - t0, 1)}s | " + pg.locator("text=OCR engine:").first.inner_text()[:100])
        out("ocr text sample: " + ocr_text[:140].replace("\n", " / "))
        out("filled inputs: " + json.dumps(pg.eval_on_selector_all("input", "els => els.map(e => e.value).filter(Boolean)")))

        pg.get_by_role("button", name="Confirm & Recalculate Active Journey").click()
        pg.wait_for_function("() => document.body.innerText.includes('Confirmed!')", timeout=60000)
        after = api("GET", "/api/journeys/demo-in-winter-rail?include_weather=false")
        out(f"confirm revision: {rev_before} -> {after['journey']['revision']} | status: {after['assessment']['connection']['status']}")

        pg.goto(BASE + "/command", wait_until="domcontentloaded", timeout=90000)
        pg.wait_for_selector("svg[aria-label='Journey ripple graph from real assessment nodes and edges']", timeout=60000)
        out("command ripple graph + Change Watch: " + str("Change Watch" in pg.inner_text("body")))

        pg.goto(BASE + "/recovery", wait_until="domcontentloaded", timeout=90000)
        pg.wait_for_selector("text=RescueKit", timeout=60000)
        out("recovery RescueKit: OK")

        pg.goto(BASE + "/assistant", wait_until="domcontentloaded", timeout=90000)
        pg.wait_for_selector("textarea", timeout=45000)
        pg.locator("textarea").fill("What should I do now?")
        pg.keyboard.press("Enter")
        pg.wait_for_selector("details:has-text('Agent evidence panel')", timeout=120000)
        pg.locator("details summary").last.click()
        body = pg.inner_text("body")
        out(f"assistant evidence panel: Agent mode={'Agent mode:' in body} | Sarvam engine visible={'SARVAM' in body}")

        link = api("POST", "/api/share-links", {"journey_id": "demo-in-winter-rail", "expires_hours": 12, "consent_confirmed": True})
        token = link["share_link"]["token"]
        pg.goto(f"{BASE}/shared/{token}", wait_until="domcontentloaded", timeout=90000)
        pg.wait_for_selector("text=ESTIMATED ARRIVAL RANGE", timeout=60000)
        out("shared page: OK")
        api("DELETE", f"/api/share-links/{token}")
        out("page errors: " + json.dumps(errs[:3]))
        b.close()
    api("POST", "/api/demo/reset", {})
    out("== production smoke complete ==")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
