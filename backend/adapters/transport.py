"""Extensible transport data provider interface.

Do not scrape restricted railway or airline portals. Attach authorized API
adapters implementing TransportDataAdapter when credentials are provisioned.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from backend.schemas.models import DataMode, Journey


class TransportDataAdapter(ABC):
    @abstractmethod
    def get_provider_name(self) -> str:
        """Human-readable adapter identifier."""

    @abstractmethod
    def get_service_status(self, service_id: str, travel_date: Optional[str] = None) -> dict[str, Any]:
        """Return normalized service status without inventing unverified facts."""


class SyntheticTransportAdapter(TransportDataAdapter):
    """Deterministic local adapter backed by active journey state."""

    def __init__(self, journey: Optional[Journey] = None) -> None:
        self.journey = journey

    def get_provider_name(self) -> str:
        return "SyntheticDemoAdapter"

    def get_service_status(self, service_id: str, travel_date: Optional[str] = None) -> dict[str, Any]:
        if self.journey:
            for leg in self.journey.legs:
                if leg.service_id.upper() == service_id.upper():
                    return {
                        "service_id": leg.service_id,
                        "mode": leg.mode.value,
                        "status": leg.source_status,
                        "scheduled_departure": leg.scheduled_departure.isoformat(),
                        "scheduled_arrival": leg.scheduled_arrival.isoformat(),
                        "platform_or_gate": leg.platform_or_gate_dest,
                        "data_mode": DataMode.SIMULATED.value,
                        "provider": self.get_provider_name(),
                    }
        return {
            "service_id": service_id,
            "status": "UNKNOWN",
            "data_mode": DataMode.SIMULATED.value,
            "provider": self.get_provider_name(),
            "note": "No live authorized transport API configured.",
        }
