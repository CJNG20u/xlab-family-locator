"""Trip history orchestration: live samples, Recorder queries and retention."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant

from .companion import resolve_address_entity, resolve_notify_target
from .const import TRIP_QUERY_DEFAULT_LIMIT, TRIP_QUERY_MAX_DAYS, TRIP_QUERY_MAX_LIMIT
from .history import HistoryResult, async_get_history_samples, recorder_is_available
from .models import MemberConfig
from .state import get_location, member_payload, speed_mph_from_tracker, zone_payloads
from .trip_store import TripStore
from .trips import (
    TripRecord,
    TripSample,
    TripSettings,
    detect_trips,
    validate_samples,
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
        self.invalidate_cache()

    def invalidate_cache(self) -> None:
        """Drop authorization- and permission-dependent query results."""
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
        *,
        auth_scope: str = "system",
    ) -> HistoryQuery:
        """Query a bounded range and merge detected trips into the trip store.

        Cached results are isolated by authorization scope so a query result
        produced for one user or permission state is never served to another.
        """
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

        cache_key = (member.id, start.isoformat(), end.isoformat(), auth_scope)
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

    def remove_trips(self, trip_ids: set[str]) -> int:
        removed = self.store.remove_trips(trip_ids)
        if removed:
            self.store.async_delay_save()
            self.invalidate_cache()
        return removed

    def purge_member(self, member_id: str) -> int:
        removed = self.store.remove_member(member_id)
        if removed:
            self.store.async_delay_save()
            self.invalidate_cache()
        return removed

    async def async_member_diagnostics(
        self,
        member: MemberConfig,
        settings: TripSettings,
        stale_after_minutes: int = 15,
    ) -> dict[str, Any]:
        """Return privacy-safe tracking diagnostics for one enrolled device."""
        now = datetime.now(UTC)
        start = now - timedelta(hours=1)
        history = await async_get_history_samples(
            self.hass,
            member,
            start,
            now,
            zones=zone_payloads(self.hass),
            settings=settings,
        )
        validation = validate_samples(history.samples, settings)
        accepted = validation.samples
        intervals = [
            (accepted[index].timestamp - accepted[index - 1].timestamp).total_seconds()
            for index in range(1, len(accepted))
        ]
        tracker_state = self.hass.states.get(member.tracker_entity_id)
        location = get_location(tracker_state)
        speed_available = bool(member.speed_entity_id) or (
            tracker_state is not None and speed_mph_from_tracker(tracker_state) is not None
        )
        activity_available = bool(
            member.activity_entity_id
            and self.hass.states.get(member.activity_entity_id) is not None
        )
        address_entity = resolve_address_entity(self.hass, member)
        address_available = bool(
            address_entity and self.hass.states.get(address_entity) is not None
        )
        notify_target = resolve_notify_target(self.hass, member)
        capabilities = [
            {"key": "gps", "label": "GPS location", "available": location is not None},
            {
                "key": "accuracy",
                "label": "GPS accuracy",
                "available": location is not None and location.get("accuracyMeters") is not None,
            },
            {
                "key": "battery",
                "label": "Battery percentage",
                "available": bool(member.battery_entity_id)
                and self.hass.states.get(member.battery_entity_id) is not None,
            },
            {
                "key": "charging",
                "label": "Charging state",
                "available": bool(member.charging_entity_id)
                and self.hass.states.get(member.charging_entity_id) is not None,
            },
            {
                "key": "activity",
                "label": "Activity classification",
                "available": activity_available,
            },
            {
                "key": "speed",
                "label": "Movement speed",
                "available": speed_available,
            },
            {
                "key": "heading",
                "label": "Direction of travel",
                "available": location is not None and location.get("heading") is not None,
            },
            {
                "key": "address",
                "label": "Geocoded location",
                "available": address_available,
            },
            {
                "key": "notifications",
                "label": "Companion notifications",
                "available": notify_target is not None,
            },
        ]
        missing = [item["label"] for item in capabilities if not item["available"]]
        platform = member.platform
        recommended: list[str] = []
        if platform == "android":
            recommended.extend(
                [
                    "Enable high-accuracy location for the Companion app.",
                    "Allow background location access.",
                    "Exclude the Companion app from aggressive battery optimisation.",
                ]
            )
        elif platform == "ios":
            recommended.extend(
                [
                    "Allow Always location access for the Companion app.",
                    "Enable Background App Refresh and Motion & Fitness.",
                    "Expect iOS to throttle background updates; do not require constant tracking.",
                ]
            )
        if notify_target is None:
            recommended.append(
                "Enable notifications in the Companion app and reload Home Assistant so the notify target is registered."
            )
        if not activity_available:
            recommended.append("Enable the Companion activity sensor for movement classification.")
        if not address_available:
            recommended.append(
                "Enable the Companion Geocoded Location sensor for readable addresses."
            )
        rejection_reasons = dict(validation.rejected)
        return {
            "memberId": member.id,
            "recorderAvailable": history.recorder_available,
            "lastGpsUpdateIso": history.samples[-1].timestamp.isoformat()
            if history.samples
            else None,
            "accuracyMeters": None if location is None else location["accuracyMeters"],
            "gpsUpdatesLastHour": len(accepted),
            "rawGpsUpdatesLastHour": validation.raw_count,
            "averageIntervalSeconds": round(sum(intervals) / len(intervals), 1)
            if intervals
            else None,
            "nativeSpeedAvailable": speed_available,
            "activityAvailable": activity_available,
            "geocodedLocationAvailable": address_available,
            "platform": member.platform,
            "deviceModel": member.device_model,
            "trackerEntityId": member.tracker_entity_id,
            "notificationAvailable": notify_target is not None,
            "notificationTargetReason": None
            if notify_target is not None
            else "No available official Companion notify target. Open the Companion app, enable notifications, and reload Home Assistant.",
            "locationSource": "speed_sensor" if member.speed_entity_id else "device_tracker",
            "directionDegrees": None if location is None else location.get("heading"),
            "freshness": payload.get("signalQuality")
            if (
                payload := member_payload(
                    self.hass,
                    member,
                    zones=zone_payloads(self.hass),
                    stale_after_minutes=stale_after_minutes,
                    now=now,
                )
            )
            else None,
            "capabilities": capabilities,
            "missingCapabilities": missing,
            "recommendedSettings": recommended,
            "acceptedSamples": len(accepted),
            "rejectedSamples": validation.rejected_count,
            "rejectionReasons": rejection_reasons,
            "message": history.message,
        }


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
            "totalDistanceMiles": round(
                sum(trip.distance_miles for trip in self.trips if trip.distance_available),
                2,
            ),
            "totalDistanceAvailable": any(trip.distance_available for trip in self.trips),
            "totalRecordedDistanceMiles": round(
                sum(trip.recorded_distance_miles for trip in self.trips if trip.distance_available),
                2,
            ),
            "totalEstimatedDistanceMiles": round(
                sum(
                    max(0.0, trip.distance_miles - trip.recorded_distance_miles)
                    for trip in self.trips
                    if trip.distance_available and trip.distance_estimated
                ),
                2,
            ),
            "totalDistancePartial": any(not trip.distance_available for trip in self.trips),
            "distanceUnavailableTripCount": sum(
                1 for trip in self.trips if not trip.distance_available
            ),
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
