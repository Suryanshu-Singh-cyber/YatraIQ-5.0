"""AWS Lambda handlers sharing the canonical YatraIQ 5.0 decision engine.

Handlers:
- monitor_handler: triggered by Amazon EventBridge Scheduler
- observation_handler: processes incoming observation event
- health_handler: lightweight readiness check
"""
from __future__ import annotations

import json
import uuid
from typing import Any

from backend.adapters.aws_adapter import (
    log_structured_event,
    persist_decision_dynamodb,
    publish_material_alert,
)
from backend.domain.engine import evaluate_journey
from backend.fixtures.demos import build_demo_a_india_winter_rail
from backend.schemas.models import Journey, Observation


def _resp(status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def health_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    return _resp(200, {"status": "ok", "service": "yatraiq-lambda", "engine": "canonical-v5"})


def monitor_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """Scheduled monitoring Lambda handler using the shared decision engine."""
    cid = (event or {}).get("correlation_id") or uuid.uuid4().hex[:10]
    try:
        if event and "journey" in event:
            journey = Journey.model_validate(event["journey"])
            observations = [Observation.model_validate(o) for o in event.get("observations", [])]
        else:
            journey, observations = build_demo_a_india_winter_rail()

        assessment = evaluate_journey(journey, observations)
        ddb_res = persist_decision_dynamodb(journey.id, journey.revision, assessment)
        published_alerts = [
            publish_material_alert(a, correlation_id=cid)
            for a in assessment.get("alerts", [])
            if a.get("severity") in {"CRITICAL", "WARNING"}
        ]
        log_structured_event("monitor_completed", cid, {
            "journey_id": journey.id,
            "connection_status": assessment["connection"]["status"],
            "alerts_count": len(assessment.get("alerts", [])),
        })
        return _resp(200, {
            "correlation_id": cid,
            "journey_id": journey.id,
            "connection_status": assessment["connection"]["status"],
            "waitwise_action": assessment["waitwise"]["action"],
            "headline": assessment["waitwise"]["headline"],
            "dynamodb": ddb_res,
            "sns_results": published_alerts,
            "latency_ms": assessment["latency_ms"],
        })
    except Exception as exc:
        log_structured_event("monitor_failed", cid, {"error": type(exc).__name__})
        return _resp(500, {"correlation_id": cid, "error": str(exc)})


def risk_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """API Gateway handler: assess connection risk and recovery feasibility on the canonical engine."""
    cid = (event or {}).get("correlation_id") or uuid.uuid4().hex[:10]
    try:
        body = event.get("body", event) if isinstance(event, dict) else {}
        if isinstance(body, str):
            body = json.loads(body) if body.strip() else {}
        if body and "journey" in body:
            journey = Journey.model_validate(body["journey"])
            observations = [Observation.model_validate(o) for o in body.get("observations", [])]
        else:
            journey, observations = build_demo_a_india_winter_rail()
        assessment = evaluate_journey(journey, observations)
        log_structured_event("risk_assessed", cid, {
            "journey_id": journey.id,
            "connection_status": assessment["connection"]["status"],
            "waitwise_action": assessment["waitwise"]["action"],
        })
        return _resp(200, {
            "correlation_id": cid,
            "journey_id": journey.id,
            "engine": "canonical-v5",
            "execution": "AWS_LAMBDA_HANDLER",
            "connection": assessment["connection"],
            "waitwise": assessment["waitwise"],
            "signal_trust": assessment.get("signal_trust"),
            "option_decay": assessment.get("option_decay"),
            "recovery_feasible_count": assessment["recovery"]["feasible_count"],
            "alerts_count": len(assessment.get("alerts", [])),
            "latency_ms": assessment["latency_ms"],
        })
    except Exception as exc:
        log_structured_event("risk_assessment_failed", cid, {"error": type(exc).__name__})
        return _resp(500, {"correlation_id": cid, "error": str(exc)})


def observation_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """Process an observation payload and recalculate decision state."""
    cid = (event or {}).get("correlation_id") or uuid.uuid4().hex[:10]
    body = event.get("body", event) if isinstance(event, dict) else {}
    if isinstance(body, str):
        body = json.loads(body)
    if "journey" not in body or "observation" not in body:
        return _resp(400, {"error": "Payload must include 'journey' and 'observation'."})
    journey = Journey.model_validate(body["journey"])
    obs = Observation.model_validate(body["observation"])
    existing = [Observation.model_validate(o) for o in body.get("existing_observations", [])]
    all_obs = existing + [obs]
    assessment = evaluate_journey(journey, all_obs)
    log_structured_event("observation_processed", cid, {
        "journey_id": journey.id,
        "service_id": obs.service_id,
        "connection_status": assessment["connection"]["status"],
    })
    return _resp(200, {"correlation_id": cid, "assessment": assessment})
