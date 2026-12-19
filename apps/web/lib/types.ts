export type TransportMode = "train" | "flight" | "bus" | "car" | "taxi" | "walk";

export interface LocationPoint {
  name: string;
  code: string;
  city: string;
  country: string;
  lat?: number | null;
  lon?: number | null;
  timezone: string;
  terminal_or_platform?: string | null;
}

export interface JourneyLeg {
  id: string;
  sequence: number;
  mode: TransportMode;
  service_id: string;
  service_name: string;
  origin: LocationPoint;
  destination: LocationPoint;
  scheduled_departure: string;
  scheduled_arrival: string;
  updated_departure?: string | null;
  earliest_arrival?: string | null;
  latest_arrival?: string | null;
  platform_or_gate_origin?: string | null;
  platform_or_gate_dest?: string | null;
  ticket_readiness: string;
  source_status: string;
  data_mode: string;
  estimated_cost: number;
  currency: string;
  weather_corridor: string;
  weather_exposure_score: number;
  status_note: string;
}

export interface Journey {
  id: string;
  name: string;
  description: string;
  demo_key?: string | null;
  reference_now: string;
  legs: JourneyLeg[];
  commitments: Array<{
    id: string;
    title: string;
    kind: string;
    location: string;
    deadline: string;
    hard_deadline: boolean;
    cost_at_risk: number;
    currency: string;
  }>;
  preferences: {
    budget_limit: number;
    currency: string;
    language: string;
    travel_purpose: string;
    passengers: number;
    prioritize: string;
  };
  data_mode: string;
  currency: string;
  revision: number;
  status: string;
  approved_recovery_id?: string | null;
}

export interface RecoveryCandidate {
  id: string;
  title: string;
  mode: TransportMode;
  service_id: string;
  origin_code: string;
  origin_name: string;
  destination_code: string;
  destination_name: string;
  departure: string;
  arrival: string;
  estimated_cost: number;
  additional_cost: number;
  currency: string;
  transfers: number;
  availability_status: string;
  accessibility_friendly: boolean;
  weather_corridor: string;
  shares_weather_corridor: boolean;
  last_safe_switch: string;
  minutes_to_last_safe_switch: number;
  last_safe_switch_driver: string;
  data_mode: string;
  notes: string;
  dimensions: Record<string, string>;
  feasible: boolean;
  rejection_reasons: string[];
  score: number;
}

export interface Assessment {
  journey_id: string;
  journey_name: string;
  revision: number;
  is_simulation: boolean;
  evaluated_at: string;
  data_mode: string;
  currency: string;
  latency_ms: number;
  what_changed: string;
  connection: {
    status: string;
    best_slack_minutes: number;
    worst_slack_minutes: number;
    earliest_arrival: string;
    latest_arrival: string;
    connecting_departure: string | null;
    transfer_bounds: {
      min_transfer_minutes: number;
      max_transfer_minutes: number;
      safety_buffer_minutes: number;
      assumptions: string[];
    };
    reasons: string[];
    synthetic_scenario_analysis: {
      label: string;
      scenarios_feasible: number;
      scenarios_total: number;
    };
  };
  signal_trust: {
    trust_label: string;
    trust_score: number;
    conflict_detected: boolean;
    conflict_spread_minutes: number;
    missing_source: boolean;
    fresh_source_count: number;
    stale_source_count: number;
    duplicate_count: number;
    out_of_order_count: number;
    effective_platform_or_gate?: string | null;
    effective_status: string;
    evidence: Array<{
      id: string;
      source_id: string;
      source_type: string;
      observed_at: string;
      age_minutes: number;
      stale: boolean;
      eta?: string | null;
      delay_minutes?: number | null;
      platform_or_gate?: string | null;
      status?: string | null;
      data_mode: string;
      raw_text: string;
    }>;
    rejected: Array<{ id: string; reason: string }>;
  };
  waitwise: {
    action: string;
    headline: string;
    reasons: string[];
    flip_conditions: string[];
    urgency: string;
    primary_alternative_id?: string | null;
    primary_alternative_title?: string | null;
    decision_window_minutes?: number | null;
  };
  recovery: {
    feasible: RecoveryCandidate[];
    rejected: RecoveryCandidate[];
    picks: Record<string, string | null>;
    best_candidate: RecoveryCandidate | null;
    feasible_count: number;
    rejected_count: number;
  };
  option_decay: {
    offsets_minutes: number[];
    points: Array<{
      offset_minutes: number;
      label: string;
      at_time: string;
      remaining_count: number;
      expired_count: number;
      cheapest_remaining_cost: number | null;
      extra_cost_if_waiting: number | null;
      best_remaining_title: string | null;
      currency: string;
      deadline_safe: boolean;
    }>;
    base_cheapest_cost: number | null;
    first_cost_jump: { at_offset_minutes: number; extra_cost: number; currency: string } | null;
    summary: string;
  };
  fogshield: {
    primary_corridor: string;
    shared_exposure_warning: boolean;
    correlated_alternatives_count: number;
    label: string;
    matrix: Array<{
      id: string;
      title: string;
      mode: string;
      weather_corridor: string;
      shares_primary_corridor: boolean;
      scenarios_passed: number;
      scenarios_total: number;
      outcomes: Array<{ scenario: string; feasible: boolean; score: number }>;
    }>;
  };
  ripple: {
    nodes: Array<{ id: string; type: string; label: string; scheduled: string; impact: string; margin_minutes?: number; hard_deadline?: boolean }>;
    edges: Array<{ from: string; to: string; relation: string }>;
    commitments: Array<{
      id: string;
      title: string;
      kind: string;
      location: string;
      deadline: string;
      hard_deadline: boolean;
      margin_minutes: number;
      impact: string;
      cost_at_risk: number;
      currency: string;
    }>;
    recovery_comparison: {
      original_final_arrival: string;
      proposed_recovery_arrival?: string | null;
      proposed_title?: string | null;
    };
  };
  plan_ladder: Array<{
    plan: string;
    title: string;
    activation_condition: string;
    status: string;
    estimated_arrival?: string | null;
    estimated_cost?: number | null;
    currency: string;
    expiry?: string | null;
    checklist: string[];
  }>;
  smart_data_requests: Array<{
    id: string;
    priority: string;
    question: string;
    why: string;
    action_route: string;
  }>;
  weather: {
    location?: string;
    status: string;
    source?: string;
    data_mode: string;
    temperature_c?: number | null;
    humidity_pct?: number | null;
    visibility_m?: number | null;
    wind_speed_kmh?: number | null;
    condition?: string;
    exposure_score: number;
    exposure_level: string;
    exposure_drivers?: string[];
    note?: string;
  };
  alerts: Array<{
    dedup_key: string;
    kind: string;
    severity: string;
    title: string;
    message: string;
    what_changed?: string;
    why_it_matters?: string;
    verify?: string;
    decision_window_minutes?: number | null;
  }>;
  regret?: {
    label: string;
    conclusion: string;
    currency: string;
    actions: Array<{
      id: string;
      label: string;
      wait_minutes: number;
      feasible_options: number;
      cheapest_cost: number | null;
      best_option: string | null;
      arrival_range: { earliest: string; latest: string } | null;
      deadline_consequence: string;
      information_uncertainty: string;
      recovery_flexibility: number;
      latest_decision_minutes: number | null;
      first_option_expiry_minutes: number | null;
      currency: string;
      estimated_bound: boolean;
    }>;
    wait_curve: Array<{
      offset_minutes: number;
      feasible_options: number;
      cheapest_cost: number | null;
      extra_cost: number | null;
      best_option: string | null;
      deadline_safe: boolean;
    }>;
  };
  change_watch?: {
    computed_at: string;
    mode: string;
    note: string;
    has_material_change: boolean;
    changes: Array<{
      kind: string;
      severity: string;
      what_changed: string;
      why_it_matters: string;
      verify: string;
      decision_window_minutes?: number | null;
      evidence_timestamps: string[];
    }>;
  };
  rescue_kit?: {
    label: string;
    passenger_tags: string[];
    actions: Array<{
      id: string;
      title: string;
      detail: string;
      link: string | null;
      link_label: string | null;
      applies_when: string;
    }>;
    deadline_warnings: string[];
  };
  strands_agent?: any;
}

export interface Destination {
  id: string;
  name: string;
  country: string;
  city: string;
  region: string;
  lat: number;
  lon: number;
  best_season: string;
  categories: string[];
  budget_tier: string;
  estimated_daily_cost: Record<string, number>;
  description: string;
  image_gradient: string;
  attractions: Array<{ title: string; category: string; duration: number; cost_inr: number; indoor_alt: string }>;
}
