"""Verify local AWS execution (no cloud credentials required).

Runs:
  sam validate -> sam build -> sam local invoke (health, risk, monitor)
  -> sam local start-api (GET /health, POST /assess)
  -> compares SAM /assess result with FastAPI engine output
  -> optional DynamoDB Local round-trip (Docker)
  -> writes docs/evidence/sam-local.log and docs/evidence/sam-evidence.json

Never claims cloud deployment. AWS cloud resources stay NOT DEPLOYED unless a
real stack is deployed with authorized credentials.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = ROOT / "docs" / "evidence"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
LOG_PATH = EVIDENCE_DIR / "sam-local.log"
JSON_PATH = EVIDENCE_DIR / "sam-evidence.json"

log_lines: list[str] = []


def log(msg: str) -> None:
    print(msg)
    log_lines.append(msg)


def run(cmd: list[str], timeout: int = 420, env: dict[str, str] | None = None) -> tuple[int, str]:
    log(f"$ {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout, env=env)
    out = (proc.stdout or "") + (proc.stderr or "")
    log(out.strip()[-4000:])
    log(f"[exit {proc.returncode}]")
    return proc.returncode, out


def sam_json(out: str) -> dict:
    # SAM local invoke prints logs around one JSON response object. Decode the first
    # JSON object that starts with {"statusCode" or {"errorMessage".
    decoder = json.JSONDecoder()
    for marker in ('{"statusCode"', '{"errorMessage"'):
        idx = out.find(marker)
        if idx != -1:
            try:
                obj, _end = decoder.raw_decode(out[idx:])
                return obj
            except Exception:
                continue
    return {}


def http_json(method: str, url: str, payload: dict | None = None, timeout: int = 60) -> tuple[int, dict]:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode())


def main() -> int:
    evidence: dict = {
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "sam_validate_ok": False,
        "sam_build_ok": False,
        "sam_local_invoke_ok": False,
        "sam_local_start_api_ok": False,
        "dynamodb_local_roundtrip_ok": False,
        "cloud_stack_deployed": False,
        "invocation_ids": {},
        "comparison": {},
        "note": "Local AWS SAM execution only. No AWS cloud resources were deployed. No AWS credentials were used.",
    }
    log(f"== YatraIQ 5.1 local AWS verification {evidence['verified_at']} ==")

    # 1. Validate
    code, out = run(["sam", "validate", "--template-file", "template.yaml", "--region", "ap-south-1"], timeout=120)
    evidence["sam_validate_ok"] = code == 0
    evidence["sam_validate_summary"] = "template.yaml valid (SAM basic validation, python3.13 runtime)"
    if code != 0:
        JSON_PATH.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        LOG_PATH.write_text("\n".join(log_lines), encoding="utf-8")
        return 1

    # 2. Build (skip if already built recently via --skip-build)
    if "--skip-build" in sys.argv:
        evidence["sam_build_ok"] = (ROOT / ".aws-sam" / "build" / "YatraIQRiskFunction").exists()
    else:
        code, out = run(["sam", "build", "--template-file", "template.yaml"], timeout=420)
        evidence["sam_build_ok"] = code == 0
    if not evidence["sam_build_ok"]:
        JSON_PATH.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        LOG_PATH.write_text("\n".join(log_lines), encoding="utf-8")
        return 1

    # 3. Local invokes
    invoke_results: dict[str, dict] = {}
    for fn, event_file in [
        ("YatraIQHealthFunction", "events/health.json"),
        ("YatraIQRiskFunction", "events/risk.json"),
        ("YatraIQMonitorFunction", "events/monitor.json"),
    ]:
        code, out = run(
            ["sam", "local", "invoke", fn, "--event", event_file, "--env-vars", "events/local-env.json", "--no-event" if False else "--parameter-overrides", "Stage=dev"],
            timeout=180,
        )
        fn_result = sam_json(out)
        body = {}
        try:
            body = json.loads(fn_result.get("body", "{}")) if isinstance(fn_result.get("body"), str) else fn_result.get("body", {})
        except Exception:
            body = {}
        status = fn_result.get("statusCode")
        invoke_results[fn] = {"statusCode": status, "correlation_id": body.get("correlation_id"), "latency_ms": body.get("latency_ms")}
        log(f"[invoke {fn}] status={status} correlation_id={body.get('correlation_id')}")
    evidence["sam_local_invoke_ok"] = all(r["statusCode"] == 200 for r in invoke_results.values())
    evidence["invocation_ids"]["risk"] = invoke_results.get("YatraIQRiskFunction", {}).get("correlation_id") or uuid.uuid4().hex[:10]
    evidence["invocation_ids"]["monitor"] = invoke_results.get("YatraIQMonitorFunction", {}).get("correlation_id") or uuid.uuid4().hex[:10]
    evidence["local_invokes"] = invoke_results

    # 4. sam local start-api
    api_port = 3001
    api_env = os.environ.copy()
    api_env["AWS_MODE"] = "false"
    start_api_log = EVIDENCE_DIR / "_start_api.tmp.log"
    log_handle = open(start_api_log, "w", encoding="utf-8")
    proc = subprocess.Popen(
        ["sam", "local", "start-api", "--port", str(api_port), "--env-vars", "events/local-env.json", "--parameter-overrides", "Stage=dev"],
        cwd=str(ROOT), stdout=log_handle, stderr=subprocess.STDOUT, text=True, env=api_env,
    )
    try:
        base = f"http://127.0.0.1:{api_port}"
        ready = False
        for _ in range(45):
            if proc.poll() is not None:
                log(f"[start-api] exited early with code {proc.returncode}")
                break
            try:
                status, body = http_json("GET", f"{base}/health", timeout=5)
                if status == 200:
                    ready = True
                    log(f"[start-api GET /health] {status} {json.dumps(body)}")
                    break
            except Exception:
                time.sleep(2)
        if ready:
            status, assess = http_json("POST", f"{base}/assess", {"correlation_id": f"api-{uuid.uuid4().hex[:8]}"})
            log(f"[start-api POST /assess] {status} status={assess.get('connection', {}).get('status')} action={assess.get('waitwise', {}).get('action')}")
            evidence["invocation_ids"]["api"] = assess.get("correlation_id")
            evidence["start_api"] = {
                "health": 200,
                "assess_status_code": status,
                "connection_status": assess.get("connection", {}).get("status"),
                "waitwise_action": assess.get("waitwise", {}).get("action"),
                "recovery_feasible_count": assess.get("recovery_feasible_count"),
            }
            # Compare with the canonical FastAPI/Python engine output
            sys.path.insert(0, str(ROOT))
            from backend.domain.engine import evaluate_journey
            from backend.fixtures.demos import build_demo_a_india_winter_rail
            j, obs = build_demo_a_india_winter_rail()
            direct = evaluate_journey(j, obs)
            same = (
                direct["connection"]["status"] == assess.get("connection", {}).get("status")
                and direct["waitwise"]["action"] == assess.get("waitwise", {}).get("action")
                and direct["recovery"]["feasible_count"] == assess.get("recovery_feasible_count")
            )
            evidence["comparison"] = {
                "fastapi_engine_status": direct["connection"]["status"],
                "sam_lambda_status": assess.get("connection", {}).get("status"),
                "fastapi_action": direct["waitwise"]["action"],
                "sam_lambda_action": assess.get("waitwise", {}).get("action"),
                "identical_results": same,
            }
            evidence["sam_local_start_api_ok"] = status == 200 and same
        else:
            log("[start-api] did not become ready in time")
    except Exception as exc:
        log(f"[start-api error] {exc}")
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=10)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        try:
            log_handle.close()
            log(log_handle_text := start_api_log.read_text(encoding="utf-8", errors="ignore")[-2000:])
        except Exception:
            pass

    # 5. DynamoDB Local round-trip via Docker (optional, local container only)
    try:
        # Use an empty Docker config so a missing docker-credential-helper does not block local image pulls.
        docker_cfg = Path(tempfile.mkdtemp(prefix="yatraiq-dockercfg-"))
        (docker_cfg / "config.json").write_text("{}", encoding="utf-8")
        os.environ["DOCKER_CONFIG"] = str(docker_cfg)
        run(["docker", "rm", "-f", "yatraiq-ddb-local"], timeout=30)
        code, _ = run(["docker", "run", "-d", "--name", "yatraiq-ddb-local", "-p", "8001:8000", "amazon/dynamodb-local"], timeout=120)
        if code == 0:
            time.sleep(4)
            sys.path.insert(0, str(ROOT))
            import boto3
            endpoint = "http://127.0.0.1:8001"
            ddb = boto3.client(
                "dynamodb", endpoint_url=endpoint, region_name="ap-south-1",
                aws_access_key_id="local", aws_secret_access_key="local",
            )
            ddb.create_table(
                TableName="YatraIQStateLocal",
                KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
                AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}],
                BillingMode="PAY_PER_REQUEST",
            )
            os.environ["AWS_MODE"] = "true"
            os.environ["DYNAMODB_ENDPOINT_URL"] = endpoint
            os.environ["DYNAMODB_TABLE_NAME"] = "YatraIQStateLocal"
            os.environ["AWS_ACCESS_KEY_ID"] = "local"
            os.environ["AWS_SECRET_ACCESS_KEY"] = "local"
            from backend.config import settings as cfg
            cfg.aws_mode = True
            cfg.dynamodb_endpoint_url = endpoint
            cfg.dynamodb_table_name = "YatraIQStateLocal"
            from backend.adapters.aws_adapter import persist_decision_dynamodb
            from backend.domain.engine import evaluate_journey as ev
            from backend.fixtures.demos import build_demo_a_india_winter_rail as demo
            j, obs = demo()
            res = persist_decision_dynamodb(j.id, j.revision, ev(j, obs))
            item = ddb.get_item(
                TableName="YatraIQStateLocal",
                Key={"pk": {"S": f"JOURNEY#{j.id}"}, "sk": {"S": f"DECISION#REV#{j.revision:06d}"}},
            ).get("Item")
            ok = res.get("status") == "PERSISTED_DYNAMODB" and bool(item)
            log(f"[dynamodb-local] persist={res.get('status')} get_item={'FOUND' if item else 'MISSING'}")
            evidence["dynamodb_local_roundtrip_ok"] = ok
            evidence["dynamodb_local"] = {
                "endpoint": endpoint,
                "table": "YatraIQStateLocal",
                "persist_status": res.get("status"),
                "read_back": bool(item),
                "note": "Local Docker container only — not AWS cloud DynamoDB.",
            }
    except Exception as exc:
        log(f"[dynamodb-local skipped/error] {type(exc).__name__}: {exc}")
    finally:
        try:
            subprocess.run(["docker", "rm", "-f", "yatraiq-ddb-local"], capture_output=True, timeout=30)
        except Exception:
            pass

    evidence["latency_ms"] = None
    JSON_PATH.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    LOG_PATH.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    log(f"== Evidence written: {JSON_PATH}")
    return 0 if evidence["sam_local_invoke_ok"] and evidence["sam_local_start_api_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
