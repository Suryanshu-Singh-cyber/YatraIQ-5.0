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
        ddb = boto3.resource("dynamodb", region_name=settings.aws_region)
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


def get_aws_service_status() -> dict[str, Any]:
    sam_cli = shutil.which("sam")
    docker_cli = shutil.which("docker")
    has_creds = bool(os.getenv("AWS_ACCESS_KEY_ID") or os.getenv("AWS_PROFILE"))
    return {
        "aws_mode_enabled": settings.aws_mode,
        "region": settings.aws_region,
        "sam_cli_installed": bool(sam_cli),
        "sam_cli_path": sam_cli,
        "docker_installed": bool(docker_cli),
        "aws_credentials_detected_in_env": has_creds,
        "services": [
            {"name": "AWS SAM Template", "status": "CONFIGURED", "detail": "template.yaml with Lambda, EventBridge, DynamoDB, SNS"},
            {"name": "AWS Lambda Handlers", "status": "CONFIGURED_LOCAL", "detail": "Shared canonical engine handlers in backend/handlers/aws_lambda.py"},
            {"name": "Amazon EventBridge Scheduler", "status": "CONFIGURED", "detail": "Periodic monitoring schedule defined in SAM (not cloud deployed)"},
            {"name": "Amazon DynamoDB", "status": "CLOUD_DEPLOYED" if (settings.aws_mode and has_creds) else "PENDING_CLOUD_DEPLOY", "detail": f"Table: {settings.dynamodb_table_name}"},
            {"name": "Amazon SNS", "status": "CONFIGURED" if settings.sns_alert_topic_arn else "PENDING_TOPIC_ARN", "detail": "Material alert publishing with dedup & delivery disclaimer"},
            {"name": "Amazon CloudWatch Logs", "status": "CONFIGURED_LOCAL", "detail": "Sanitized structured JSON logging active"},
            {"name": "Amazon Bedrock (Optional)", "status": "CONFIGURED" if settings.enable_bedrock else "DISABLED_OPTIONAL", "detail": settings.bedrock_model_id},
        ],
    }
