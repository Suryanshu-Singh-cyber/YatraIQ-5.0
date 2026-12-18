"""Real executed benchmark: naive point-ETA baseline vs YatraIQ 5.0 engine."""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from backend.domain.engine import evaluate_journey
from backend.fixtures.demos import build_demo_a_india_winter_rail
from backend.schemas.models import Observation, SimulationRequest

IST = timezone(timedelta(hours=5, minutes=30))


def _naive_point_eta_recommendation(
    scheduled_dep: datetime,
    etas: list[datetime],
    fixed_transfer_min: int = 10,
) -> dict[str, Any]:
    """Documented baseline: averages conflicting ETAs and uses a fixed 10-min transfer."""
    if not etas:
        return {"recommends_continue": True, "assumes_feasible": True}
    avg_ts = sum(e.timestamp() for e in etas) / len(etas)
    avg_eta = datetime.fromtimestamp(avg_ts, tz=IST)
    slack = (scheduled_dep - avg_eta).total_seconds() / 60.0 - fixed_transfer_min
    return {"recommends_continue": slack >= 0, "slack": round(slack, 1)}


def run_benchmark(output_path: str | Path | None = None) -> dict[str, Any]:
    journey, base_obs = build_demo_a_india_winter_rail()
    dep = journey.legs[1].scheduled_departure

    scenarios: list[dict[str, Any]] = [
        {"name": "tight_conflict_fog", "etas": [dep - timedelta(minutes=30), dep - timedelta(minutes=12)], "delay": 0, "extra_t": 8, "plat": True, "actually_safe": False},
        {"name": "heavy_fog_45m", "etas": [dep - timedelta(minutes=5)], "delay": 30, "extra_t": 0, "plat": False, "actually_safe": False},
        {"name": "on_time_margin", "etas": [dep - timedelta(minutes=45)], "delay": -15, "extra_t": 0, "plat": False, "actually_safe": True},
        {"name": "platform_change_tight", "etas": [dep - timedelta(minutes=22)], "delay": 5, "extra_t": 0, "plat": True, "actually_safe": False},
        {"name": "luggage_slowdown", "etas": [dep - timedelta(minutes=20)], "delay": 8, "extra_t": 10, "plat": False, "actually_safe": False},
        {"name": "conflict_wide_spread", "etas": [dep - timedelta(minutes=40), dep - timedelta(minutes=8)], "delay": 10, "extra_t": 0, "plat": False, "actually_safe": False},
        {"name": "borderline_safe_plus_12", "etas": [dep - timedelta(minutes=50)], "delay": -20, "extra_t": 0, "plat": False, "actually_safe": True},
        {"name": "severe_delay_60m", "etas": [dep + timedelta(minutes=15)], "delay": 60, "extra_t": 0, "plat": True, "actually_safe": False},
    ]

    naive_invalid = 0
    yatra_invalid = 0
    yatra_feasible_cov = 0
    yatra_option_preserved = 0
    yatra_dup_alerts = 0
    yatra_evidence_traced = 0
    latencies: list[float] = []

    details: list[dict[str, Any]] = []
    for idx, sc in enumerate(scenarios):
        # Naive baseline
        n_res = _naive_point_eta_recommendation(dep, sc["etas"])
        if n_res["recommends_continue"] and not sc["actually_safe"]:
            naive_invalid += 1

        # YatraIQ with synthetic observations mirroring the scenario
        obs_list: list[Observation] = []
        for k, eta in enumerate(sc["etas"]):
            obs_list.append(Observation(
                id=f"bench-{idx}-{k}",
                journey_id=journey.id,
                leg_id=journey.legs[0].id,
                service_id=journey.legs[0].service_id,
                source_id=f"bench-src-{k}",
                observed_at=journey.reference_now - timedelta(minutes=3),
                received_at=journey.reference_now - timedelta(minutes=2),
                estimated_arrival=eta,
                confirmed_by_user=True,
            ))
        # Add an intentional duplicate to verify AlertBrain/SignalTrust deduplication
        if obs_list:
            dup = obs_list[0].model_copy(update={"id": f"bench-{idx}-dup"})
            obs_list.append(dup)

        t0 = time.perf_counter()
        res = evaluate_journey(
            journey,
            obs_list,
            simulation=SimulationRequest(
                first_leg_delay_minutes=sc["delay"],
                extra_transfer_minutes=sc["extra_t"],
                platform_or_gate_changed=sc["plat"],
            ),
        )
        latencies.append((time.perf_counter() - t0) * 1000)

        y_continue = res["waitwise"]["action"] == "CONTINUE_ORIGINAL_JOURNEY"
        if y_continue and not sc["actually_safe"]:
            yatra_invalid += 1
        if res["recovery"]["feasible_count"] > 0 or sc["actually_safe"]:
            yatra_feasible_cov += 1
        if res["option_decay"]["points"][0]["remaining_count"] >= 1:
            yatra_option_preserved += 1
        # Check evidence traceability
        if res["signal_trust"]["evidence"] and res["connection"]["transfer_bounds"]["assumptions"]:
            yatra_evidence_traced += 1

        # Check duplicate alert prevention on real non-sim call
        non_sim = evaluate_journey(journey, obs_list)
        keys = [a["dedup_key"] for a in non_sim["alerts"]]
        yatra_dup_alerts += len(keys) - len(set(keys))

        details.append({
            "scenario": sc["name"],
            "naive_continue": n_res["recommends_continue"],
            "yatra_action": res["waitwise"]["action"],
            "yatra_status": res["connection"]["status"],
            "feasible_alternatives": res["recovery"]["feasible_count"],
            "signal_dups_filtered": res["signal_trust"]["duplicate_count"],
        })

    n = len(scenarios)
    report = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "scenarios_count": n,
        "label": "EXECUTED_DETERMINISTIC_BENCHMARK (Point-ETA average baseline vs YatraIQ 5.0)",
        "baseline_point_eta": {
            "invalid_recommendation_rate_pct": round((naive_invalid / n) * 100, 1),
            "invalid_recommendations": naive_invalid,
        },
        "yatraiq_5": {
            "invalid_recommendation_rate_pct": round((yatra_invalid / n) * 100, 1),
            "invalid_recommendations": yatra_invalid,
            "feasible_coverage_pct": round((yatra_feasible_cov / n) * 100, 1),
            "option_preservation_pct": round((yatra_option_preserved / n) * 100, 1),
            "duplicate_alert_count": yatra_dup_alerts,
            "evidence_traceability_pct": round((yatra_evidence_traced / n) * 100, 1),
            "avg_decision_latency_ms": round(sum(latencies) / len(latencies), 2),
        },
        "details": details,
    }

    if output_path is not None:
        Path(output_path).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
