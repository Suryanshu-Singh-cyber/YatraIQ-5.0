"""Comprehensive test suite for YatraIQ 5.0 (32 deterministic scenarios + API integration)."""
from __future__ import annotations

import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.agents.yatrasaathi import answer_query
from backend.domain.benchmark import run_benchmark
from backend.domain.engine import (
    assess_connection,
    calculate_transfer_bounds,
    evaluate_journey,
    evaluate_signal_trust,
    run_resilience_stress_test,
    validate_recovery_candidate,
)
from backend.fixtures.demos import (
    CET,
    GMT,
    IST,
    build_demo_a_india_winter_rail,
    build_demo_b_intl_flight,
    build_demo_c_multimodal_tourism,
)
from backend.handlers.aws_lambda import health_handler, monitor_handler
from backend.schemas.models import (
    DataMode,
    FeasibilityStatus,
    Observation,
    RecoveryCandidate,
    SimulationRequest,
    TransportMode,
)
from backend.services.ocr import parse_announcement_text
from backend.services.weather import compute_weather_exposure
from backend.storage.db import LocalDatabase

# Use isolated temporary SQLite DB for integration tests
_TMP_DB = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_TMP_DB.close()
os.environ["DATABASE_PATH"] = _TMP_DB.name

from backend.main import app  # noqa: E402
from backend.storage import db as db_mod  # noqa: E402


@pytest.fixture(scope="module")
def client():
    db_mod.db = LocalDatabase(_TMP_DB.name)
    # Rebind routes db reference cleanly
    from backend.api import routes as routes_mod
    routes_mod.db = db_mod.db
    db_mod.db.reset_demos()
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# 32 Deterministic Decision Engine Scenarios
# ---------------------------------------------------------------------------

def test_01_on_time_train_connection():
    j, _ = build_demo_a_india_winter_rail()
    j.legs[0].earliest_arrival = j.legs[0].scheduled_arrival - timedelta(minutes=10)
    j.legs[0].latest_arrival = j.legs[0].scheduled_arrival - timedelta(minutes=5)
    j.legs[0].source_status = "ON_TIME"
    res = evaluate_journey(j, [])
    assert res["connection"]["status"] == FeasibilityStatus.FEASIBLE.value


def test_02_delayed_train():
    j, _ = build_demo_a_india_winter_rail()
    res = evaluate_journey(j, [], simulation=SimulationRequest(first_leg_delay_minutes=45))
    assert res["connection"]["status"] == FeasibilityStatus.INFEASIBLE.value


def test_03_delayed_flight():
    j, obs = build_demo_b_intl_flight()
    res = evaluate_journey(j, obs, simulation=SimulationRequest(first_leg_delay_minutes=50))
    assert res["connection"]["status"] == FeasibilityStatus.INFEASIBLE.value


def test_04_flight_to_train_transfer_bounds():
    j, _ = build_demo_b_intl_flight()
    j.legs[1].mode = TransportMode.TRAIN
    bounds = calculate_transfer_bounds(j.legs[0], j.legs[1], j.preferences)
    assert bounds["min_transfer_minutes"] >= 28


def test_05_conflicting_eta_envelope():
    j, obs = build_demo_a_india_winter_rail()
    sig = evaluate_signal_trust(j.legs[0], obs, j.reference_now)
    assert sig["conflict_detected"] is True
    assert sig["conflict_spread_minutes"] >= 10


def test_06_stale_source_detection():
    j, _ = build_demo_a_india_winter_rail()
    stale = Observation(
        id="stale-1", journey_id=j.id, leg_id="leg-in-1", service_id="12419",
        source_id="old-feed", observed_at=j.reference_now - timedelta(minutes=90),
        received_at=j.reference_now - timedelta(minutes=89),
        estimated_arrival=j.legs[0].scheduled_arrival, confirmed_by_user=True,
    )
    sig = evaluate_signal_trust(j.legs[0], [stale], j.reference_now)
    assert sig["stale_source_count"] == 1
    assert sig["trust_label"] == "DEGRADED_STALE_SOURCES"


def test_07_missing_source_handling():
    j, _ = build_demo_a_india_winter_rail()
    j.legs[1].source_status = "UNVERIFIED"
    res = evaluate_journey(j, [])
    assert res["signal_trust"]["missing_source"] is True
    assert res["connection"]["status"] == FeasibilityStatus.UNKNOWN.value


def test_08_platform_change_increases_transfer():
    j, _ = build_demo_a_india_winter_rail()
    base = calculate_transfer_bounds(j.legs[0], j.legs[1], j.preferences, platform_or_gate_changed=False)
    changed = calculate_transfer_bounds(j.legs[0], j.legs[1], j.preferences, platform_or_gate_changed=True)
    assert changed["min_transfer_minutes"] > base["min_transfer_minutes"]


def test_09_gate_change_flight_transfer():
    j, _ = build_demo_b_intl_flight()
    base = calculate_transfer_bounds(j.legs[0], j.legs[1], j.preferences, platform_or_gate_changed=False)
    changed = calculate_transfer_bounds(j.legs[0], j.legs[1], j.preferences, platform_or_gate_changed=True)
    assert changed["max_transfer_minutes"] > base["max_transfer_minutes"]


def test_10_wrong_service_announcement_rejected():
    j, _ = build_demo_a_india_winter_rail()
    parsed = parse_announcement_text("Train 99999 delayed by 20 min at PF 2", j)
    assert parsed["matched_leg_id"] is None
    assert parsed["errors"]


def test_11_accessibility_constraints_filter():
    j, _ = build_demo_a_india_winter_rail()
    j.preferences.accessibility.step_free_required = True
    res = evaluate_journey(j, [])
    econ = next(c for c in res["recovery"]["rejected"] if c["id"] == "alt-in-express-econ")
    assert econ["dimensions"]["accessibility"] == "REJECTED_ACCESSIBILITY"


def test_12_luggage_allowance_adds_buffer():
    j, _ = build_demo_a_india_winter_rail()
    j.preferences.accessibility.heavy_luggage = False
    no_lug = calculate_transfer_bounds(j.legs[0], j.legs[1], j.preferences)
    j.preferences.accessibility.heavy_luggage = True
    with_lug = calculate_transfer_bounds(j.legs[0], j.legs[1], j.preferences)
    assert with_lug["max_transfer_minutes"] > no_lug["max_transfer_minutes"]


def test_13_midnight_rollover():
    j, _ = build_demo_a_india_winter_rail()
    j.legs[0].scheduled_arrival = datetime(2026, 1, 15, 23, 45, tzinfo=IST)
    j.legs[0].earliest_arrival = datetime(2026, 1, 15, 23, 45, tzinfo=IST)
    j.legs[0].latest_arrival = datetime(2026, 1, 15, 23, 55, tzinfo=IST)
    j.legs[1].scheduled_departure = datetime(2026, 1, 16, 0, 35, tzinfo=IST)
    bounds = calculate_transfer_bounds(j.legs[0], j.legs[1], j.preferences)
    conn = assess_connection(
        j.legs[0], j.legs[1], j.legs[0].earliest_arrival, j.legs[0].latest_arrival, bounds
    )
    assert conn["best_slack_minutes"] > 0


def test_14_international_timezone_handling():
    j, obs = build_demo_b_intl_flight()
    # LHR arrival in GMT vs FRA departure in CET (+1)
    assert j.legs[0].scheduled_departure.utcoffset() != j.legs[1].scheduled_departure.utcoffset()
    res = evaluate_journey(j, obs)
    assert res["connection"]["status"] in {
        FeasibilityStatus.FEASIBLE.value,
        FeasibilityStatus.UNCERTAIN.value,
        FeasibilityStatus.INFEASIBLE.value,
    }


def test_15_wrong_station_observation_rejected():
    j, _ = build_demo_a_india_winter_rail()
    wrong = Observation(
        id="bad-stn", journey_id=j.id, leg_id="leg-in-1", service_id="12419",
        source_id="src-x", observed_at=j.reference_now, received_at=j.reference_now,
        station_or_airport_code="BOM", estimated_arrival=j.legs[0].scheduled_arrival, confirmed_by_user=True,
    )
    sig = evaluate_signal_trust(j.legs[0], [wrong], j.reference_now)
    assert len(sig["rejected"]) == 1
    assert "STATION_MISMATCH" in sig["rejected"][0]["reason"]


def test_16_wrong_airport_candidate_rejected():
    j, _ = build_demo_b_intl_flight()
    bad_cand = RecoveryCandidate(
        id="wrong-apt", title="Flight from MUC", mode=TransportMode.FLIGHT, service_id="LH999",
        origin_code="MUC", origin_name="Munich", destination_code="ZRH", destination_name="Zurich",
        departure=datetime(2026, 1, 18, 15, 0, tzinfo=CET),
        arrival=datetime(2026, 1, 18, 16, 0, tzinfo=CET),
        estimated_cost=200.0, currency="EUR",
    )
    v = validate_recovery_candidate(
        bad_cand, j.reference_now, j.legs[0].earliest_arrival, j.legs[0].latest_arrival,
        "FRA", "ZRH", j.preferences, j.commitments,
    )
    assert v["dimensions"]["physical_reachability"] == "REJECTED_WRONG_HUB"
    assert v["feasible"] is False


def test_17_unreachable_alternative_rejected():
    j, _ = build_demo_a_india_winter_rail()
    res = evaluate_journey(j, [])
    bad = next(c for c in res["recovery"]["rejected"] if c["id"] == "alt-in-unreachable")
    assert bad["feasible"] is False


def test_18_unknown_ticket_availability_flagged():
    j, _ = build_demo_a_india_winter_rail()
    res = evaluate_journey(j, [])
    all_c = res["recovery"]["feasible"] + res["recovery"]["rejected"]
    taxi = next(c for c in all_c if c["id"] == "alt-in-taxi")
    assert taxi["dimensions"]["booking_availability"] == "REQUIRES_VERIFICATION"


def test_19_expired_option_rejected():
    j, _ = build_demo_a_india_winter_rail()
    res = evaluate_journey(j, [], simulation=SimulationRequest(wait_minutes=60))
    econ = next(c for c in res["recovery"]["rejected"] if c["id"] == "alt-in-express-econ")
    assert "REJECTED_" in econ["dimensions"]["physical_reachability"]


def test_20_waiting_related_option_loss_option_decay():
    j, obs = build_demo_a_india_winter_rail()
    res = evaluate_journey(j, obs)
    pts = res["option_decay"]["points"]
    assert pts[0]["remaining_count"] >= pts[-1]["remaining_count"]
    assert len(pts) == 7


def test_21_hard_deadline_breach_rejected():
    j, _ = build_demo_a_india_winter_rail()
    late_cand = RecoveryCandidate(
        id="late-1", title="Very Late Train", mode=TransportMode.TRAIN, service_id="99111",
        origin_code="CNB", origin_name="Kanpur", destination_code="NDLS", destination_name="New Delhi",
        departure=datetime(2026, 1, 15, 11, 0, tzinfo=IST),
        arrival=datetime(2026, 1, 15, 16, 30, tzinfo=IST),
        estimated_cost=900.0, currency="INR", availability_status="AVAILABLE_SIMULATED",
    )
    v = validate_recovery_candidate(
        late_cand, j.reference_now, j.legs[0].earliest_arrival, j.legs[0].latest_arrival,
        "CNB", "NDLS", j.preferences, j.commitments,
    )
    assert v["dimensions"]["deadline_compliance"] == "REJECTED_HARD_DEADLINE"


def test_22_budget_constraint_enforced():
    j, _ = build_demo_a_india_winter_rail()
    j.preferences.budget_limit = 1500.0
    res = evaluate_journey(j, [])
    flight = next(c for c in res["recovery"]["rejected"] if c["id"] == "alt-in-flight")
    assert flight["dimensions"]["budget"] == "OVER_BUDGET"


def test_23_shared_weather_exposure_detected():
    j, obs = build_demo_a_india_winter_rail()
    res = evaluate_journey(j, obs)
    assert res["fogshield"]["shared_exposure_warning"] is True
    assert res["fogshield"]["correlated_alternatives_count"] >= 2


def test_24_improved_eta_updates_status():
    j, _ = build_demo_a_india_winter_rail()
    improved = Observation(
        id="imp-1", journey_id=j.id, leg_id="leg-in-1", service_id="12419",
        source_id="fresh-rail", observed_at=j.reference_now - timedelta(minutes=1),
        received_at=j.reference_now, estimated_arrival=datetime(2026, 1, 15, 7, 10, tzinfo=IST),
        status="ON_TIME", confirmed_by_user=True,
    )
    res = evaluate_journey(j, [improved])
    assert res["connection"]["best_slack_minutes"] > 0


def test_25_duplicate_observation_filtered():
    j, obs = build_demo_a_india_winter_rail()
    dup = obs[0].model_copy(update={"id": "dup-copy"})
    sig = evaluate_signal_trust(j.legs[0], [obs[0], dup], j.reference_now)
    assert sig["duplicate_count"] == 1


def test_26_reordered_observation_detected():
    j, obs = build_demo_a_india_winter_rail()
    newer = obs[1]
    older = obs[0]
    sig = evaluate_signal_trust(j.legs[0], [newer, older], j.reference_now)
    assert sig["out_of_order_count"] == 1


def test_27_duplicate_alert_prevention():
    j, obs = build_demo_a_india_winter_rail()
    res = evaluate_journey(j, obs)
    keys = [a["dedup_key"] for a in res["alerts"]]
    assert len(keys) == len(set(keys))


def test_28_simulation_does_not_mutate_active_journey():
    j, obs = build_demo_a_india_winter_rail()
    orig_rev = j.revision
    orig_eta = j.legs[0].latest_arrival
    evaluate_journey(j, obs, simulation=SimulationRequest(first_leg_delay_minutes=120, wait_minutes=30))
    assert j.revision == orig_rev
    assert j.legs[0].latest_arrival == orig_eta


def test_29_stale_approval_rejection_api(client):
    resp = client.post(
        "/api/journeys/demo-in-winter-rail/approve",
        json={"candidate_id": "alt-in-vande", "expected_revision": 999},
    )
    assert resp.status_code == 409


def test_30_no_recovery_option_triggers_seek_assistance():
    j, obs = build_demo_a_india_winter_rail()
    j.preferences.budget_limit = 100.0
    res = evaluate_journey(j, obs, simulation=SimulationRequest(first_leg_delay_minutes=60))
    assert res["recovery"]["feasible_count"] == 0
    assert res["waitwise"]["action"] == "SEEK_PASSENGER_ASSISTANCE"


def test_31_ai_unavailable_fallback_hindi_and_english():
    j, obs = build_demo_a_india_winter_rail()
    ans_en = answer_query("Can I still catch my connecting train?", j, obs, language="en")
    assert ans_en["reply"]
    assert "assess_connection" in ans_en["tools_called"]
    ans_hi = answer_query("Agar main 15 minute wait karun toh mere paas kaunse options bachenge?", j, obs, language="hi")
    assert ans_hi["reply"]
    assert "simulate_scenario" in ans_hi["tools_called"]


def test_32_weather_exposure_separation():
    score, level, drivers = compute_weather_exposure(300, 0.0, 0.0, 12.0, 45)
    assert level == "HIGH"
    assert score >= 65
    assert any("Fog" in d for d in drivers)


# ---------------------------------------------------------------------------
# Extra Integration, Lambda, OCR, Tourism & Benchmark Tests
# ---------------------------------------------------------------------------

def test_multimodal_demo_c_and_stress_test():
    j, obs = build_demo_c_multimodal_tourism()
    st = run_resilience_stress_test(j, obs)
    assert st["cases_tested"] >= 5


def test_ocr_text_extraction_and_irrelevant_rejection():
    j, _ = build_demo_a_india_winter_rail()
    good = parse_announcement_text("TRAIN 12419 AT CNB PF 9 DELAYED BY 35 MIN ETA 07:50", j)
    assert good["relevant"] is True
    assert good["extracted"]["service_id"] == "12419"
    assert good["extracted"]["platform_or_gate"] == "PF 9"
    assert good["extracted"]["delay_minutes"] == 35
    bad = parse_announcement_text("Buy coffee 20% off near gate exit!", j)
    assert bad["relevant"] is False


def test_aws_lambda_shared_handlers():
    h = health_handler({})
    assert h["statusCode"] == 200
    m = monitor_handler({})
    assert m["statusCode"] == 200


def test_api_end_to_end_flow(client):
    assert client.get("/api/health").status_code == 200
    j_list = client.get("/api/journeys").json()["journeys"]
    assert len(j_list) >= 3

    detail = client.get("/api/journeys/demo-in-winter-rail?include_weather=false")
    assert detail.status_code == 200
    rev = detail.json()["journey"]["revision"]

    # Inject unconfirmed obs -> revision must NOT change
    r_unconf = client.post(
        "/api/journeys/demo-in-winter-rail/observations",
        json={
            "service_id": "12419",
            "delay_minutes": 40,
            "platform_or_gate": "PF 8",
            "confirmed_by_user": False,
        },
    )
    assert r_unconf.status_code == 200
    assert r_unconf.json()["revision"] == rev

    # Inject confirmed obs -> revision MUST increment
    r_conf = client.post(
        "/api/journeys/demo-in-winter-rail/observations",
        json={
            "service_id": "12419",
            "delay_minutes": 38,
            "platform_or_gate": "PF 9",
            "station_or_airport_code": "CNB",
            "confirmed_by_user": True,
        },
    )
    assert r_conf.status_code == 200
    new_rev = r_conf.json()["revision"]
    assert new_rev == rev + 1

    # Simulate isolation check
    r_sim = client.post(
        "/api/journeys/demo-in-winter-rail/simulate",
        json={"first_leg_delay_minutes": 25, "wait_minutes": 15},
    )
    assert r_sim.status_code == 200
    assert r_sim.json()["active_revision_unchanged"] == new_rev

    # Tourism & itinerary persistence
    r_itin = client.post(
        "/api/itineraries/generate",
        json={
            "origin": "Delhi",
            "destination": "Jaipur",
            "start_date": "2026-01-25",
            "days": 3,
            "budget": 18000,
        },
    )
    assert r_itin.status_code == 200
    itin_id = r_itin.json()["itinerary"]["id"]
    assert client.get("/api/itineraries").status_code == 200
    assert client.delete(f"/api/itineraries/{itin_id}").status_code == 200

    # Copilot API
    r_chat = client.post(
        "/api/ai/chat",
        json={"message": "What should I do now?", "journey_id": "demo-in-winter-rail", "language": "en"},
    )
    assert r_chat.status_code == 200
    assert r_chat.json()["reply"]

    # Demo reset
    assert client.post("/api/demo/reset").status_code == 200


def test_benchmark_executes_real_comparison():
    bench = run_benchmark()
    assert bench["scenarios_count"] >= 8
    assert bench["yatraiq_5"]["duplicate_alert_count"] == 0
    assert bench["yatraiq_5"]["evidence_traceability_pct"] == 100.0


def test_ocr_parser_handles_flight_ocr_confusion():
    from backend.services.ocr import parse_announcement_text

    res = parse_announcement_text(
        "FLIGHT: LH9@3 FROM LHR TO FRA\nAIRPORT: FRA GATE: B48\n"
        "STATUS: DELAYED BY 45 MIN\nETA: 11:55 DATE: 2026-01-18"
    )
    assert res["relevant"] is True
    assert res["extracted"]["service_id"] == "LH903"
    assert res["extracted"]["platform_or_gate"] == "Gate B48"
    assert res["extracted"]["delay_minutes"] == 45
    assert res["extracted"]["updated_arrival_hhmm"] == "11:55"


def test_ocr_parser_handles_train_board_format():
    from backend.services.ocr import parse_announcement_text

    res = parse_announcement_text(
        "TRAIN NO: 12419 GOMTI EXPRESS\nSTATION: CNB PLATFORM: PF 9\n"
        "STATUS: DELAYED BY 35 MIN (DENSE WINTER FOG)\nETA: 07:50 DATE: 2026-01-15"
    )
    assert res["relevant"] is True
    assert res["extracted"]["service_id"] == "12419"
    assert res["extracted"]["platform_or_gate"] == "PF 9"
    assert res["extracted"]["delay_minutes"] == 35
    assert res["extracted"]["updated_arrival_hhmm"] == "07:50"


def test_sam_risk_handler_returns_grounded_assessment():
    import json as _json
    from backend.handlers.aws_lambda import risk_handler

    resp = risk_handler({"body": "{}"})
    assert resp["statusCode"] == 200
    body = _json.loads(resp["body"])
    assert body["execution"] == "AWS_LAMBDA_HANDLER"
    assert body["journey_id"] == "demo-in-winter-rail"
    assert body["connection"]["status"] in {"UNCERTAIN", "LIKELY_FEASIBLE", "LIKELY_MISSED"}
    assert "waitwise" in body and "recovery_feasible_count" in body


# ---------------------------------------------------------------------------
# YatraIQ 5.1 additions
# ---------------------------------------------------------------------------

def test_regret_analysis_uses_engine_outputs():
    from backend.domain.engine import compute_regret_analysis
    j, obs = build_demo_a_india_winter_rail()
    res = evaluate_journey(j, obs)
    regret = res["regret"]
    assert regret is not None
    assert "COUNTERFACTUAL" in regret["label"]
    ids = [a["id"] for a in regret["actions"]]
    assert ids == ["switch_now", "wait_15", "wait_30", "continue_original"]
    for a in regret["actions"]:
        assert "feasible_options" in a and "deadline_consequence" in a
        assert a["estimated_bound"] is True
    assert len(regret["wait_curve"]) >= 5
    assert isinstance(regret["conclusion"], str) and regret["conclusion"]


def test_change_watch_detects_material_difference():
    j, obs = build_demo_a_india_winter_rail()
    base = evaluate_journey(j, obs)
    prev = dict(base)
    prev["connection"] = dict(base["connection"])
    prev["connection"]["status"] = "FEASIBLE"
    prev["connection"]["best_slack_minutes"] = 80.0
    current = evaluate_journey(j, obs, previous_assessment=prev)
    watch = current["change_watch"]
    kinds = {c["kind"] for c in watch["changes"]}
    assert watch["has_material_change"] is True
    assert "STATUS_CHANGE" in kinds
    assert "DELAY_INCREASED" in kinds
    for c in watch["changes"]:
        assert c["what_changed"] and c["why_it_matters"] and c["verify"]


def test_alerts_are_deduplicated_and_explainable():
    j, obs = build_demo_a_india_winter_rail()
    res = evaluate_journey(j, obs)
    keys = [a["dedup_key"] for a in res["alerts"]]
    assert len(keys) == len(set(keys))
    for a in res["alerts"]:
        assert a["what_changed"] and a["why_it_matters"] and a["verify"]


def test_ripple_graph_contains_recovery_node_and_edges():
    j, obs = build_demo_a_india_winter_rail()
    res = evaluate_journey(j, obs)
    nodes = res["ripple"]["nodes"]
    edges = res["ripple"]["edges"]
    assert any(n["type"] == "leg" for n in nodes)
    assert any(n["type"] == "commitment" for n in nodes)
    best = res["recovery"]["best_candidate"]
    if best:
        rid = f"recovery-{best['id']}"
        assert any(n["id"] == rid for n in nodes)
        assert any(e["to"] == rid for e in edges)


def test_rescue_kit_respects_passenger_constraints():
    j, _ = build_demo_a_india_winter_rail()
    j.preferences.accessibility.limited_mobility = True
    j.preferences.accessibility.step_free_required = True
    res = evaluate_journey(j, [])
    kit = res["rescue_kit"]
    assert "mobility_limited" in kit["passenger_tags"]
    ids = {a["id"] for a in kit["actions"]}
    assert "transfer-accessibility" in ids
    assert "official-rail-help" in ids
    rail = next(a for a in kit["actions"] if a["id"] == "official-rail-help")
    assert rail["link"].startswith("https://railmadil" if False else "https://railmadad")
    assert "READ_ONLY" in kit["label"]


def test_change_watch_endpoint_is_idempotent_on_repeat(client):
    client.post("/api/demo/reset")
    r1 = client.post("/api/journeys/demo-in-winter-rail/watch")
    assert r1.status_code == 200
    r2 = client.post("/api/journeys/demo-in-winter-rail/watch")
    assert r2.status_code == 200
    assert r2.json()["new_alerts_persisted"] == 0
    assert r2.json()["monitoring_mode"] == "USER_TRIGGERED_OR_SCHEDULED_RECALCULATION"


def test_share_link_recipient_fields_expiry_and_revocation(client):
    from backend.storage.db import db as db_mod_local
    r = client.post("/api/share-links", json={"journey_id": "demo-in-winter-rail", "expires_hours": 12, "consent_confirmed": False})
    assert r.status_code == 400
    r = client.post("/api/share-links", json={"journey_id": "demo-in-winter-rail", "expires_hours": 12, "consent_confirmed": True})
    assert r.status_code == 200
    token = r.json()["share_link"]["token"]
    assert len(token) >= 16
    read = client.get(f"/api/share-links/{token}")
    assert read.status_code == 200
    body = read.json()
    assert body["read_only"] is True
    assert "estimated_arrival_range" in body
    assert body["narrative"]
    assert body["notice"]
    assert "account" not in str(body).lower() or "no personal" in body["notice"].lower()
    # Expire the link directly and confirm rejection
    with db_mod_local._connect() as conn:
        conn.execute("UPDATE share_links SET expires_at = ? WHERE token = ?", ("2000-01-01T00:00:00+00:00", token))
    assert client.get(f"/api/share-links/{token}").status_code == 404
    r2 = client.post("/api/share-links", json={"journey_id": "demo-in-winter-rail", "expires_hours": 12, "consent_confirmed": True})
    t2 = r2.json()["share_link"]["token"]
    assert client.delete(f"/api/share-links/{t2}").status_code == 200
    assert client.get(f"/api/share-links/{t2}").status_code == 404
    assert client.get("/api/share-links/nonexistent-token-xyz").status_code == 404


def test_ocr_status_mentions_browser_fallback(client):
    r = client.get("/api/ocr/status")
    assert r.status_code == 200
    body = r.json()
    assert body["browser_ocr_fallback"] == "tesseract.js"
    assert body["mode"] in {"TESSERACT_OCR", "TYPED_FALLBACK_ONLY"}


def test_invalid_image_upload_rejected(client):
    r = client.post(
        "/api/ocr/extract",
        files={"file": ("bad.png", b"not-an-image", "image/png")},
    )
    assert r.status_code == 400


def test_ai_status_reports_strands_tools_and_fallback_evidence(client):
    r = client.get("/api/ai/status")
    assert r.status_code == 200
    body = r.json()
    assert "strands_active" in body
    assert "assess_connection_risk" in body["strands_tools"]
    assert len(body["strands_tools"]) == 11
    chat = client.post("/api/ai/chat", json={"message": "What should I do now?", "journey_id": "demo-in-winter-rail", "language": "en"})
    assert chat.status_code == 200
    assert chat.json()["agent_evidence"]["agent_mode"]


def test_benchmark_14_scenarios_and_metrics():
    bench = run_benchmark()
    assert bench["scenarios_count"] == 14
    y = bench["yatraiq_5"]
    assert y["duplicate_alert_count"] == 0
    for key in ("uncertain_rate_pct", "missed_viable_opportunities", "decision_window_accuracy_pct", "avg_decision_latency_ms"):
        assert key in y
    assert bench["limitations"]


def test_monitor_handler_idempotent_and_sam_matches_engine():
    import json as _json
    from backend.handlers.aws_lambda import risk_handler
    j, obs = build_demo_a_india_winter_rail()
    direct = evaluate_journey(j, obs)
    sam = _json.loads(risk_handler({"body": "{}"})["body"])
    assert sam["connection"]["status"] == direct["connection"]["status"]
    assert sam["waitwise"]["action"] == direct["waitwise"]["action"]
    assert sam["recovery_feasible_count"] == direct["recovery"]["feasible_count"]
    m1 = _json.loads(monitor_handler({})["body"])
    m2 = _json.loads(monitor_handler({})["body"])
    assert m1["connection_status"] == m2["connection_status"]
    assert m1["dynamodb"]["status"] == "SKIPPED_LOCAL_MODE"


def test_invalid_recovery_selection_rejected(client):
    client.post("/api/demo/reset")
    r = client.post(
        "/api/journeys/demo-in-winter-rail/approve",
        json={"candidate_id": "does-not-exist", "expected_revision": 1, "acknowledge_unverified_booking": True, "notes": ""},
    )
    assert r.status_code in {400, 409}
