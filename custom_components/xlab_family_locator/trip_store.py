"""Integration-owned trip record storage.

Only detected trips and their recorded route segments are stored. This is not
a continuous GPS history database and does not replace or purge Home Assistant
Recorder history.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import STORAGE_KEY, STORAGE_VERSION
from .trips import TripRecord

_LOGGER = logging.getLogger(__name__)


class TripStore:
    """Persist bounded integration-owned trip records."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass,
            STORAGE_VERSION,
            f"{STORAGE_KEY}.trips.{entry_id}",
        )
        self.trips: list[TripRecord] = []

    async def async_load(self, retention_days: int) -> None:
        data = await self._store.async_load()
        if not isinstance(data, dict):
            return
        loaded: list[TripRecord] = []
        for raw in data.get("trips") or []:
            if not isinstance(raw, dict):
                continue
            try:
                loaded.append(TripRecord.from_dict(raw))
            except (KeyError, TypeError, ValueError):
                _LOGGER.warning("Ignoring invalid stored trip record")
        self.trips = loaded
        self.purge_older_than(retention_days)

    def purge_older_than(self, retention_days: int) -> None:
        cutoff = datetime.now(UTC) - timedelta(days=max(1, retention_days))
        self.trips = [trip for trip in self.trips if trip.last_seen >= cutoff]

    def add_or_replace(self, trip: TripRecord) -> bool:
        """Merge a detected trip, preferring the most complete/latest record."""
        for index, existing in enumerate(self.trips):
            if existing.member_id != trip.member_id:
                continue
            same_start = abs((existing.started_at - trip.started_at).total_seconds()) < 120
            overlaps = (
                trip.started_at <= existing.last_seen and trip.last_seen >= existing.started_at
            )
            if same_start or overlaps:
                if trip.status == "completed" and existing.status != "completed":
                    self.trips[index] = trip
                    return True
                if existing.status == "completed" and trip.status != "completed":
                    return False
                if (
                    trip.recorded_points >= existing.recorded_points
                    or trip.last_seen >= existing.last_seen
                ):
                    self.trips[index] = trip
                    return True
                return False
        self.trips.append(trip)
        return True

    def active_for_member(self, member_id: str) -> TripRecord | None:
        return next(
            (
                trip
                for trip in sorted(self.trips, key=lambda item: item.last_seen, reverse=True)
                if trip.member_id == member_id and trip.status == "active"
            ),
            None,
        )

    def active_trips(self) -> list[TripRecord]:
        return [trip for trip in self.trips if trip.status == "active"]

    def remove_trips(self, trip_ids: set[str]) -> int:
        before = len(self.trips)
        self.trips = [trip for trip in self.trips if trip.id not in trip_ids]
        return before - len(self.trips)

    def remove_member(self, member_id: str) -> int:
        before = len(self.trips)
        self.trips = [trip for trip in self.trips if trip.member_id != member_id]
        return before - len(self.trips)

    def list_for_member(self, member_id: str) -> list[TripRecord]:
        return sorted(
            (trip for trip in self.trips if trip.member_id == member_id),
            key=lambda trip: trip.started_at,
            reverse=True,
        )

    def _as_dict(self) -> dict[str, Any]:
        return {
            "version": STORAGE_VERSION,
            "trips": [trip.to_dict() for trip in self.trips],
        }

    async def async_save(self) -> None:
        await self._store.async_save(self._as_dict())

    def async_delay_save(self) -> None:
        self._store.async_delay_save(self._as_dict, 2.0)

    async def async_remove(self) -> None:
        await self._store.async_remove()
