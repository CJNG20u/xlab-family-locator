"""Native Home Assistant Companion (mobile_app) discovery helpers.

Only device-registry associations and entity-registry metadata are read.
No third-party tracking integration is required. GPS coordinates are never
returned by these helpers.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import slugify

from .const import (
    ADDRESS_DOMAINS,
    BATTERY_DOMAINS,
    CHARGING_DOMAINS,
    SPEED_DOMAINS,
    TRACKER_DOMAINS,
)
from .models import MemberConfig

MOBILE_APP_PLATFORM = "mobile_app"
SPEED_UNITS = {"km/h", "kph", "mph", "mi/h", "m/s", "ms"}


def _format_iso(value: datetime | None) -> str | None:
    """Format a datetime without importing the state snapshot module."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


def _is_speed_sensor(state_attributes: dict[str, Any], entity_id: str) -> bool:
    unit = str(state_attributes.get("unit_of_measurement", "")).lower().replace(" ", "")
    return "speed" in entity_id or unit in SPEED_UNITS


def _is_battery_sensor(state_attributes: dict[str, Any], entity_id: str) -> bool:
    return (
        state_attributes.get("device_class") == "battery"
        or "battery_level" in entity_id
        or entity_id.endswith("_battery")
    )


def _is_charging_sensor(state_attributes: dict[str, Any], entity_id: str, domain: str) -> bool:
    if domain == "binary_sensor":
        return (
            state_attributes.get("device_class") in ("battery_charging", "plug")
            or "charging" in entity_id
        )
    return "battery_state" in entity_id or "charging" in entity_id


def _is_activity_sensor(entity_id: str) -> bool:
    return "activity" in entity_id


def _is_address_sensor(entity_id: str) -> bool:
    return "geocoded_location" in entity_id or "address" in entity_id


def _platform_for(device: dr.DeviceEntry, entity_ids: set[str]) -> str:
    manufacturer = (device.manufacturer or "").lower()
    model = (device.model or "").lower()
    if "apple" in manufacturer or "iphone" in model or "ipad" in model:
        return "ios"
    if any(entity_id.endswith("_battery_state") for entity_id in entity_ids):
        return "ios"
    if any(entity_id.endswith("_is_charging") for entity_id in entity_ids):
        return "android"
    return "android"


def _best_entity(
    hass: HomeAssistant,
    entries: list[er.RegistryEntry],
    predicate: Any,
    preferred: tuple[str, ...] = (),
) -> str | None:
    candidates = [entry for entry in entries if entry.disabled_by is None and predicate(entry)]
    if not candidates:
        return None
    for token in preferred:
        for entry in candidates:
            if token in entry.entity_id:
                return entry.entity_id

    def sort_key(entry: er.RegistryEntry) -> tuple[int, str]:
        state = hass.states.get(entry.entity_id)
        unavailable = 1 if state is None or state.state in ("unavailable", "unknown") else 0
        return (unavailable, entry.entity_id)

    return sorted(candidates, key=sort_key)[0].entity_id


def _entry_state(hass: HomeAssistant, entity_id: str | None) -> tuple[str | None, str | None]:
    if not entity_id:
        return None, None
    state = hass.states.get(entity_id)
    if state is None:
        return "missing", None
    if state.state in ("unavailable", "unknown"):
        return state.state, None
    return "available", state.state


def mobile_app_devices(hass: HomeAssistant, members: list[MemberConfig]) -> list[dict[str, Any]]:
    """Group native mobile_app entities by Home Assistant device registry ID."""
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)

    grouped: dict[str, list[er.RegistryEntry]] = {}
    for entry in entity_registry.entities.values():
        if entry.disabled_by is not None:
            continue
        if entry.platform != MOBILE_APP_PLATFORM or entry.device_id is None:
            continue
        grouped.setdefault(entry.device_id, []).append(entry)

    devices: list[dict[str, Any]] = []
    notify_services = hass.services.async_services().get("notify", {})

    for device_id, entries in grouped.items():
        device = device_registry.async_get(device_id)
        if device is None:
            continue

        entity_ids = {entry.entity_id for entry in entries}
        tracker_entity_id = _best_entity(
            hass,
            entries,
            lambda entry: entry.domain in TRACKER_DOMAINS,
            preferred=("device_tracker.",),
        )
        battery_entity_id = _best_entity(
            hass,
            entries,
            lambda entry: (
                entry.domain in BATTERY_DOMAINS
                and _is_battery_sensor(
                    hass.states.get(entry.entity_id).attributes
                    if hass.states.get(entry.entity_id)
                    else {},
                    entry.entity_id,
                )
            ),
            preferred=("battery_level",),
        )
        charging_entity_id = _best_entity(
            hass,
            entries,
            lambda entry: (
                entry.domain in CHARGING_DOMAINS
                and _is_charging_sensor(
                    hass.states.get(entry.entity_id).attributes
                    if hass.states.get(entry.entity_id)
                    else {},
                    entry.entity_id,
                    entry.domain,
                )
            ),
            preferred=("is_charging", "battery_state"),
        )
        activity_entity_id = _best_entity(
            hass,
            entries,
            lambda entry: entry.domain == "sensor" and _is_activity_sensor(entry.entity_id),
        )
        speed_entity_id = _best_entity(
            hass,
            entries,
            lambda entry: (
                entry.domain in SPEED_DOMAINS
                and _is_speed_sensor(
                    hass.states.get(entry.entity_id).attributes
                    if hass.states.get(entry.entity_id)
                    else {},
                    entry.entity_id,
                )
            ),
            preferred=("speed",),
        )
        address_entity_id = _best_entity(
            hass,
            entries,
            lambda entry: entry.domain in ADDRESS_DOMAINS and _is_address_sensor(entry.entity_id),
            preferred=("geocoded_location",),
        )
        notify_entity_id = _best_entity(
            hass,
            entries,
            lambda entry: entry.domain == "notify",
        )

        device_name = device.name_by_user or device.name or "Companion device"
        notify_service = f"{MOBILE_APP_PLATFORM}_{slugify(device.name or device_name)}"
        if notify_service not in notify_services:
            notify_service = None

        tracker_status, tracker_state = _entry_state(hass, tracker_entity_id)
        tracker_state_obj = hass.states.get(tracker_entity_id) if tracker_entity_id else None
        mapped = next(
            (
                member
                for member in members
                if member.device_id == device_id
                or (tracker_entity_id and member.tracker_entity_id == tracker_entity_id)
                or bool(member.entity_ids & entity_ids)
            ),
            None,
        )

        devices.append(
            {
                "deviceId": device_id,
                "name": device_name,
                "manufacturer": device.manufacturer,
                "model": device.model,
                "platform": _platform_for(device, entity_ids),
                "trackerEntityId": tracker_entity_id,
                "batteryEntityId": battery_entity_id,
                "chargingEntityId": charging_entity_id,
                "activityEntityId": activity_entity_id,
                "speedEntityId": speed_entity_id,
                "addressEntityId": address_entity_id,
                "notifyEntityId": notify_entity_id,
                "notifyService": notify_service,
                "sensorCount": len(entries),
                "trackerStatus": tracker_status,
                "trackerState": tracker_state,
                "lastUpdatedIso": _format_iso(tracker_state_obj.last_updated)
                if tracker_state_obj
                else None,
                "mappedMemberId": None if mapped is None else mapped.id,
                "mappedMemberName": None if mapped is None else mapped.name,
                "enrollable": tracker_entity_id is not None,
            }
        )

    return sorted(devices, key=lambda item: item["name"].lower())


def get_member_device_id(hass: HomeAssistant, member: MemberConfig) -> str | None:
    """Resolve the HA device registry ID for an enrolled member."""
    if member.device_id:
        return member.device_id
    entry = er.async_get(hass).async_get(member.tracker_entity_id)
    return None if entry is None else entry.device_id


def resolve_address_entity(hass: HomeAssistant, member: MemberConfig) -> str | None:
    """Resolve the native Geocoded Location sensor for an enrolled device.

    Explicit mappings win. If an older member has no address mapping, look it
    up from the member's native mobile_app device on every snapshot.
    """
    if member.address_entity_id and hass.states.get(member.address_entity_id) is not None:
        return member.address_entity_id

    try:
        device_id = get_member_device_id(hass, member)
    except (AttributeError, KeyError, TypeError):
        return member.address_entity_id
    if not device_id:
        return member.address_entity_id
    try:
        registry = er.async_get(hass)
    except (AttributeError, KeyError, TypeError):
        return member.address_entity_id

    candidates = [
        entry
        for entry in registry.entities.values()
        if entry.device_id == device_id
        and entry.disabled_by is None
        and entry.domain in ADDRESS_DOMAINS
        and _is_address_sensor(entry.entity_id)
    ]
    if not candidates:
        return member.address_entity_id
    return sorted(
        candidates,
        key=lambda entry: (
            0 if "geocoded_location" in entry.entity_id else 1,
            entry.entity_id,
        ),
    )[0].entity_id


def resolve_notify_target(hass: HomeAssistant, member: MemberConfig) -> dict[str, str] | None:
    """Find the native Companion notify target for a member's device."""
    device_id = get_member_device_id(hass, member)
    if not device_id:
        return None

    entity_registry = er.async_get(hass)
    for entry in entity_registry.entities.values():
        if (
            entry.device_id == device_id
            and entry.domain == "notify"
            and entry.platform == MOBILE_APP_PLATFORM
            and entry.disabled_by is None
            and hass.states.get(entry.entity_id) is not None
        ):
            return {"kind": "entity", "entity_id": entry.entity_id}

    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        return None
    services = hass.services.async_services().get("notify", {})
    for name in (device.name, device.name_by_user, device.model):
        if not name:
            continue
        service = f"{MOBILE_APP_PLATFORM}_{slugify(name)}"
        if service in services:
            return {"kind": "service", "service": service}
    return None


def resolve_notify_service(hass: HomeAssistant, member: MemberConfig) -> str | None:
    """Return the legacy mobile_app notify service name, if registered."""
    device_id = get_member_device_id(hass, member)
    if not device_id:
        return None
    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        return None
    services = hass.services.async_services().get("notify", {})
    for name in (device.name, device.name_by_user, device.model):
        if not name:
            continue
        service = f"{MOBILE_APP_PLATFORM}_{slugify(name)}"
        if service in services:
            return service
    return None


async def async_send_companion_notification(
    hass: HomeAssistant,
    member: MemberConfig,
    *,
    title: str,
    message: str,
    data: dict[str, Any] | None = None,
) -> tuple[bool, str | None]:
    """Send a notification through a member's official Companion target.

    Returns ``(sent_to_service, failure_reason)``. A successful service call
    means the notification was handed to Home Assistant/Companion; it is not
    proof of device delivery.
    """
    target = resolve_notify_target(hass, member)
    if target is None:
        return (
            False,
            "No available official Companion notify target. Open the Companion app, enable notifications, and reload the integration.",
        )
    payload: dict[str, Any] = {"title": title, "message": message}
    if data:
        payload["data"] = data
    try:
        if target["kind"] == "entity":
            await hass.services.async_call(
                "notify",
                "send_message",
                payload,
                target={"entity_id": target["entity_id"]},
                blocking=True,
            )
            return True, None
        service = resolve_notify_service(hass, member)
        if service is None:
            return (
                False,
                "The Companion notify service is not registered. Reload Home Assistant after enabling notifications.",
            )
        await hass.services.async_call(
            "notify",
            service,
            payload,
            blocking=True,
        )
        return True, None
    except HomeAssistantError as err:
        return False, str(err) or "Companion notification service failed"
