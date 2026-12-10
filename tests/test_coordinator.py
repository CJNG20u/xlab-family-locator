"""Coordinator enrollment, mapping and sharing tests."""

from __future__ import annotations

from typing import Any

import pytest
from custom_components.xlab_family_locator.const import DOMAIN
from custom_components.xlab_family_locator.models import MemberValidationError
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry


def add_phone_states(hass: HomeAssistant, *, unavailable_battery: bool = False) -> None:
    hass.states.async_set(
        "device_tracker.phone",
        "not_home",
        {
            "friendly_name": "Phone",
            "latitude": 45.5,
            "longitude": -122.6,
            "gps_accuracy": 15,
            "speed": 5,
        },
    )
    hass.states.async_set(
        "sensor.phone_battery_level",
        "unavailable" if unavailable_battery else "55",
        {"friendly_name": "Phone Battery", "unit_of_measurement": "%"},
    )
    hass.states.async_set(
        "binary_sensor.phone_is_charging",
        "off",
        {"friendly_name": "Phone Charging", "device_class": "battery_charging"},
    )
    hass.states.async_set("sensor.phone_activity", "walking", {"friendly_name": "Phone Activity"})
    hass.states.async_set(
        "sensor.phone_speed",
        "2",
        {"friendly_name": "Phone Speed", "unit_of_measurement": "m/s"},
    )


def member_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": "Test Person",
        "role": "member",
        "platform": "android",
        "device_model": "Test Phone",
        "tracker_entity_id": "device_tracker.phone",
        "battery_entity_id": "sensor.phone_battery_level",
        "charging_entity_id": "binary_sensor.phone_is_charging",
        "activity_entity_id": "sensor.phone_activity",
        "speed_entity_id": "sensor.phone_speed",
        "sharing_enabled": True,
        "consent_given": True,
    }
    payload.update(overrides)
    return payload


async def test_enroll_remove_and_persist_without_coordinates(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_admin_user
) -> None:
    add_phone_states(hass)
    data = hass.data[DOMAIN][config_entry.entry_id]

    member = await data.async_add_member(member_payload())
    await hass.async_block_till_done()

    snapshot = data.snapshot_for_user(hass_admin_user)
    assert snapshot["members"][0]["name"] == "Test Person"
    assert snapshot["members"][0]["location"]["lat"] == 45.5
    assert snapshot["members"][0]["batteryPercent"] == 55
    assert snapshot["members"][0]["movementState"] == "walking"

    stored = data.store._as_dict()
    serialized = str(stored).lower()
    assert "latitude" not in serialized
    assert "longitude" not in serialized
    assert member.id in serialized

    assert await data.async_remove_member(member.id)
    assert data.store.members == []
    assert data.snapshot_for_user(hass_admin_user)["members"] == []


async def test_missing_entity_is_rejected(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    data = hass.data[DOMAIN][config_entry.entry_id]
    with pytest.raises(MemberValidationError, match="Entity not found"):
        await data.async_add_member(
            member_payload(tracker_entity_id="device_tracker.does_not_exist")
        )


async def test_unavailable_sensor_is_null_not_zero(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_admin_user
) -> None:
    add_phone_states(hass, unavailable_battery=True)
    data = hass.data[DOMAIN][config_entry.entry_id]
    await data.async_add_member(member_payload())

    member = data.snapshot_for_user(hass_admin_user)["members"][0]
    assert member["batteryPercent"] is None
    assert member["batteryEntityId"] == "sensor.phone_battery_level"
    assert member["sensors"]["battery"]["status"] == "unavailable"


async def test_sharing_pause_removes_location_from_snapshot(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_admin_user
) -> None:
    add_phone_states(hass)
    data = hass.data[DOMAIN][config_entry.entry_id]
    member = await data.async_add_member(member_payload())

    await data.async_set_sharing(member.id, False)
    paused = data.snapshot_for_user(hass_admin_user)["members"][0]
    assert paused["sharingEnabled"] is False
    assert paused["signalQuality"] == "paused"
    assert paused["location"] is None
    assert paused["speedMph"] is None

    await data.async_set_sharing(member.id, True)
    resumed = data.snapshot_for_user(hass_admin_user)["members"][0]
    assert resumed["location"] is not None
    assert resumed["signalQuality"] in ("live", "stale", "unknown")


async def test_mapping_update_and_duplicate_protection(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    add_phone_states(hass)
    hass.states.async_set(
        "device_tracker.second_phone",
        "home",
        {"latitude": 45.4, "longitude": -122.5, "gps_accuracy": 20},
    )
    data = hass.data[DOMAIN][config_entry.entry_id]
    first = await data.async_add_member(member_payload())
    second = await data.async_add_member(
        member_payload(
            name="Second Person",
            tracker_entity_id="device_tracker.second_phone",
            battery_entity_id=None,
            charging_entity_id=None,
            activity_entity_id=None,
            speed_entity_id=None,
        )
    )

    updated = await data.async_update_member(first.id, {"name": "Renamed Person"})
    assert updated.name == "Renamed Person"

    with pytest.raises(MemberValidationError, match="already enrolled"):
        await data.async_update_member(second.id, {"tracker_entity_id": first.tracker_entity_id})
