"""Entity discovery tests, including coordinate redaction."""

from __future__ import annotations

from typing import Any

from custom_components.xlab_family_locator.discovery import discover_entities_payload
from homeassistant.core import HomeAssistant


def _keys(value: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            keys.add(str(key))
            keys |= _keys(item)
    elif isinstance(value, list):
        for item in value:
            keys |= _keys(item)
    return keys


async def test_discovery_categorizes_entities_without_coordinates(
    hass: HomeAssistant,
) -> None:
    hass.states.async_set(
        "person.alex",
        "home",
        {
            "friendly_name": "Alex",
            "latitude": 45.5,
            "longitude": -122.6,
            "gps_accuracy": 10,
        },
    )
    hass.states.async_set(
        "device_tracker.alex_phone",
        "not_home",
        {
            "friendly_name": "Alex Phone",
            "latitude": 45.6,
            "longitude": -122.7,
            "gps_accuracy": 12,
        },
    )
    hass.states.async_set(
        "sensor.alex_phone_battery_level",
        "77",
        {
            "friendly_name": "Alex Phone Battery",
            "unit_of_measurement": "%",
            "device_class": "battery",
        },
    )
    hass.states.async_set(
        "binary_sensor.alex_phone_is_charging",
        "on",
        {"friendly_name": "Alex Phone Charging", "device_class": "battery_charging"},
    )
    hass.states.async_set(
        "sensor.alex_phone_activity",
        "walking",
        {"friendly_name": "Alex Activity"},
    )
    hass.states.async_set(
        "sensor.alex_phone_battery_state",
        "Charging",
        {"friendly_name": "Alex Battery State"},
    )
    hass.states.async_set(
        "sensor.humidity",
        "45",
        {"friendly_name": "Humidity", "unit_of_measurement": "%"},
    )
    hass.states.async_set(
        "sensor.alex_phone_speed",
        "3.2",
        {"friendly_name": "Alex Speed", "unit_of_measurement": "m/s"},
    )

    payload = discover_entities_payload(hass, [])

    assert [item["entityId"] for item in payload["persons"]] == ["person.alex"]
    assert [item["entityId"] for item in payload["deviceTrackers"]] == ["device_tracker.alex_phone"]
    assert [item["entityId"] for item in payload["batteries"]] == [
        "sensor.alex_phone_battery_level"
    ]
    charging_ids = {item["entityId"] for item in payload["charging"]}
    assert "binary_sensor.alex_phone_is_charging" in charging_ids
    assert "sensor.alex_phone_battery_state" in charging_ids
    assert [item["entityId"] for item in payload["activity"]] == ["sensor.alex_phone_activity"]
    assert [item["entityId"] for item in payload["speed"]] == ["sensor.alex_phone_speed"]
    assert payload["persons"][0]["hasLocation"] is True
    assert all(item["entityId"] != "sensor.humidity" for item in payload["batteries"])

    keys = _keys(payload)
    assert "latitude" not in keys
    assert "longitude" not in keys
    assert "gps_accuracy" not in keys


async def test_discovery_reports_unavailable_status(hass: HomeAssistant) -> None:
    hass.states.async_set("device_tracker.offline_phone", "unavailable", {})
    payload = discover_entities_payload(hass, [])
    item = payload["deviceTrackers"][0]
    assert item["status"] == "unavailable"
    assert item["state"] is None
