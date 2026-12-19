"""REST API routes for YatraIQ 5.0."""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

from backend.adapters.aws_adapter import get_aws_service_status, log_structured_event, publish_material_alert
from backend.config import settings
from backend.agents.yatrasaathi import answer_conversation, answer_query, get_ai_status
from backend.domain.benchmark import run_benchmark
from backend.domain.engine import evaluate_journey, run_resilience_stress_test
from backend.schemas.models import (
    ApprovalRequest,
    ChatRequest,
    DataMode,
    ItineraryRequest,
    Journey,
    Observation,
    ObservationInput,
    ProfileUpdate,
    ShareLinkRequest,
    SimulationRequest,
    TTSRequest,
)
from backend.services.ocr import extract_text_from_image, get_ocr_status, parse_announcement_text
from backend.services.tourism import generate_itinerary, get_destination, list_destinations
from backend.services.trip_planner import analyze_conversation, build_planner_result
from backend.services.weather import fetch_weather
from backend.services.sarvam import SarvamError, sarvam_configured, synthesize_speech, transcribe_audio
from backend.storage.db import db

router = APIRouter(prefix="/api")

ROOT_DIR = Path(__file__).resolve().parents[2]
FIXTURES_DIR = ROOT_DIR / "fixtures"


def _guard_public_journey(journey_id: str) -> None:
    """In public demo mode, only synthetic demo journeys may be read or changed."""
    if settings.public_demo_mode and not journey_id.startswith("demo-"):
        raise HTTPException(status_code=403, detail="Public demo mode allows synthetic demo journeys only.")


async def _get_journey_weather(journey: Journey) -> dict[str, Any]:
    leg = journey.legs[0]
    lat = leg.destination.lat or leg.origin.lat
    lon = leg.destination.lon or leg.origin.lon
    if lat is None or lon is None:
        return {
            "status": "UNAVAILABLE",
            "data_mode": DataMode.ESTIMATED.value,
            "exposure_score": leg.weather_exposure_score,
            "exposure_level": "HIGH" if leg.weather_exposure_score >= 65 else "MODERATE",
            "note": "No coordinates available for live Open-Meteo query.",
        }
    return await fetch_weather(lat, lon, location_name=f"{leg.destination.city} ({leg.destination.code})")


def _evaluate_and_persist(journey: Journey, previous_status: Optional[str] = None, weather: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    obs = db.get_observations(journey.id)
    previous_assessment = db.get_latest_decision_payload(journey.id)
    assessment = evaluate_journey(
        journey, obs, weather_snapshot=weather, previous_status=previous_status,
        previous_assessment=previous_assessment,
    )
    db.record_decision(journey.id, journey.revision, assessment)
    new_alerts = db.save_alerts(assessment.get("alerts", []))
    if new_alerts > 0:
        for alert in assessment.get("alerts", []):
            if alert.get("severity") in {"CRITICAL", "WARNING"}:
                publish_material_alert(alert)
    return assessment


# ---------------------------------------------------------------------------
# Health & System Status
# ---------------------------------------------------------------------------

@router.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "YatraIQ 5.0 API",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/system/status")
def system_status() -> dict[str, Any]:
    test_results_path = ROOT_DIR / "test_results.json"
    bench_path = ROOT_DIR / "benchmark_results.json"
    test_summary = json.loads(test_results_path.read_text(encoding="utf-8")) if test_results_path.exists() else None
    bench_summary = json.loads(bench_path.read_text(encoding="utf-8")) if bench_path.exists() else None
    return {
        "api": {"status": "ok"},
        "ai": get_ai_status(),
        "ocr": get_ocr_status(),
        "aws": get_aws_service_status(),
        "tests": test_summary,
        "benchmark": bench_summary,
        "journeys_count": len(db.list_journeys()),
    }


# ---------------------------------------------------------------------------
# Journeys & Assessments
# ---------------------------------------------------------------------------

@router.get("/journeys")
def list_journeys() -> dict[str, Any]:
    journeys = db.list_journeys()
    return {"journeys": [j.model_dump(mode="json") for j in journeys]}


@router.post("/journeys")
def create_journey(journey: Journey) -> dict[str, Any]:
    if settings.public_demo_mode:
        raise HTTPException(status_code=403, detail="Public demo mode does not allow creating new journeys.")
    if not journey.legs:
        raise HTTPException(status_code=400, detail="Journey must contain at least one leg.")
    db.save_journey(journey)
    assessment = _evaluate_and_persist(journey)
    return {"journey": journey.model_dump(mode="json"), "assessment": assessment}


@router.get("/journeys/{journey_id}")
async def get_journey_detail(journey_id: str, include_weather: bool = True) -> dict[str, Any]:
    _guard_public_journey(journey_id)
    journey = db.get_journey(journey_id)
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found.")
    weather = await _get_journey_weather(journey) if include_weather else None
    obs = db.get_observations(journey.id)
    assessment = evaluate_journey(journey, obs, weather_snapshot=weather)
    return {
        "journey": journey.model_dump(mode="json"),
        "observations": [o.model_dump(mode="json") for o in obs],
        "assessment": assessment,
        "history": db.get_decision_history(journey.id),
        "alerts": db.list_alerts(journey.id),
        "approvals": db.list_approvals(journey.id),
    }


@router.post("/journeys/{journey_id}/assess")
async def assess_journey(journey_id: str) -> dict[str, Any]:
    _guard_public_journey(journey_id)
    journey = db.get_journey(journey_id)
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found.")
    weather = await _get_journey_weather(journey)
    assessment = _evaluate_and_persist(journey, weather=weather)
    return {"assessment": assessment, "revision": journey.revision}


@router.post("/journeys/{journey_id}/observations")
async def add_observation(journey_id: str, payload: ObservationInput) -> dict[str, Any]:
    _guard_public_journey(journey_id)
    journey = db.get_journey(journey_id)
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found.")

    prev_obs = db.get_observations(journey_id)
    prev_assessment = evaluate_journey(journey, prev_obs)
    prev_status = prev_assessment["connection"]["status"]

    now = journey.reference_now
    obs_time = payload.observed_at or now
    target_leg = next(
        (l for l in journey.legs if l.id == payload.leg_id or l.service_id.upper() == payload.service_id.upper()),
        None,
    )

    valid = True
    note = ""
    if target_leg is None:
        valid = False
        note = f"Service ID {payload.service_id} does not match any leg in this journey."
    elif payload.station_or_airport_code and payload.station_or_airport_code.upper() not in {
        target_leg.origin.code.upper(),
        target_leg.destination.code.upper(),
    }:
        valid = False
        note = f"Station/airport mismatch: {payload.station_or_airport_code}."

    obs = Observation(
        id=f"obs-{uuid.uuid4().hex[:8]}",
        journey_id=journey_id,
        leg_id=target_leg.id if target_leg else payload.leg_id,
        service_id=payload.service_id,
        source_id=payload.source_id,
        source_type=payload.source_type,
        observed_at=obs_time,
        received_at=datetime.now(timezone.utc),
        estimated_arrival=payload.estimated_arrival,
        updated_departure=payload.updated_departure,
        delay_minutes=payload.delay_minutes,
        platform_or_gate=payload.platform_or_gate,
        station_or_airport_code=payload.station_or_airport_code,
        service_date=payload.service_date,
        status=payload.status,
        raw_text=payload.raw_text,
        confirmed_by_user=payload.confirmed_by_user,
        data_mode=payload.data_mode,
        valid=valid,
        validation_note=note,
    )
    db.add_observation(obs)

    # Only confirmed, valid observations advance the journey revision
    if obs.confirmed_by_user and obs.valid:
        journey.revision += 1
        if target_leg and obs.platform_or_gate and obs.platform_or_gate != target_leg.platform_or_gate_dest:
            target_leg.status_note = f"Platform/gate update confirmed: {obs.platform_or_gate}"
        db.save_journey(journey)
        log_structured_event("observation_confirmed", obs.id, {
            "journey_id": journey.id,
            "revision": journey.revision,
            "service_id": obs.service_id,
        })

    weather = await _get_journey_weather(journey)
    assessment = _evaluate_and_persist(journey, previous_status=prev_status, weather=weather)
    return {
        "observation": obs.model_dump(mode="json"),
        "revision": journey.revision,
        "previous_status": prev_status,
        "assessment": assessment,
    }


@router.post("/journeys/{journey_id}/simulate")
def simulate_journey(journey_id: str, sim: SimulationRequest) -> dict[str, Any]:
    """DecisionTwin isolated simulation — never mutates active journey state."""
    _guard_public_journey(journey_id)
    journey = db.get_journey(journey_id)
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found.")
    obs = db.get_observations(journey_id)
    base = evaluate_journey(journey, obs)
    simulated = evaluate_journey(journey, obs, simulation=sim)
    return {
        "active_revision_unchanged": journey.revision,
        "baseline": {
            "status": base["connection"]["status"],
            "worst_slack_minutes": base["connection"]["worst_slack_minutes"],
            "best_slack_minutes": base["connection"]["best_slack_minutes"],
            "feasible_count": base["recovery"]["feasible_count"],
            "waitwise_action": base["waitwise"]["action"],
        },
        "simulation": simulated,
    }


@router.post("/journeys/{journey_id}/approve")
def approve_recovery(journey_id: str, req: ApprovalRequest) -> dict[str, Any]:
    """Approve a conditional recovery proposal with strict revision check."""
    _guard_public_journey(journey_id)
    journey = db.get_journey(journey_id)
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found.")
    if req.expected_revision != journey.revision:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Stale decision revision ({req.expected_revision} != active {journey.revision}). "
                "Please refresh and review the latest assessment before approving."
            ),
        )
    obs = db.get_observations(journey_id)
    assessment = evaluate_journey(journey, obs)
    cand = next((c for c in assessment["recovery"]["feasible"] if c["id"] == req.candidate_id), None)
    if cand is None:
        raise HTTPException(
            status_code=400,
            detail="Selected candidate is not currently feasible under stated hard constraints.",
        )
    if cand["dimensions"]["booking_availability"] == "REQUIRES_VERIFICATION" and not req.acknowledge_unverified_booking:
        raise HTTPException(
            status_code=400,
            detail="Booking availability is UNKNOWN. Please acknowledge manual verification requirement.",
        )

    journey.approved_recovery_id = req.candidate_id
    journey.approved_at = datetime.now(timezone.utc)
    journey.status = "RECOVERED"
    journey.revision += 1
    db.save_journey(journey)
    db.record_approval(journey.id, req.candidate_id, journey.revision, req.notes)
    log_structured_event("recovery_approved", journey.id, {
        "candidate_id": req.candidate_id,
        "new_revision": journey.revision,
    })
    return {
        "status": "APPROVED_CONDITIONAL_PLAN",
        "journey_id": journey.id,
        "candidate_id": req.candidate_id,
        "new_revision": journey.revision,
        "disclaimer": "Approval saves your chosen conditional recovery plan only. No ticket booking or cancellation was performed.",
    }


@router.post("/journeys/{journey_id}/watch")
async def watch_journey(journey_id: str) -> dict[str, Any]:
    """Change Watch: recompute assessment, report material changes, and emit deduplicated alerts."""
    _guard_public_journey(journey_id)
    journey = db.get_journey(journey_id)
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found.")
    previous = db.get_latest_decision_payload(journey_id)
    obs = db.get_observations(journey_id)
    weather = await _get_journey_weather(journey)
    previous_status = previous.get("connection", {}).get("status") if previous else None
    assessment = evaluate_journey(
        journey, obs, weather_snapshot=weather, previous_status=previous_status,
        previous_assessment=previous,
    )
    db.record_decision(journey_id, journey.revision, assessment)
    inserted = db.save_alerts(assessment.get("alerts", []))
    watch = assessment.get("change_watch") or {}
    return {
        "journey_id": journey_id,
        "revision": journey.revision,
        "has_material_change": watch.get("has_material_change", False),
        "changes": watch.get("changes", []),
        "monitoring_mode": watch.get("mode"),
        "note": watch.get("note"),
        "new_alerts_persisted": inserted,
        "assessment": assessment,
    }


@router.post("/journeys/{journey_id}/stress-test")
def stress_test(journey_id: str) -> dict[str, Any]:
    _guard_public_journey(journey_id)
    journey = db.get_journey(journey_id)
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found.")
    return run_resilience_stress_test(journey, db.get_observations(journey_id))


@router.post("/journeys/{journey_id}/inject-conflict-demo")
async def inject_conflict_demo(journey_id: str) -> dict[str, Any]:
    """Quick helper for the 3-minute guided hackathon demo."""
    _guard_public_journey(journey_id)
    journey = db.get_journey(journey_id)
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found.")
    leg = journey.legs[0]
    eta_late = leg.scheduled_arrival + timedelta(minutes=34)
    return await add_observation(
        journey_id,
        ObservationInput(
            leg_id=leg.id,
            service_id=leg.service_id,
            source_id="station-fog-sensor-demo",
            source_type="PASSENGER_MANUAL",
            observed_at=journey.reference_now - timedelta(minutes=1),
            estimated_arrival=eta_late,
            delay_minutes=34,
            platform_or_gate="PF 9" if leg.mode.value == "train" else "Gate C14",
            station_or_airport_code=leg.destination.code,
            status="DELAYED",
            raw_text=f"Demo conflict injection: {leg.service_id} delayed +34 min with platform/gate reassignment.",
            confirmed_by_user=True,
            data_mode=DataMode.SIMULATED,
        ),
    )


@router.post("/demo/reset")
def reset_demo() -> dict[str, Any]:
    ids = db.reset_demos()
    # Immediately evaluate primary demo so dashboard & alerts are primed
    for jid in ids:
        j = db.get_journey(jid)
        if j:
            _evaluate_and_persist(j)
    return {"status": "reset", "demo_journey_ids": ids}


# ---------------------------------------------------------------------------
# Smart Capture / OCR (AnnouncementLens 2.0)
# ---------------------------------------------------------------------------

@router.get("/ocr/status")
def ocr_status() -> dict[str, Any]:
    return get_ocr_status()


@router.post("/ocr/parse-text")
def ocr_parse_text(raw_text: str = Form(...), journey_id: Optional[str] = Form(None)) -> dict[str, Any]:
    journey = db.get_journey(journey_id) if journey_id else None
    return parse_announcement_text(raw_text, journey)


@router.post("/ocr/extract")
async def ocr_extract_image(
    file: UploadFile = File(...),
    journey_id: Optional[str] = Form(None),
    fallback_text: Optional[str] = Form(None),
) -> dict[str, Any]:
    data = await file.read()
    img_res = extract_text_from_image(data)
    if not img_res["ok"]:
        raise HTTPException(status_code=400, detail=img_res["error"])
    text_to_parse = img_res["text"] or (fallback_text or "")
    journey = db.get_journey(journey_id) if journey_id else None
    parsed = parse_announcement_text(text_to_parse, journey) if text_to_parse else None
    return {
        "filename": file.filename,
        "ocr_used": img_res["ocr_used"],
        "extracted_text": img_res["text"],
        "image_info": img_res.get("image_info"),
        "notice": img_res.get("error"),
        "parsed": parsed,
    }


@router.get("/fixtures/sample-image/{kind}")
def get_sample_image(kind: str):
    mapping = {
        "train": FIXTURES_DIR / "sample_train_announcement.png",
        "flight": FIXTURES_DIR / "sample_flight_gate_announcement.png",
    }
    path = mapping.get(kind)
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="Sample image not found.")
    return FileResponse(str(path), media_type="image/png", filename=path.name)


# ---------------------------------------------------------------------------
# Weather (Real Open-Meteo)
# ---------------------------------------------------------------------------

@router.get("/weather")
async def weather_lookup(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    name: str = Query(""),
) -> dict[str, Any]:
    return await fetch_weather(lat, lon, location_name=name)


# ---------------------------------------------------------------------------
# Tourism & AI Trip Architect
# ---------------------------------------------------------------------------

@router.get("/trip/compare")
async def trip_compare(
    origin: str,
    destination: str,
    budget: Optional[float] = None,
    mode: Optional[str] = None,
    language: str = "en",
    travel_date: Optional[str] = None,
    passengers: int = Query(1, ge=1, le=9),
) -> dict[str, Any]:
    """Deterministic multi-modal route comparison (train, flight, bus, car) with live weather."""
    message = f"I want to go from {origin} to {destination}"
    if mode in {"train", "flight", "bus", "car"}:
        message += f", which is best option {mode}"
    message += f", budget under {int(budget)} rupees per person" if budget else ", no limit"
    analysis = analyze_conversation(message, [], language)
    if not analysis.get("handled") or analysis.get("stage") != "ready":
        raise HTTPException(
            status_code=404,
            detail="No route found. Use two Indian cities from the YatraIQ network, for example Delhi and Lucknow.",
        )
    dest = analysis.get("destination")
    weather = None
    if dest:
        try:
            weather = await fetch_weather(dest["lat"], dest["lon"], location_name=dest["name"])
        except Exception:
            weather = None
    result = build_planner_result(analysis, weather=weather, language=language)
    plan = result.get("plan") or {}
    for opt in plan.get("options", []):
        if isinstance(opt.get("fare_typical"), (int, float)):
            opt["fare_total_estimate"] = int(opt["fare_typical"] * passengers)
    plan["travel_date"] = travel_date
    plan["passengers"] = passengers
    return {
        "plan": plan,
        "reply": result.get("reply"),
        "quick_replies": result.get("quick_replies", []),
        "stage": result.get("stage"),
        "data_mode": DataMode.ESTIMATED.value,
        "notice": "Fares and durations are ESTIMATED. Weather is live from Open-Meteo.",
    }


@router.get("/tourism/destinations")
def tourism_destinations(category: Optional[str] = None, q: Optional[str] = None) -> dict[str, Any]:
    return {
        "destinations": list_destinations(category=category, query=q),
        "data_mode": DataMode.ESTIMATED.value,
        "notice": "Curated starter destinations — verify live opening hours, entry fees, and advisories.",
    }


@router.get("/tourism/destinations/{dest_id}")
async def tourism_destination_detail(dest_id: str) -> dict[str, Any]:
    dest = get_destination(dest_id)
    if not dest:
        raise HTTPException(status_code=404, detail="Destination not found.")
    weather = await fetch_weather(dest["lat"], dest["lon"], location_name=dest["city"])
    return {"destination": dest, "weather": weather}


@router.post("/itineraries/generate")
async def create_itinerary(req: ItineraryRequest, save: bool = True) -> dict[str, Any]:
    dest = next(
        (d for d in list_destinations() if req.destination.lower() in d["name"].lower() or req.destination.lower() in d["city"].lower()),
        None,
    )
    weather = await fetch_weather(dest["lat"], dest["lon"], dest["city"]) if dest else None
    itin = generate_itinerary(req, weather=weather)
    if save:
        db.save_itinerary(itin)
    return {"itinerary": itin}


@router.get("/itineraries")
def list_itineraries() -> dict[str, Any]:
    return {"itineraries": db.list_itineraries()}


@router.delete("/itineraries/{itinerary_id}")
def delete_itinerary(itinerary_id: str) -> dict[str, Any]:
    deleted = db.delete_itinerary(itinerary_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Itinerary not found.")
    return {"deleted": True, "id": itinerary_id}


@router.get("/saved-destinations")
def get_saved_destinations() -> dict[str, Any]:
    return {"destinations": db.list_saved_destinations()}


@router.post("/saved-destinations/{dest_id}")
def save_destination(dest_id: str) -> dict[str, Any]:
    dest = get_destination(dest_id)
    if not dest:
        raise HTTPException(status_code=404, detail="Destination not found.")
    db.save_destination(dest)
    return {"saved": True, "destination": dest}


@router.delete("/saved-destinations/{dest_id}")
def delete_saved_destination(dest_id: str) -> dict[str, Any]:
    db.remove_saved_destination(dest_id)
    return {"removed": True, "id": dest_id}


# ---------------------------------------------------------------------------
# YatraSaathi AI Assistant (Sarvam AI conversational + voice)
# ---------------------------------------------------------------------------

@router.get("/ai/status")
def ai_status() -> dict[str, Any]:
    return get_ai_status()


def _load_journey(journey_id: Optional[str]) -> tuple[Any, list[Any]]:
    journey = db.get_journey(journey_id) if journey_id else None
    if journey is None:
        journeys = db.list_journeys()
        journey = journeys[0] if journeys else None
    obs = db.get_observations(journey.id) if journey else []
    return journey, obs


@router.post("/ai/chat")
async def ai_chat(req: ChatRequest) -> dict[str, Any]:
    journey, obs = _load_journey(req.journey_id)
    return await answer_conversation(
        req.message,
        journey,
        obs,
        language=req.language,
        history=req.history,
        session_id=req.session_id,
    )


def _sse(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.post("/ai/chat/stream")
async def ai_chat_stream(req: ChatRequest) -> StreamingResponse:
    journey, obs = _load_journey(req.journey_id)
    result = await answer_conversation(
        req.message,
        journey,
        obs,
        language=req.language,
        history=req.history,
        session_id=req.session_id,
    )

    async def event_generator():
        meta = {
            "engine": result.get("engine"),
            "agent_evidence": result.get("agent_evidence"),
            "tools_called": result.get("tools_called", []),
            "quick_replies": result.get("quick_replies", []),
            "plan": result.get("plan"),
            "language": result.get("language"),
            "stage": result.get("stage"),
            "journey_id": result.get("journey_id"),
            "disclaimer": result.get("disclaimer"),
        }
        yield _sse("meta", meta)
        reply = result.get("reply", "")
        words = reply.split(" ")
        buffer = ""
        for index, word in enumerate(words):
            buffer += (word if index == 0 else " " + word)
            if len(buffer) >= 3 or index == len(words) - 1:
                yield _sse("token", {"text": buffer})
                buffer = ""
                await asyncio.sleep(0.022)
        yield _sse("done", {"reply": reply, "engine": result.get("engine")})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/voice/stt")
async def voice_stt(
    file: UploadFile = File(...),
    language_code: str = Form("unknown"),
    mode: str = Form("transcribe"),
) -> dict[str, Any]:
    if not sarvam_configured():
        raise HTTPException(
            status_code=503,
            detail="Sarvam AI speech-to-text is not configured. Set SARVAM_API_KEY in the backend environment (browser speech recognition fallback is available).",
        )
    audio = await file.read()
    if not audio:
        raise HTTPException(status_code=400, detail="Empty audio upload.")
    if len(audio) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio upload is too large.")
    try:
        return await run_in_threadpool(
            transcribe_audio,
            audio,
            file.filename or "recording.wav",
            file.content_type or "audio/wav",
            language_code,
            mode,
        )
    except SarvamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/voice/tts")
async def voice_tts(req: TTSRequest) -> dict[str, Any]:
    if not sarvam_configured():
        raise HTTPException(
            status_code=503,
            detail="Sarvam AI text-to-speech is not configured. Set SARVAM_API_KEY (browser speech synthesis fallback is available).",
        )
    try:
        return await run_in_threadpool(synthesize_speech, req.text, req.language, req.speaker)
    except SarvamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Profile, Alerts, Evidence, Benchmark & Journey Circle
# ---------------------------------------------------------------------------

@router.get("/profile")
def get_profile() -> dict[str, Any]:
    return {"profile": db.get_profile()}


@router.put("/profile")
def update_profile(updates: ProfileUpdate) -> dict[str, Any]:
    profile = db.update_profile(updates.model_dump())
    return {"profile": profile}


@router.get("/alerts")
def all_alerts(journey_id: Optional[str] = None) -> dict[str, Any]:
    return {"alerts": db.list_alerts(journey_id=journey_id)}


@router.post("/benchmark/run")
def execute_benchmark() -> dict[str, Any]:
    return run_benchmark(output_path=ROOT_DIR / "benchmark_results.json")


@router.post("/share-links")
def create_share_link(req: ShareLinkRequest) -> dict[str, Any]:
    if not req.consent_confirmed:
        raise HTTPException(status_code=400, detail="Explicit sharing consent is required.")
    if not db.get_journey(req.journey_id):
        raise HTTPException(status_code=404, detail="Journey not found.")
    link = db.create_share_link(req.journey_id, req.expires_hours)
    return {"share_link": link}


@router.get("/share-links/{token}")
def read_share_link(token: str) -> dict[str, Any]:
    link = db.get_share_link(token)
    if not link or link["revoked"] or link["expired"]:
        raise HTTPException(status_code=404, detail="Share link is invalid, expired, or revoked.")
    journey = db.get_journey(link["journey_id"])
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found.")
    obs = db.get_observations(journey.id)
    assessment = evaluate_journey(journey, obs)
    conn = assessment["connection"]
    status = conn["status"]
    narrative = (
        "Journey is progressing under stated bounds."
        if status == "FEASIBLE"
        else "Connection is uncertain — passenger is monitoring official updates."
        if status == "UNCERTAIN"
        else "Passenger is evaluating alternatives."
        if status == "INFEASIBLE"
        else "Waiting for confirmed journey information."
    )
    best = assessment["recovery"].get("best_candidate")
    approved = next(
        (c for c in assessment["recovery"]["feasible"] if c["id"] == journey.approved_recovery_id),
        None,
    )
    return {
        "journey_name": journey.name,
        "status": status,
        "headline": assessment["waitwise"]["headline"],
        "narrative": narrative,
        "read_only": True,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "expires_at": link["expires_at"],
        "estimated_arrival_range": {
            "earliest": conn.get("earliest_arrival"),
            "latest": conn.get("latest_arrival"),
        },
        "recovery_plan_selected": bool(journey.approved_recovery_id),
        "approved_plan_title": approved["title"] if approved else None,
        "family_update_draft": assessment.get("rescue_kit", {}).get("actions") and (
            f"Update: My journey ({journey.name}) is currently {status}. {assessment['waitwise']['headline']}"
            + (f" Reviewing backup: {best['title']}." if best else "")
            + " I will confirm once settled."
        ),
        "data_mode": journey.data_mode.value,
        "notice": "Read-only summary shared by the passenger. No personal or account data is included.",
    }


@router.delete("/share-links/{token}")
def revoke_share_link(token: str) -> dict[str, Any]:
    ok = db.revoke_share_link(token)
    return {"revoked": ok}
