"""Historical sample construction through bounded Recorder-shaped states."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from custom_components.xlab_family_locator import history as history_module
from custom_components.xlab_family_locator.history import async_get_history_samples
from custom_components.xlab_family_locator.models import MemberConfig
from custom_components.xlab_family_locator.trips import TripSettings
from homeassistant.core import HomeAssistant, State

START = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)


def member(**overrides: object) -> MemberConfig:
    data = {
        "id": "member_1",
        "name": "Test Person",
        "role": "member",
        "platform": "android",
        "device_model": "Test Phone",
        "tracker_entity_id": "device_tracker.phone",
    }
    data.update(overrides)
    return MemberConfig(**data)  # type: ignore[arg-type]


def tracker_state(minutes: int, lat: float = 45.5, lng: float = -122.6) -> State:
    return State(
        "device_tracker.phone",
        "not_home",
        {
            "latitude": lat,
            "longitude": lng,
            "gps_accuracy": 12,
            "speed": 10,
        },
        last_changed=START + timedelta(minutes=minutes),
        last_updated=START + timedelta(minutes=minutes),
    )


def address_state(
    minutes: int,
    *,
    lat: float = 45.5,
    lng: float = -122.6,
    city: str = "Testville",
) -> State:
    return State(
        "sensor.phone_geocoded_location",
        "1 Test Street",
        {
            "Location": [lat, lng],
            "Street Number": "1",
            "Street": "Test Street",
            "City": city,
            "Region": "Test State",
            "Country": "Testland",
        },
        last_changed=START + timedelta(minutes=minutes),
        last_updated=START + timedelta(minutes=minutes),
    )


async def test_builds_samples_with_historical_geocoded_address(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    states = {
        "device_tracker.phone": [tracker_state(0), tracker_state(4)],
        "sensor.phone_geocoded_location": [
            address_state(0),
            address_state(4),
        ],
    }

    async def fake_query(_hass, entity_id, _start, _end):
        return states.get(entity_id, []), False

    monkeypatch.setattr(history_module, "recorder_is_available", lambda _hass: True)
    monkeypatch.setattr(history_module, "_query_states", fake_query)

    result = await async_get_history_samples(
        hass,
        member(address_entity_id="sensor.phone_geocoded_location"),
        START,
        START + timedelta(minutes=10),
        zones=[],
        settings=TripSettings(),
    )

    assert len(result.samples) == 2
    assert result.address_available is True
    assert result.samples[0].address_label == "Testville, Test State, Testland"
    assert result.samples[0].address_street == "1 Test Street"
    assert result.samples[0].speed_mph == pytest.approx(22.369, rel=1e-3)
    assert result.samples[0].speed_source == "device_tracker"


async def test_hides_address_when_location_does_not_match(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_query(_hass, entity_id, _start, _end):
        if entity_id == "device_tracker.phone":
            return [tracker_state(0)], False
        return [address_state(0, lat=10.0, lng=10.0)], False

    monkeypatch.setattr(history_module, "recorder_is_available", lambda _hass: True)
    monkeypatch.setattr(history_module, "_query_states", fake_query)

    result = await async_get_history_samples(
        hass,
        member(address_entity_id="sensor.phone_geocoded_location"),
        START,
        START + timedelta(minutes=10),
        zones=[],
        settings=TripSettings(),
    )

    assert result.samples[0].address_label is None
    assert result.samples[0].address_street is None


async def test_recorder_unavailable_is_reported_without_blocking(
    hass: HomeAssistant,
) -> None:
    result = await async_get_history_samples(
        hass,
        member(),
        START,
        START + timedelta(minutes=10),
        zones=[],
        settings=TripSettings(),
    )
    assert result.recorder_available is False
    assert result.samples == []
    assert "Recorder" in (result.message or "")


async def test_invalid_coordinates_are_not_returned(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = State(
        "device_tracker.phone",
        "not_home",
        {"latitude": 200, "longitude": 999},
        last_changed=START,
        last_updated=START,
    )

    async def fake_query(_hass, entity_id, _start, _end):
        return ([broken] if entity_id == "device_tracker.phone" else []), False

    monkeypatch.setattr(history_module, "recorder_is_available", lambda _hass: True)
    monkeypatch.setattr(history_module, "_query_states", fake_query)

    result = await async_get_history_samples(
        hass,
        member(),
        START,
        START + timedelta(minutes=10),
        zones=[],
        settings=TripSettings(),
    )
    assert result.samples == []
    assert "No historical GPS" in (result.message or "")


async def test_history_uses_all_state_updates_not_only_state_changes(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GPS attribute changes must survive Recorder retrieval."""
    calls: list[tuple] = []

    def fake_significant_states(*args):
        calls.append(args)
        return {"device_tracker.phone": [tracker_state(0)]}

    class FakeRecorder:
        async def async_add_executor_job(self, func, *args):
            return func(*args)

    monkeypatch.setattr(history_module.history, "get_significant_states", fake_significant_states)
    monkeypatch.setattr(history_module, "get_instance", lambda _hass: FakeRecorder())

    states, truncated = await history_module._query_states(
        hass, "device_tracker.phone", START, START + timedelta(minutes=15)
    )

    assert states
    assert truncated is False
    assert calls
    # entity_ids, filters, include_start_state, significant_changes_only
    assert calls[0][3] == ["device_tracker.phone"]
    assert calls[0][6] is False


async def test_address_is_matched_just_after_gps_sample(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Companion address updates may arrive a few seconds after the GPS fix."""

    async def fake_query(_hass, entity_id, _start, _end):
        if entity_id == "device_tracker.phone":
            return [tracker_state(0)], False
        return [address_state(1)], False

    monkeypatch.setattr(history_module, "recorder_is_available", lambda _hass: True)
    monkeypatch.setattr(history_module, "_query_states", fake_query)

    result = await async_get_history_samples(
        hass,
        member(address_entity_id="sensor.phone_geocoded_location"),
        START,
        START + timedelta(minutes=10),
        zones=[],
        settings=TripSettings(),
    )

    assert result.samples[0].address_label == "Testville, Test State, Testland"
