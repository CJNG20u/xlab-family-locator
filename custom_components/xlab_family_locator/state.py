"""Build privacy-preserving snapshots from Home Assistant state.

This module intentionally contains no logging of coordinates and never
persists live telemetry. It only derives a view from the current state
machine each time a subscriber asks for it.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN, UnitOfLength
from homeassistant.core import HomeAssistant, State

from .const import (
    CAPABILITIES,
    CONF_ALLOW_NON_ADMIN_VIEWERS,
    CONF_EXTERNAL_TILES_CONSENT,
    CONF_MAP_ATTRIBUTION,
    CONF_MAP_SOURCE,
    CONF_MAP_TILE_URL,
    CONF_STALE_AFTER_MINUTES,
    DEFAULT_ALLOW_NON_ADMIN_VIEWERS,
    DEFAULT_EXTERNAL_TILES_CONSENT,
    DEFAULT_MAP_ATTRIBUTION,
    DEFAULT_MAP_SOURCE,
    DEFAULT_MAP_TILE_URL,
    DEFAULT_STALE_AFTER_MINUTES,
    DEFAULT_UNIT_SYSTEM,
    DOMAIN,
    LEGACY_MAP_SOURCE_CARTO,
    MAP_SOURCE_AMOLED,
    MAP_SOURCE_OPENFREEMAP_DARK,
    OPENFREEMAP_ATTRIBUTION,
    OPENFREEMAP_STYLE_URLS,
    VERSION,
)
from .models import MemberConfig

MILES_PER_METER = 1 / 1609.344
MPS_TO_MPH = 2.2369362920544
KMH_TO_MPH = 0.62137119223733

_MOVEMENT_MAP = {
    "automotive": "driving",
    "in_vehicle": "driving",
    "driving": "driving",
    "car": "driving",
    "on_bicycle": "cycling",
    "bicycle": "cycling",
    "cycling": "cycling",
    "bike": "cycling",
    "walking": "walking",
    "on_foot": "walking",
    "running": "walking",
    "jogging": "walking",
    "still": "stationary",
    "stationary": "stationary",
    "idle": "stationary",
}


def as_float(value: object) -> float | None:
    """Convert a value to a finite float or return None."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(result):
        return None
    return result


def format_iso(value: datetime | None) -> str | None:
    """Format a datetime as an ISO string."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance between two coordinates."""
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


def get_location(state: State | None) -> dict[str, float | None] | None:
    """Read GPS coordinates from a person or device_tracker state."""
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    latitude = as_float(state.attributes.get("latitude"))
    longitude = as_float(state.attributes.get("longitude"))
    if latitude is None or longitude is None:
        return None
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return None
    accuracy = as_float(state.attributes.get("gps_accuracy"))
    heading = as_float(state.attributes.get("course"))
    altitude = as_float(state.attributes.get("altitude"))
    return {
        "lat": round(latitude, 6),
        "lng": round(longitude, 6),
        "accuracyMeters": round(accuracy, 1) if accuracy is not None else None,
        "heading": round(heading, 1) if heading is not None else None,
        "altitudeMeters": round(altitude, 1) if altitude is not None else None,
    }


def zone_payloads(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Return real Home Assistant zones as read-only map places."""
    zones: list[dict[str, Any]] = []
    for state in hass.states.async_all("zone"):
        latitude = as_float(state.attributes.get("latitude"))
        longitude = as_float(state.attributes.get("longitude"))
        radius = as_float(state.attributes.get("radius"))
        if latitude is None or longitude is None or radius is None:
            continue
        category = "home" if state.entity_id == "zone.home" else "custom"
        zones.append(
            {
                "id": state.entity_id,
                "name": state.name,
                "category": category,
                "address": "",
                "lat": round(latitude, 6),
                "lng": round(longitude, 6),
                "radiusMeters": round(radius, 1),
                "haZoneEntityId": state.entity_id,
                "passive": bool(state.attributes.get("passive", False)),
                "readOnly": True,
            }
        )
    zones.sort(key=lambda item: (item["category"] != "home", item["name"].lower()))
    return zones


def find_zone(
    latitude: float,
    longitude: float,
    zones: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Return the smallest real HA zone containing the coordinate."""
    matches = [
        zone
        for zone in zones
        if haversine_meters(latitude, longitude, zone["lat"], zone["lng"])
        <= float(zone["radiusMeters"])
    ]
    if not matches:
        return None
    return min(matches, key=lambda item: float(item["radiusMeters"]))


def home_distance_miles(
    latitude: float,
    longitude: float,
    zones: list[dict[str, Any]],
) -> float | None:
    """Return straight-line distance to zone.home, if it exists."""
    home = next((zone for zone in zones if zone["id"] == "zone.home"), None)
    if home is None:
        return None
    meters = haversine_meters(latitude, longitude, home["lat"], home["lng"])
    return round(meters * MILES_PER_METER, 2)


def _state_age_seconds(state: State, now: datetime) -> float:
    last_updated = state.last_updated
    if last_updated.tzinfo is None:
        last_updated = last_updated.replace(tzinfo=UTC)
    return max(0.0, (now - last_updated).total_seconds())


def _sensor_state(state: State | None) -> str | None:
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    return state.state


def battery_percent(state: State | None, tracker: State | None) -> int | None:
    """Read battery percentage from a sensor, then tracker attributes."""
    raw: object = None
    if state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        raw = state.state
    elif tracker is not None:
        raw = tracker.attributes.get("battery_level")
    value = as_float(raw)
    if value is None or value < 0 or value > 100:
        return None
    return round(value)


def charging_state(state: State | None) -> bool | None:
    """Read an explicit charging binary sensor or battery-state sensor."""
    if state is None:
        return None
    if state.state == "on":
        return True
    if state.state == "off":
        return False
    normalized = state.state.strip().lower()
    if normalized in ("charging", "full", "plugged in", "plugged_in"):
        return True
    if normalized in ("unplugged", "discharging", "not charging", "not_charging"):
        return False
    return None


def speed_mph_from_sensor(state: State | None) -> float | None:
    """Normalize a sensor speed using its declared unit."""
    value = as_float(_sensor_state(state))
    if value is None or state is None:
        return None
    unit = str(state.attributes.get("unit_of_measurement", "")).lower().replace(" ", "")
    if unit in ("km/h", "kph", "kmh"):
        return value * KMH_TO_MPH
    if unit in ("mph", "mi/h", "mih"):
        return value
    if unit in ("m/s", "ms"):
        return value * MPS_TO_MPH
    # Without a unit we cannot safely convert the value, so do not guess.
    return None


def speed_mph_from_tracker(state: State | None) -> float | None:
    """Read the companion device_tracker speed attribute (meters/second)."""
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    value = as_float(state.attributes.get("speed"))
    if value is None:
        return None
    return value * MPS_TO_MPH


def activity_from_sensor(state: State | None) -> tuple[str | None, str | None]:
    """Return a coarse movement state and the raw activity label."""
    raw = _sensor_state(state)
    if raw is None:
        return None, None
    normalized = raw.strip().lower()
    return _MOVEMENT_MAP.get(normalized), normalized


def movement_from_speed(speed_mph: float | None) -> str | None:
    """Derive a coarse movement state from a real speed value.

    The caller records that this came from a speed source so the UI never
    presents it as an activity sensor reading.
    """
    if speed_mph is None:
        return None
    if speed_mph >= 25:
        return "driving"
    if speed_mph >= 8:
        return "cycling"
    if speed_mph >= 2:
        return "walking"
    return "stationary"


def _entity_status(state: State | None) -> str:
    if state is None:
        return "missing"
    if state.state == STATE_UNAVAILABLE:
        return "unavailable"
    if state.state == STATE_UNKNOWN:
        return "unknown"
    return "available"


def _sensor_descriptor(state: State | None, entity_id: str | None) -> dict[str, Any]:
    return {
        "entityId": entity_id,
        "status": _entity_status(state) if entity_id else "not_mapped",
        "state": None
        if state is None
        else (state.state if state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN) else None),
        "unit": None if state is None else state.attributes.get("unit_of_measurement"),
        "lastUpdatedIso": None if state is None else format_iso(state.last_updated),
    }


def member_payload(
    hass: HomeAssistant,
    member: MemberConfig,
    *,
    zones: list[dict[str, Any]],
    stale_after_minutes: int,
    now: datetime,
) -> dict[str, Any]:
    """Build one member payload from current HA state without fabricating values."""
    tracker = hass.states.get(member.tracker_entity_id)
    battery_entity = hass.states.get(member.battery_entity_id) if member.battery_entity_id else None
    charging_entity = (
        hass.states.get(member.charging_entity_id) if member.charging_entity_id else None
    )
    activity_entity = (
        hass.states.get(member.activity_entity_id) if member.activity_entity_id else None
    )
    speed_entity = hass.states.get(member.speed_entity_id) if member.speed_entity_id else None
    address_entity = hass.states.get(member.address_entity_id) if member.address_entity_id else None

    warnings: list[str] = []
    if tracker is None:
        warnings.append("tracker_missing")
    elif tracker.state == STATE_UNAVAILABLE:
        warnings.append("tracker_unavailable")
    elif tracker.state == STATE_UNKNOWN:
        warnings.append("tracker_unknown")

    battery = battery_percent(battery_entity, tracker)
    if member.battery_entity_id and battery is None and battery_entity is None:
        warnings.append("battery_entity_missing")
    charging = charging_state(charging_entity)

    location = get_location(tracker)
    picture = tracker.attributes.get("entity_picture") if tracker is not None else None
    avatar_url = (
        picture
        if isinstance(picture, str)
        and (picture.startswith("/") or picture.startswith("data:image/"))
        else None
    )
    last_updated = tracker.last_updated if tracker is not None else None
    last_updated_iso = format_iso(last_updated)

    age_seconds: float | None = None
    if tracker is not None:
        age_seconds = _state_age_seconds(tracker, now)

    signal_quality = "unknown"
    if not member.sharing_enabled:
        signal_quality = "paused"
    elif tracker is None or tracker.state == STATE_UNAVAILABLE:
        signal_quality = "unavailable"
    elif tracker.state == STATE_UNKNOWN:
        signal_quality = "unknown"
    elif location is None:
        signal_quality = "unknown"
        warnings.append("no_coordinates")
    elif age_seconds is not None and age_seconds > stale_after_minutes * 60:
        signal_quality = "stale"
    else:
        signal_quality = "live"

    location_updated_iso = last_updated_iso if location is not None else None

    zone: dict[str, Any] | None = None
    distance_home: float | None = None
    if member.sharing_enabled and location is not None:
        zone = find_zone(float(location["lat"]), float(location["lng"]), zones)
        distance_home = home_distance_miles(float(location["lat"]), float(location["lng"]), zones)

    address_label: str | None = None
    if (
        member.sharing_enabled
        and address_entity is not None
        and address_entity.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
    ):
        candidate = address_entity.state.strip()
        if candidate and len(candidate) <= 200:
            address_label = candidate

    activity_raw: str | None = None
    activity_state: str | None = None
    if member.sharing_enabled:
        activity_state, activity_raw = activity_from_sensor(activity_entity)

    sensor_speed = speed_mph_from_sensor(speed_entity)
    tracker_speed = speed_mph_from_tracker(tracker)
    speed_mph: float | None = None
    speed_source: str | None = None
    if member.sharing_enabled:
        if sensor_speed is not None:
            speed_mph = sensor_speed
            speed_source = "speed_sensor"
        elif tracker_speed is not None:
            speed_mph = tracker_speed
            speed_source = "device_tracker"

    movement_state = activity_state
    movement_source = "activity_sensor" if activity_state else "unknown"
    if movement_state is None:
        derived = movement_from_speed(speed_mph)
        if derived is not None:
            movement_state = derived
            movement_source = speed_source or "speed"
    if movement_state is None:
        movement_state = "unknown"

    if not member.sharing_enabled:
        location = None
        speed_mph = None
        speed_source = None
        movement_state = "unknown"
        movement_source = "paused"
        activity_raw = None
        address_label = None
        location_updated_iso = None
        distance_home = None

    location_label = None
    if member.sharing_enabled:
        if address_label is not None:
            location_label = address_label
        elif zone is not None:
            location_label = zone["name"]
        elif location is not None:
            location_label = "Outside known zones"

    return {
        "id": member.id,
        "name": member.name,
        "initials": member.initials,
        "avatarUrl": avatar_url,
        "accentColor": member.accent_color,
        "role": member.role,
        "deviceModel": member.device_model,
        "platform": member.platform,
        "privacyMode": "home_assistant_local",
        "sharingEnabled": member.sharing_enabled,
        "trackerEntityId": member.tracker_entity_id,
        "batteryEntityId": member.battery_entity_id,
        "chargingEntityId": member.charging_entity_id,
        "activityEntityId": member.activity_entity_id,
        "speedEntityId": member.speed_entity_id,
        "addressEntityId": member.address_entity_id,
        "deviceId": member.device_id,
        "entityChangeable": False,
        "deviceState": None if tracker is None else tracker.state,
        "entityStatus": _entity_status(tracker),
        "location": location,
        "movementState": movement_state,
        "movementSource": movement_source,
        "activityLabel": activity_raw,
        "signalQuality": signal_quality,
        "locationLabel": location_label,
        "addressLabel": address_label,
        "currentStreet": address_label,
        "zoneId": None if zone is None else zone["id"],
        "zoneName": None if zone is None else zone["name"],
        "savedPlaceId": None if zone is None else zone["id"],
        "savedPlaceName": None if zone is None else zone["name"],
        "batteryPercent": battery,
        "isCharging": charging,
        "speedMph": None if speed_mph is None else round(speed_mph, 1),
        "speedSource": speed_source,
        "distanceFromHomeMiles": distance_home,
        "etaMinutes": None,
        "etaDestination": None,
        "lastUpdatedIso": last_updated_iso,
        "locationUpdatedIso": location_updated_iso,
        "staleAfterMinutes": stale_after_minutes,
        "warnings": warnings,
        "sensors": {
            "tracker": _sensor_descriptor(tracker, member.tracker_entity_id),
            "battery": _sensor_descriptor(battery_entity, member.battery_entity_id),
            "charging": _sensor_descriptor(charging_entity, member.charging_entity_id),
            "activity": _sensor_descriptor(activity_entity, member.activity_entity_id),
            "speed": _sensor_descriptor(speed_entity, member.speed_entity_id),
            "address": _sensor_descriptor(address_entity, member.address_entity_id),
        },
        "consentAt": member.consent_at,
    }


def _resolve_unit_system(hass: HomeAssistant, source: str) -> str:
    """Resolve explicit units or follow the Home Assistant unit system."""
    if source in ("metric", "imperial"):
        return source
    return "imperial" if hass.config.units.length_unit == UnitOfLength.MILES else "metric"


def build_snapshot(
    hass: HomeAssistant,
    members: list[MemberConfig],
    *,
    unit_system: str,
    show_place_geofences: bool,
    show_accuracy: bool,
    options: dict[str, Any],
    viewer_is_admin: bool,
) -> dict[str, Any]:
    """Build the complete panel snapshot for one authorized connection."""
    now = datetime.now(UTC)
    zones = zone_payloads(hass)
    stale_after = int(options.get(CONF_STALE_AFTER_MINUTES, DEFAULT_STALE_AFTER_MINUTES))
    configured_map_source = str(options.get(CONF_MAP_SOURCE, DEFAULT_MAP_SOURCE))
    legacy_carto = configured_map_source == LEGACY_MAP_SOURCE_CARTO
    if legacy_carto:
        configured_map_source = MAP_SOURCE_OPENFREEMAP_DARK
    external_tiles_consent = (
        bool(options.get(CONF_EXTERNAL_TILES_CONSENT, DEFAULT_EXTERNAL_TILES_CONSENT))
        and not legacy_carto
    )
    effective_map_source = (
        configured_map_source
        if configured_map_source == MAP_SOURCE_AMOLED or external_tiles_consent
        else MAP_SOURCE_AMOLED
    )
    map_tile_url = options.get(CONF_MAP_TILE_URL, DEFAULT_MAP_TILE_URL)
    map_style_url = OPENFREEMAP_STYLE_URLS.get(effective_map_source, "")
    if effective_map_source in OPENFREEMAP_STYLE_URLS:
        map_attribution = OPENFREEMAP_ATTRIBUTION
    elif effective_map_source == MAP_SOURCE_AMOLED:
        map_attribution = ""
    else:
        map_attribution = options.get(CONF_MAP_ATTRIBUTION, DEFAULT_MAP_ATTRIBUTION)
    allow_non_admin = bool(
        options.get(CONF_ALLOW_NON_ADMIN_VIEWERS, DEFAULT_ALLOW_NON_ADMIN_VIEWERS)
    )
    unit_source = (
        unit_system
        if unit_system in ("home_assistant", "metric", "imperial")
        else DEFAULT_UNIT_SYSTEM
    )
    resolved_unit_system = _resolve_unit_system(hass, unit_source)

    return {
        "origin": "home_assistant",
        "generatedAtIso": now.isoformat(),
        "members": [
            member_payload(
                hass,
                member,
                zones=zones,
                stale_after_minutes=stale_after,
                now=now,
            )
            for member in members
        ],
        "trips": [],
        "alerts": [],
        "places": zones,
        "safety": {
            "sosEnabled": False,
            "crashDetectionExperimental": False,
            "crashDetectionSupported": False,
            "crashCountdownSeconds": 0,
            "emergencyContacts": [],
            "incidents": [],
        },
        "settings": {
            "unitSystem": resolved_unit_system,
            "unitSystemSource": unit_source,
            "mapSource": effective_map_source,
            "mapSourceConfigured": configured_map_source,
            "externalTilesConsent": external_tiles_consent,
            "mapStyleUrl": map_style_url,
            "mapTileUrl": map_tile_url,
            "mapAttribution": map_attribution,
            "showTrafficVectors": False,
            "showPlaceGeofences": show_place_geofences,
            "showAccuracy": show_accuracy,
            "historyRetentionDays": 0,
            "notifications": {
                "pushEnabled": False,
                "criticalSosBypassMute": False,
                "quietHoursEnabled": False,
                "quietHoursStart": "00:00",
                "quietHoursEnd": "00:00",
            },
            "haConnectionStatus": "connected",
            "respectHaTheme": False,
            "staleAfterMinutes": stale_after,
            "allowNonAdminViewers": allow_non_admin,
        },
        "capabilities": dict(CAPABILITIES),
        "viewer": {
            "isAdmin": viewer_is_admin,
            "canConfigure": viewer_is_admin,
            "canView": viewer_is_admin or allow_non_admin,
        },
        "integration": {
            "domain": DOMAIN,
            "version": VERSION,
            "staleAfterMinutes": stale_after,
            "recorderHistory": False,
        },
    }
