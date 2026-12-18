"""Canonical Pydantic schemas for YatraIQ 5.0."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class TransportMode(str, Enum):
    TRAIN = "train"
    FLIGHT = "flight"
    BUS = "bus"
    CAR = "car"
    TAXI = "taxi"
    WALK = "walk"


class DataMode(str, Enum):
    LIVE = "LIVE"
    USER_ENTERED = "USER_ENTERED"
    PASSENGER_OBSERVED = "PASSENGER_OBSERVED"
    ESTIMATED = "ESTIMATED"
    SIMULATED = "SIMULATED"
    CACHED = "CACHED"


class FeasibilityStatus(str, Enum):
    FEASIBLE = "FEASIBLE_UNDER_STATED_BOUNDS"
    UNCERTAIN = "UNCERTAIN"
    INFEASIBLE = "INFEASIBLE"
    UNKNOWN = "UNKNOWN"


class RecommendationAction(str, Enum):
    CONTINUE = "CONTINUE_ORIGINAL_JOURNEY"
    WAIT_RECHECK = "WAIT_AND_RECHECK"
    VERIFY_CONNECTION = "VERIFY_CONNECTING_SERVICE"
    VERIFY_ALTERNATIVE = "VERIFY_ALTERNATIVE"
    CONSIDER_SWITCH = "CONSIDER_SWITCHING"
    SEEK_ASSISTANCE = "SEEK_PASSENGER_ASSISTANCE"


class TravelPurpose(str, Enum):
    VACATION = "vacation"
    BUSINESS = "business"
    FAMILY = "family"
    EXAM = "examination"
    INTERVIEW = "interview"
    RELIGIOUS = "religious_tourism"
    ADVENTURE = "adventure"
    HONEYMOON = "honeymoon"
    MEDICAL = "medical_appointment"
    FLEXIBLE = "flexible"


class AccessibilityProfile(BaseModel):
    step_free_required: bool = False
    limited_mobility: bool = False
    heavy_luggage: bool = False
    traveling_with_children: bool = False
    extra_transfer_minutes: int = Field(default=0, ge=0, le=120)
    notes: str = ""


class LocationPoint(BaseModel):
    name: str
    code: str
    city: str
    country: str = "IN"
    lat: Optional[float] = None
    lon: Optional[float] = None
    timezone: str = "Asia/Kolkata"
    terminal_or_platform: Optional[str] = None


class JourneyLeg(BaseModel):
    id: str
    sequence: int
    mode: TransportMode
    service_id: str
    service_name: str = ""
    origin: LocationPoint
    destination: LocationPoint
    scheduled_departure: datetime
    scheduled_arrival: datetime
    updated_departure: Optional[datetime] = None
    earliest_arrival: Optional[datetime] = None
    latest_arrival: Optional[datetime] = None
    platform_or_gate_origin: Optional[str] = None
    platform_or_gate_dest: Optional[str] = None
    ticket_readiness: str = "CONFIRMED"  # CONFIRMED, WAITLIST, UNBOOKED, UNKNOWN
    source_status: str = "ON_TIME"  # ON_TIME, DELAYED, CANCELLED, UNVERIFIED
    data_mode: DataMode = DataMode.SIMULATED
    estimated_cost: float = 0.0
    currency: str = "INR"
    weather_corridor: str = "default"
    weather_exposure_score: float = Field(default=0.0, ge=0.0, le=100.0)
    transfer_requires_security: bool = False
    transfer_requires_baggage: bool = False
    transfer_requires_immigration: bool = False
    inter_station_transfer_min: int = 0
    accessibility_friendly: bool = True
    boarding_cutoff_minutes: int = 10
    status_note: str = ""


class DownstreamCommitment(BaseModel):
    id: str
    title: str
    kind: str  # hotel_checkin, flight, exam, interview, pickup, tour, meeting, event
    location: str
    deadline: datetime
    hard_deadline: bool = True
    flexibility_minutes: int = 0
    depends_on_leg_id: Optional[str] = None
    cost_at_risk: float = 0.0
    currency: str = "INR"
    notes: str = ""


class RecoveryCandidate(BaseModel):
    id: str
    title: str
    mode: TransportMode
    service_id: str
    origin_code: str
    origin_name: str
    destination_code: str
    destination_name: str
    departure: datetime
    arrival: datetime
    booking_cutoff: Optional[datetime] = None
    estimated_cost: float
    additional_cost: float = 0.0
    currency: str = "INR"
    transfers: int = 0
    availability_status: str = "UNKNOWN"  # AVAILABLE_SIMULATED, LIMITED, UNKNOWN, SOLD_OUT
    status: str = "OPERATING"  # OPERATING, DELAYED, CANCELLED, UNVERIFIED
    accessibility_friendly: bool = True
    weather_corridor: str = "default"
    requires_platform_change: bool = False
    inter_station_transfer_min: int = 0
    data_mode: DataMode = DataMode.SIMULATED
    notes: str = ""
    seats_remaining_hint: Optional[int] = None


class Observation(BaseModel):
    id: str
    journey_id: str
    leg_id: Optional[str] = None
    service_id: str
    source_id: str
    source_type: str = "SYSTEM_FEED"  # OFFICIAL_FEED, PASSENGER_OCR, PASSENGER_MANUAL, VOICE, WEATHER
    observed_at: datetime
    received_at: datetime
    estimated_arrival: Optional[datetime] = None
    updated_departure: Optional[datetime] = None
    delay_minutes: Optional[int] = None
    platform_or_gate: Optional[str] = None
    station_or_airport_code: Optional[str] = None
    service_date: Optional[str] = None
    status: Optional[str] = None  # ON_TIME, DELAYED, CANCELLED
    raw_text: str = ""
    confirmed_by_user: bool = True
    data_mode: DataMode = DataMode.PASSENGER_OBSERVED
    valid: bool = True
    validation_note: str = ""


class ObservationInput(BaseModel):
    leg_id: Optional[str] = None
    service_id: str
    source_id: str = "manual-entry"
    source_type: str = "PASSENGER_MANUAL"
    observed_at: Optional[datetime] = None
    estimated_arrival: Optional[datetime] = None
    updated_departure: Optional[datetime] = None
    delay_minutes: Optional[int] = None
    platform_or_gate: Optional[str] = None
    station_or_airport_code: Optional[str] = None
    service_date: Optional[str] = None
    status: Optional[str] = None
    raw_text: str = ""
    confirmed_by_user: bool = False
    data_mode: DataMode = DataMode.USER_ENTERED


class PassengerPreferences(BaseModel):
    budget_limit: float = 10000.0
    currency: str = "INR"
    language: str = "en"
    travel_purpose: TravelPurpose = TravelPurpose.BUSINESS
    passengers: int = Field(default=1, ge=1, le=12)
    prioritize: str = "balanced"  # fastest, cheapest, fewest_transfers, balanced
    accessibility: AccessibilityProfile = Field(default_factory=AccessibilityProfile)
    allow_mode_switch: bool = True
    max_transfers: int = 2
    safety_buffer_minutes: int = Field(default=10, ge=0, le=90)
    immigration_allowance_minutes: int = Field(default=45, ge=0, le=240)
    security_allowance_minutes: int = Field(default=30, ge=0, le=180)
    baggage_allowance_minutes: int = Field(default=25, ge=0, le=120)


class Journey(BaseModel):
    id: str
    name: str
    description: str = ""
    demo_key: Optional[str] = None
    reference_now: datetime
    legs: list[JourneyLeg]
    commitments: list[DownstreamCommitment] = Field(default_factory=list)
    alternatives: list[RecoveryCandidate] = Field(default_factory=list)
    preferences: PassengerPreferences = Field(default_factory=PassengerPreferences)
    data_mode: DataMode = DataMode.SIMULATED
    currency: str = "INR"
    revision: int = 1
    status: str = "ACTIVE"  # ACTIVE, RECOVERED, COMPLETED, ARCHIVED
    approved_recovery_id: Optional[str] = None
    approved_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class SimulationRequest(BaseModel):
    first_leg_delay_minutes: int = Field(default=0, ge=-60, le=480)
    connecting_leg_delay_minutes: int = Field(default=0, ge=-60, le=480)
    extra_transfer_minutes: int = Field(default=0, ge=0, le=180)
    platform_or_gate_changed: bool = False
    wait_minutes: int = Field(default=0, ge=0, le=120)
    weather_severity_delta: float = Field(default=0.0, ge=-50.0, le=100.0)
    budget_limit: Optional[float] = None
    deadline_shift_minutes: int = Field(default=0, ge=-180, le=360)
    mark_cheapest_sold_out: bool = False
    limited_mobility: Optional[bool] = None


class ApprovalRequest(BaseModel):
    candidate_id: str
    expected_revision: int
    acknowledge_unverified_booking: bool = False
    notes: str = ""


class ChatRequest(BaseModel):
    message: str
    journey_id: Optional[str] = None
    language: str = "en"
    voice_mode: bool = False
    session_id: Optional[str] = None
    history: list[dict[str, str]] = Field(default_factory=list)


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    language: str = "en"
    speaker: Optional[str] = None


class ItineraryRequest(BaseModel):
    origin: str
    destination: str
    start_date: str
    days: int = Field(default=3, ge=1, le=14)
    budget: float = Field(default=25000.0, ge=1000.0)
    currency: str = "INR"
    passengers: int = Field(default=2, ge=1, le=12)
    preferred_transport: str = "train"
    travel_purpose: str = "vacation"
    interests: list[str] = Field(default_factory=list)
    language: str = "en"
    step_free_required: bool = False
    notes: str = ""


class ItineraryActivity(BaseModel):
    day: int
    slot: str  # Morning, Afternoon, Evening
    title: str
    category: str
    duration_hours: float
    estimated_cost: float
    indoor_alternative: str
    travel_note: str
    lat: Optional[float] = None
    lon: Optional[float] = None
    data_mode: DataMode = DataMode.ESTIMATED


class ProfileUpdate(BaseModel):
    display_name: Optional[str] = None
    preferred_language: Optional[str] = None
    preferred_currency: Optional[str] = None
    default_budget: Optional[float] = None
    step_free_required: Optional[bool] = None
    limited_mobility: Optional[bool] = None
    heavy_luggage: Optional[bool] = None
    traveling_with_children: Optional[bool] = None


class ShareLinkRequest(BaseModel):
    journey_id: str
    expires_hours: int = Field(default=12, ge=1, le=72)
    consent_confirmed: bool = False
