"""Canonical YatraIQ 5.0 Decision Engine.

Single source of truth shared by:
- FastAPI backend endpoints
- AWS Lambda handlers
- DecisionTwin simulations
- YatraSaathi AI tool calls
- Deterministic benchmark runner

All time calculations operate on timezone-aware datetimes converted to UTC
internally for slack/expiry math, while preserving local timezone ISO outputs.
No real-world probabilities are fabricated.
"""
from __future__ import annotations

import hashlib
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from backend.schemas.models import (
    DataMode,
    DownstreamCommitment,
    FeasibilityStatus,
    Journey,
    JourneyLeg,
    Observation,
    PassengerPreferences,
    RecommendationAction,
    RecoveryCandidate,
    SimulationRequest,
    TransportMode,
)

UTC = timezone.utc


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _minutes_between(later: datetime, earlier: datetime) -> float:
    return (_to_utc(later) - _to_utc(earlier)).total_seconds() / 60.0


def _iso_local(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt is not None else None


# ---------------------------------------------------------------------------
# 1. SignalTrust — conservative ETA envelope & observation hygiene
# ---------------------------------------------------------------------------

def evaluate_signal_trust(
    leg: JourneyLeg,
    observations: list[Observation],
    reference_now: datetime,
    stale_after_minutes: int = 30,
) -> dict[str, Any]:
    """Build a conservative arrival envelope without blindly averaging conflicts."""
    now_utc = _to_utc(reference_now)
    leg_obs = [o for o in observations if (o.leg_id == leg.id or o.service_id == leg.service_id)]

    seen_keys: set[str] = set()
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    duplicate_count = 0
    stale_count = 0
    out_of_order_count = 0

    # Sort chronologically by observed_at to detect reordered arrivals
    prev_observed: Optional[datetime] = None
    for obs in leg_obs:
        # Dedup key based on source, service, ETA, delay, platform, status
        key_raw = (
            f"{obs.source_id}|{obs.service_id}|{_iso_local(obs.estimated_arrival)}|"
            f"{obs.delay_minutes}|{obs.platform_or_gate}|{obs.status}"
        )
        dedup_key = hashlib.sha256(key_raw.encode("utf-8")).hexdigest()[:16]
        if dedup_key in seen_keys:
            duplicate_count += 1
            rejected.append({"id": obs.id, "reason": "DUPLICATE_OBSERVATION"})
            continue
        seen_keys.add(dedup_key)

        if not obs.confirmed_by_user:
            rejected.append({"id": obs.id, "reason": "AWAITING_USER_CONFIRMATION"})
            continue

        if not obs.valid:
            rejected.append({"id": obs.id, "reason": obs.validation_note or "INVALID_OBSERVATION"})
            continue

        if obs.station_or_airport_code and obs.station_or_airport_code.upper() not in {
            leg.origin.code.upper(),
            leg.destination.code.upper(),
        }:
            rejected.append({
                "id": obs.id,
                "reason": f"STATION_MISMATCH ({obs.station_or_airport_code} != {leg.origin.code}/{leg.destination.code})",
            })
            continue

        if obs.service_id.upper() != leg.service_id.upper():
            rejected.append({"id": obs.id, "reason": f"SERVICE_MISMATCH ({obs.service_id} != {leg.service_id})"})
            continue

        obs_utc = _to_utc(obs.observed_at)
        age_min = (now_utc - obs_utc).total_seconds() / 60.0
        is_stale = age_min > stale_after_minutes
        if is_stale:
            stale_count += 1

        if prev_observed is not None and obs_utc < prev_observed:
            out_of_order_count += 1
        prev_observed = obs_utc if (prev_observed is None or obs_utc > prev_observed) else prev_observed

        eta = obs.estimated_arrival
        if eta is None and obs.delay_minutes is not None:
            eta = leg.scheduled_arrival + timedelta(minutes=obs.delay_minutes)

        accepted.append({
            "id": obs.id,
            "source_id": obs.source_id,
            "source_type": obs.source_type,
            "observed_at": _iso_local(obs.observed_at),
            "age_minutes": round(age_min, 1),
            "stale": is_stale,
            "eta": _iso_local(eta),
            "eta_dt": eta,
            "delay_minutes": obs.delay_minutes,
            "platform_or_gate": obs.platform_or_gate,
            "status": obs.status,
            "data_mode": obs.data_mode.value,
            "raw_text": obs.raw_text,
        })

    # Prefer fresh observations for ETA envelope; fall back to stale if no fresh exist
    fresh = [a for a in accepted if not a["stale"]]
    pool = fresh if fresh else accepted

    eta_candidates = [a["eta_dt"] for a in pool if a["eta_dt"] is not None]
    if leg.earliest_arrival is not None:
        base_earliest = leg.earliest_arrival
    else:
        base_earliest = leg.scheduled_arrival
    if leg.latest_arrival is not None:
        base_latest = leg.latest_arrival
    else:
        base_latest = leg.scheduled_arrival

    conflict = False
    conflict_spread_min = 0.0
    missing_source = len(pool) == 0

    if eta_candidates:
        earliest_eta = min(eta_candidates)
        latest_eta = max(eta_candidates)
        conflict_spread_min = _minutes_between(latest_eta, earliest_eta)
        if conflict_spread_min >= 10:
            conflict = True
        # Preserve conservative lower bound with scheduled if fresh update arrived early
        if earliest_eta < leg.scheduled_arrival:
            earliest_eta = leg.scheduled_arrival
        # If only one fresh ETA exists, add a small uncertainty pad if older stale source existed
        if len(eta_candidates) == 1 and stale_count > 0:
            latest_eta = max(latest_eta, base_latest)
    else:
        earliest_eta = base_earliest
        latest_eta = base_latest

    # Latest confirmed platform/gate override
    latest_platform = leg.platform_or_gate_dest
    latest_status = leg.source_status
    sorted_pool = sorted(pool, key=lambda x: x["observed_at"] or "", reverse=True)
    for item in sorted_pool:
        if item["platform_or_gate"]:
            latest_platform = item["platform_or_gate"]
            break
    for item in sorted_pool:
        if item["status"]:
            latest_status = item["status"]
            break

    # Trust score (transparent rule-based indicator, NOT a probability)
    if missing_source:
        trust_label = "LOW_NO_RECENT_OBSERVATION"
        trust_score = 35
    elif not fresh:
        trust_label = "DEGRADED_STALE_SOURCES"
        trust_score = 45
    elif conflict:
        trust_label = "MIXED_CONFLICTING_SOURCES"
        trust_score = 60
    else:
        trust_label = "HIGH_CONSISTENT_FRESH"
        trust_score = 90

    # Strip non-serializable datetime objects from output
    evidence_clean = [
        {k: v for k, v in a.items() if k != "eta_dt"} for a in accepted
    ]

    return {
        "leg_id": leg.id,
        "service_id": leg.service_id,
        "earliest_arrival": _iso_local(earliest_eta),
        "latest_arrival": _iso_local(latest_eta),
        "earliest_arrival_dt": earliest_eta,
        "latest_arrival_dt": latest_eta,
        "effective_platform_or_gate": latest_platform,
        "effective_status": latest_status,
        "conflict_detected": conflict,
        "conflict_spread_minutes": round(conflict_spread_min, 1),
        "missing_source": missing_source,
        "fresh_source_count": len(fresh),
        "stale_source_count": stale_count,
        "duplicate_count": duplicate_count,
        "out_of_order_count": out_of_order_count,
        "trust_label": trust_label,
        "trust_score": trust_score,
        "evidence": evidence_clean,
        "rejected": rejected,
    }


# ---------------------------------------------------------------------------
# 2. TransferIQ — conservative transfer time bounds
# ---------------------------------------------------------------------------

def calculate_transfer_bounds(
    arriving_leg: JourneyLeg,
    departing_leg: Optional[JourneyLeg],
    prefs: PassengerPreferences,
    platform_or_gate_changed: bool = False,
    extra_transfer_minutes: int = 0,
) -> dict[str, Any]:
    """Compute min/max transfer duration with explicit, auditable assumptions."""
    assumptions: list[str] = []
    min_t = 5
    max_t = 12

    if arriving_leg.mode == TransportMode.TRAIN and (
        departing_leg is None or departing_leg.mode == TransportMode.TRAIN
    ):
        min_t, max_t = 6, 14
        assumptions.append("Same-station rail transfer base: 6–14 min")
    elif arriving_leg.mode == TransportMode.FLIGHT and (
        departing_leg is not None and departing_leg.mode == TransportMode.FLIGHT
    ):
        min_t, max_t = 22, 38
        assumptions.append("Airside terminal walking/gate transfer base: 22–38 min")
    elif arriving_leg.mode == TransportMode.FLIGHT or (
        departing_leg is not None and departing_leg.mode == TransportMode.FLIGHT
    ):
        min_t, max_t = 28, 45
        assumptions.append("Intermodal airport-landside transfer base: 28–45 min")
    elif departing_leg is not None and arriving_leg.mode != departing_leg.mode:
        min_t, max_t = 12, 22
        assumptions.append("Intermodal station/bay transfer base: 12–22 min")
    else:
        assumptions.append("Standard transfer base: 5–12 min")

    if departing_leg is not None:
        if departing_leg.origin.code.upper() != arriving_leg.destination.code.upper():
            inter = max(departing_leg.inter_station_transfer_min, 35)
            min_t += inter
            max_t += inter + 20
            assumptions.append(
                f"Different hubs ({arriving_leg.destination.code} → {departing_leg.origin.code}): +{inter}–{inter+20} min"
            )
        elif departing_leg.inter_station_transfer_min > 0:
            inter = departing_leg.inter_station_transfer_min
            min_t += inter
            max_t += inter + 10
            assumptions.append(f"Inter-bay/station walk: +{inter}–{inter+10} min")

        if departing_leg.transfer_requires_security:
            sec = prefs.security_allowance_minutes
            min_t += max(10, int(sec * 0.65))
            max_t += sec
            assumptions.append(f"Security screening (user allowance): +{max(10, int(sec*0.65))}–{sec} min")
        if departing_leg.transfer_requires_baggage:
            bag = prefs.baggage_allowance_minutes
            min_t += max(10, int(bag * 0.7))
            max_t += bag
            assumptions.append(f"Baggage reclaim (user allowance): +{max(10, int(bag*0.7))}–{bag} min")
        if departing_leg.transfer_requires_immigration:
            imm = prefs.immigration_allowance_minutes
            min_t += max(15, int(imm * 0.6))
            max_t += imm
            assumptions.append(f"Immigration control (user allowance): +{max(15, int(imm*0.6))}–{imm} min")

    if platform_or_gate_changed:
        min_t += 5
        max_t += 10
        assumptions.append("Confirmed platform/gate change penalty: +5–10 min")

    acc = prefs.accessibility
    if acc.limited_mobility or acc.step_free_required:
        min_t += 8
        max_t += 16
        assumptions.append("Step-free / limited mobility allowance: +8–16 min")
    if acc.heavy_luggage:
        min_t += 4
        max_t += 8
        assumptions.append("Heavy luggage allowance: +4–8 min")
    if acc.traveling_with_children:
        min_t += 5
        max_t += 10
        assumptions.append("Family / children allowance: +5–10 min")
    if acc.extra_transfer_minutes > 0:
        min_t += acc.extra_transfer_minutes
        max_t += acc.extra_transfer_minutes
        assumptions.append(f"Passenger custom transfer allowance: +{acc.extra_transfer_minutes} min")
    if extra_transfer_minutes > 0:
        min_t += extra_transfer_minutes
        max_t += extra_transfer_minutes
        assumptions.append(f"Scenario extra transfer time: +{extra_transfer_minutes} min")

    safety_buffer = prefs.safety_buffer_minutes
    assumptions.append(f"Safety margin buffer: +{safety_buffer} min")

    return {
        "min_transfer_minutes": min_t,
        "max_transfer_minutes": max_t,
        "safety_buffer_minutes": safety_buffer,
        "assumptions": assumptions,
    }


# ---------------------------------------------------------------------------
# 3. ConnectProb — bounded slack feasibility (no fabricated probabilities)
# ---------------------------------------------------------------------------

def assess_connection(
    arriving_leg: JourneyLeg,
    departing_leg: JourneyLeg,
    earliest_arrival: datetime,
    latest_arrival: datetime,
    transfer_bounds: dict[str, Any],
    arriving_status: str = "ON_TIME",
    departing_status: str = "ON_TIME",
    missing_source: bool = False,
) -> dict[str, Any]:
    """Evaluate connection feasibility strictly from stated time bounds."""
    dep_earliest = departing_leg.updated_departure or departing_leg.scheduled_departure
    dep_latest = departing_leg.updated_departure or departing_leg.scheduled_departure

    min_t = transfer_bounds["min_transfer_minutes"]
    max_t = transfer_bounds["max_transfer_minutes"]
    buf = transfer_bounds["safety_buffer_minutes"]

    best_slack = _minutes_between(dep_latest, earliest_arrival) - min_t - buf
    worst_slack = _minutes_between(dep_earliest, latest_arrival) - max_t - buf

    reasons: list[str] = []
    if arriving_status == "CANCELLED" or departing_status == "CANCELLED":
        status = FeasibilityStatus.INFEASIBLE
        reasons.append("At least one leg is reported CANCELLED.")
    elif arriving_leg.destination.code.upper() != departing_leg.origin.code.upper() and departing_leg.inter_station_transfer_min <= 0:
        reasons.append(
            f"Station/airport mismatch ({arriving_leg.destination.code} vs {departing_leg.origin.code}); assumed hub transfer included."
        )
        status = FeasibilityStatus.INFEASIBLE if best_slack < 0 else (
            FeasibilityStatus.UNCERTAIN if worst_slack < 0 else FeasibilityStatus.FEASIBLE
        )
    elif missing_source and departing_status == "UNVERIFIED":
        status = FeasibilityStatus.UNKNOWN
        reasons.append("Source observations are missing and connecting service status is unverified.")
    elif worst_slack >= 0:
        status = FeasibilityStatus.FEASIBLE
        reasons.append(f"Even at latest ETA and max transfer time, +{worst_slack:.0f} min slack remains.")
    elif best_slack < 0:
        status = FeasibilityStatus.INFEASIBLE
        reasons.append(f"Even at earliest ETA and min transfer time, connection misses by {abs(best_slack):.0f} min.")
    else:
        status = FeasibilityStatus.UNCERTAIN
        reasons.append(
            f"Outcome spans feasible (+{best_slack:.0f} min) to missed ({worst_slack:.0f} min) under stated bounds."
        )

    # Synthetic deterministic scenario grid (5 evenly spaced arrivals x 3 transfer times = 15 scenarios)
    # Explicitly labeled as SYNTHETIC_SCENARIO_ANALYSIS, never observed probability.
    arr_span = max(0.0, _minutes_between(latest_arrival, earliest_arrival))
    t_span = max(0.0, float(max_t - min_t))
    scenario_passes = 0
    total_scenarios = 15
    for i in range(5):
        arr_sample = earliest_arrival + timedelta(minutes=arr_span * (i / 4.0))
        for j in range(3):
            tr_sample = min_t + t_span * (j / 2.0)
            if _minutes_between(dep_earliest, arr_sample) - tr_sample - buf >= 0:
                scenario_passes += 1

    return {
        "status": status.value,
        "best_slack_minutes": round(best_slack, 1),
        "worst_slack_minutes": round(worst_slack, 1),
        "earliest_arrival": _iso_local(earliest_arrival),
        "latest_arrival": _iso_local(latest_arrival),
        "connecting_departure": _iso_local(dep_earliest),
        "transfer_bounds": transfer_bounds,
        "reasons": reasons,
        "synthetic_scenario_analysis": {
            "label": "SYNTHETIC_SCENARIO_ANALYSIS (not an observed real-world probability)",
            "scenarios_feasible": scenario_passes,
            "scenarios_total": total_scenarios,
        },
    }


# ---------------------------------------------------------------------------
# 4. DeadlineIQ — hard/soft downstream commitment checks
# ---------------------------------------------------------------------------

def evaluate_deadlines(
    arrival: datetime,
    commitments: list[DownstreamCommitment],
    deadline_shift_minutes: int = 0,
) -> list[dict[str, Any]]:
    results = []
    for c in commitments:
        effective_deadline = c.deadline + timedelta(minutes=deadline_shift_minutes)
        margin = _minutes_between(effective_deadline, arrival)
        effective_margin = margin + c.flexibility_minutes
        if margin >= 0:
            impact = "ON_TIME"
        elif effective_margin >= 0 and not c.hard_deadline:
            impact = "WITHIN_FLEXIBILITY"
        elif c.hard_deadline:
            impact = "HARD_DEADLINE_BREACHED"
        else:
            impact = "SOFT_DEADLINE_AT_RISK"
        results.append({
            "id": c.id,
            "title": c.title,
            "kind": c.kind,
            "location": c.location,
            "deadline": _iso_local(effective_deadline),
            "hard_deadline": c.hard_deadline,
            "margin_minutes": round(margin, 1),
            "impact": impact,
            "cost_at_risk": c.cost_at_risk,
            "currency": c.currency,
        })
    return results


# ---------------------------------------------------------------------------
# 5. RecoveryFeasibility Guardian & Last Safe Switch
# ---------------------------------------------------------------------------

def validate_recovery_candidate(
    candidate: RecoveryCandidate,
    eval_time: datetime,
    passenger_earliest_arrival: datetime,
    passenger_latest_arrival: datetime,
    origin_hub_code: str,
    dest_target_code: str,
    prefs: PassengerPreferences,
    commitments: list[DownstreamCommitment],
    weather_delta: float = 0.0,
    shared_corridor: Optional[str] = None,
    deadline_shift_minutes: int = 0,
) -> dict[str, Any]:
    """Validate a candidate across independent dimensions before ranking."""
    reasons: list[str] = []

    # Movement allowance from current hub/platform to candidate origin
    move_min = max(8, candidate.inter_station_transfer_min)
    if candidate.requires_platform_change:
        move_min += 6
    if prefs.accessibility.limited_mobility or prefs.accessibility.step_free_required:
        move_min += 10
    if prefs.accessibility.heavy_luggage:
        move_min += 4
    if candidate.mode == TransportMode.FLIGHT:
        move_min += max(25, prefs.security_allowance_minutes)
    boarding_margin = 10 if candidate.mode == TransportMode.FLIGHT else 5
    safety = prefs.safety_buffer_minutes

    # Earliest time passenger can be ready to board this candidate
    base_ready = max(_to_utc(eval_time), _to_utc(passenger_latest_arrival))
    # For same-hub taxi/walk/post-arrival transfer, use passenger arrival; if already at hub, eval_time
    earliest_boardable_utc = base_ready + timedelta(minutes=move_min + boarding_margin)
    dep_utc = _to_utc(candidate.departure)

    # Last Safe Switch = latest practical decision time to still reach candidate + booking cutoff
    physical_lss_utc = dep_utc - timedelta(minutes=move_min + boarding_margin + safety)
    if candidate.booking_cutoff is not None:
        cutoff_utc = _to_utc(candidate.booking_cutoff)
        lss_utc = min(physical_lss_utc, cutoff_utc)
        lss_driver = "PROVIDER_BOOKING_CUTOFF" if cutoff_utc <= physical_lss_utc else "PHYSICAL_REACHABILITY"
    else:
        lss_utc = physical_lss_utc
        lss_driver = "ESTIMATED_PHYSICAL_REACHABILITY"

    minutes_to_lss = (lss_utc - _to_utc(eval_time)).total_seconds() / 60.0

    # Dimension 1: Physical reachability
    same_hub = candidate.origin_code.upper() == origin_hub_code.upper() or candidate.inter_station_transfer_min > 0
    if not same_hub:
        physical = "REJECTED_WRONG_HUB"
        reasons.append(f"Origin {candidate.origin_code} differs from {origin_hub_code} with no transfer allowance.")
    elif candidate.departure <= eval_time:
        physical = "REJECTED_ALREADY_DEPARTED"
        reasons.append("Service has already departed.")
    elif earliest_boardable_utc > dep_utc:
        physical = "REJECTED_UNREACHABLE"
        gap = (earliest_boardable_utc - dep_utc).total_seconds() / 60.0
        reasons.append(f"Cannot reach boarding before departure (short by {gap:.0f} min incl. transfer/safety).")
    elif minutes_to_lss < 0:
        physical = "REJECTED_DECISION_WINDOW_EXPIRED"
        reasons.append(f"Last Safe Switch passed {abs(minutes_to_lss):.0f} min ago ({lss_driver}).")
    else:
        physical = "PASS"

    # Dimension 2: Operational verification
    if candidate.status == "CANCELLED":
        operational = "REJECTED_CANCELLED"
        reasons.append("Alternative service is CANCELLED.")
    elif candidate.status == "UNVERIFIED":
        operational = "UNVERIFIED"
        reasons.append("Operational status requires manual verification.")
    else:
        operational = "PASS"

    # Dimension 3: Booking availability
    if candidate.availability_status == "SOLD_OUT":
        booking = "REJECTED_SOLD_OUT"
        reasons.append("Alternative is sold out.")
    elif candidate.availability_status == "UNKNOWN":
        booking = "REQUIRES_VERIFICATION"
    else:
        booking = "PASS_SIMULATED"

    # Dimension 4: Accessibility
    if (prefs.accessibility.step_free_required or prefs.accessibility.limited_mobility) and not candidate.accessibility_friendly:
        accessibility = "REJECTED_ACCESSIBILITY"
        reasons.append("Does not meet step-free / limited mobility requirement.")
    else:
        accessibility = "PASS"

    # Dimension 5: Budget
    total_cost = candidate.estimated_cost * max(1, prefs.passengers)
    if total_cost > prefs.budget_limit:
        budget = "OVER_BUDGET"
        reasons.append(f"Total estimated cost {total_cost:.0f} {candidate.currency} exceeds budget {prefs.budget_limit:.0f}.")
    else:
        budget = "PASS"

    # Dimension 6: Deadline compliance
    deadline_checks = evaluate_deadlines(candidate.arrival, commitments, deadline_shift_minutes)
    hard_breached = any(d["impact"] == "HARD_DEADLINE_BREACHED" for d in deadline_checks)
    deadline_status = "REJECTED_HARD_DEADLINE" if hard_breached else "PASS"
    if hard_breached:
        reasons.append("Misses at least one hard downstream deadline.")

    # Shared weather exposure
    shares_weather = bool(shared_corridor and candidate.weather_corridor == shared_corridor)

    # Hard rejection check
    hard_rejected = any(
        d.startswith("REJECTED_")
        for d in [physical, operational, booking, accessibility, deadline_status]
    ) or budget == "OVER_BUDGET"

    # Transparent multi-objective score (lower is better for internal ranking -> invert to 0-100)
    # Note: hard-rejected options are never ranked as feasible.
    duration_penalty = max(0.0, _minutes_between(candidate.arrival, eval_time) / 10.0)
    cost_penalty = (candidate.additional_cost / max(100.0, prefs.budget_limit)) * 35.0
    transfer_penalty = candidate.transfers * 10.0
    uncertainty_penalty = (12.0 if booking == "REQUIRES_VERIFICATION" else 0.0) + (
        10.0 if operational == "UNVERIFIED" else 0.0
    )
    corridor_penalty = (12.0 if shares_weather else 0.0) + max(0.0, weather_delta * 0.2)

    if prefs.prioritize == "fastest":
        raw_score = 100 - (duration_penalty * 1.4 + cost_penalty * 0.4 + transfer_penalty * 0.6 + uncertainty_penalty)
    elif prefs.prioritize == "cheapest":
        raw_score = 100 - (cost_penalty * 1.8 + duration_penalty * 0.5 + transfer_penalty * 0.6 + uncertainty_penalty)
    elif prefs.prioritize == "fewest_transfers":
        raw_score = 100 - (transfer_penalty * 2.2 + duration_penalty * 0.7 + cost_penalty * 0.7 + uncertainty_penalty)
    else:
        raw_score = 100 - (duration_penalty * 0.9 + cost_penalty * 0.9 + transfer_penalty * 0.8 + uncertainty_penalty + corridor_penalty * 0.5)

    return {
        "id": candidate.id,
        "title": candidate.title,
        "mode": candidate.mode.value,
        "service_id": candidate.service_id,
        "origin_code": candidate.origin_code,
        "origin_name": candidate.origin_name,
        "destination_code": candidate.destination_code,
        "destination_name": candidate.destination_name,
        "departure": _iso_local(candidate.departure),
        "arrival": _iso_local(candidate.arrival),
        "estimated_cost": round(total_cost, 2),
        "unit_cost": round(candidate.estimated_cost, 2),
        "additional_cost": round(candidate.additional_cost * max(1, prefs.passengers), 2),
        "currency": candidate.currency,
        "transfers": candidate.transfers,
        "availability_status": candidate.availability_status,
        "accessibility_friendly": candidate.accessibility_friendly,
        "weather_corridor": candidate.weather_corridor,
        "shares_weather_corridor": shares_weather,
        "seats_remaining_hint": candidate.seats_remaining_hint,
        "last_safe_switch": _iso_local(lss_utc.astimezone(candidate.departure.tzinfo or UTC)),
        "minutes_to_last_safe_switch": round(minutes_to_lss, 1),
        "last_safe_switch_driver": lss_driver,
        "data_mode": candidate.data_mode.value,
        "notes": candidate.notes,
        "dimensions": {
            "physical_reachability": physical,
            "operational_verification": operational,
            "booking_availability": booking,
            "accessibility": accessibility,
            "budget": budget,
            "deadline_compliance": deadline_status,
        },
        "deadline_checks": deadline_checks,
        "feasible": not hard_rejected,
        "rejection_reasons": reasons,
        "score": round(max(1.0, min(99.0, raw_score)), 1) if not hard_rejected else 0.0,
    }


# ---------------------------------------------------------------------------
# 6. RecoveryIQ — constrained alternative ranking
# ---------------------------------------------------------------------------

def rank_recovery_options(validated: list[dict[str, Any]]) -> dict[str, Any]:
    feasible = [c for c in validated if c["feasible"]]
    rejected = [c for c in validated if not c["feasible"]]

    feasible_sorted = sorted(feasible, key=lambda x: x["score"], reverse=True)
    fastest = min(feasible, key=lambda x: x["arrival"]) if feasible else None
    cheapest = min(feasible, key=lambda x: x["estimated_cost"]) if feasible else None
    fewest_transfers = min(feasible, key=lambda x: (x["transfers"], x["arrival"])) if feasible else None
    balanced = feasible_sorted[0] if feasible_sorted else None

    return {
        "feasible": feasible_sorted,
        "rejected": rejected,
        "picks": {
            "balanced": balanced["id"] if balanced else None,
            "fastest": fastest["id"] if fastest else None,
            "cheapest": cheapest["id"] if cheapest else None,
            "fewest_transfers": fewest_transfers["id"] if fewest_transfers else None,
        },
        "best_candidate": balanced,
        "feasible_count": len(feasible_sorted),
        "rejected_count": len(rejected),
    }


# ---------------------------------------------------------------------------
# 7. OptionDecay — flagship timeline of vanishing choices
# ---------------------------------------------------------------------------

def compute_option_decay(
    journey: Journey,
    earliest_arrival: datetime,
    latest_arrival: datetime,
    origin_hub_code: str,
    dest_target_code: str,
    eval_now: datetime,
    weather_delta: float = 0.0,
    shared_corridor: Optional[str] = None,
    deadline_shift_minutes: int = 0,
    candidates_override: Optional[list[RecoveryCandidate]] = None,
    prefs_override: Optional[PassengerPreferences] = None,
) -> dict[str, Any]:
    """Re-run RecoveryFeasibility Guardian at +0, +5, +10, +15, +20, +30, +60 min."""
    offsets = [0, 5, 10, 15, 20, 30, 60]
    candidates = candidates_override if candidates_override is not None else journey.alternatives
    prefs = prefs_override if prefs_override is not None else journey.preferences

    base_validated = [
        validate_recovery_candidate(
            c, eval_now, earliest_arrival, latest_arrival,
            origin_hub_code, dest_target_code, prefs, journey.commitments,
            weather_delta=weather_delta, shared_corridor=shared_corridor,
            deadline_shift_minutes=deadline_shift_minutes,
        )
        for c in candidates
    ]
    base_cheapest = (
        min((x["estimated_cost"] for x in base_validated if x["feasible"]), default=None)
    )

    points: list[dict[str, Any]] = []
    for offset in offsets:
        t = eval_now + timedelta(minutes=offset)
        vals = [
            validate_recovery_candidate(
                c, t, earliest_arrival, latest_arrival,
                origin_hub_code, dest_target_code, prefs, journey.commitments,
                weather_delta=weather_delta, shared_corridor=shared_corridor,
                deadline_shift_minutes=deadline_shift_minutes,
            )
            for c in candidates
        ]
        feas = [x for x in vals if x["feasible"]]
        expired_ids = [
            x["id"] for x in vals
            if "REJECTED_DECISION_WINDOW_EXPIRED" in x["dimensions"]["physical_reachability"]
            or "REJECTED_ALREADY_DEPARTED" in x["dimensions"]["physical_reachability"]
        ]
        cheapest_cost = min((x["estimated_cost"] for x in feas), default=None)
        extra_cost_vs_now = (
            round(cheapest_cost - base_cheapest, 2)
            if (cheapest_cost is not None and base_cheapest is not None)
            else None
        )
        best = max(feas, key=lambda x: x["score"]) if feas else None
        points.append({
            "offset_minutes": offset,
            "label": "Now" if offset == 0 else f"+{offset}m",
            "at_time": _iso_local(t),
            "remaining_count": len(feas),
            "expired_count": len(expired_ids),
            "expired_ids": expired_ids,
            "cheapest_remaining_cost": cheapest_cost,
            "extra_cost_if_waiting": extra_cost_vs_now,
            "best_remaining_id": best["id"] if best else None,
            "best_remaining_title": best["title"] if best else None,
            "currency": journey.currency,
            "deadline_safe": best is not None,
        })

    # Detect exact moment cheapest option disappears
    cost_jump = None
    if base_cheapest is not None:
        for p in points[1:]:
            if p["extra_cost_if_waiting"] is not None and p["extra_cost_if_waiting"] > 0:
                cost_jump = {
                    "at_offset_minutes": p["offset_minutes"],
                    "extra_cost": p["extra_cost_if_waiting"],
                    "currency": journey.currency,
                }
                break

    return {
        "offsets_minutes": offsets,
        "points": points,
        "base_cheapest_cost": base_cheapest,
        "first_cost_jump": cost_jump,
        "summary": (
            f"Waiting {cost_jump['at_offset_minutes']} min increases cheapest remaining option by "
            f"+{cost_jump['extra_cost']:.0f} {cost_jump['currency']}."
            if cost_jump
            else (
                "No feasible alternatives currently remain."
                if base_cheapest is None
                else "Remaining conditional options stay cost-stable across the next 60 minutes under stated assumptions."
            )
        ),
    }


# ---------------------------------------------------------------------------
# 8. WaitWise — single clear next action
# ---------------------------------------------------------------------------

def compute_waitwise(
    conn_result: dict[str, Any],
    recovery: dict[str, Any],
    option_decay: dict[str, Any],
    signal_trust: dict[str, Any],
    shared_corridor_warning: bool,
) -> dict[str, Any]:
    status = conn_result["status"]
    best = recovery["best_candidate"]
    reasons: list[str] = []
    flip_conditions: list[str] = []

    if status == FeasibilityStatus.INFEASIBLE.value:
        if best is None:
            action = RecommendationAction.SEEK_ASSISTANCE
            headline = "No verified recovery option fits your constraints — seek station/airline assistance immediately."
            reasons.append("Original connection is infeasible under stated bounds.")
            reasons.append("No alternative passed reachability, budget, accessibility, and deadline checks.")
            flip_conditions.append("Confirming a flexible deadline or higher budget may unlock alternatives.")
        elif best["dimensions"]["booking_availability"] == "REQUIRES_VERIFICATION":
            action = RecommendationAction.VERIFY_ALTERNATIVE
            headline = f"Connection likely missed — verify availability for {best['title']} now."
            reasons.append(f"Best slack is {conn_result['best_slack_minutes']:.0f} min (infeasible).")
            reasons.append("Best backup requires booking/seat verification before switching.")
            flip_conditions.append("If the connecting train is delayed, original journey may become feasible again.")
        else:
            action = RecommendationAction.CONSIDER_SWITCH
            headline = f"Original connection infeasible — consider switching to {best['title']}."
            reasons.append(f"Best slack is {conn_result['best_slack_minutes']:.0f} min even under optimistic bounds.")
            reasons.append(f"Last Safe Switch: {best['minutes_to_last_safe_switch']:.0f} min remaining ({best['last_safe_switch_driver']}).")
            if option_decay.get("first_cost_jump"):
                jump = option_decay["first_cost_jump"]
                reasons.append(
                    f"Waiting {jump['at_offset_minutes']} min adds ~{jump['extra_cost']:.0f} {jump['currency']} as cheaper option expires."
                )
            flip_conditions.append("A verified delay to the connecting service could restore feasibility.")
    elif status == FeasibilityStatus.UNCERTAIN.value:
        if best is not None and best["minutes_to_last_safe_switch"] <= 20:
            action = RecommendationAction.VERIFY_ALTERNATIVE
            headline = f"Connection uncertain and backup expires soon — verify {best['title']} within {max(0, best['minutes_to_last_safe_switch']):.0f} min."
            reasons.append(
                f"Slack spans {conn_result['worst_slack_minutes']:.0f} to +{conn_result['best_slack_minutes']:.0f} min."
            )
            reasons.append("Waiting past the backup's Last Safe Switch removes your safety net.")
            flip_conditions.append("A fresh ETA improving leg 1 arrival by >=10 min supports staying on Plan A.")
        elif signal_trust["conflict_detected"] or signal_trust["stale_source_count"] > 0:
            action = RecommendationAction.WAIT_RECHECK
            headline = "Connection uncertain due to conflicting/stale ETA — recheck source before switching."
            reasons.append("Arrival envelope is wide because sources disagree or are stale.")
            flip_conditions.append("Confirm actual platform/ETA via station announcement or Smart Capture.")
        else:
            action = RecommendationAction.VERIFY_CONNECTION
            headline = "Connection tight — verify connecting platform/gate status and keep Plan B ready."
            reasons.append(
                f"Worst-case slack is {conn_result['worst_slack_minutes']:.0f} min under stated transfer bounds."
            )
            flip_conditions.append("Any extra +10 min delay pushes this connection to INFEASIBLE.")
    elif status == FeasibilityStatus.UNKNOWN.value:
        action = RecommendationAction.VERIFY_CONNECTION
        headline = "Data incomplete — confirm current ETA and connecting service status."
        reasons.append("Insufficient fresh observations to assess slack safely.")
        flip_conditions.append("Add a confirmed observation via Smart Capture.")
    else:
        action = RecommendationAction.CONTINUE
        headline = "Continue original journey — connection is feasible under stated bounds."
        reasons.append(f"Worst-case slack remains +{conn_result['worst_slack_minutes']:.0f} min.")
        if shared_corridor_warning:
            reasons.append("Monitor weather closely: both legs share the same weather corridor.")
        flip_conditions.append("If delay increases beyond the worst-case slack buffer, reassess immediately.")

    if shared_corridor_warning:
        flip_conditions.append("Worsening fog/snow impacts both primary and correlated alternatives.")

    return {
        "action": action.value,
        "headline": headline,
        "reasons": reasons,
        "flip_conditions": flip_conditions,
        "urgency": (
            "CRITICAL" if action in {RecommendationAction.SEEK_ASSISTANCE, RecommendationAction.CONSIDER_SWITCH}
            else "HIGH" if action == RecommendationAction.VERIFY_ALTERNATIVE
            else "MEDIUM" if action in {RecommendationAction.WAIT_RECHECK, RecommendationAction.VERIFY_CONNECTION}
            else "LOW"
        ),
        "primary_alternative_id": best["id"] if best else None,
        "primary_alternative_title": best["title"] if best else None,
        "decision_window_minutes": best["minutes_to_last_safe_switch"] if best else None,
    }


# ---------------------------------------------------------------------------
# 9. JourneyGraph & RippleSim
# ---------------------------------------------------------------------------

def compute_ripple_impact(
    journey: Journey,
    leg1_latest_arrival: datetime,
    conn_result: Optional[dict[str, Any]],
    recovery_best: Optional[dict[str, Any]],
) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []

    for i, leg in enumerate(journey.legs):
        impact = "DELAYED" if (i == 0 and leg1_latest_arrival > leg.scheduled_arrival) else "ON_TIME"
        if i == 1 and conn_result:
            if conn_result["status"] == FeasibilityStatus.INFEASIBLE.value:
                impact = "MISSED_RISK"
            elif conn_result["status"] == FeasibilityStatus.UNCERTAIN.value:
                impact = "AT_RISK"
        nodes.append({
            "id": leg.id,
            "type": "leg",
            "mode": leg.mode.value,
            "label": f"{leg.service_id}: {leg.origin.code} → {leg.destination.code}",
            "scheduled": _iso_local(leg.scheduled_arrival),
            "impact": impact,
        })
        if i > 0:
            edges.append({"from": journey.legs[i - 1].id, "to": leg.id, "relation": "TRANSFER"})

    final_arr = (
        datetime.fromisoformat(recovery_best["arrival"])
        if recovery_best
        else journey.legs[-1].scheduled_arrival
    )
    if recovery_best:
        nodes.append({
            "id": f"recovery-{recovery_best['id']}",
            "type": "recovery",
            "label": f"Recovery: {recovery_best['title']}",
            "scheduled": recovery_best["arrival"],
            "impact": "PROPOSED_RECOVERY",
        })
        edges.append({
            "from": journey.legs[-1].id,
            "to": f"recovery-{recovery_best['id']}",
            "relation": "RECOVERY_OPTION",
        })
    deadline_checks = evaluate_deadlines(final_arr, journey.commitments)
    for d in deadline_checks:
        nodes.append({
            "id": d["id"],
            "type": "commitment",
            "label": d["title"],
            "scheduled": d["deadline"],
            "impact": d["impact"],
            "hard_deadline": d["hard_deadline"],
            "margin_minutes": d["margin_minutes"],
        })
        dep_leg = next((c.depends_on_leg_id for c in journey.commitments if c.id == d["id"]), None)
        edges.append({"from": dep_leg or (f"recovery-{recovery_best['id']}" if recovery_best else journey.legs[-1].id), "to": d["id"], "relation": "DEADLINE"})

    return {
        "nodes": nodes,
        "edges": edges,
        "commitments": deadline_checks,
        "recovery_comparison": {
            "original_final_arrival": _iso_local(journey.legs[-1].scheduled_arrival),
            "proposed_recovery_arrival": _iso_local(final_arr) if recovery_best else None,
            "proposed_title": recovery_best["title"] if recovery_best else None,
        },
    }


# ---------------------------------------------------------------------------
# 10. Adaptive Plan Ladder (A / B / C / D)
# ---------------------------------------------------------------------------

def build_plan_ladder(
    journey: Journey,
    conn_result: Optional[dict[str, Any]],
    recovery: dict[str, Any],
) -> list[dict[str, Any]]:
    primary_mode = journey.legs[0].mode.value if journey.legs else "train"
    feas = recovery["feasible"]
    same_mode = next((c for c in feas if c["mode"] == primary_mode), None)
    diff_mode = next((c for c in feas if c["mode"] != primary_mode), None)

    return [
        {
            "plan": "Plan A",
            "title": "Continue Original Journey",
            "activation_condition": "Fresh ETA confirms worst-case slack >= 0 min.",
            "status": conn_result["status"] if conn_result else "FEASIBLE",
            "estimated_arrival": _iso_local(journey.legs[-1].scheduled_arrival),
            "estimated_cost": round(sum(l.estimated_cost for l in journey.legs), 2),
            "currency": journey.currency,
            "expiry": _iso_local(journey.legs[1].scheduled_departure) if len(journey.legs) > 1 else None,
            "checklist": [
                "Monitor arriving platform/gate announcements.",
                "Keep luggage accessible for faster transfer.",
            ],
        },
        {
            "plan": "Plan B",
            "title": same_mode["title"] if same_mode else "Same-mode alternative (none currently feasible)",
            "activation_condition": "Original connection drops to UNCERTAIN with tight slack or INFEASIBLE.",
            "status": "READY_TO_VERIFY" if same_mode else "UNAVAILABLE",
            "estimated_arrival": same_mode["arrival"] if same_mode else None,
            "estimated_cost": same_mode["estimated_cost"] if same_mode else None,
            "currency": journey.currency,
            "expiry": same_mode["last_safe_switch"] if same_mode else None,
            "checklist": [
                "Verify live seat/ticket availability with authorized carrier.",
                "Confirm platform/terminal location before cancelling original leg.",
            ] if same_mode else ["No feasible same-mode backup under stated constraints."],
        },
        {
            "plan": "Plan C",
            "title": diff_mode["title"] if diff_mode else "Cross-mode backup (none currently feasible)",
            "activation_condition": "Same-mode corridor is disrupted or alternatives expire.",
            "status": "READY_TO_VERIFY" if diff_mode else "UNAVAILABLE",
            "estimated_arrival": diff_mode["arrival"] if diff_mode else None,
            "estimated_cost": diff_mode["estimated_cost"] if diff_mode else None,
            "currency": journey.currency,
            "expiry": diff_mode["last_safe_switch"] if diff_mode else None,
            "checklist": [
                "Factor inter-station/airport transit into departure time.",
                "Confirm weather exposure on the alternate road/air corridor.",
            ] if diff_mode else ["Relax budget or deadline to unlock cross-mode routes."],
        },
        {
            "plan": "Plan D",
            "title": "RescueKit — Verified Passenger Assistance",
            "activation_condition": "No supported recovery option passes hard constraints.",
            "status": "ALWAYS_AVAILABLE",
            "estimated_arrival": None,
            "estimated_cost": None,
            "currency": journey.currency,
            "expiry": None,
            "checklist": [
                "Contact official railway/airline helpdesk or station master.",
                "Send drafted late-arrival message to hotel and family.",
                "Save offline journey snapshot before battery or network drops.",
            ],
        },
    ]


# ---------------------------------------------------------------------------
# 11. FogShield & Robust Recovery
# ---------------------------------------------------------------------------

def compute_fogshield(
    journey: Journey,
    earliest_arrival: datetime,
    latest_arrival: datetime,
    origin_hub: str,
    dest_target: str,
    eval_now: datetime,
) -> dict[str, Any]:
    corridor = journey.legs[0].weather_corridor if journey.legs else "default"
    scenarios = [
        {"name": "Improving Conditions", "delay_delta": -10, "weather_delta": -20.0},
        {"name": "Persistent Disruption", "delay_delta": 0, "weather_delta": 10.0},
        {"name": "Worsening Disruption", "delay_delta": 20, "weather_delta": 35.0},
    ]

    candidate_matrix = []
    for cand in journey.alternatives:
        passes = 0
        outcomes = []
        for sc in scenarios:
            extra_delay = sc["delay_delta"] if cand.weather_corridor == corridor else int(sc["delay_delta"] * 0.2)
            adj_latest = latest_arrival + timedelta(minutes=max(-15, extra_delay))
            v = validate_recovery_candidate(
                cand, eval_now, earliest_arrival, adj_latest,
                origin_hub, dest_target, journey.preferences, journey.commitments,
                weather_delta=sc["weather_delta"], shared_corridor=corridor,
            )
            if v["feasible"]:
                passes += 1
            outcomes.append({"scenario": sc["name"], "feasible": v["feasible"], "score": v["score"]})
        candidate_matrix.append({
            "id": cand.id,
            "title": cand.title,
            "mode": cand.mode.value,
            "weather_corridor": cand.weather_corridor,
            "shares_primary_corridor": cand.weather_corridor == corridor,
            "scenarios_passed": passes,
            "scenarios_total": len(scenarios),
            "outcomes": outcomes,
        })

    shared_count = sum(1 for c in journey.alternatives if c.weather_corridor == corridor)
    return {
        "primary_corridor": corridor,
        "shared_exposure_warning": shared_count >= 2 or (
            len(journey.legs) > 1 and journey.legs[0].weather_corridor == journey.legs[1].weather_corridor
        ),
        "correlated_alternatives_count": shared_count,
        "label": "DETERMINISTIC_SCENARIO_STRESS (not observed real-world probability)",
        "matrix": candidate_matrix,
    }


# ---------------------------------------------------------------------------
# 12. Smart Data Request — minimum facts that could flip the decision
# ---------------------------------------------------------------------------

def build_smart_data_requests(
    journey: Journey,
    signal_trust: dict[str, Any],
    recovery: dict[str, Any],
) -> list[dict[str, str]]:
    requests: list[dict[str, str]] = []
    if signal_trust["conflict_detected"]:
        requests.append({
            "id": "sdr-eta-conflict",
            "priority": "HIGH",
            "question": f"Confirm latest expected arrival for {journey.legs[0].service_id} (sources disagree by {signal_trust['conflict_spread_minutes']:.0f} min).",
            "why": "Narrowing the arrival envelope could flip the recommendation between switching and continuing.",
            "action_route": "/capture",
        })
    if signal_trust["missing_source"] or signal_trust["stale_source_count"] > 0:
        requests.append({
            "id": "sdr-fresh-platform",
            "priority": "HIGH",
            "question": "Upload or enter the latest station board / gate announcement.",
            "why": "No fresh verified observation is available for the active leg.",
            "action_route": "/capture",
        })
    best = recovery.get("best_candidate")
    if best and best["dimensions"]["booking_availability"] == "REQUIRES_VERIFICATION":
        requests.append({
            "id": "sdr-booking-verify",
            "priority": "MEDIUM",
            "question": f"Confirm live seat/ticket availability for {best['title']}.",
            "why": "YatraIQ cannot verify live carrier inventory without an authorized booking feed.",
            "action_route": "/recovery",
        })
    if any(c.hard_deadline for c in journey.commitments):
        requests.append({
            "id": "sdr-deadline-flex",
            "priority": "LOW",
            "question": "Confirm whether your hard downstream deadline has any grace window.",
            "why": "Even 20–30 min of flexibility can unlock lower-cost recovery options.",
            "action_route": "/recovery",
        })
    return requests[:4]


# ---------------------------------------------------------------------------
# 13. AlertBrain — material, deduplicated alerts
# ---------------------------------------------------------------------------

def generate_alerts(
    journey: Journey,
    assessment: dict[str, Any],
    previous_status: Optional[str] = None,
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    conn = assessment.get("connection")
    ww = assessment["waitwise"]
    st = assessment["signal_trust"]
    decay = assessment["option_decay"]
    decision_window = ww.get("decision_window_minutes")

    def add(
        kind: str,
        severity: str,
        title: str,
        message: str,
        what_changed: str = "",
        why_it_matters: str = "",
        verify: str = "",
    ) -> None:
        dedup_seed = f"{journey.id}|rev{journey.revision}|{kind}|{conn['status'] if conn else 'NA'}"
        dedup_key = hashlib.sha256(dedup_seed.encode("utf-8")).hexdigest()[:16]
        alerts.append({
            "dedup_key": dedup_key,
            "journey_id": journey.id,
            "revision": journey.revision,
            "kind": kind,
            "severity": severity,
            "title": title,
            "message": message,
            "what_changed": what_changed or message,
            "why_it_matters": why_it_matters or "This change can alter your connection feasibility or recovery window.",
            "verify": verify or "Confirm the latest status on the official station/airline display.",
            "decision_window_minutes": decision_window,
        })

    if conn and previous_status and previous_status != conn["status"]:
        if conn["status"] == FeasibilityStatus.INFEASIBLE.value:
            add(
                "CONNECTION_DETERIORATION",
                "CRITICAL",
                "Connection Became Infeasible",
                f"Status moved {previous_status} → {conn['status']} (best slack {conn['best_slack_minutes']:.0f} min).",
                what_changed=f"Connection status moved {previous_status} → {conn['status']}.",
                why_it_matters="You can no longer rely on the original connection under stated bounds.",
                verify="Check the official platform/gate and confirm your backup availability now.",
            )
        elif conn["status"] == FeasibilityStatus.FEASIBLE.value:
            add(
                "CONDITIONS_IMPROVED",
                "INFO",
                "Connection Feasibility Improved",
                f"Status improved {previous_status} → {conn['status']}.",
                what_changed=f"Connection status improved {previous_status} → {conn['status']}.",
                why_it_matters="Staying on the original journey is safer under stated bounds.",
                verify="Still confirm your platform/gate before boarding.",
            )
    elif conn and conn["status"] == FeasibilityStatus.INFEASIBLE.value:
        add(
            "CONNECTION_INFEASIBLE",
            "CRITICAL",
            "Missed Connection Risk",
            ww["headline"],
            what_changed="Current bounds show the connection is infeasible.",
            why_it_matters="Waiting removes recovery options.",
            verify="Verify the next alternative at the official booking counter.",
        )

    if decay.get("first_cost_jump"):
        j = decay["first_cost_jump"]
        add(
            "DECISION_WINDOW",
            "WARNING",
            f"Option Decay Alert (+{j['at_offset_minutes']}m)",
            f"Waiting {j['at_offset_minutes']} min adds ~{j['extra_cost']:.0f} {j['currency']} as cheapest alternative expires.",
            what_changed=f"Cheapest remaining alternative expires around +{j['at_offset_minutes']} min.",
            why_it_matters=f"Waiting adds about {j['extra_cost']:.0f} {j['currency']} or removes the low-cost recovery option.",
            verify="Check seat availability for the cheapest backup before the Last Safe Switch time.",
        )

    if st.get("conflict_detected"):
        add(
            "CONFLICTING_SIGNAL",
            "WARNING",
            "Conflicting ETA Observations",
            f"Confirmed sources disagree by {st['conflict_spread_minutes']:.0f} min. Using conservative bounds.",
            what_changed=f"Confirmed sources disagree by {st['conflict_spread_minutes']:.0f} min.",
            why_it_matters="Your arrival window is wide, so the safe action stays uncertain.",
            verify="Confirm the live ETA on the official display or upload a fresh announcement.",
        )

    if st.get("stale_source_count", 0) > 0 and st.get("fresh_source_count", 0) == 0:
        add(
            "STALE_SOURCE",
            "WARNING",
            "Stale Source Warning",
            "All confirmed observations are older than 30 minutes. Please re-verify.",
            what_changed="No fresh confirmed observation exists for the arriving leg.",
            why_it_matters="Old data can hide a new delay or platform change.",
            verify="Upload or type the latest station announcement in Smart Capture.",
        )

    st_eff = (st.get("effective_status") or "").upper()
    if st_eff == "CANCELLED":
        add(
            "CANCELLATION_REPORTED",
            "CRITICAL",
            "Cancellation Reported",
            "A confirmed observation reports the arriving service as CANCELLED.",
            what_changed="Confirmed cancellation observation received.",
            why_it_matters="The original connection cannot be used.",
            verify="Confirm cancellation and re-accommodation at the official carrier counter.",
        )

    if ww.get("decision_window_minutes") is not None and 0 <= ww["decision_window_minutes"] <= 20:
        add(
            "EXPIRING_ALTERNATIVE",
            "WARNING",
            "Recovery Option Expires Soon",
            f"Best backup Last Safe Switch is in {ww['decision_window_minutes']:.0f} min.",
            what_changed=f"Best backup expires in about {ww['decision_window_minutes']:.0f} min.",
            why_it_matters="Waiting past this point removes your main safety net.",
            verify="Verify availability for the top backup now.",
        )

    hard_breaches = [
        c for c in assessment.get("ripple", {}).get("commitments", [])
        if c["impact"] == "HARD_DEADLINE_BREACHED"
    ]
    if hard_breaches:
        add(
            "DEADLINE_IMPACT",
            "CRITICAL",
            "Hard Deadline Threatened",
            f"Affected commitment: {hard_breaches[0]['title']}.",
            what_changed=f"Hard deadline breached: {hard_breaches[0]['title']}.",
            why_it_matters=f"Estimated cost at risk: {hard_breaches[0].get('cost_at_risk', 0)} {hard_breaches[0].get('currency', journey.currency)}.",
            verify="Contact the venue/hotel now and consider the fastest feasible alternative.",
        )

    return alerts


# ---------------------------------------------------------------------------
# 13b. Regret Analysis — counterfactual waiting comparison
# ---------------------------------------------------------------------------

def compute_regret_analysis(
    journey: Journey,
    base_assessment: dict[str, Any],
    wait_assessments: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    """Compare switch now vs wait 15/30 vs continue original using engine outputs."""
    decay = base_assessment["option_decay"]
    decay_by_offset = {p["offset_minutes"]: p for p in decay["points"]}
    base_recovery = base_assessment["recovery"]
    conn = base_assessment["connection"]
    curr = journey.currency

    def arrival_range(recovery: dict[str, Any]) -> Optional[dict[str, str]]:
        feas = recovery.get("feasible") or []
        if not feas:
            return None
        return {
            "earliest": min(c["arrival"] for c in feas),
            "latest": max(c["arrival"] for c in feas),
        }

    def deadline_consequence(recovery: dict[str, Any]) -> str:
        best = recovery.get("best_candidate")
        if not best:
            return "No feasible alternative can protect downstream deadlines."
        breached = [d for d in best.get("deadline_checks", []) if d["impact"] in {"HARD_DEADLINE_BREACHED", "SOFT_DEADLINE_AT_RISK"}]
        if breached:
            return f"Best option still risks: {', '.join(d['title'] for d in breached)}."
        return "Best option keeps all listed downstream commitments on time."

    def action_from_recovery(action_id: str, label: str, wait: int, rec: dict[str, Any], point: Optional[dict[str, Any]]) -> dict[str, Any]:
        feas = rec.get("feasible") or []
        best = rec.get("best_candidate")
        lss_values = [c["minutes_to_last_safe_switch"] for c in feas]
        latest_safe = max(lss_values) if lss_values else None
        first_expiry = min([v for v in lss_values if v >= 0], default=None)
        return {
            "id": action_id,
            "label": label,
            "wait_minutes": wait,
            "feasible_options": len(feas),
            "cheapest_cost": min((c["estimated_cost"] for c in feas), default=None),
            "best_option": best["title"] if best else None,
            "arrival_range": arrival_range(rec),
            "deadline_consequence": deadline_consequence(rec),
            "information_uncertainty": base_assessment["signal_trust"]["trust_label"],
            "recovery_flexibility": len(feas),
            "latest_decision_minutes": round(latest_safe, 1) if latest_safe is not None else None,
            "first_option_expiry_minutes": round(first_expiry, 1) if first_expiry is not None else None,
            "currency": curr,
            "estimated_bound": True,
        }

    actions: list[dict[str, Any]] = []
    actions.append(action_from_recovery("switch_now", "Switch now", 0, base_recovery, decay_by_offset.get(0)))
    for wait in (15, 30):
        wa = wait_assessments.get(wait)
        if wa:
            actions.append(action_from_recovery(f"wait_{wait}", f"Wait {wait} minutes", wait, wa["recovery"], decay_by_offset.get(wait)))

    continue_deadlines = base_assessment.get("ripple", {}).get("commitments", [])
    continue_breached = [d for d in continue_deadlines if d["impact"] in {"HARD_DEADLINE_BREACHED", "SOFT_DEADLINE_AT_RISK"}]
    continuation_flexibility = 1 if conn["status"] != FeasibilityStatus.INFEASIBLE.value else 0
    actions.append({
        "id": "continue_original",
        "label": "Continue original journey",
        "wait_minutes": 0,
        "feasible_options": continuation_flexibility,
        "cheapest_cost": round(sum(l.estimated_cost for l in journey.legs), 2),
        "best_option": "Original journey" if continuation_flexibility else None,
        "arrival_range": {
            "earliest": conn["earliest_arrival"],
            "latest": conn["latest_arrival"],
        } if conn.get("earliest_arrival") else None,
        "deadline_consequence": (
            f"Original journey risks: {', '.join(d['title'] for d in continue_breached)}."
            if continue_breached
            else "Original journey keeps listed commitments on time."
        ),
        "information_uncertainty": base_assessment["signal_trust"]["trust_label"],
        "recovery_flexibility": continuation_flexibility,
        "latest_decision_minutes": base_assessment["waitwise"].get("decision_window_minutes"),
        "first_option_expiry_minutes": None,
        "currency": curr,
        "estimated_bound": True,
    })

    # Build an evidence-based conclusion
    conclusion = "Switching now and waiting look similar under current assumptions."
    now_action = actions[0]
    wait15 = next((a for a in actions if a["id"] == "wait_15"), None)
    wait30 = next((a for a in actions if a["id"] == "wait_30"), None)
    if decay.get("first_cost_jump"):
        j = decay["first_cost_jump"]
        conclusion = f"Waiting {j['at_offset_minutes']} minutes may eliminate a lower-cost recovery option and add about {j['extra_cost']:.0f} {curr}."
    elif now_action["feasible_options"] > 0 and wait15 and wait15["feasible_options"] < now_action["feasible_options"]:
        lost = now_action["feasible_options"] - wait15["feasible_options"]
        conclusion = f"Waiting another 15 minutes may eliminate {lost} feasible recovery option(s)."
    elif now_action["feasible_options"] == 0 and now_action["best_option"] is None:
        conclusion = "No feasible recovery option currently remains; seek official assistance now."
    elif wait30 and now_action["feasible_options"] > 0 and wait30["feasible_options"] == 0:
        conclusion = "Waiting 30 minutes may remove all feasible recovery options."

    wait_curve = [
        {
            "offset_minutes": p["offset_minutes"],
            "feasible_options": p["remaining_count"],
            "cheapest_cost": p["cheapest_remaining_cost"],
            "extra_cost": p["extra_cost_if_waiting"],
            "best_option": p["best_remaining_title"],
            "deadline_safe": p["deadline_safe"],
        }
        for p in decay["points"]
    ]

    return {
        "label": "COUNTERFACTUAL_ENGINE_ESTIMATE (not an observed outcome)",
        "conclusion": conclusion,
        "actions": actions,
        "wait_curve": wait_curve,
        "currency": curr,
    }


# ---------------------------------------------------------------------------
# 13c. Change Watch — material change detection with evidence timestamps
# ---------------------------------------------------------------------------

def _change_snapshot(assessment: dict[str, Any]) -> dict[str, Any]:
    conn = assessment["connection"]
    sig = assessment["signal_trust"]
    rec = assessment["recovery"]
    best = rec.get("best_candidate")
    return {
        "connection_status": conn["status"],
        "best_slack_minutes": conn["best_slack_minutes"],
        "worst_slack_minutes": conn["worst_slack_minutes"],
        "effective_platform_or_gate": sig.get("effective_platform_or_gate"),
        "effective_status": sig.get("effective_status"),
        "trust_label": sig.get("trust_label"),
        "feasible_count": rec["feasible_count"],
        "best_candidate_id": best["id"] if best else None,
        "action": assessment["waitwise"]["action"],
    }


def compute_change_watch(
    journey: Journey,
    observations: list[Observation],
    assessment: dict[str, Any],
    previous_assessment: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Summarize what materially changed since the previous evaluation."""
    snap = _change_snapshot(assessment)
    prev_snap = _change_snapshot(previous_assessment) if previous_assessment else None
    changes: list[dict[str, Any]] = []
    decision_window = assessment["waitwise"].get("decision_window_minutes")

    def push(kind: str, severity: str, what: str, why: str, verify: str, **extra: Any) -> None:
        changes.append({
            "kind": kind,
            "severity": severity,
            "what_changed": what,
            "why_it_matters": why,
            "verify": verify,
            "decision_window_minutes": decision_window,
            "evidence_timestamps": [e["observed_at"] for e in assessment["signal_trust"]["evidence"]][-3:],
            **extra,
        })

    if prev_snap:
        if prev_snap["connection_status"] != snap["connection_status"]:
            push(
                "STATUS_CHANGE",
                "CRITICAL" if snap["connection_status"] == FeasibilityStatus.INFEASIBLE.value else "WARNING",
                f"Connection status changed {prev_snap['connection_status']} → {snap['connection_status']}.",
                "Your recommended action depends on connection feasibility.",
                "Confirm the latest platform/ETA and review the new recommendation.",
                previous=prev_snap["connection_status"],
                current=snap["connection_status"],
            )
        if snap["best_slack_minutes"] < prev_snap["best_slack_minutes"] - 5:
            push(
                "DELAY_INCREASED",
                "WARNING",
                f"Best-case slack dropped from {prev_snap['best_slack_minutes']:.0f} to {snap['best_slack_minutes']:.0f} min.",
                "Less slack means fewer recovery options survive while you wait.",
                "Check whether a fresh delay is confirmed on the official display.",
            )
        if snap["effective_platform_or_gate"] and snap["effective_platform_or_gate"] != prev_snap["effective_platform_or_gate"]:
            push(
                "PLATFORM_CHANGE",
                "WARNING",
                f"Platform/gate changed {prev_snap['effective_platform_or_gate']} → {snap['effective_platform_or_gate']}.",
                "A platform or gate change adds transfer time and can break a tight connection.",
                "Walk to the new platform/gate and confirm it on the station board.",
            )
        if snap["feasible_count"] < prev_snap["feasible_count"]:
            push(
                "OPTIONS_LOST",
                "WARNING",
                f"Feasible recovery options dropped {prev_snap['feasible_count']} → {snap['feasible_count']}.",
                "Recovery flexibility is shrinking as time passes.",
                "Check the Last Safe Switch for remaining options now.",
            )
        if prev_snap["action"] != snap["action"]:
            push(
                "ACTION_CHANGE",
                "WARNING",
                f"Recommended action changed {prev_snap['action']} → {snap['action']}.",
                "The engine now advises a different next step.",
                "Read the updated recommendation and verify the underlying evidence.",
            )
        if snap["effective_status"] == "CANCELLED" and prev_snap.get("effective_status") != "CANCELLED":
            push(
                "CANCELLATION",
                "CRITICAL",
                "Cancellation reported in confirmed observations.",
                "A cancelled service cannot complete the planned journey.",
                "Confirm re-accommodation at the official carrier counter.",
            )

    # Standing risks are included even on first evaluation
    sig = assessment["signal_trust"]
    if sig.get("conflict_detected") and not any(c["kind"] == "CONFLICTING_SIGNALS" for c in changes):
        push(
            "CONFLICTING_SIGNALS",
            "WARNING",
            f"Confirmed sources disagree by {sig['conflict_spread_minutes']:.0f} min.",
            "A wide arrival envelope keeps the decision uncertain.",
            "Upload or type a fresh official announcement in Smart Capture.",
        )
    if sig.get("stale_source_count", 0) > 0 and sig.get("fresh_source_count", 0) == 0:
        push(
            "STALE_INFORMATION",
            "WARNING",
            "All confirmed observations are stale (>30 min).",
            "Stale data can hide new delays or platform changes.",
            "Re-verify the live status from an official display.",
        )
    best = assessment["recovery"].get("best_candidate")
    if best and 0 <= best["minutes_to_last_safe_switch"] <= 20:
        push(
            "EXPIRING_ALTERNATIVE",
            "WARNING",
            f"Best backup ({best['title']}) expires in {best['minutes_to_last_safe_switch']:.0f} min.",
            "Waiting past the Last Safe Switch removes your main backup.",
            "Verify availability for this backup now.",
        )
    if assessment.get("weather", {}).get("data_mode") == DataMode.LIVE.value:
        exp = assessment["weather"].get("exposure_score", 0)
        if exp >= 65:
            push(
                "WEATHER_EXPOSURE",
                "WARNING",
                f"Live weather exposure is HIGH ({exp}/100).",
                "Weather exposure can widen delays and hit several alternatives on the same corridor.",
                "Check the official weather and travel advisory before departure.",
            )
    for c in assessment.get("ripple", {}).get("commitments", []):
        if c["impact"] == "HARD_DEADLINE_BREACHED":
            push(
                "DEADLINE_RISK",
                "CRITICAL",
                f"Hard deadline threatened: {c['title']}.",
                f"Estimated cost at risk: {c.get('cost_at_risk', 0)} {c.get('currency', journey.currency)}.",
                "Contact the venue/hotel and consider the fastest feasible recovery.",
            )

    return {
        "computed_at": datetime.now(timezone.utc).isoformat(),
        "mode": "USER_TRIGGERED_OR_SCHEDULED_RECALCULATION",
        "note": "Change Watch runs when an assessment or observation is submitted. It does not claim continuous background monitoring unless a scheduler runs.",
        "has_material_change": bool(changes),
        "changes": changes,
        "snapshot": snap,
        "previous_snapshot": prev_snap,
        "observation_count": len(observations),
    }


# ---------------------------------------------------------------------------
# 13d. RescueKit — passenger-constraint aware assistance
# ---------------------------------------------------------------------------

def build_rescue_kit(
    journey: Journey,
    recovery: dict[str, Any],
    ripple: dict[str, Any],
) -> dict[str, Any]:
    acc = journey.preferences.accessibility
    tags: list[str] = []
    if acc.limited_mobility or acc.step_free_required:
        tags.append("mobility_limited")
    if acc.heavy_luggage:
        tags.append("heavy_luggage")
    if acc.traveling_with_children:
        tags.append("children")
    if journey.legs and journey.legs[0].mode == TransportMode.TRAIN:
        tags.append("rail")
    if journey.legs and any(l.mode == TransportMode.FLIGHT for l in journey.legs):
        tags.append("air")

    actions: list[dict[str, Any]] = [
        {
            "id": "official-rail-help",
            "title": "Contact official railway assistance (RailMadad / 139)",
            "detail": "Use the official RailMadad portal or call Indian Railways helpline 139 for verified assistance and re-accommodation.",
            "link": "https://railmadad.indianrailways.gov.in",
            "link_label": "Open RailMadad",
            "applies_when": "rail",
        },
        {
            "id": "official-irctc",
            "title": "Review official booking, refund and rescheduling rules",
            "detail": "Check cancellation, refund and rescheduling rules only on IRCTC or the official airline source. YatraIQ cannot book tickets or obtain refunds.",
            "link": "https://www.irctc.co.in",
            "link_label": "Open IRCTC",
            "applies_when": "rail",
        },
        {
            "id": "verify-platform",
            "title": "Verify platform or gate at the station/airport",
            "detail": "Confirm the latest platform/gate on the official display or with station staff before moving.",
            "link": None,
            "link_label": None,
            "applies_when": "always",
        },
        {
            "id": "verify-alternative",
            "title": "Check availability for the top alternative",
            "detail": (
                f"Confirm seat availability for {recovery['best_candidate']['title']} with the official carrier before cancelling anything."
                if recovery.get("best_candidate")
                else "Ask the official helpdesk for the next available alternative that meets your constraints."
            ),
            "link": None,
            "link_label": None,
            "applies_when": "always",
        },
        {
            "id": "transfer-accessibility",
            "title": "Plan an accessible transfer",
            "detail": "Request wheelchair, porter or step-free assistance from official station/airport staff if mobility support is needed.",
            "link": None,
            "link_label": None,
            "applies_when": "mobility_limited",
        },
        {
            "id": "family-update",
            "title": "Prepare a family update (not sent automatically)",
            "detail": "Open YatraSaathi to draft a message with your current status and estimated arrival range. Review it before sharing.",
            "link": None,
            "link_label": None,
            "applies_when": "always",
        },
        {
            "id": "documents",
            "title": "Keep tickets and ID handy (also saved offline)",
            "detail": "Keep your ticket/PNR and photo ID accessible, and save the offline snapshot in My Trips before connectivity drops.",
            "link": None,
            "link_label": None,
            "applies_when": "always",
        },
    ]
    relevant = [
        a for a in actions
        if a["applies_when"] == "always" or a["applies_when"] in tags
    ]
    return {
        "label": "READ_ONLY_PASSENGER_GUIDANCE (does not guarantee safety, booking, or refunds)",
        "passenger_tags": tags,
        "actions": relevant,
        "deadline_warnings": [
            f"{c['title']}: {c['impact']} (margin {c['margin_minutes']} min)"
            for c in ripple.get("commitments", [])
            if c["impact"] != "ON_TIME"
        ],
    }


# ---------------------------------------------------------------------------
# 14. Master evaluation entrypoint
# ---------------------------------------------------------------------------

def evaluate_journey(
    journey: Journey,
    observations: list[Observation],
    weather_snapshot: Optional[dict[str, Any]] = None,
    simulation: Optional[SimulationRequest] = None,
    previous_status: Optional[str] = None,
    previous_assessment: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Run the entire canonical decision pipeline on a journey."""
    t0 = time.perf_counter()

    # Work on a shallow-safe copy when simulating so active state is NEVER mutated
    j = journey.model_copy(deep=True)
    eval_now = j.reference_now
    extra_transfer = 0
    platform_changed = False
    weather_delta = 0.0
    deadline_shift = 0

    if simulation is not None:
        eval_now = eval_now + timedelta(minutes=simulation.wait_minutes)
        extra_transfer = simulation.extra_transfer_minutes
        platform_changed = simulation.platform_or_gate_changed
        weather_delta = simulation.weather_severity_delta
        deadline_shift = simulation.deadline_shift_minutes
        if simulation.budget_limit is not None:
            j.preferences.budget_limit = simulation.budget_limit
        if simulation.limited_mobility is not None:
            j.preferences.accessibility.limited_mobility = simulation.limited_mobility
        if simulation.first_leg_delay_minutes != 0 and j.legs:
            l0 = j.legs[0]
            base_e = l0.earliest_arrival or l0.scheduled_arrival
            base_l = l0.latest_arrival or l0.scheduled_arrival
            l0.earliest_arrival = base_e + timedelta(minutes=simulation.first_leg_delay_minutes)
            l0.latest_arrival = base_l + timedelta(minutes=simulation.first_leg_delay_minutes)
            l0.source_status = "DELAYED" if simulation.first_leg_delay_minutes > 0 else l0.source_status
        if simulation.connecting_leg_delay_minutes != 0 and len(j.legs) > 1:
            l1 = j.legs[1]
            base_dep = l1.updated_departure or l1.scheduled_departure
            l1.updated_departure = base_dep + timedelta(minutes=simulation.connecting_leg_delay_minutes)
        if simulation.mark_cheapest_sold_out and j.alternatives:
            cheapest = min(j.alternatives, key=lambda c: c.estimated_cost)
            cheapest.availability_status = "SOLD_OUT"

    leg1 = j.legs[0]
    leg2 = j.legs[1] if len(j.legs) > 1 else None

    # SignalTrust ignores external observation ETA overrides if simulation injected a delay directly
    sig = evaluate_signal_trust(leg1, observations, eval_now)
    earliest_arr = sig["earliest_arrival_dt"]
    latest_arr = sig["latest_arrival_dt"]
    if simulation is not None and simulation.first_leg_delay_minutes != 0:
        earliest_arr = leg1.earliest_arrival or earliest_arr
        latest_arr = leg1.latest_arrival or latest_arr

    # Detect platform change from confirmed observations
    if leg1.platform_or_gate_dest and sig["effective_platform_or_gate"] and (
        sig["effective_platform_or_gate"] != leg1.platform_or_gate_dest
    ):
        platform_changed = True

    transfer_bounds = calculate_transfer_bounds(
        leg1, leg2, j.preferences,
        platform_or_gate_changed=platform_changed,
        extra_transfer_minutes=extra_transfer,
    )

    conn = None
    if leg2 is not None:
        conn = assess_connection(
            leg1, leg2, earliest_arr, latest_arr, transfer_bounds,
            arriving_status=sig["effective_status"],
            departing_status=leg2.source_status,
            missing_source=sig["missing_source"],
        )
    else:
        conn = {
            "status": FeasibilityStatus.FEASIBLE.value,
            "best_slack_minutes": 999.0,
            "worst_slack_minutes": 999.0,
            "earliest_arrival": _iso_local(earliest_arr),
            "latest_arrival": _iso_local(latest_arr),
            "connecting_departure": None,
            "transfer_bounds": transfer_bounds,
            "reasons": ["Single-leg journey with no transfer connection."],
            "synthetic_scenario_analysis": {
                "label": "SYNTHETIC_SCENARIO_ANALYSIS",
                "scenarios_feasible": 15,
                "scenarios_total": 15,
            },
        }

    origin_hub = leg1.destination.code
    dest_target = j.legs[-1].destination.code
    corridor = leg1.weather_corridor

    validated = [
        validate_recovery_candidate(
            cand, eval_now, earliest_arr, latest_arr,
            origin_hub, dest_target, j.preferences, j.commitments,
            weather_delta=weather_delta, shared_corridor=corridor,
            deadline_shift_minutes=deadline_shift,
        )
        for cand in j.alternatives
    ]
    recovery = rank_recovery_options(validated)

    decay = compute_option_decay(
        j, earliest_arr, latest_arr, origin_hub, dest_target, eval_now,
        weather_delta=weather_delta, shared_corridor=corridor,
        deadline_shift_minutes=deadline_shift,
    )

    fogshield = compute_fogshield(j, earliest_arr, latest_arr, origin_hub, dest_target, eval_now)
    waitwise = compute_waitwise(conn, recovery, decay, sig, fogshield["shared_exposure_warning"])
    ripple = compute_ripple_impact(j, latest_arr, conn, recovery["best_candidate"])
    plan_ladder = build_plan_ladder(j, conn, recovery)
    smart_requests = build_smart_data_requests(j, sig, recovery)

    # Strip datetime objects from signal_trust before returning JSON
    sig_clean = {k: v for k, v in sig.items() if k not in {"earliest_arrival_dt", "latest_arrival_dt"}}

    # Build lightweight weather summary separation
    weather_summary = weather_snapshot or {
        "status": "UNAVAILABLE",
        "data_mode": DataMode.ESTIMATED.value,
        "exposure_score": round(min(100.0, max(0.0, leg1.weather_exposure_score + weather_delta)), 1),
        "exposure_level": "HIGH" if leg1.weather_exposure_score + weather_delta >= 65 else "MODERATE" if leg1.weather_exposure_score + weather_delta >= 35 else "LOW",
        "note": "Weather exposure is kept separate from confirmed operational delays.",
    }

    regret = None
    if simulation is None:
        wait_map: dict[int, dict[str, Any]] = {}
        for wait in (15, 30):
            wait_map[wait] = evaluate_journey(j, observations, simulation=SimulationRequest(wait_minutes=wait))
        base_for_regret = {
            "connection": conn,
            "signal_trust": sig_clean,
            "waitwise": waitwise,
            "recovery": recovery,
            "option_decay": decay,
            "ripple": ripple,
        }
        regret = compute_regret_analysis(j, base_for_regret, wait_map)
    rescue_kit = build_rescue_kit(j, recovery, ripple)
    change_watch = compute_change_watch(j, observations, {
        "connection": conn,
        "signal_trust": sig_clean,
        "waitwise": waitwise,
        "recovery": recovery,
        "option_decay": decay,
        "ripple": ripple,
        "weather": weather_snapshot or {},
    }, previous_assessment) if simulation is None else None

    latency_ms = round((time.perf_counter() - t0) * 1000, 2)

    result = {
        "journey_id": j.id,
        "journey_name": j.name,
        "revision": j.revision,
        "is_simulation": simulation is not None,
        "evaluated_at": _iso_local(eval_now),
        "data_mode": j.data_mode.value,
        "currency": j.currency,
        "connection": conn,
        "signal_trust": sig_clean,
        "waitwise": waitwise,
        "recovery": recovery,
        "option_decay": decay,
        "fogshield": fogshield,
        "ripple": ripple,
        "plan_ladder": plan_ladder,
        "smart_data_requests": smart_requests,
        "regret": regret,
        "change_watch": change_watch,
        "rescue_kit": rescue_kit,
        "weather": weather_summary,
        "latency_ms": latency_ms,
        "what_changed": (
            f"Simulated delta: delay={simulation.first_leg_delay_minutes:+d}m, wait=+{simulation.wait_minutes}m, extra_transfer=+{simulation.extra_transfer_minutes}m"
            if simulation is not None
            else f"Revision {j.revision} evaluated with {sig_clean['fresh_source_count']} fresh observation(s)."
        ),
    }
    if simulation is None:
        result["alerts"] = generate_alerts(j, result, previous_status=previous_status)
    else:
        result["alerts"] = []
    result["strands_agent"] = None

    return result


# ---------------------------------------------------------------------------
# 15. Resilience Stress Test (pre-departure deterministic suite)
# ---------------------------------------------------------------------------

def run_resilience_stress_test(journey: Journey, observations: list[Observation]) -> dict[str, Any]:
    cases = [
        ("On-time baseline", SimulationRequest()),
        ("+15 min first-leg delay", SimulationRequest(first_leg_delay_minutes=15)),
        ("+30 min first-leg delay", SimulationRequest(first_leg_delay_minutes=30)),
        ("+45 min fog delay + gate change", SimulationRequest(first_leg_delay_minutes=45, platform_or_gate_changed=True)),
        ("+20 min wait before switching", SimulationRequest(first_leg_delay_minutes=30, wait_minutes=20)),
        ("Cheapest alternative sold out", SimulationRequest(first_leg_delay_minutes=30, mark_cheapest_sold_out=True)),
    ]
    rows = []
    fragile_count = 0
    for name, sim in cases:
        res = evaluate_journey(journey, observations, simulation=sim)
        feasible_alt = res["recovery"]["feasible_count"]
        conn_status = res["connection"]["status"]
        fragile = conn_status == FeasibilityStatus.INFEASIBLE.value and feasible_alt == 0
        if fragile:
            fragile_count += 1
        rows.append({
            "case": name,
            "connection_status": conn_status,
            "worst_slack_minutes": res["connection"]["worst_slack_minutes"],
            "feasible_alternatives": feasible_alt,
            "action": res["waitwise"]["action"],
            "fragile": fragile,
        })
    return {
        "journey_id": journey.id,
        "cases_tested": len(rows),
        "fragile_cases": fragile_count,
        "resilience_rating": "STRONG" if fragile_count == 0 else "MODERATE" if fragile_count == 1 else "FRAGILE",
        "results": rows,
        "label": "DETERMINISTIC_STRESS_TEST (synthetic disruption scenarios)",
    }
