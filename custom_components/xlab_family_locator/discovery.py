"""Entity discovery for graphical enrollment in xLab Family Locator.

Only non-sensitive metadata is returned. GPS coordinates, accuracy and raw
state attributes are deliberately excluded from discovery results.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .companion import mobile_app_devices
from .models import MemberConfig
from .state import format_iso


def _device_metadata(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    entity_registry = er.async_get(hass)
    entity = entity_registry.async_get(entity_id)
    if entity is None or entity.device_id is None:
        return {
            "deviceModel": None,
            "manufacturer": None,
            "platform": entity.platform if entity is not None else None,
            "deviceId": entity.device_id if entity is not None else None,
        }
    device_registry = dr.async_get(hass)
    device = device_registry.async_get(entity.device_id)
    if device is None:
        return {
            "deviceModel": None,
            "manufacturer": None,
            "platform": entity.platform,
            "deviceId": entity.device_id,
        }
    return {
        "deviceModel": device.model,
        "manufacturer": device.manufacturer,
        "platform": entity.platform,
        "deviceId": entity.device_id,
    }


def _base_item(hass: HomeAssistant, state: State, members: list[MemberConfig]) -> dict[str, Any]:
    mapped = next((member for member in members if state.entity_id in member.entity_ids), None)
    metadata = _device_metadata(hass, state.entity_id)
    return {
        "entityId": state.entity_id,
        "name": state.name,
        "domain": state.domain,
        "state": None if state.state in ("unavailable", "unknown") else state.state,
        "status": "unavailable"
        if state.state == "unavailable"
        else "unknown"
        if state.state == "unknown"
        else "available",
        "deviceClass": state.attributes.get("device_class"),
        "unit": state.attributes.get("unit_of_measurement"),
        "icon": state.attributes.get("icon"),
        "lastUpdatedIso": format_iso(state.last_updated),
        "deviceModel": metadata["deviceModel"],
        "manufacturer": metadata["manufacturer"],
        "platform": metadata["platform"],
        "mappedMemberId": None if mapped is None else mapped.id,
        "mappedMemberName": None if mapped is None else mapped.name,
        "deviceId": metadata["deviceId"],
        "hasLocation": state.attributes.get("latitude") is not None
        and state.attributes.get("longitude") is not None,
    }


def _is_battery(state: State) -> bool:
    return state.attributes.get("device_class") == "battery" or "battery" in state.entity_id


def _is_charging(state: State) -> bool:
    return (
        state.attributes.get("device_class") in ("battery_charging", "plug")
        or "charging" in state.entity_id
        or "is_charging" in state.entity_id
        or "battery_state" in state.entity_id
    )


def _is_activity(state: State) -> bool:
    return any(
        token in state.entity_id for token in ("activity", "motion_activity", "detected_activity")
    )


def _is_speed(state: State) -> bool:
    unit = str(state.attributes.get("unit_of_measurement", "")).lower().replace(" ", "")
    return "speed" in state.entity_id or unit in ("km/h", "kph", "mph", "m/s", "mi/h")


def _is_address(state: State) -> bool:
    return "geocoded_location" in state.entity_id or "address" in state.entity_id


def discover_entities(hass: HomeAssistant, members: list[MemberConfig]) -> dict[str, Any]:
    """Return categorized, coordinate-free entity candidates for mapping."""
    persons: list[dict[str, Any]] = []
    trackers: list[dict[str, Any]] = []
    batteries: list[dict[str, Any]] = []
    charging: list[dict[str, Any]] = []
    activity: list[dict[str, Any]] = []
    speed: list[dict[str, Any]] = []
    addresses: list[dict[str, Any]] = []

    for state in hass.states.async_all():
        if state.domain == "person":
            persons.append(_base_item(hass, state, members))
        elif state.domain == "device_tracker":
            trackers.append(_base_item(hass, state, members))
        elif state.domain in ("binary_sensor", "sensor") and _is_charging(state):
            charging.append(_base_item(hass, state, members))
        elif state.domain == "sensor" and _is_battery(state):
            batteries.append(_base_item(hass, state, members))
        elif state.domain == "sensor" and _is_activity(state):
            activity.append(_base_item(hass, state, members))
        elif state.domain == "sensor" and _is_speed(state):
            speed.append(_base_item(hass, state, members))
        elif state.domain == "sensor" and _is_address(state):
            addresses.append(_base_item(hass, state, members))

    def _sort(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(items, key=lambda item: (item["name"] or item["entityId"]).lower())

    return {
        "persons": _sort(persons),
        "deviceTrackers": _sort(trackers),
        "batteries": _sort(batteries),
        "charging": _sort(charging),
        "activity": _sort(activity),
        "speed": _sort(speed),
        "addresses": _sort(addresses),
        "mobileApps": mobile_app_devices(hass, members),
    }


def discover_entities_payload(hass: HomeAssistant, members: list[MemberConfig]) -> dict[str, Any]:
    """Public wrapper adding a stable timestamp."""
    from datetime import UTC, datetime

    payload = discover_entities(hass, members)
    payload["generatedAtIso"] = datetime.now(UTC).isoformat()
    return payload
