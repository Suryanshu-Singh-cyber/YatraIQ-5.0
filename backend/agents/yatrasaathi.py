"""YatraSaathi Agentic AI Orchestrator.

Uses real Ollama HTTP inference when available (configured via OLLAMA_MODEL env var)
with an allowlisted 17-tool architecture grounded strictly in the canonical decision engine.
Falls back cleanly to deterministic grounded responses in English, Hindi, and Hinglish
when Ollama is unavailable. Never mutates active journey state.
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable, Optional

import httpx

from backend.config import settings
from backend.domain.engine import evaluate_journey
from backend.schemas.models import Journey, Observation, SimulationRequest
from backend.services.tourism import generate_itinerary, list_destinations
from backend.schemas.models import ItineraryRequest
from backend.storage.db import db
from backend.services.sarvam import chat_completion as sarvam_chat, check_sarvam_status, sarvam_configured
from backend.agents.strands_agent import run_strands_turn, strands_sdk_available, STRANDS_TOOL_NAMES
from backend.services.trip_planner import analyze_conversation, build_planner_result, planner_prompt, quick_replies_for, DISCLAIMER
from backend.services.weather import fetch_weather

ALLOWLISTED_TOOLS: list[str] = [
    "get_journey_status",
    "get_weather",
    "get_evidence",
    "assess_connection",
    "get_transfer_estimate",
    "get_decision_window",
    "get_option_decay",
    "compare_alternatives",
    "evaluate_wait_or_switch",
    "simulate_scenario",
    "get_ripple_impact",
    "get_conditional_plans",
    "suggest_itinerary",
    "estimate_travel_budget",
    "get_saved_destinations",
    "generate_family_update",
    "generate_rescue_checklist",
]


_OLLAMA_CACHE: tuple[float, dict[str, Any]] | None = None


def _check_ollama_status() -> dict[str, Any]:
    global _OLLAMA_CACHE
    import time as _time
    now = _time.time()
    if _OLLAMA_CACHE is not None and (now - _OLLAMA_CACHE[0]) < 30.0:
        return _OLLAMA_CACHE[1]

    if not settings.enable_ollama:
        res = {"available": False, "model": settings.ollama_model, "models_installed": [], "note": "Ollama disabled via env."}
        _OLLAMA_CACHE = (now, res)
        return res
    try:
        timeout = httpx.Timeout(0.6, connect=0.4)
        with httpx.Client(timeout=timeout) as client:
            r = client.get(f"{settings.ollama_base_url}/api/tags")
            r.raise_for_status()
            models = [m.get("name", "") for m in r.json().get("models", [])]
            active_model = settings.ollama_model
            if models and active_model not in models:
                # Prefer any installed llama/qwen/gemma/mistral model if configured one missing
                active_model = models[0]
            res = {
                "available": len(models) > 0,
                "server_reachable": True,
                "model": active_model,
                "models_installed": models,
                "note": "Ollama ready for local inference." if models else "Ollama server reachable but no models pulled.",
            }
    except Exception:
        res = {
            "available": False,
            "server_reachable": False,
            "model": settings.ollama_model,
            "models_installed": [],
            "note": "Ollama daemon not running — using deterministic grounded assistant fallback.",
        }
    _OLLAMA_CACHE = (now, res)
    return res


def get_ai_status() -> dict[str, Any]:
    ollama = _check_ollama_status()
    sarvam = check_sarvam_status()
    strands_installed = strands_sdk_available()
    strands_active = bool(strands_installed and ollama["available"])
    if sarvam["configured"]:
        mode = "SARVAM_AI"
    elif strands_active:
        mode = "STRANDS_AGENT_LOCAL"
    elif ollama["available"]:
        mode = "OLLAMA_LOCAL_LLM"
    else:
        mode = "DETERMINISTIC_GROUNDED_FALLBACK"
    return {
        "sarvam": sarvam,
        "ollama": ollama,
        "bedrock_enabled": settings.enable_bedrock,
        "bedrock_model_id": settings.bedrock_model_id,
        "strands_package_installed": strands_installed,
        "strands_active": strands_active,
        "strands_model_provider": f"OllamaModel:{ollama['model']}" if strands_active else None,
        "strands_tools": STRANDS_TOOL_NAMES,
        "strands_note": (
            f"Strands Agents SDK active with OllamaModel ({ollama['model']}), bounded to 6 tool calls and 30s."
            if strands_active
            else (
                "strands-agents SDK installed; no local Ollama model available on this runtime."
                if strands_installed
                else "strands-agents SDK not installed; using direct allowlisted tool orchestrator."
            )
        ),
        "allowlisted_tools": ALLOWLISTED_TOOLS,
        "voice": {
            "stt": "sarvam" if sarvam["configured"] else "browser_speech_recognition",
            "tts": "sarvam" if sarvam["configured"] else "browser_speech_synthesis",
            "streaming": True,
        },
        "mode": mode,
    }


def _run_tools_for_query(
    message: str,
    journey: Optional[Journey],
    observations: list[Observation],
    language: str,
) -> tuple[list[str], dict[str, Any], Optional[dict[str, Any]]]:
    """Select and execute allowlisted read-only tools based on user intent."""
    q = message.lower()
    tools_called: list[str] = []
    tool_outputs: dict[str, Any] = {}
    assessment: Optional[dict[str, Any]] = None

    if journey is not None:
        assessment = evaluate_journey(journey, observations)

        # Always include core context for journey questions
        if any(k in q for k in ["status", "miss", "train", "flight", "connect", "kya", "meri", "catch", "delay", "late", "what should", "now"]):
            tools_called.extend(["get_journey_status", "assess_connection", "evaluate_wait_or_switch"])
            tool_outputs["get_journey_status"] = {
                "journey_name": journey.name,
                "revision": journey.revision,
                "data_mode": journey.data_mode.value,
            }
            tool_outputs["assess_connection"] = assessment["connection"]
            tool_outputs["evaluate_wait_or_switch"] = assessment["waitwise"]

        if any(k in q for k in ["wait", "15", "20", "30", "decay", "option", "expire", "ruku", "wait karun", "bachenge", "lose"]):
            m = re.search(r"(\d{1,2})\s*(?:min|minute|m)\b", q)
            wait_min = int(m.group(1)) if m else 15
            tools_called.extend(["get_option_decay", "get_decision_window", "simulate_scenario"])
            tool_outputs["get_option_decay"] = assessment["option_decay"]
            sim = evaluate_journey(journey, observations, simulation=SimulationRequest(wait_minutes=wait_min))
            tool_outputs["simulate_scenario"] = {
                "wait_minutes": wait_min,
                "remaining_options": sim["recovery"]["feasible_count"],
                "best_candidate": sim["recovery"]["best_candidate"]["title"] if sim["recovery"]["best_candidate"] else None,
                "cheapest_cost": min((c["estimated_cost"] for c in sim["recovery"]["feasible"]), default=None),
                "currency": journey.currency,
            }

        if any(k in q for k in ["alternative", "backup", "switch", "compare", "best", "option", "cheapest", "fastest"]):
            tools_called.append("compare_alternatives")
            tool_outputs["compare_alternatives"] = {
                "feasible": [
                    {
                        "title": c["title"],
                        "mode": c["mode"],
                        "cost": c["estimated_cost"],
                        "currency": c["currency"],
                        "arrival": c["arrival"],
                        "minutes_to_lss": c["minutes_to_last_safe_switch"],
                    }
                    for c in assessment["recovery"]["feasible"][:3]
                ],
                "rejected_count": assessment["recovery"]["rejected_count"],
            }

        if any(k in q for k in ["weather", "fog", "snow", "rain", "mausam", "kohra"]):
            tools_called.append("get_weather")
            tool_outputs["get_weather"] = assessment["weather"]

        if any(k in q for k in ["evidence", "source", "trust", "proof", "conflict", "stale"]):
            tools_called.append("get_evidence")
            tool_outputs["get_evidence"] = assessment["signal_trust"]

        if any(k in q for k in ["plan", "ladder", "plan b", "plan c"]):
            tools_called.append("get_conditional_plans")
            tool_outputs["get_conditional_plans"] = assessment["plan_ladder"]

        if any(k in q for k in ["hotel", "deadline", "interview", "exam", "ripple", "impact"]):
            tools_called.append("get_ripple_impact")
            tool_outputs["get_ripple_impact"] = assessment["ripple"]

        if any(k in q for k in ["family", "message", "sms", "whatsapp", "notify", "update"]):
            tools_called.append("generate_family_update")
            best = assessment["recovery"]["best_candidate"]
            tool_outputs["generate_family_update"] = {
                "draft": (
                    f"Update: My journey ({journey.name}) is currently {assessment['connection']['status']}. "
                    f"Recommended action: {assessment['waitwise']['action']}."
                    + (f" Reviewing backup: {best['title']}." if best else "")
                    + " Will confirm once settled. (Draft generated locally — nothing sent.)"
                )
            }

        if any(k in q for k in ["stranded", "help", "rescue", "checklist", "stuck"]):
            tools_called.append("generate_rescue_checklist")
            tool_outputs["generate_rescue_checklist"] = [
                "Verify live departure/delay status at the official station/airline counter.",
                "Do not cancel original ticket until replacement seat is confirmed.",
                "Notify hotel/family if arrival slips past check-in deadline.",
                "Keep offline snapshot saved in YatraIQ My Trips.",
            ]

        if any(k in q for k in ["transfer", "platform", "gate", "walk", "luggage"]):
            tools_called.append("get_transfer_estimate")
            tool_outputs["get_transfer_estimate"] = assessment["connection"]["transfer_bounds"]

        if not tools_called:
            tools_called.extend(["get_journey_status", "evaluate_wait_or_switch"])
            tool_outputs["get_journey_status"] = {"journey_name": journey.name, "status": assessment["connection"]["status"]}
            tool_outputs["evaluate_wait_or_switch"] = assessment["waitwise"]

    # Tourism / planning tools
    if any(k in q for k in ["trip", "itinerary", "plan", "day", "switzerland", "japan", "paris", "jaipur", "dubai", "budget", "destination", "visit"]):
        matched_dest = next(
            (d for d in list_destinations() if d["country"].lower() in q or d["city"].lower() in q or d["name"].lower().split()[0] in q),
            None,
        )
        days_m = re.search(r"(\d)\s*[-\s]?(?:day|days|din)", q)
        days = int(days_m.group(1)) if days_m else 3
        dest_name = matched_dest["name"] if matched_dest else "Jaipur & Amber"
        budget = 45000 if (matched_dest and matched_dest["budget_tier"] == "Premium") else 18000
        itin = generate_itinerary(ItineraryRequest(
            origin="Home",
            destination=dest_name,
            start_date="2026-01-20",
            days=days,
            budget=budget,
            currency="INR",
            passengers=2,
        ))
        tools_called.extend(["suggest_itinerary", "estimate_travel_budget"])
        tool_outputs["suggest_itinerary"] = {"title": itin["title"], "days": itin["days"], "highlights": [d["activities"][0]["title"] for d in itin["days_plan"]]}
        tool_outputs["estimate_travel_budget"] = itin["budget_breakdown"]

    if "saved" in q:
        tools_called.append("get_saved_destinations")
        tool_outputs["get_saved_destinations"] = [d["name"] for d in db.list_saved_destinations()]

    # Deduplicate tool names while preserving order
    unique_tools = list(dict.fromkeys([t for t in tools_called if t in ALLOWLISTED_TOOLS]))
    return unique_tools, tool_outputs, assessment


def _format_grounded_fallback(
    message: str,
    language: str,
    journey: Optional[Journey],
    assessment: Optional[dict[str, Any]],
    tool_outputs: dict[str, Any],
) -> str:
    """Crisp, accurate, grounded response when Ollama is unavailable."""
    lang = language.lower()
    is_hi = lang in {"hi", "hi-in", "hindi"}
    is_hinglish = lang in {"hinglish", "hi-en"} or any(w in message.lower() for w in ["meri", "kya", "agar", "karun", "bachenge", "raasta", "ruku"])

    if "suggest_itinerary" in tool_outputs and "assess_connection" not in tool_outputs:
        itin = tool_outputs["suggest_itinerary"]
        bud = tool_outputs["estimate_travel_budget"]
        highlights = ", ".join(itin["highlights"])
        if is_hi or is_hinglish:
            return (
                f"Maine {itin['title']} ka starter plan bana diya hai. Highlights: {highlights}. "
                f"Estimated budget: {bud['total']:.0f} {bud['currency']} (Transport {bud['transport']:.0f}, Stay {bud['accommodation']:.0f}, Food {bud['food']:.0f}). "
                "Yeh estimate hai — booking se pehle live fares aur timings verify karein."
            )
        return (
            f"Here is a starter outline for **{itin['title']}**: {highlights}. "
            f"Estimated total budget: {bud['total']:.0f} {bud['currency']} "
            f"(Transport {bud['transport']:.0f}, Stay {bud['accommodation']:.0f}, Food {bud['food']:.0f}, Activities {bud['activities']:.0f}, Buffer {bud['contingency']:.0f}). "
            "Note: These are starter estimates, not live carrier offers."
        )

    if assessment is None or journey is None:
        if is_hi:
            return "Kripya pehle koi active journey select karein ya Demo journey load karein taaki main connection aur recovery options bata sakoon."
        return "Please select or load a demo journey so I can inspect live connection bounds, OptionDecay, and recovery alternatives."

    conn = assessment["connection"]
    ww = assessment["waitwise"]
    decay = assessment["option_decay"]
    best = assessment["recovery"]["best_candidate"]

    if "simulate_scenario" in tool_outputs:
        sim = tool_outputs["simulate_scenario"]
        if is_hi:
            return (
                f"अगर आप {sim['wait_minutes']} मिनट रुकते हैं, तो {sim['remaining_options']} विकल्प बचेंगे। "
                + (
                    f"सबसे अच्छा बाकी विकल्प: {sim['best_candidate']} (~{sim['cheapest_cost']:.0f} {sim['currency']} न्यूनतम)। "
                    if sim["best_candidate"] else "कोई valid विकल्प नहीं बचेगा — तुरंत सहायता लें। "
                )
                + f"मुख्य सलाह: {ww['headline']}"
            )
        if is_hinglish:
            return (
                f"Agar aap {sim['wait_minutes']} minute wait karte hain, toh {sim['remaining_options']} feasible options bachenge. "
                + (
                    f"Sabse sasta remaining option approx {sim['cheapest_cost']:.0f} {sim['currency']} ka hoga; best backup: {sim['best_candidate']}. "
                    if sim["best_candidate"] else "Koi feasible option nahi bachega! "
                )
                + (f"{decay['summary']}" if decay.get("first_cost_jump") else "")
            )
        return (
            f"If you wait **+{sim['wait_minutes']} minutes**, **{sim['remaining_options']} feasible option(s)** remain "
            + (f"(cheapest remaining ~{sim['cheapest_cost']:.0f} {sim['currency']}; best backup: **{sim['best_candidate']}**). " if sim["best_candidate"] else "(none remain — seek assistance). ")
            + decay["summary"]
        )

    if "generate_family_update" in tool_outputs:
        return tool_outputs["generate_family_update"]["draft"]

    if "generate_rescue_checklist" in tool_outputs:
        steps = " ".join(f"{i+1}. {s}" for i, s in enumerate(tool_outputs["generate_rescue_checklist"]))
        return f"Stranded Recovery Checklist (read-only guidance): {steps}"

    if is_hi:
        return (
            f"आपकी यात्रा **{journey.name}** की स्थिति: **{conn['status']}** "
            f"(slack: {conn['worst_slack_minutes']:.0f} से {conn['best_slack_minutes']:.0f} मिनट)। "
            f"सलाह: {ww['headline']} "
            + (f"सबसे अच्छा विकल्प: {best['title']} (~{best['estimated_cost']:.0f} {best['currency']}, Last Safe Switch {best['minutes_to_last_safe_switch']:.0f} मिनट में)।" if best else "अभी कोई विकल्प constraints पूरा नहीं कर रहा।")
        )
    if is_hinglish:
        return (
            f"Aapki journey **{journey.name}** abhi **{conn['status']}** hai "
            f"(slack range: {conn['worst_slack_minutes']:.0f} se {conn['best_slack_minutes']:.0f} min). "
            f"Meri salaah: **{ww['action']}** — {ww['headline']} "
            + (f"Best backup: {best['title']} (~{best['estimated_cost']:.0f} {best['currency']}, {best['minutes_to_last_safe_switch']:.0f} min bache hain)." if best else "Abhi koi feasible backup nahi hai.")
        )

    return (
        f"Current status for **{journey.name}**: **{conn['status']}** "
        f"(slack bounds: {conn['worst_slack_minutes']:.0f} to {conn['best_slack_minutes']:.0f} min). "
        f"**Recommended action:** {ww['headline']} "
        + (
            f"Top conditional backup: **{best['title']}** (~{best['estimated_cost']:.0f} {best['currency']}, "
            f"Last Safe Switch in {best['minutes_to_last_safe_switch']:.0f} min). "
            if best else "No candidate currently passes all hard constraints. "
        )
        + f"{decay['summary']} (Source data mode: {journey.data_mode.value}.)"
    )


def answer_query(
    message: str,
    journey: Optional[Journey],
    observations: list[Observation],
    language: str = "en",
    history: Optional[list[dict[str, str]]] = None,
) -> dict[str, Any]:
    """Run grounded tool execution + optional Sarvam AI / Ollama explanation."""
    tools_called, tool_outputs, assessment = _run_tools_for_query(message, journey, observations, language)
    ollama_status = _check_ollama_status()
    reply = ""
    engine_used = "DETERMINISTIC_GROUNDED_FALLBACK"

    if sarvam_configured():
        system_prompt = (
            "You are YatraSaathi, an honest, concise travel recovery AI assistant for YatraIQ 5.0.\n"
            f"Respond in language code: {language} (support English, Hindi, or Hinglish naturally).\n"
            "STRICT RULES:\n"
            "- Only cite numbers, ETAs, costs, statuses, and alternatives present in TOOL_OUTPUTS.\n"
            "- Never invent booking confirmations, live fares, or probabilities.\n"
            "- Mention briefly if data is SIMULATED or ESTIMATED.\n"
            "- Keep the reply concise (3-5 sentences) and actionable.\n"
        )
        messages = [{"role": "system", "content": system_prompt}]
        for turn in (history or [])[-8:]:
            role = str(turn.get("role") or "").lower()
            content = str(turn.get("content") or "")
            if role in {"user", "assistant"} and content.strip():
                messages.append({"role": role, "content": content})
        messages.append({
            "role": "user",
            "content": (
                f"USER_QUESTION: {message}\n\n"
                f"LIVE_CONTEXT: journey={journey.name if journey else None}; revision={journey.revision if journey else None}\n\n"
                f"TOOL_OUTPUTS: {json.dumps(tool_outputs, ensure_ascii=False, default=str)[:3200]}"
            ),
        })
        try:
            text = sarvam_chat(messages, temperature=0.3, max_tokens=600)
            if text:
                reply = text
                engine_used = f"SARVAM:{settings.sarvam_chat_model}"
        except Exception:
            reply = ""

    agent_evidence: Optional[dict[str, Any]] = None
    if not reply and ollama_status["available"] and journey is not None and assessment is not None:
        strands_res = run_strands_turn(
            message, journey, observations, language, assessment, tool_outputs,
            ollama_status["model"],
        )
        if strands_res:
            if strands_res.get("agent_evidence"):
                agent_evidence = strands_res["agent_evidence"]
            if strands_res.get("reply"):
                reply = strands_res["reply"]
                engine_used = strands_res["engine"]
                if strands_res.get("tools_called"):
                    tools_called = list(dict.fromkeys(tools_called + strands_res["tools_called"]))

    if not reply and ollama_status["available"]:
        prompt = (
            "You are YatraSaathi, an honest, concise travel recovery AI assistant for YatraIQ 5.0.\n"
            f"Respond in language code: {language} (support English, Hindi, or Hinglish naturally).\n"
            "STRICT RULES:\n"
            "- Only cite numbers, ETAs, costs, statuses, and alternatives present in TOOL_OUTPUTS.\n"
            "- Never invent booking confirmations, live fares, or probabilities.\n"
            "- Mention briefly if data is SIMULATED or ESTIMATED.\n"
            "- Keep the reply concise (3-5 sentences) and actionable.\n\n"
            f"USER_QUESTION: {message}\n\n"
            f"TOOL_OUTPUTS: {json.dumps(tool_outputs, ensure_ascii=False)[:3500]}\n"
        )
        try:
            with httpx.Client(timeout=12.0) as client:
                r = client.post(
                    f"{settings.ollama_base_url}/api/generate",
                    json={"model": ollama_status["model"], "prompt": prompt, "stream": False},
                )
                r.raise_for_status()
                text = r.json().get("response", "").strip()
                if text:
                    reply = text
                    engine_used = f"OLLAMA:{ollama_status['model']}"
        except Exception:
            reply = ""

    if not reply:
        reply = _format_grounded_fallback(message, language, journey, assessment, tool_outputs)

    if agent_evidence is None:
        agent_evidence = {
            "agent_mode": "STRANDS_AGENTS_SDK" if engine_used.startswith("STRANDS") else (
                "SARVAM_GROUNDED_ORCHESTRATOR" if engine_used.startswith("SARVAM") else (
                    "OLLAMA_GROUNDED_PROMPT" if engine_used.startswith("OLLAMA") else "DETERMINISTIC_GROUNDED_FALLBACK"
                )
            ),
            "provider": "Sarvam AI" if engine_used.startswith("SARVAM") else ("Ollama" if engine_used.startswith("OLLAMA") else "Canonical engine"),
            "model": engine_used,
            "tools_executed": tools_called,
            "data_freshness": assessment["signal_trust"]["trust_label"] if assessment else None,
            "recommendation_explanation": assessment["waitwise"]["headline"] if assessment else None,
            "executed_at": assessment["evaluated_at"] if assessment else None,
        }

    return {
        "reply": reply,
        "language": language,
        "engine": engine_used,
        "tools_called": tools_called,
        "agent_evidence": agent_evidence,
        "grounded_data": tool_outputs,
        "journey_id": journey.id if journey else None,
        "disclaimer": "Read-only decision support. YatraSaathi never performs unauthorized bookings or sends external messages.",
    }


async def answer_conversation(
    message: str,
    journey: Optional[Journey],
    observations: list[Observation],
    language: str = "en",
    history: Optional[list[dict[str, str]]] = None,
    session_id: Optional[str] = None,
) -> dict[str, Any]:
    """Full conversational turn: multi-turn trip planner first, then general grounded Q&A."""
    history = history or []
    analysis = analyze_conversation(message, history, language)
    lang = analysis.get("language") or language

    if analysis.get("handled"):
        weather = None
        dest = analysis.get("destination")
        if analysis.get("stage") == "ready" and dest:
            try:
                weather = await fetch_weather(dest["lat"], dest["lon"], location_name=dest["name"])
            except Exception:
                weather = None
        result = build_planner_result(analysis, weather=weather, language=lang)
        reply = result["reply"]
        engine_used = "DETERMINISTIC_PLANNER"
        if sarvam_configured():
            try:
                messages = planner_prompt(analysis, result, message, history, lang)
                text = sarvam_chat(messages, temperature=0.35, max_tokens=700, session_id=session_id)
                if text:
                    reply = text
                    engine_used = f"SARVAM:{settings.sarvam_chat_model}"
            except Exception:
                pass
        plan = result["plan"]
        grounded = {
            "planner": {
                "stage": result["stage"],
                "slots": result["slots"],
                "options": plan["options"] if plan else [],
                "best": plan["best_mode"] if plan else None,
                "weather": weather if (weather and weather.get("status") == "AVAILABLE") else None,
            }
        }
        return {
            "reply": reply,
            "language": lang,
            "engine": engine_used,
            "tools_called": result["tools_called"],
            "grounded_data": grounded,
            "journey_id": journey.id if journey else None,
            "plan": plan,
            "quick_replies": result["quick_replies"],
            "stage": result["stage"],
            "disclaimer": DISCLAIMER,
        }

    base = answer_query(message, journey, observations, language=language, history=history)
    base["plan"] = None
    base["quick_replies"] = quick_replies_for("start", lang)
    base["stage"] = "general"
    return base
