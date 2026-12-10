"""Bounded historical GPS retrieval through supported Recorder APIs."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.components.recorder import history
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers.recorder import get_instance

from .companion import resolve_address_entity
from .const import TRIP_QUERY_MAX_SAMPLES
from .models import MemberConfig
from .state import (
    find_zone,
    get_location,
    speed_mph_from_sensor,
    speed_mph_from_tracker,
    structured_address,
)
from .trips import TripSample, TripSettings

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class HistoryResult:
    """Historical samples plus an honest availability report."""

    samples: list[TripSample] = field(default_factory=list)
    recorder_available: bool = True
    message: str | None = None
    truncated: bool = False
    address_available: bool = False


def recorder_is_available(hass: HomeAssistant) -> bool:
    """Return whether the Recorder integration is loaded."""
    if "recorder" not in hass.config.components:
        return False
    try:
        get_instance(hass)
    except (AttributeError, KeyError, RuntimeError):
        return False
    return True


async def async_get_history_samples(
    hass: HomeAssistant,
    member: MemberConfig,
    start: datetime,
    end: datetime,
    *,
    zones: list[dict[str, Any]],
    settings: TripSettings,
    address_entity_id: str | None = None,
) -> HistoryResult:
    """Fetch bounded tracker history and build trip samples.

    Only supported Recorder history APIs are used. No SQL is executed by the
    integration and no duplicate continuous GPS database is created.
    """
    if not recorder_is_available(hass):
        return HistoryResult(
            recorder_available=False,
            message=(
                "Home Assistant Recorder is not available. Trip history cannot be "
                "read from Recorder right now."
            ),
        )

    start = _as_utc(start)
    end = _as_utc(end)
    if end <= start:
        return HistoryResult(message="The requested history range is empty.")

    try:
        tracker_states = await _query_states(hass, member.tracker_entity_id, start, end)
    except Exception:
        _LOGGER.warning("Recorder trip history query failed for a mapped tracker")
        return HistoryResult(
            recorder_available=False,
            message="Recorder could not read historical tracker data.",
        )

    activity_states = await _safe_query(hass, member.activity_entity_id, start, end)
    speed_states = await _safe_query(hass, member.speed_entity_id, start, end)
    address_entity_id = address_entity_id or resolve_address_entity(hass, member)
    address_states = await _safe_query(hass, address_entity_id, start, end)

    tracker_points = [
        (state, location)
        for state in tracker_states
        if (location := get_location(state)) is not None
    ]
    if not tracker_points:
        return HistoryResult(
            message=(
                "No historical GPS was found. The tracker may be excluded from "
                "Recorder, its history may have been purged, or it may not have "
                "reported during this range."
            ),
            address_available=bool(address_states),
        )

    samples: list[TripSample] = []
    for state, location in tracker_points:
        timestamp = _as_utc(state.last_updated)
        activity = _last_state_value(activity_states, timestamp, timedelta(minutes=30))
        speed_sensor = _last_state(speed_states, timestamp, timedelta(minutes=15))
        speed_mph = speed_mph_from_sensor(speed_sensor) if speed_sensor else None
        speed_source = "speed_sensor" if speed_mph is not None else None
        if speed_mph is None:
            speed_mph = speed_mph_from_tracker(state)
            if speed_mph is not None:
                speed_source = "device_tracker"
        address_state = _last_state(address_states, timestamp, timedelta(hours=24))
        address = _historical_address(address_state, location)
        zone = find_zone(float(location["lat"]), float(location["lng"]), zones)
        samples.append(
            TripSample(
                timestamp=timestamp,
                lat=float(location["lat"]),
                lng=float(location["lng"]),
                accuracy_m=location.get("accuracyMeters"),
                speed_mph=speed_mph,
                speed_source=speed_source,
                activity=activity,
                zone_id=None if zone is None else zone["id"],
                zone_name=None if zone is None else zone["name"],
                address_label=None if address is None else address.get("label"),
                address_street=None if address is None else address.get("street"),
            )
        )

    return HistoryResult(
        samples=samples,
        recorder_available=True,
        truncated=len(tracker_states) >= TRIP_QUERY_MAX_SAMPLES,
        address_available=bool(address_states),
        message=(
            "History was truncated to the maximum supported sample count."
            if len(tracker_states) >= TRIP_QUERY_MAX_SAMPLES
            else None
        ),
    )


async def _query_states(
    hass: HomeAssistant,
    entity_id: str,
    start: datetime,
    end: datetime,
) -> list[State]:
    instance = get_instance(hass)
    result = await instance.async_add_executor_job(
        history.state_changes_during_period,
        hass,
        start,
        end,
        entity_id,
        False,
        False,
        TRIP_QUERY_MAX_SAMPLES,
        True,
    )
    return list(result.get(entity_id, []))


async def _safe_query(
    hass: HomeAssistant,
    entity_id: str | None,
    start: datetime,
    end: datetime,
) -> list[State]:
    if not entity_id:
        return []
    try:
        return await _query_states(hass, entity_id, start, end)
    except Exception:
        return []


def _last_state(states: list[State], timestamp: datetime, tolerance: timedelta) -> State | None:
    selected: State | None = None
    for state in states:
        state_time = _as_utc(state.last_updated)
        if state_time > timestamp:
            break
        selected = state
    if selected is None:
        return None
    if timestamp - _as_utc(selected.last_updated) > tolerance:
        return None
    return selected


def _last_state_value(states: list[State], timestamp: datetime, tolerance: timedelta) -> str | None:
    state = _last_state(states, timestamp, tolerance)
    if state is None or state.state in ("unavailable", "unknown"):
        return None
    return state.state


def _historical_address(state: State | None, location: dict[str, Any]) -> dict[str, Any] | None:
    if state is None:
        return None
    parsed = structured_address(state)
    if parsed["status"] != "available" or not parsed["label"]:
        return None
    address_location = parsed.get("_location")
    if address_location is not None:
        distance = _haversine_meters(
            address_location[0],
            address_location[1],
            float(location["lat"]),
            float(location["lng"]),
        )
        if distance > max(500.0, float(location.get("accuracyMeters") or 0) * 3):
            return None
    return parsed


def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    import math

    radius = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def default_history_start(member: MemberConfig) -> datetime:
    """Return the earliest history date allowed for a participant."""
    try:
        enrolled = datetime.fromisoformat(member.created_at)
    except ValueError:
        return datetime.now(UTC) - timedelta(days=1)
    return _as_utc(enrolled)
