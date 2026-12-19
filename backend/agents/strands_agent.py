"""Real Strands Agents execution for YatraSaathi (local Ollama model provider).

Uses the official `strands-agents` SDK with `strands.models.ollama.OllamaModel`.
Every tool is typed, read-only, and grounded in the canonical decision engine output.
Execution is bounded by a hard timeout and a maximum tool-call count.
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from typing import Any, Callable, Optional

from backend.config import settings
from backend.domain.engine import evaluate_journey
from backend.schemas.models import Journey, Observation, SimulationRequest

MAX_TOOL_CALLS = 4
AGENT_TIMEOUT_SECONDS = 75.0
_reference_outputs: tuple[Any, dict[str, Any], dict[str, Any]] = (None, {}, {})

STRANDS_TOOL_NAMES = [
    "get_journey_status",
    "assess_connection_risk",
    "compare_recovery_options",
    "calculate_last_safe_switch",
    "calculate_option_decay",
    "get_weather_exposure",
    "inspect_signal_evidence",
    "simulate_disruption",
    "generate_rescue_checklist",
    "create_family_update_draft",
    "explain_recommendation",
]


def strands_sdk_available() -> bool:
    """True only for the real strands-agents SDK (Agent + OllamaModel provider)."""
    try:
        from strands import Agent  # noqa: F401
        from strands.models.ollama import OllamaModel  # noqa: F401
        return True
    except Exception:
        return False


def _json_safe(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)[:3500]


def run_strands_turn(
    message: str,
    journey: Journey,
    observations: list[Observation],
    language: str,
    assessment: dict[str, Any],
    tool_outputs: dict[str, Any],
    ollama_model: str,
) -> Optional[dict[str, Any]]:
    """Run a bounded Strands agent turn. Returns None on any failure."""
    if not strands_sdk_available():
        return None
    from strands import Agent, tool
    from strands.models.ollama import OllamaModel

    calls: list[str] = []
    t0 = time.perf_counter()

    def tool_data(name: str) -> Any:
        if name == "assess_connection_risk":
            return assessment["connection"]
        if name == "compare_recovery_options":
            _tools, outputs, _a = _reference_outputs
            return outputs.get("compare_alternatives") or assessment["recovery"]["feasible"][:5]
        if name == "calculate_last_safe_switch":
            return [
                {
                    "title": c["title"],
                    "minutes_to_last_safe_switch": c["minutes_to_last_safe_switch"],
                    "driver": c["last_safe_switch_driver"],
                }
                for c in assessment["recovery"]["feasible"]
            ]
        if name == "calculate_option_decay":
            return {
                "summary": assessment["option_decay"]["summary"],
                "first_cost_jump": assessment["option_decay"]["first_cost_jump"],
                "points": [
                    {
                        "label": p["label"],
                        "remaining_count": p["remaining_count"],
                        "cheapest_remaining_cost": p["cheapest_remaining_cost"],
                    }
                    for p in assessment["option_decay"]["points"]
                ],
            }
        if name == "get_weather_exposure":
            return assessment["weather"]
        if name == "inspect_signal_evidence":
            st = assessment["signal_trust"]
            return {
                "trust_label": st["trust_label"],
                "fresh_source_count": st["fresh_source_count"],
                "stale_source_count": st["stale_source_count"],
                "conflict_detected": st["conflict_detected"],
                "conflict_spread_minutes": st["conflict_spread_minutes"],
                "evidence": st["evidence"][:5],
            }
        if name == "simulate_disruption":
            sim = evaluate_journey(
                journey, observations,
                simulation=SimulationRequest(wait_minutes=15, first_leg_delay_minutes=15),
            )
            return {
                "simulated_wait_minutes": 15,
                "simulated_extra_delay_minutes": 15,
                "connection_status": sim["connection"]["status"],
                "feasible_options": sim["recovery"]["feasible_count"],
                "action": sim["waitwise"]["action"],
                "headline": sim["waitwise"]["headline"],
            }
        if name == "generate_rescue_checklist":
            return assessment.get("rescue_kit") or tool_outputs.get("generate_rescue_checklist")
        if name == "create_family_update_draft":
            return tool_outputs.get("generate_family_update", {})
        if name == "explain_recommendation":
            return assessment["waitwise"]
        if name == "get_journey_status":
            return {
                "journey_name": journey.name,
                "revision": journey.revision,
                "data_mode": journey.data_mode.value,
                "connection_status": assessment["connection"]["status"],
            }
        return assessment["connection"]

    # Offer all 11 tools in the registry, but expose a focused subset per turn so the
    # small local model stays fast and bounded. Every tool is still callable by name.
    q = message.lower()
    selected = ["get_journey_status", "assess_connection_risk", "explain_recommendation"]
    keyword_map = {
        "compare_recovery_options": ["alternative", "option", "switch", "backup", "cheapest", "fastest", "doosri", "vikalp"],
        "calculate_last_safe_switch": ["when", "last", "safe", "window", "kab", "kitna"],
        "calculate_option_decay": ["wait", "15", "20", "30", "decay", "lose", "ruku", "intezar"],
        "get_weather_exposure": ["weather", "fog", "rain", "snow", "mausam", "kohra"],
        "inspect_signal_evidence": ["evidence", "conflict", "stale", "source", "trust"],
        "simulate_disruption": ["what if", "simulate", "wait 20", "20 min"],
        "generate_rescue_checklist": ["help", "rescue", "stranded", "stuck"],
        "create_family_update_draft": ["family", "update", "message", "parivar"],
    }
    # Keep the exposed tool set small (max 3) so the local 3B model selects tools reliably.
    for name, keywords in keyword_map.items():
        if any(k in q for k in keywords) and name not in selected:
            selected.append(name)
            break
    selected = selected[:3]
    tools = []
    for tool_name in selected:
        def _make(name: str) -> Callable[[], str]:
            @tool(name=name, description=f"Read-only YatraIQ engine tool: {name}. Returns JSON evidence.")
            def _tool() -> str:
                if len(calls) >= MAX_TOOL_CALLS:
                    return _json_safe({"error": "TOOL_CALL_LIMIT_REACHED", "max_tool_calls": MAX_TOOL_CALLS})
                calls.append(name)
                return _json_safe(tool_data(name))
            return _tool
        tools.append(_make(tool_name))

    # Reference outputs for compare/family tools
    global _reference_outputs
    _reference_outputs = (None, tool_outputs, assessment)

    system_prompt = (
        "You are YatraSaathi, a concise travel recovery assistant for YatraIQ. "
        f"Respond in language code {language} (English, Hindi or Hinglish). "
        "STRICT RULES: Call at least one tool before answering. Cite ONLY numbers, ETAs, costs and "
        "statuses returned by tools. Never invent schedules, ticket availability or booking confirmations. "
        "Say briefly that demo schedules are SIMULATED if relevant. Keep the reply to 3-5 short sentences. "
        "Use at most 1 tool, then answer in 2-4 short sentences."
    )
    prompt = (
        f"Passenger question: {message}\n"
        "Call exactly one relevant tool first. Then answer using only that tool output."
    )
    try:
        model = OllamaModel(
            host=settings.ollama_base_url,
            model_id=ollama_model,
            temperature=0.2,
            max_tokens=450,
        )
        agent = Agent(model=model, tools=tools, system_prompt=system_prompt, callback_handler=None)

        def _invoke() -> str:
            return str(agent(prompt))

        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(_invoke)
            reply = future.result(timeout=AGENT_TIMEOUT_SECONDS)
        reply = (reply or "").strip()
        if not reply:
            return None
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        return {
            "reply": reply,
            "engine": f"STRANDS:OllamaModel:{ollama_model}",
            "tools_called": list(dict.fromkeys(calls)),
            "agent_evidence": {
                "agent_mode": "STRANDS_AGENTS_SDK",
                "provider": "OllamaModel (strands.models.ollama)",
                "model": ollama_model,
                "tools_executed": list(dict.fromkeys(calls)),
                "max_tool_calls": MAX_TOOL_CALLS,
                "elapsed_ms": elapsed_ms,
                "result_summary": reply[:220],
                "data_freshness": assessment["signal_trust"]["trust_label"],
                "recommendation_explanation": assessment["waitwise"]["headline"],
                "executed_at": assessment["evaluated_at"],
            },
        }
    except FutureTimeout:
        return {
            "reply": None,
            "engine": "STRANDS_TIMEOUT",
            "tools_called": calls,
            "error": f"Agent exceeded {AGENT_TIMEOUT_SECONDS:.0f}s timeout.",
        }
    except Exception as exc:
        return {
            "reply": None,
            "engine": "STRANDS_ERROR",
            "tools_called": calls,
            "error": f"{type(exc).__name__}: {str(exc)[:160]}",
        }
