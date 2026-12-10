"""Native mobile_app device grouping and Companion request tests."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from custom_components.xlab_family_locator.companion import (
    mobile_app_devices,
    resolve_notify_target,
)
from custom_components.xlab_family_locator.const import DOMAIN
from custom_components.xlab_family_locator.coordinator import (
    LocationRequestRateLimited,
    LocationRequestUnavailable,
)
from custom_components.xlab_family_locator.models import MemberConfig, MemberValidationError
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry


def create_native_device(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    *,
    device_id: str = "native_device_1",
    name: str = "Pixel 9",
    manufacturer: str = "Google",
) -> dr.DeviceEntry:
    """Create a realistic native mobile_app device and entity group."""
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id,
        identifiers={("mobile_app", device_id)},
        name=name,
        manufacturer=manufacturer,
        model="Pixel 9",
    )
    registry = er.async_get(hass)

    def register(
        domain: str,
        unique_id: str,
        object_id: str,
        state: str,
        attributes: dict[str, Any],
    ) -> str:
        entry = registry.async_get_or_create(
            domain,
            "mobile_app",
            unique_id,
            suggested_object_id=object_id,
            device_id=device.id,
            config_entry=config_entry,
        )
        hass.states.async_set(entry.entity_id, state, attributes)
        return entry.entity_id

    register(
        "device_tracker",
        "pixel_tracker",
        "pixel_9",
        "not_home",
        {
            "friendly_name": "Pixel 9",
            "latitude": 45.5,
            "longitude": -122.6,
            "gps_accuracy": 12,
        },
    )
    register(
        "sensor",
        "pixel_battery",
        "pixel_9_battery_level",
        "77",
        {"friendly_name": "Pixel 9 Battery", "unit_of_measurement": "%", "device_class": "battery"},
    )
    register(
        "binary_sensor",
        "pixel_charging",
        "pixel_9_is_charging",
        "on",
        {"friendly_name": "Pixel 9 Is Charging", "device_class": "battery_charging"},
    )
    register(
        "sensor",
        "pixel_activity",
        "pixel_9_activity",
        "walking",
        {"friendly_name": "Pixel 9 Activity"},
    )
    register(
        "sensor",
        "pixel_speed",
        "pixel_9_speed",
        "3",
        {"friendly_name": "Pixel 9 Speed", "unit_of_measurement": "m/s"},
    )
    register(
        "sensor",
        "pixel_address",
        "pixel_9_geocoded_location",
        "1 Test Street, Testville",
        {"friendly_name": "Pixel 9 Geocoded Location"},
    )
    register(
        "notify",
        "pixel_notify",
        "pixel_9_notify",
        "idle",
        {"friendly_name": "Pixel 9 Notify"},
    )
    return device


async def test_native_device_grouping_has_no_coordinates(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    device = create_native_device(hass, config_entry)
    devices = mobile_app_devices(hass, [])

    assert len(devices) == 1
    item = devices[0]
    assert item["deviceId"] == device.id
    assert item["name"] == "Pixel 9"
    assert item["platform"] == "android"
    assert item["trackerEntityId"] == "device_tracker.pixel_9"
    assert item["batteryEntityId"] == "sensor.pixel_9_battery_level"
    assert item["chargingEntityId"] == "binary_sensor.pixel_9_is_charging"
    assert item["activityEntityId"] == "sensor.pixel_9_activity"
    assert item["speedEntityId"] == "sensor.pixel_9_speed"
    assert item["addressEntityId"] == "sensor.pixel_9_geocoded_location"
    assert item["notifyEntityId"] == "notify.pixel_9_notify"
    assert item["enrollable"] is True
    assert "latitude" not in str(item).lower()
    assert "longitude" not in str(item).lower()


async def test_device_enrollment_auto_maps_native_sensors(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    device = create_native_device(hass, config_entry)
    data = hass.data[DOMAIN][config_entry.entry_id]

    member = await data.async_add_member(
        {
            "name": "Native Person",
            "role": "member",
            "platform": "android",
            "device_model": "",
            "device_id": device.id,
            "consent_given": True,
        }
    )

    assert member.device_id == device.id
    assert member.tracker_entity_id == "device_tracker.pixel_9"
    assert member.battery_entity_id == "sensor.pixel_9_battery_level"
    assert member.charging_entity_id == "binary_sensor.pixel_9_is_charging"
    assert member.activity_entity_id == "sensor.pixel_9_activity"
    assert member.speed_entity_id == "sensor.pixel_9_speed"
    assert member.address_entity_id == "sensor.pixel_9_geocoded_location"
    assert member.device_model == "Pixel 9"


async def test_duplicate_native_device_is_rejected(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    device = create_native_device(hass, config_entry)
    data = hass.data[DOMAIN][config_entry.entry_id]
    payload = {
        "name": "First",
        "role": "member",
        "platform": "android",
        "device_model": "Pixel 9",
        "device_id": device.id,
        "consent_given": True,
    }
    await data.async_add_member(payload)

    with pytest.raises(MemberValidationError, match="already enrolled"):
        await data.async_add_member({**payload, "name": "Second"})


async def test_location_request_is_rate_limited(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    device = create_native_device(hass, config_entry)
    data = hass.data[DOMAIN][config_entry.entry_id]
    member = await data.async_add_member(
        {
            "name": "Native Person",
            "role": "member",
            "platform": "android",
            "device_model": "",
            "device_id": device.id,
            "consent_given": True,
        }
    )

    with patch.object(type(hass.services), "async_call", AsyncMock()) as call:
        result = await data.async_request_location_update(member.id)
        assert result["requested"] is True
        assert result["retryAfterSeconds"] == 60
        call.assert_awaited_once()
        assert call.await_args.args[:2] == ("notify", "send_message")
        assert call.await_args.args[2]["message"] == "request_location_update"

        with pytest.raises(LocationRequestRateLimited):
            await data.async_request_location_update(member.id)


async def test_location_request_requires_sharing_and_target(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    device = create_native_device(hass, config_entry)
    data = hass.data[DOMAIN][config_entry.entry_id]
    member = await data.async_add_member(
        {
            "name": "Native Person",
            "role": "member",
            "platform": "android",
            "device_model": "",
            "device_id": device.id,
            "consent_given": True,
        }
    )
    await data.async_set_sharing(member.id, False)
    with pytest.raises(LocationRequestUnavailable, match="paused"):
        await data.async_request_location_update(member.id)


async def test_notify_target_resolution(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    device = create_native_device(hass, config_entry)
    member = MemberConfig.create(
        {
            "name": "Native Person",
            "role": "member",
            "platform": "android",
            "device_model": "Pixel 9",
            "device_id": device.id,
            "tracker_entity_id": "device_tracker.pixel_9",
            "consent_given": True,
        },
        existing=[],
    )
    assert resolve_notify_target(hass, member) == {
        "kind": "entity",
        "entity_id": "notify.pixel_9_notify",
    }


def test_existing_member_dict_remains_compatible() -> None:
    """Old stored members without new fields still load unchanged."""
    member = MemberConfig.from_dict(
        {
            "id": "member_old",
            "name": "Old Member",
            "role": "member",
            "platform": "android",
            "device_model": "Old Phone",
            "tracker_entity_id": "device_tracker.old_phone",
            "battery_entity_id": "sensor.old_phone_battery_level",
            "sharing_enabled": True,
            "consent_given": True,
            "consent_at": "2026-01-01T00:00:00+00:00",
            "created_at": "2026-01-01T00:00:00+00:00",
            "updated_at": "2026-01-01T00:00:00+00:00",
        }
    )
    assert member.device_id is None
    assert member.address_entity_id is None
    assert member.sharing_enabled is True


async def test_existing_member_auto_discovers_address_sensor(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Older members without an explicit address mapping still get discovery."""
    device = create_native_device(hass, config_entry)
    member = MemberConfig.create(
        {
            "name": "Existing Person",
            "role": "member",
            "platform": "android",
            "device_model": "Pixel 9",
            "device_id": device.id,
            "tracker_entity_id": "device_tracker.pixel_9",
            "consent_given": True,
        },
        existing=[],
    )
    assert member.address_entity_id is None
    from custom_components.xlab_family_locator.companion import resolve_address_entity

    assert resolve_address_entity(hass, member) == "sensor.pixel_9_geocoded_location"
