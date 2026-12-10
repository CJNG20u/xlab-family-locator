"""Bounded historical GPS retrieval through supported Recorder APIs."""

from __future__ import annotations

import logging
from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.components.recorder import history
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers.recorder import get_instance

from .companion import resolve_address_entity
from .const import TRIP_HISTORY_CHUNK_DAYS, TRIP_QUERY_MAX_SAMPLES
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
    raw_tracker_states: int = 0
    missing_location_states: int = 0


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
        tracker_states, truncated = await _query_states(hass, member.tracker_entity_id, start, end)
    except Exception:
        _LOGGER.warning("Recorder trip history query failed for a mapped tracker")
        return HistoryResult(
            recorder_available=False,
            message="Recorder could not read historical tracker data.",
        )

    activity_states, _ = await _safe_query(hass, member.activity_entity_id, start, end)
    speed_states, _ = await _safe_query(hass, member.speed_entity_id, start, end)
    address_entity_id = address_entity_id or resolve_address_entity(hass, member)
    address_states, _ = await _safe_query(hass, address_entity_id, start, end)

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
            raw_tracker_states=len(tracker_states),
            missing_location_states=len(tracker_states),
        )

    samples: list[TripSample] = []
    for state, location in tracker_points:
        timestamp = _as_utc(state.last_updated)
        activity_state = _nearest_state(activity_states, timestamp, timedelta(minutes=30))
        activity, activity_confidence, activity_age = _activity_details(activity_state, timestamp)
        speed_sensor = _nearest_state(speed_states, timestamp, timedelta(minutes=5))
        speed_mph = speed_mph_from_sensor(speed_sensor) if speed_sensor else None
        speed_source = "speed_sensor" if speed_mph is not None else None
        if speed_mph is None:
            speed_mph = speed_mph_from_tracker(state)
            if speed_mph is not None:
                speed_source = "device_tracker"
        address_state = _nearest_state(address_states, timestamp, timedelta(hours=2))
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
                activity_confidence=activity_confidence,
                activity_age_seconds=activity_age,
                zone_id=None if zone is None else zone["id"],
                zone_name=None if zone is None else zone["name"],
                address_label=None if address is None else address.get("label"),
                address_street=None if address is None else address.get("street"),
            )
        )

    return HistoryResult(
        samples=samples,
        recorder_available=True,
        truncated=truncated,
        address_available=bool(address_states),
        raw_tracker_states=len(tracker_states),
        missing_location_states=len(tracker_states) - len(tracker_points),
        message=(
            "History was truncated to the maximum supported sample count." if truncated else None
        ),
    )


async def _query_states(
    hass: HomeAssistant,
    entity_id: str,
    start: datetime,
    end: datetime,
) -> tuple[list[State], bool]:
    """Read all state updates, including attribute-only GPS changes.

    ``state_changes_during_period`` intentionally filters out rows where only
    attributes changed. Companion device trackers often keep the same
    home/not_home state while their latitude/longitude attributes move, so that
    API loses most GPS updates. ``get_significant_states`` with
    ``significant_changes_only=False`` is the supported all-state API.
    """
    instance = get_instance(hass)
    states: list[State] = []
    truncated = False
    chunk_end = end
    while chunk_end > start:
        chunk_start = max(start, chunk_end - timedelta(days=TRIP_HISTORY_CHUNK_DAYS))
        result = await instance.async_add_executor_job(
            history.get_significant_states,
            hass,
            chunk_start,
            chunk_end,
            [entity_id],
            None,
            True,
            False,
            False,
            False,
            False,
        )
        states.extend(result.get(entity_id, []))
        if len(states) >= TRIP_QUERY_MAX_SAMPLES:
            truncated = True
            break
        chunk_end = chunk_start
    states.sort(key=lambda state: _as_utc(state.last_updated))
    if len(states) > TRIP_QUERY_MAX_SAMPLES:
        states = states[-TRIP_QUERY_MAX_SAMPLES:]
        truncated = True
    return states, truncated


async def _safe_query(
    hass: HomeAssistant,
    entity_id: str | None,
    start: datetime,
    end: datetime,
) -> tuple[list[State], bool]:
    if not entity_id:
        return [], False
    try:
        return await _query_states(hass, entity_id, start, end)
    except Exception:
        return [], False


def _nearest_state(states: list[State], timestamp: datetime, tolerance: timedelta) -> State | None:
    """Return the closest historical state in either direction.

    State lists are sorted ascending by the Recorder query. Binary search keeps
    history assembly efficient for large sample counts.
    """
    if not states:
        return None
    index = bisect_left(states, timestamp, key=lambda state: _as_utc(state.last_updated))
    candidates = states[max(0, index - 1) : index + 1]
    best = min(
        candidates,
        key=lambda state: abs((_as_utc(state.last_updated) - timestamp).total_seconds()),
    )
    if abs((_as_utc(best.last_updated) - timestamp).total_seconds()) > tolerance.total_seconds():
        return None
    return best


def _nearest_state_value(
    states: list[State], timestamp: datetime, tolerance: timedelta
) -> str | None:
    state = _nearest_state(states, timestamp, tolerance)
    if state is None or state.state in ("unavailable", "unknown"):
        return None
    return state.state


def _activity_details(
    state: State | None, timestamp: datetime
) -> tuple[str | None, float | None, float | None]:
    """Return activity value, optional confidence and age in seconds."""
    if state is None or state.state in ("unavailable", "unknown"):
        return None, None, None
    age = abs((_as_utc(state.last_updated) - timestamp).total_seconds())
    confidence: float | None = None
    raw_confidence = state.attributes.get("confidence") or state.attributes.get(
        "activity_confidence"
    )
    if raw_confidence is not None:
        normalized = str(raw_confidence).strip().lower()
        if normalized in ("high", "100"):
            confidence = 1.0
        elif normalized in ("medium", "med", "50"):
            confidence = 0.7
        elif normalized in ("low", "0"):
            confidence = 0.4
        else:
            try:
                number = float(normalized)
                confidence = number / 100 if number > 1 else number
            except ValueError:
                confidence = None
    return state.state, confidence, age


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
