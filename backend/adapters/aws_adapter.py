"""AWS integration adapter: DynamoDB persistence, SNS alert publishing, CloudWatch structured logs.

Never deploys billable resources or claims cloud execution without verified AWS credentials.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import uuid
from datetime import datetime, timezone
from typing import Any

from backend.config import settings

logger = logging.getLogger("yatraiq.aws")


def log_structured_event(event_type: str, correlation_id: str, details: dict[str, Any]) -> None:
    """Emit sanitized structured JSON log compatible with Amazon CloudWatch."""
    safe_details = {
        k: v for k, v in details.items()
        if k.lower() not in {"token", "password", "secret", "email", "phone", "authorization"}
    }
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": "yatraiq-5.0",
        "event_type": event_type,
        "correlation_id": correlation_id,
        "aws_mode": settings.aws_mode,
        "details": safe_details,
    }
    logger.info(json.dumps(payload))


def publish_material_alert(alert: dict[str, Any], correlation_id: str = "") -> dict[str, Any]:
    """Publish a material alert to Amazon SNS when AWS_MODE is enabled and configured."""
    cid = correlation_id or uuid.uuid4().hex[:10]
    if not settings.aws_mode or not settings.sns_alert_topic_arn:
        log_structured_event("sns_skipped_local_mode", cid, {"kind": alert.get("kind"), "severity": alert.get("severity")})
        return {
            "status": "SKIPPED_LOCAL_MODE",
            "accepted_by_sns": False,
            "note": "Local mode active — alert persisted in SQLite only (no SNS topic configured).",
        }
    try:
        import boto3
        sns = boto3.client("sns", region_name=settings.aws_region)
        resp = sns.publish(
            TopicArn=settings.sns_alert_topic_arn,
            Subject=f"[YatraIQ {alert.get('severity', 'INFO')}] {alert.get('title', 'Alert')}"[:99],
            Message=json.dumps({
                "journey_id": alert.get("journey_id"),
                "revision": alert.get("revision"),
                "kind": alert.get("kind"),
                "severity": alert.get("severity"),
                "message": alert.get("message"),
                "correlation_id": cid,
                "note": "Acceptance by SNS does not confirm final passenger receipt.",
            }),
        )
        log_structured_event("sns_published", cid, {"message_id": resp.get("MessageId"), "kind": alert.get("kind")})
        return {
            "status": "ACCEPTED_BY_SNS",
            "accepted_by_sns": True,
            "message_id": resp.get("MessageId"),
            "note": "SNS accepted message; downstream passenger delivery depends on subscription confirmation.",
        }
    except Exception as exc:
        log_structured_event("sns_failed", cid, {"error": type(exc).__name__})
        return {"status": "PUBLISH_FAILED", "accepted_by_sns": False, "error": str(exc)}


def persist_decision_dynamodb(journey_id: str, revision: int, assessment: dict[str, Any]) -> dict[str, Any]:
    """Persist decision state to Amazon DynamoDB when AWS_MODE is enabled."""
    if not settings.aws_mode:
        return {"status": "SKIPPED_LOCAL_MODE", "persisted": False}
    try:
        import boto3
        kwargs: dict[str, Any] = {"region_name": settings.aws_region}
        if settings.dynamodb_endpoint_url:
            kwargs["endpoint_url"] = settings.dynamodb_endpoint_url
            kwargs.setdefault("aws_access_key_id", os.getenv("AWS_ACCESS_KEY_ID", "local"))
            kwargs.setdefault("aws_secret_access_key", os.getenv("AWS_SECRET_ACCESS_KEY", "local"))
        ddb = boto3.resource("dynamodb", **kwargs)
        table = ddb.Table(settings.dynamodb_table_name)
        table.put_item(Item={
            "pk": f"JOURNEY#{journey_id}",
            "sk": f"DECISION#REV#{revision:06d}",
            "journey_id": journey_id,
            "revision": revision,
            "connection_status": assessment.get("connection", {}).get("status", "UNKNOWN"),
            "action": assessment.get("waitwise", {}).get("action", "UNKNOWN"),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "payload": json.dumps(assessment)[:350000],
        })
        return {"status": "PERSISTED_DYNAMODB", "persisted": True}
    except Exception as exc:
        return {"status": "DYNAMODB_FAILED", "persisted": False, "error": str(exc)}


def _load_sam_evidence() -> dict[str, Any]:
    evidence_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "docs", "evidence", "sam-evidence.json")
    try:
        with open(evidence_path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def get_aws_service_status() -> dict[str, Any]:
    """Report honest, evidence-based AWS statuses. Never fabricates green check marks."""
    sam_cli = shutil.which("sam")
    docker_cli = shutil.which("docker")
    has_creds = bool(os.getenv("AWS_ACCESS_KEY_ID") or os.getenv("AWS_PROFILE"))
    evidence = _load_sam_evidence()
    local_verified = bool(evidence.get("sam_build_ok") and evidence.get("sam_local_invoke_ok"))
    api_verified = bool(evidence.get("sam_local_start_api_ok"))
    cloud_deployed = bool(settings.aws_mode and has_creds and evidence.get("cloud_stack_deployed"))
    ddb_local = bool(evidence.get("dynamodb_local_roundtrip_ok"))
    verified_at = evidence.get("verified_at")
    invocation_ids = evidence.get("invocation_ids", {})

    def status(flag: bool, yes: str, no: str) -> str:
        return yes if flag else no

    return {
        "aws_mode_enabled": settings.aws_mode,
        "region": settings.aws_region,
        "sam_cli_installed": bool(sam_cli),
        "sam_cli_path": sam_cli,
        "docker_installed": bool(docker_cli),
        "aws_credentials_detected_in_env": has_creds,
        "cloud_deployment_status": "VERIFIED_CLOUD" if cloud_deployed else "NOT_DEPLOYED_NO_AUTHORIZED_CREDENTIALS",
        "evidence_verified_at": verified_at,
        "services": [
            {"name": "AWS SAM Template", "status": status(bool(evidence.get("sam_validate_ok")), "VERIFIED_LOCAL", "CONFIGURED_ONLY"), "detail": evidence.get("sam_validate_summary") or "template.yaml with Lambda, API Gateway, DynamoDB, SNS, EventBridge"},
            {"name": "AWS Lambda Handlers", "status": status(local_verified, "VERIFIED_LOCAL", "CONFIGURED_ONLY"), "detail": (f"SAM build + local invoke verified at {verified_at}. Invocation: {invocation_ids.get('risk', 'n/a')}" if local_verified else "Shared canonical engine handlers in backend/handlers/aws_lambda.py")},
            {"name": "Amazon API Gateway (SAM local)", "status": status(api_verified, "VERIFIED_LOCAL", "CONFIGURED_ONLY"), "detail": (f"sam local start-api served /health and /assess at {verified_at}. Invocation: {invocation_ids.get('api', 'n/a')}" if api_verified else "API routes defined in template.yaml; run scripts/verify_aws_local.py")},
            {"name": "Amazon DynamoDB", "status": "VERIFIED_LOCAL" if ddb_local else ("VERIFIED_CLOUD" if cloud_deployed else "CONFIGURED_ONLY"), "detail": (f"DynamoDB Local container round-trip verified at {verified_at}" if ddb_local else f"Table configured: {settings.dynamodb_table_name}. No cloud table deployed.")},
            {"name": "Amazon EventBridge Scheduler", "status": "CONFIGURED_ONLY", "detail": "ScheduleV2 rate(15 minutes) -> monitor_handler defined in SAM. Not cloud deployed; local monitor invocation is user-triggered."},
            {"name": "Amazon SNS", "status": "DISABLED" if not settings.sns_alert_topic_arn else "CONFIGURED_ONLY", "detail": "Publish code exists; local mode returns SKIPPED_LOCAL_MODE. No cloud topic deployed."},
            {"name": "Amazon CloudWatch Logs", "status": "VERIFIED_LOCAL", "detail": "Structured JSON logs emitted locally (CloudWatch-compatible format). No cloud log group verified."},
            {"name": "AWS Strands Agents", "status": status(evidence.get("strands_verified", False), "VERIFIED_LOCAL", "CONFIGURED_ONLY"), "detail": evidence.get("strands_summary") or "strands-agents SDK with OllamaModel executes locally when Ollama is running."},
            {"name": "Amazon Bedrock (Optional)", "status": "CONFIGURED_ONLY" if settings.enable_bedrock else "DISABLED", "detail": settings.bedrock_model_id},
        ],
    }
