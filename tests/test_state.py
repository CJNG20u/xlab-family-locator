"""Tests for snapshot derivation and honest telemetry states."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

from custom_components.xlab_family_locator.models import MemberConfig
from custom_components.xlab_family_locator.state import member_payload
from homeassistant.core import State


class FakeStates:
    """Minimal state machine lookup used by pure payload tests."""

    def __init__(self, states: dict[str, State]) -> None:
        self._states = states

    def get(self, entity_id: str) -> State | None:
        return self._states.get(entity_id)


def fake_hass(states: dict[str, State]) -> SimpleNamespace:
    return SimpleNamespace(states=FakeStates(states))


def make_state(
    entity_id: str,
    value: str,
    attributes: dict[str, Any] | None = None,
    age_minutes: int = 0,
) -> State:
    now = datetime.now(UTC)
    return State(
        entity_id,
        value,
        attributes or {},
        last_changed=now - timedelta(minutes=age_minutes),
        last_updated=now - timedelta(minutes=age_minutes),
    )


def make_member(**overrides: Any) -> MemberConfig:
    data = {
        "name": "Test Member",
        "role": "member",
        "platform": "android",
        "device_model": "Test Phone",
        "tracker_entity_id": "device_tracker.test_phone",
        "battery_entity_id": "sensor.test_phone_battery_level",
        "charging_entity_id": "binary_sensor.test_phone_is_charging",
        "activity_entity_id": "sensor.test_phone_activity",
        "speed_entity_id": "sensor.test_phone_speed",
        "consent_given": True,
    }
    data.update(overrides)
    return MemberConfig.create(data, existing=[])


def build_payload(
    member: MemberConfig,
    states: dict[str, State],
    *,
    stale_after_minutes: int = 15,
    zones: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return member_payload(
        fake_hass(states),  # type: ignore[arg-type]
        member,
        zones=zones or [],
        stale_after_minutes=stale_after_minutes,
        now=datetime.now(UTC),
    )


def test_live_location_and_activity() -> None:
    """A live tracker with real sensor data is represented faithfully."""
    member = make_member()
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "not_home",
            {
                "latitude": 45.5231,
                "longitude": -122.6819,
                "gps_accuracy": 12,
                "speed": 10,
                "course": 90,
                "altitude": 42,
            },
            age_minutes=1,
        ),
        "sensor.test_phone_battery_level": make_state(
            "sensor.test_phone_battery_level", "84", {"unit_of_measurement": "%"}
        ),
        "binary_sensor.test_phone_is_charging": make_state(
            "binary_sensor.test_phone_is_charging", "on"
        ),
        "sensor.test_phone_activity": make_state("sensor.test_phone_activity", "in_vehicle"),
        "sensor.test_phone_speed": make_state(
            "sensor.test_phone_speed", "30", {"unit_of_measurement": "km/h"}
        ),
    }
    payload = build_payload(member, states)

    assert payload["signalQuality"] == "live"
    assert payload["location"]["lat"] == 45.5231
    assert payload["location"]["accuracyMeters"] == 12
    assert payload["batteryPercent"] == 84
    assert payload["isCharging"] is True
    assert payload["movementState"] == "driving"
    assert payload["movementSource"] == "activity_sensor"
    assert payload["speedSource"] == "speed_sensor"
    assert payload["speedMph"] == 18.6  # 30 km/h converted to mph
    assert payload["locationLabel"] is None


def test_stale_location_is_not_called_offline() -> None:
    """Old coordinates are stale, not a fabricated offline/powered-off claim."""
    member = make_member()
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "not_home",
            {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 20},
            age_minutes=45,
        )
    }
    payload = build_payload(member, states, stale_after_minutes=15)

    assert payload["signalQuality"] == "stale"
    assert payload["location"] is not None
    assert payload["batteryPercent"] is None
    assert payload["speedMph"] is None
    assert payload["movementState"] == "unknown"
    assert payload["deviceState"] == "not_home"


def test_missing_tracker_does_not_fabricate_values() -> None:
    """A missing mapped entity yields nulls and explicit warnings."""
    member = make_member(
        battery_entity_id=None,
        charging_entity_id=None,
        activity_entity_id=None,
        speed_entity_id=None,
    )
    payload = build_payload(member, {})

    assert payload["signalQuality"] == "unavailable"
    assert payload["location"] is None
    assert payload["batteryPercent"] is None
    assert payload["isCharging"] is None
    assert payload["speedMph"] is None
    assert payload["movementState"] == "unknown"
    assert payload["lastUpdatedIso"] is None
    assert "tracker_missing" in payload["warnings"]


def test_unavailable_tracker_is_distinct_from_unknown() -> None:
    """HA unavailable and unknown states remain distinct in the contract."""
    member = make_member()
    unavailable = build_payload(
        member,
        {"device_tracker.test_phone": make_state("device_tracker.test_phone", "unavailable")},
    )
    unknown = build_payload(
        member,
        {"device_tracker.test_phone": make_state("device_tracker.test_phone", "unknown")},
    )

    assert unavailable["signalQuality"] == "unavailable"
    assert unknown["signalQuality"] == "unknown"
    assert unavailable["location"] is None
    assert unknown["location"] is None


def test_sharing_paused_hides_location_and_speed() -> None:
    """Pausing integration-level sharing removes sensitive live telemetry."""
    member = make_member()
    member.sharing_enabled = False
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "not_home",
            {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 20, "speed": 10},
        ),
        "sensor.test_phone_battery_level": make_state(
            "sensor.test_phone_battery_level", "60", {"unit_of_measurement": "%"}
        ),
    }
    payload = build_payload(member, states)

    assert payload["sharingEnabled"] is False
    assert payload["signalQuality"] == "paused"
    assert payload["location"] is None
    assert payload["speedMph"] is None
    assert payload["locationUpdatedIso"] is None
    assert payload["movementState"] == "unknown"
    assert payload["batteryPercent"] == 60  # battery is not a location


def test_real_zone_match_and_home_distance() -> None:
    """Zone names and distance come from real HA zone geometry."""
    member = make_member(
        battery_entity_id=None,
        charging_entity_id=None,
        activity_entity_id=None,
        speed_entity_id=None,
    )
    zones = [
        {
            "id": "zone.home",
            "name": "Home",
            "category": "home",
            "lat": 45.5231,
            "lng": -122.6819,
            "radiusMeters": 150,
            "readOnly": True,
        }
    ]
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "home",
            {"latitude": 45.5231, "longitude": -122.6819, "gps_accuracy": 8},
        )
    }
    payload = build_payload(member, states, zones=zones)

    assert payload["zoneId"] == "zone.home"
    assert payload["zoneName"] == "Home"
    assert payload["distanceFromHomeMiles"] == 0.0


def test_speed_alone_does_not_claim_movement() -> None:
    """Speed is not an activity sensor and must not create a movement label."""
    member = make_member(activity_entity_id=None)
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "not_home",
            {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 20},
        ),
        "sensor.test_phone_speed": make_state(
            "sensor.test_phone_speed", "35", {"unit_of_measurement": "mph"}
        ),
    }
    payload = build_payload(member, states)

    assert payload["movementState"] == "unknown"
    assert payload["movementSource"] == "unknown"
    assert payload["speedSource"] == "speed_sensor"
    assert payload["speedMph"] == 35.0


def test_sensor_battery_state_maps_charging_status() -> None:
    """iOS-style battery_state sensors are supported without guessing."""
    member = make_member(
        charging_entity_id="sensor.test_phone_battery_state",
        activity_entity_id=None,
        speed_entity_id=None,
    )
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "home",
            {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 10},
        ),
        "sensor.test_phone_battery_state": make_state(
            "sensor.test_phone_battery_state", "Charging"
        ),
    }
    payload = build_payload(member, states)
    assert payload["isCharging"] is True
    assert payload["movementState"] == "unknown"


def test_geocoded_address_sensor_is_used_as_readable_label() -> None:
    """Companion geocoded-location state provides a real address label."""
    member = make_member(
        address_entity_id="sensor.test_phone_geocoded_location",
        activity_entity_id=None,
        speed_entity_id=None,
    )
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "not_home",
            {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 10},
        ),
        "sensor.test_phone_geocoded_location": make_state(
            "sensor.test_phone_geocoded_location",
            "1 Test Street, Testville",
            {
                "thoroughfare": "Test Street",
                "sub_thoroughfare": "1",
                "locality": "Testville",
                "administrative_area": "Test State",
                "country": "Testland",
            },
        ),
    }
    payload = build_payload(member, states)

    assert payload["addressLabel"] == "Testville, Test State, Testland"
    assert payload["locationLabel"] == "Testville, Test State, Testland"
    assert payload["addressStreet"] == "1 Test Street"
    assert payload["addressCity"] == "Testville"
    assert payload["addressRegion"] == "Test State"
    assert payload["addressCountry"] == "Testland"
    assert payload["currentStreet"] == "1 Test Street"
    assert payload["sensors"]["address"]["status"] == "available"


def test_zone_name_has_priority_over_address_label() -> None:
    """A named HA zone is the primary location, with street secondary."""
    member = make_member(
        address_entity_id="sensor.test_phone_geocoded_location",
        activity_entity_id=None,
        speed_entity_id=None,
    )
    zones = [
        {
            "id": "zone.home",
            "name": "Home",
            "category": "home",
            "lat": 45.5,
            "lng": -122.6,
            "radiusMeters": 150,
            "readOnly": True,
        }
    ]
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "home",
            {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 8},
        ),
        "sensor.test_phone_geocoded_location": make_state(
            "sensor.test_phone_geocoded_location",
            "Home",
            {
                "thoroughfare": "Test Street",
                "sub_thoroughfare": "1",
                "locality": "Testville",
                "administrative_area": "Test State",
                "country": "Testland",
            },
        ),
    }
    payload = build_payload(member, states, zones=zones)

    assert payload["locationLabel"] == "Home"
    assert payload["addressLabel"] == "Testville, Test State, Testland"
    assert payload["addressStreet"] == "1 Test Street"


def test_stale_address_is_never_presented_as_current() -> None:
    """An old geocoded address is hidden, not shown as the current place."""
    member = make_member(
        address_entity_id="sensor.test_phone_geocoded_location",
        activity_entity_id=None,
        speed_entity_id=None,
    )
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "not_home",
            {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 10},
        ),
        "sensor.test_phone_geocoded_location": make_state(
            "sensor.test_phone_geocoded_location",
            "Old Street",
            {
                "thoroughfare": "Old Street",
                "locality": "Old City",
                "administrative_area": "Old State",
                "country": "Old Country",
            },
            age_minutes=30,
        ),
    }
    payload = build_payload(member, states, stale_after_minutes=15)

    assert payload["addressLabel"] is None
    assert payload["addressStreet"] is None
    assert payload["locationLabel"] is None
    assert payload["addressStale"] is True
    assert "address_stale" in payload["warnings"]


def test_missing_structured_address_attributes_do_not_fabricate_street() -> None:
    """The state string may be a fallback display, but no street is invented."""
    member = make_member(
        address_entity_id="sensor.test_phone_geocoded_location",
        activity_entity_id=None,
        speed_entity_id=None,
    )
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "not_home",
            {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 10},
        ),
        "sensor.test_phone_geocoded_location": make_state(
            "sensor.test_phone_geocoded_location", "Some readable address"
        ),
    }
    payload = build_payload(member, states)

    assert payload["addressLabel"] == "Some readable address"
    assert payload["addressStreet"] is None
    assert payload["addressCity"] is None
    assert payload["addressRegion"] is None
    assert payload["addressCountry"] is None


def test_unknown_activity_sensor_does_not_show_movement() -> None:
    """An activity sensor reporting unknown must not produce a movement claim."""
    member = make_member(activity_entity_id="sensor.test_phone_activity")
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "not_home",
            {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 10},
        ),
        "sensor.test_phone_activity": make_state("sensor.test_phone_activity", "unknown"),
    }
    payload = build_payload(member, states)

    assert payload["movementState"] == "unknown"
    assert payload["movementSource"] == "unknown"


def test_unchanged_address_with_matching_location_stays_current() -> None:
    """An unchanged geocoded address is valid when its coordinates still match."""
    member = make_member(
        address_entity_id="sensor.test_phone_geocoded_location",
        activity_entity_id=None,
        speed_entity_id=None,
    )
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "not_home",
            {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 10},
        ),
        "sensor.test_phone_geocoded_location": make_state(
            "sensor.test_phone_geocoded_location",
            "1 Test Street, Testville",
            {
                "Location": "45.5, -122.6",
                "thoroughfare": "Test Street",
                "sub_thoroughfare": "1",
                "locality": "Testville",
                "administrative_area": "Test State",
                "country": "Testland",
            },
            age_minutes=120,
        ),
    }
    payload = build_payload(member, states, stale_after_minutes=15)

    assert payload["addressLabel"] == "Testville, Test State, Testland"
    assert payload["addressStale"] is False


def test_address_for_old_coordinates_is_not_shown() -> None:
    """A geocoded address for a different location is treated as stale."""
    member = make_member(
        address_entity_id="sensor.test_phone_geocoded_location",
        activity_entity_id=None,
        speed_entity_id=None,
    )
    states = {
        "device_tracker.test_phone": make_state(
            "device_tracker.test_phone",
            "not_home",
            {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 10},
        ),
        "sensor.test_phone_geocoded_location": make_state(
            "sensor.test_phone_geocoded_location",
            "Old address",
            {
                "Location": "40.0, -100.0",
                "thoroughfare": "Old Street",
                "locality": "Old City",
                "administrative_area": "Old State",
                "country": "Old Country",
            },
            age_minutes=1,
        ),
    }
    payload = build_payload(member, states, stale_after_minutes=15)

    assert payload["addressLabel"] is None
    assert payload["addressStale"] is True
    assert "address_stale" in payload["warnings"]
