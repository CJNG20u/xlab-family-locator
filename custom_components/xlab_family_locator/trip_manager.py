"""Trip history orchestration: live samples, Recorder queries and retention."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant

from .const import TRIP_QUERY_DEFAULT_LIMIT, TRIP_QUERY_MAX_DAYS, TRIP_QUERY_MAX_LIMIT
from .history import HistoryResult, async_get_history_samples, recorder_is_available
from .models import MemberConfig
from .state import zone_payloads
from .trip_store import TripStore
from .trips import (
    TripRecord,
    TripSample,
    TripSettings,
    detect_trips,
)

_LIVE_WINDOW_HOURS = 6
_LIVE_SAMPLE_LIMIT = 600
_CACHE_TTL_SECONDS = 60


class TripManager:
    """Own trip records and bounded history queries."""

    def __init__(self, hass: HomeAssistant, store: TripStore) -> None:
        self.hass = hass
        self.store = store
        self._live_samples: dict[str, list[TripSample]] = {}
        self._cache: dict[tuple[str, str, str], tuple[float, HistoryQuery]] = {}

    async def async_load(self, settings: TripSettings) -> None:
        await self.store.async_load(settings.retention_days)

    async def async_save(self) -> None:
        await self.store.async_save()

    async def async_remove(self) -> None:
        await self.store.async_remove()

    def apply_settings(self, settings: TripSettings) -> None:
        self.store.purge_older_than(settings.retention_days)
        self.store.async_delay_save()
        self._cache.clear()

    def snapshot_payload(self) -> list[dict[str, Any]]:
        """Return active trips only, for live driving/overview."""
        seen: set[str] = set()
        payload: list[dict[str, Any]] = []
        for trip in sorted(
            self.store.active_trips(), key=lambda item: item.last_seen, reverse=True
        ):
            if trip.member_id in seen:
                continue
            seen.add(trip.member_id)
            payload.append(trip.to_payload())
        return payload

    def active_trip_ids(self) -> dict[str, str]:
        result: dict[str, str] = {}
        for trip in self.store.active_trips():
            if trip.member_id not in result:
                result[trip.member_id] = trip.id
        return result

    def active_trip(self, member_id: str) -> TripRecord | None:
        return self.store.active_for_member(member_id)

    def record_live_sample(
        self, member_id: str, sample: TripSample, settings: TripSettings
    ) -> bool:
        """Append one live sample and persist newly detected trips."""
        cutoff = sample.timestamp - timedelta(hours=_LIVE_WINDOW_HOURS)
        buffer = [
            item for item in self._live_samples.get(member_id, []) if item.timestamp >= cutoff
        ]
        buffer.append(sample)
        self._live_samples[member_id] = buffer[-_LIVE_SAMPLE_LIMIT:]
        detected = detect_trips(
            member_id,
            self._live_samples[member_id],
            settings,
            now=sample.timestamp,
        )
        changed = False
        for trip in detected:
            if self.store.add_or_replace(trip):
                changed = True
        if detected:
            active = max(
                (trip for trip in detected if trip.status == "active"),
                key=lambda item: item.last_seen,
                default=None,
            )
            if active is not None:
                for existing in list(self.store.trips):
                    if (
                        existing.member_id == member_id
                        and existing.status == "active"
                        and existing.id != active.id
                        and existing.last_seen < active.started_at
                    ):
                        self.store.trips.remove(existing)
                        changed = True
        if changed:
            self.store.async_delay_save()
            self._cache.clear()
        return changed

    async def async_query_member(
        self,
        member: MemberConfig,
        start: datetime,
        end: datetime,
        settings: TripSettings,
    ) -> HistoryQuery:
        """Query a bounded range and merge detected trips into the trip store."""
        now = datetime.now(UTC)
        retention_start = now - timedelta(days=settings.retention_days)
        try:
            enrolled_start = datetime.fromisoformat(member.created_at)
            if enrolled_start.tzinfo is None:
                enrolled_start = enrolled_start.replace(tzinfo=UTC)
        except ValueError:
            enrolled_start = retention_start
        earliest = max(retention_start, enrolled_start)
        start = max(_as_utc(start), earliest)
        end = min(_as_utc(end), now)
        if end - start > timedelta(days=TRIP_QUERY_MAX_DAYS):
            start = end - timedelta(days=TRIP_QUERY_MAX_DAYS)
        if end <= start:
            return HistoryQuery(
                trips=[],
                recorder_available=recorder_is_available(self.hass),
                message="The requested history range is before this member's enrollment.",
            )

        cache_key = (member.id, start.isoformat(), end.isoformat())
        cached = self._cache.get(cache_key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL_SECONDS:
            return cached[1]

        history: HistoryResult = await async_get_history_samples(
            self.hass,
            member,
            start,
            end,
            zones=zone_payloads(self.hass),
            settings=settings,
        )
        changed = False
        if history.samples:
            for trip in detect_trips(member.id, history.samples, settings, now=now):
                if self.store.add_or_replace(trip):
                    changed = True
            self.store.purge_older_than(settings.retention_days)
            if changed:
                self.store.async_delay_save()
                self._cache.clear()

        trips = [
            trip
            for trip in self.store.list_for_member(member.id)
            if trip.started_at <= end and trip.last_seen >= start
        ]
        message = history.message
        if not message and history.samples and not trips:
            message = "No trips matched the configured thresholds in this range."
        result = HistoryQuery(
            trips=trips,
            recorder_available=history.recorder_available,
            message=message,
            truncated=history.truncated,
            address_available=history.address_available,
            source="recorder" if history.recorder_available else "integration_store",
        )
        self._cache[cache_key] = (time.monotonic(), result)
        return result

    async def async_recover_recent(
        self, members: list[MemberConfig], settings: TripSettings
    ) -> None:
        """Recover recent/ongoing trips after reload, bounded to six hours."""
        if not recorder_is_available(self.hass):
            return
        now = datetime.now(UTC)
        start = now - timedelta(hours=_LIVE_WINDOW_HOURS)
        for member in members:
            try:
                await self.async_query_member(member, start, now, settings)
            except Exception:
                continue

    def purge_member(self, member_id: str) -> int:
        removed = self.store.remove_member(member_id)
        if removed:
            self.store.async_delay_save()
            self._cache.clear()
        return removed


class HistoryQuery:
    """Result of one member history query."""

    def __init__(
        self,
        trips: list[TripRecord],
        *,
        recorder_available: bool,
        message: str | None = None,
        truncated: bool = False,
        address_available: bool = False,
        source: str = "recorder",
    ) -> None:
        self.trips = trips
        self.recorder_available = recorder_available
        self.message = message
        self.truncated = truncated
        self.address_available = address_available
        self.source = source

    def paginate(self, offset: int, limit: int) -> list[TripRecord]:
        offset = max(0, offset)
        limit = min(max(1, limit), TRIP_QUERY_MAX_LIMIT)
        return self.trips[offset : offset + limit]

    def payload(self, offset: int = 0, limit: int = TRIP_QUERY_DEFAULT_LIMIT) -> dict[str, Any]:
        page = self.paginate(offset, limit)
        return {
            "trips": [trip.to_payload() for trip in page],
            "total": len(self.trips),
            "totalDistanceMiles": round(sum(trip.distance_miles for trip in self.trips), 2),
            "totalDurationMinutes": round(sum(trip.duration_minutes for trip in self.trips), 1),
            "offset": max(0, offset),
            "limit": min(max(1, limit), TRIP_QUERY_MAX_LIMIT),
            "recorderAvailable": self.recorder_available,
            "message": self.message,
            "truncated": self.truncated,
            "addressAvailable": self.address_available,
            "source": self.source,
        }


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
