"""Coordinator enrollment, mapping and sharing tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from custom_components.xlab_family_locator.const import DOMAIN
from custom_components.xlab_family_locator.models import MemberValidationError
from custom_components.xlab_family_locator.trips import TripRecord, TripSegment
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


async def test_ha_unit_preferences_are_the_default(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_admin_user
) -> None:
    from homeassistant.util.unit_system import METRIC_SYSTEM, US_CUSTOMARY_SYSTEM

    add_phone_states(hass)
    data = hass.data[DOMAIN][config_entry.entry_id]
    await data.async_add_member(member_payload())

    hass.config.units = US_CUSTOMARY_SYSTEM
    snapshot = data.snapshot_for_user(hass_admin_user)
    assert snapshot["settings"]["unitSystem"] == "imperial"
    assert snapshot["settings"]["unitSystemSource"] == "home_assistant"

    hass.config.units = METRIC_SYSTEM
    snapshot = data.snapshot_for_user(hass_admin_user)
    assert snapshot["settings"]["unitSystem"] == "metric"

    await data.async_update_settings({"unit_system": "imperial"})
    snapshot = data.snapshot_for_user(hass_admin_user)
    assert snapshot["settings"]["unitSystemSource"] == "imperial"


async def test_map_source_requires_explicit_consent(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_admin_user
) -> None:
    add_phone_states(hass)
    data = hass.data[DOMAIN][config_entry.entry_id]

    with pytest.raises(MemberValidationError, match="consent"):
        await data.async_set_map_source(
            source="openfreemap_dark",
            tile_url="",
            attribution="© OpenStreetMap contributors · OpenMapTiles · OpenFreeMap",
            external_tiles_consent=False,
        )

    await data.async_set_map_source(
        source="openfreemap_dark",
        tile_url="",
        attribution="© OpenStreetMap contributors · OpenMapTiles · OpenFreeMap",
        external_tiles_consent=True,
    )
    snapshot = data.snapshot_for_user(hass_admin_user)
    assert snapshot["settings"]["mapSource"] == "openfreemap_dark"
    assert snapshot["settings"]["mapSourceConfigured"] == "openfreemap_dark"
    assert snapshot["settings"]["mapStyleUrl"] == "https://tiles.openfreemap.org/styles/dark"
    assert snapshot["settings"]["externalTilesConsent"] is True

    await data.async_set_map_source(
        source="openfreemap_light",
        tile_url="",
        attribution="",
        external_tiles_consent=True,
    )
    snapshot = data.snapshot_for_user(hass_admin_user)
    assert snapshot["settings"]["mapStyleUrl"] == "https://tiles.openfreemap.org/styles/liberty"

    with pytest.raises(MemberValidationError, match="placeholders"):
        await data.async_set_map_source(
            source="local_tiles",
            tile_url="https://maps.local/tiles",
            attribution="Local",
            external_tiles_consent=True,
        )

    await data.async_set_map_source(
        source="amoled",
        tile_url="",
        attribution="",
        external_tiles_consent=False,
    )
    snapshot = data.snapshot_for_user(hass_admin_user)
    assert snapshot["settings"]["mapSource"] == "amoled"


async def test_legacy_carto_migrates_to_openfreemap_and_requires_consent(
    hass: HomeAssistant, entry_options: dict, hass_admin_user
) -> None:
    entry_options["external_tiles_consent"] = True
    entry_options["map_source"] = "carto_dark"
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="xLab Family Locator",
        data={},
        options=entry_options,
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    data = hass.data[DOMAIN][entry.entry_id]

    assert entry.options["map_source"] == "openfreemap_dark"
    assert entry.options["external_tiles_consent"] is False
    assert data.options["external_tiles_consent"] is False
    snapshot = data.snapshot_for_user(hass_admin_user)
    assert snapshot["settings"]["mapSource"] == "amoled"
    assert snapshot["settings"]["mapSourceConfigured"] == "openfreemap_dark"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_map_without_consent_falls_back_to_amoled(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_admin_user
) -> None:
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            "map_source": "openfreemap_dark",
            "external_tiles_consent": False,
        },
    )
    await hass.async_block_till_done()
    data = hass.data[DOMAIN][config_entry.entry_id]
    snapshot = data.snapshot_for_user(hass_admin_user)
    assert snapshot["settings"]["mapSource"] == "amoled"
    assert snapshot["settings"]["mapSourceConfigured"] == "openfreemap_dark"
    assert snapshot["settings"]["externalTilesConsent"] is False


async def test_active_trip_routes_respect_history_permissions(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_admin_user,
    hass_read_only_user,
) -> None:
    add_phone_states(hass)
    data = hass.data[DOMAIN][config_entry.entry_id]
    member = await data.async_add_member(member_payload())

    now = datetime.now(UTC)
    data.trip_manager.store.trips.append(
        TripRecord(
            id="trip_active",
            member_id=member.id,
            status="active",
            started_at=now,
            ended_at=None,
            start_label="Recorded location",
            end_label="In progress",
            start_place_id=None,
            end_place_id=None,
            duration_minutes=10,
            distance_miles=1.2,
            avg_speed_mph=7,
            max_speed_mph=12,
            max_speed_source="native",
            movement_type="driving",
            movement_source="activity_sensor",
            recorded_points=3,
            data_completeness_percent=100,
            start_address=None,
            end_address=None,
            segments=[
                TripSegment(
                    id="segment_0",
                    coordinates=[[-122.6, 45.5], [-122.59, 45.51]],
                )
            ],
        )
    )

    # Admin sees the active trip; viewers do not when history is admin-only.
    assert data.snapshot_for_user(hass_admin_user)["trips"]
    assert data.snapshot_for_user(hass_read_only_user)["trips"] == []

    # Allowing viewers is still not enough without member history visibility.
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            "allow_non_admin_viewers": True,
            "trip_history_visibility": "viewers",
        },
    )
    await hass.async_block_till_done()
    viewer_snapshot = data.snapshot_for_user(hass_read_only_user)
    assert viewer_snapshot["trips"][0]["id"] == "trip_active"
    assert viewer_snapshot["members"][0]["activeTripId"] == "trip_active"


async def test_history_permission_is_rechecked_after_async_query(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_read_only_user,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A revocation during a Recorder query must prevent returning results."""
    from custom_components.xlab_family_locator.trip_manager import HistoryQuery

    add_phone_states(hass)
    data = hass.data[DOMAIN][config_entry.entry_id]
    member = await data.async_add_member(member_payload())
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            "allow_non_admin_viewers": True,
            "trip_history_visibility": "viewers",
        },
    )
    await hass.async_block_till_done()

    async def revoke_during_query(*_args, **_kwargs):
        current = data.store.get_member(member.id)
        assert current is not None
        data.store.replace_member(
            current.apply_update({"history_shared": False}, existing=data.store.members)
        )
        return HistoryQuery([], recorder_available=False)

    monkeypatch.setattr(data.trip_manager, "async_query_member", revoke_during_query)
    now = datetime.now(UTC)
    with pytest.raises(PermissionError):
        await data.async_query_trips(
            hass_read_only_user,
            member_id=member.id,
            start=now - timedelta(hours=1),
            end=now,
            offset=0,
            limit=50,
        )


async def test_attribute_only_tracker_updates_are_observed(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """GPS attribute changes while state stays not_home must reach trip sampling."""
    add_phone_states(hass)
    data = hass.data[DOMAIN][config_entry.entry_id]
    member = await data.async_add_member(member_payload())
    await hass.async_block_till_done()
    first = len(data.trip_manager._live_samples.get(member.id, []))

    hass.states.async_set(
        "device_tracker.phone",
        "not_home",
        {
            "friendly_name": "Phone",
            "latitude": 45.51,
            "longitude": -122.59,
            "gps_accuracy": 12,
        },
    )
    await hass.async_block_till_done()
    assert len(data.trip_manager._live_samples.get(member.id, [])) > first
