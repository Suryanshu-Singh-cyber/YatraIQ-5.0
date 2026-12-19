"""Assertion-based Playwright E2E tests for YatraIQ 5.1.

Run against production build:
  BACKEND_URL=http://127.0.0.1:5050 npm run build && BACKEND_URL=http://127.0.0.1:5050 npm run start
  E2E_BASE_URL=http://127.0.0.1:3005 python -m pytest tests/e2e -q
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

import pytest

BASE = os.getenv("E2E_BASE_URL", "http://127.0.0.1:3005")
API = os.getenv("E2E_API_URL", "http://127.0.0.1:5050")
ROOT = Path(__file__).resolve().parents[2]


def _api(method: str, path: str, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{API}{path}", data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        yield b
        b.close()


@pytest.fixture()
def page(browser):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    yield pg
    ctx.close()


def test_home_hero_and_cta(page):
    page.goto(BASE, wait_until="domcontentloaded")
    page.wait_for_selector("h1", timeout=30000)
    h1 = page.locator("h1").first.inner_text()
    assert "delayed train" in h1.lower()
    assert page.get_by_role("link", name="Launch Winter Rescue Demo").count() >= 1


def test_demo_load_inject_and_command_ripple(page):
    _api("POST", "/api/demo/reset", {})
    page.goto(f"{BASE}/demo", wait_until="domcontentloaded")
    page.get_by_role("button", name="Load Demo Journey").click()
    page.wait_for_selector("text=Revision:", timeout=30000)
    page.get_by_role("button", name="Go to step 2").click()
    page.get_by_role("button", name="Inject Conflict & Recalculate").click()
    page.wait_for_function("() => document.body.innerText.includes('Rev 2')", timeout=45000)
    page.goto(f"{BASE}/command", wait_until="domcontentloaded")
    page.wait_for_selector("text=Journey Command Centre", timeout=30000)
    page.wait_for_selector("svg[aria-label='Journey ripple graph from real assessment nodes and edges']", timeout=30000)
    assert page.locator("text=Change Watch").count() >= 1
    assert "UNCERTAIN" in page.inner_text("body")


def test_capture_ocr_review_confirm_changes_revision(page):
    _api("POST", "/api/demo/reset", {})
    before = _api("GET", "/api/journeys/demo-in-winter-rail?include_weather=false")
    rev_before = before["journey"]["revision"]
    page.goto(f"{BASE}/capture", wait_until="domcontentloaded")
    page.wait_for_selector("input[type=file]", state="attached", timeout=30000)
    page.wait_for_function("() => document.querySelector('textarea') !== null", timeout=30000)
    # The answer must never be preloaded: the textarea starts empty and must be
    # filled by real OCR from the uploaded image.
    assert page.locator("textarea").first.input_value() == ""
    page.set_input_files("input[type=file]", str(ROOT / "fixtures" / "sample_train_announcement.png"))
    # Real OCR (server Tesseract or in-browser tesseract.js) must populate the textarea.
    page.wait_for_function(
        "() => { const t = document.querySelector('textarea'); return t && t.value && /12419|CNB|PF\\s*9|DELAY/i.test(t.value); }",
        timeout=120000,
    )
    page.wait_for_function(
        "() => { const inputs = Array.from(document.querySelectorAll('input')); return inputs.some(i => /12419/.test(i.value)); }",
        timeout=30000,
    )
    engine_line = page.locator("text=OCR engine:").first.inner_text()
    assert "server-tesseract" in engine_line or "browser-tesseract-js" in engine_line
    page.get_by_role("button", name="Confirm & Recalculate Active Journey").click()
    page.wait_for_function("() => document.body.innerText.includes('Confirmed!')", timeout=45000)
    after = _api("GET", "/api/journeys/demo-in-winter-rail?include_weather=false")
    assert after["journey"]["revision"] == rev_before + 1


def test_recovery_simulation_and_approval(page):
    _api("POST", "/api/demo/reset", {})
    page.goto(f"{BASE}/recovery", wait_until="domcontentloaded")
    page.wait_for_selector("text=DecisionTwin What-If Simulator", timeout=30000)
    page.get_by_role("button", name="Run Isolated Simulation").click()
    page.wait_for_selector("text=Simulation Result:", timeout=45000)
    page.wait_for_selector("text=RescueKit", timeout=30000)
    page.get_by_role("button", name="Exit Simulation View (Showing Sandbox)").click()
    # Approve top feasible plan if a button is present
    approve = page.get_by_role("button", name="Approve Conditional Plan")
    ack = page.get_by_role("button", name="Acknowledge & Save Plan")
    if approve.count() > 0:
        approve.first.click()
    elif ack.count() > 0:
        ack.first.click()
    page.wait_for_function(
        "() => document.body.innerText.includes('Saved Conditional Plan') || document.body.innerText.includes('conditional recovery plan saved')",
        timeout=30000,
    )


def test_journey_circle_shared_page_read_only_and_revoked(page):
    _api("POST", "/api/demo/reset", {})
    link = _api("POST", "/api/share-links", {"journey_id": "demo-in-winter-rail", "expires_hours": 12, "consent_confirmed": True})
    token = link["share_link"]["token"]
    page.goto(f"{BASE}/shared/{token}", wait_until="domcontentloaded")
    page.wait_for_selector("text=Journey Circle", timeout=45000)
    page.wait_for_selector("text=ESTIMATED ARRIVAL RANGE", timeout=45000)
    body = page.inner_text("body").lower()
    assert "read-only" in body
    assert "estimated arrival range" in body
    assert "last updated" in body
    _api("DELETE", f"/api/share-links/{token}")
    page.reload(wait_until="domcontentloaded")
    page.wait_for_selector("text=Journey Circle link unavailable", timeout=30000)


def test_voice_assistant_text_fallback_and_agent_panel(page):
    _api("POST", "/api/demo/reset", {})
    page.goto(f"{BASE}/assistant", wait_until="domcontentloaded")
    page.wait_for_selector("textarea", timeout=30000)
    page.locator("textarea").fill("What should I do now?")
    page.keyboard.press("Enter")
    page.wait_for_selector("details:has-text('Agent evidence panel')", timeout=90000)
    page.locator("details summary").last.click()
    body = page.inner_text("body")
    assert "Agent mode:" in body
    assert "Tools executed:" in body


def test_mobile_layout_no_horizontal_overflow(browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    pg = ctx.new_page()
    pg.goto(BASE, wait_until="domcontentloaded")
    pg.wait_for_selector("h1", timeout=30000)
    overflow = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert overflow <= 2, f"horizontal overflow: {overflow}px"
    assert pg.locator("nav[aria-label='Mobile navigation']").count() == 1
    ctx.close()


def test_offline_shield_shows_cached_snapshot(browser):
    ctx = browser.new_context(viewport={"width": 1280, "height": 850})
    pg = ctx.new_page()
    pg.goto(f"{BASE}/command", wait_until="domcontentloaded")
    pg.wait_for_selector("text=Journey Command Centre", timeout=45000)
    # Wait until the service worker controls the page and caches the shell.
    pg.evaluate("async () => { const reg = await navigator.serviceWorker.ready; return !!reg.active; }")
    pg.wait_for_function("() => !!navigator.serviceWorker.controller", timeout=30000)
    assert pg.evaluate("() => !!localStorage.getItem('yatraiq_offline_shield_v5')")
    ctx.set_offline(True)
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_function("() => document.body.innerText.includes('OFFLINE') || document.body.innerText.includes('CACHED')", timeout=30000)
    body = pg.inner_text("body")
    assert "not current" in body.lower() or "last confirmed snapshot" in body.lower()
    ctx.set_offline(False)
    ctx.close()
