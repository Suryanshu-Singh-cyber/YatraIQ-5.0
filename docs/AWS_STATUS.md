# AWS Integration Status

| Service | Status | Notes |
| --- | --- | --- |
| AWS SAM Template (`template.yaml`) | **Locally Validated** | `sam validate --template-file template.yaml --region ap-south-1` passed (Lambda, EventBridge ScheduleV2, DynamoDB, SNS, API Gateway) |
| AWS Lambda Handlers (`backend/handlers/aws_lambda.py`) | **Locally Verified** | `health_handler` & `monitor_handler` tested via pytest sharing the canonical engine |
| Amazon EventBridge Scheduler | **Configured** | `rate(15 minutes)` periodic monitoring defined in SAM |
| Amazon DynamoDB | **Pending Cloud Deploy** | `PAY_PER_REQUEST` table defined; local mode uses SQLite |
| Amazon SNS | **Pending Topic ARN** | Publishing adapter implemented with dedup & delivery disclaimer; local mode logs skip |
| Amazon CloudWatch Logs | **Configured Local** | Sanitized structured JSON logging active in `backend/adapters/aws_adapter.py` |
| Amazon Bedrock (Optional) | **Disabled Optional** | Env-gated; requires authorized AWS credentials |

> **Cost Precaution:** No paid AWS resources were deployed automatically. Deploy only with authorized credentials and an AWS Budget alarm.
