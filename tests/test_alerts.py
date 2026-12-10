"""Synthetic smart-alert, geofence and notification tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from custom_components.xlab_family_locator import alert_manager as alert_manager_module
from custom_components.xlab_family_locator.alert_manager import AlertManager
from custom_components.xlab_family_locator.alert_store import AlertStore
from custom_components.xlab_family_locator.alerts import (
    AlertRule,
    AlertValidationError,
    CustomPlace,
    within_active_window,
)
from custom_components.xlab_family_locator.const import DEFAULT_OPTIONS
from custom_components.xlab_family_locator.models import MemberConfig
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util


def options(**overrides: Any) -> dict[str, Any]:
    data = dict(DEFAULT_OPTIONS)
    data.update(
        {
            "alert_geofence_dwell_minutes": 0,
            "alert_max_accuracy_meters": 100,
            "alert_include_place_names": True,
            "alert_history_retention_days": 90,
            "stale_after_minutes": 15,
        }
    )
    data.update(overrides)
    return data


def member(**overrides: Any) -> MemberConfig:
    data: dict[str, Any] = {
        "id": "member_1",
        "name": "Rosy Example",
        "role": "member",
        "platform": "android",
        "device_model": "Test Phone",
        "tracker_entity_id": "device_tracker.phone",
        "battery_entity_id": "sensor.phone_battery",
        "charging_entity_id": "binary_sensor.phone_charging",
        "consent_given": True,
        "sharing_enabled": True,
    }
    data.update(overrides)
    return MemberConfig(**data)


def set_location(hass: HomeAssistant, lat: float, lng: float, accuracy: float = 10) -> None:
    hass.states.async_set(
        "device_tracker.phone",
        "not_home",
        {"latitude": lat, "longitude": lng, "gps_accuracy": accuracy},
    )


def set_battery(hass: HomeAssistant, level: int, charging: bool = False) -> None:
    hass.states.async_set(
        "sensor.phone_battery",
        str(level),
        {"unit_of_measurement": "%", "device_class": "battery"},
    )
    hass.states.async_set(
        "binary_sensor.phone_charging",
        "on" if charging else "off",
        {"device_class": "battery_charging"},
    )


async def setup_manager(
    hass: HomeAssistant, people: list[MemberConfig], **option_overrides: Any
) -> AlertManager:
    store = AlertStore(hass, "alert_test")
    manager = AlertManager(hass, store)
    await manager.async_start(people, options(**option_overrides))
    return manager


async def add_place(manager: AlertManager) -> CustomPlace:
    return await manager.async_add_place(
        {
            "name": "School",
            "lat": 45.5,
            "lng": -122.6,
            "radius_meters": 200,
            "icon": "mdi:school",
            "description": "Synthetic test place",
        }
    )


async def add_rule(
    manager: AlertManager,
    people: list[MemberConfig],
    place_id: str,
    alert_type: str = "arrival",
    **overrides: Any,
) -> AlertRule:
    data: dict[str, Any] = {
        "name": f"{alert_type} rule",
        "member_id": people[0].id,
        "alert_type": alert_type,
        "place_id": place_id,
        "recipient_member_ids": [people[0].id],
        "days": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
        "cooldown_minutes": 0,
    }
    data.update(overrides)
    return await manager.async_add_alert(data, people)


@pytest.fixture
def notifications(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    async def fake_send(_hass, recipient, *, title, message, data=None):
        calls.append(
            {
                "recipient": recipient.id,
                "title": title,
                "message": message,
                "data": data,
            }
        )
        return True, None

    monkeypatch.setattr(alert_manager_module, "async_send_companion_notification", fake_send)
    return calls


async def test_arrival_and_departure_hysteresis(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    await add_rule(manager, [person], place.id, "arrival")
    await add_rule(manager, [person], place.id, "departure")

    now = datetime.now(UTC)
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(person, [person], options(), now)
    assert notifications == []
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=1))
    assert len(notifications) == 1
    assert "arrived at School" in notifications[0]["message"]

    set_location(hass, 45.4, -122.7)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=2))
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=3))
    assert len(notifications) == 2
    assert "left School" in notifications[1]["message"]


async def test_boundary_drift_does_not_fire(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    await add_rule(manager, [person], place.id, "arrival")
    now = datetime.now(UTC)
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(person, [person], options(), now)
    set_location(hass, 45.4, -122.7)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=1))
    assert notifications == []


async def test_stale_or_unknown_location_does_not_depart(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.5001, -122.6001)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    await add_rule(manager, [person], place.id, "departure")
    hass.states.async_set("device_tracker.phone", "unavailable", {})
    now = datetime.now(UTC)
    await manager.async_evaluate_member(person, [person], options(), now)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=5))
    assert notifications == []


async def test_battery_threshold_crossing_charging_and_recovery(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.5, -122.6)
    set_battery(hass, 50)
    manager = await setup_manager(hass, [person])
    rule = await add_rule(
        manager,
        [person],
        None,  # type: ignore[arg-type]
        "low_battery",
        battery_threshold=15,
    )
    now = datetime.now(UTC)
    set_battery(hass, 10)
    await manager.async_evaluate_member(person, [person], options(), now)
    assert len(notifications) == 1
    assert "below 15%" in notifications[0]["message"]

    # No repeat while the threshold remains active.
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=1))
    assert len(notifications) == 1

    # Charging resets the alert without notification.
    set_battery(hass, 10, charging=True)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=2))
    set_battery(hass, 8)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=3))
    assert len(notifications) == 2
    assert manager.store.get_alert(rule.id) is not None


async def test_notification_failure_is_recorded_without_retry_storm(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    async def failing_send(*_args, **_kwargs):
        calls.append("attempt")
        return False, "Companion target unavailable"

    monkeypatch.setattr(alert_manager_module, "async_send_companion_notification", failing_send)
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    await add_rule(manager, [person], place.id, "arrival")
    now = datetime.now(UTC)
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(person, [person], options(), now)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=1))
    assert len(calls) == 1
    assert manager.store.history[0].result == "failed"
    assert "target unavailable" in (manager.store.history[0].failure_reason or "")


async def test_consent_revocation_prevents_delivery(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    await add_rule(manager, [person], place.id, "arrival")
    revoked = member(consent_given=False, sharing_enabled=False)
    now = datetime.now(UTC)
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(revoked, [revoked], options(), now)
    await manager.async_evaluate_member(revoked, [revoked], options(), now + timedelta(seconds=1))
    assert notifications == []


async def test_restart_baseline_does_not_fire_arrival(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.5001, -122.6001)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    await add_rule(manager, [person], place.id, "arrival")
    await manager.async_evaluate_member(person, [person], options(), datetime.now(UTC))
    assert notifications == []


async def test_custom_place_validation_and_persistence(hass: HomeAssistant) -> None:
    manager = await setup_manager(hass, [member()])
    place = await add_place(manager)
    assert manager.store.get_place(place.id) is not None
    with pytest.raises(AlertValidationError):
        await manager.async_add_place({"name": "", "lat": 0, "lng": 0, "radius_meters": 100})
    await manager.async_stop()
    reloaded = AlertManager(hass, AlertStore(hass, "alert_test"))
    await reloaded.async_start([member()], options())
    assert reloaded.store.get_place(place.id) is not None


async def test_alert_validation_rejects_unknown_place_and_recipient(
    hass: HomeAssistant,
) -> None:
    person = member()
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    with pytest.raises(AlertValidationError):
        await manager.async_add_alert(
            {
                "name": "Bad",
                "member_id": person.id,
                "alert_type": "arrival",
                "place_id": "place_missing",
                "recipient_member_ids": [person.id],
            },
            [person],
        )
    with pytest.raises(AlertValidationError):
        await manager.async_add_alert(
            {
                "name": "Bad recipient",
                "member_id": person.id,
                "alert_type": "arrival",
                "place_id": place.id,
                "recipient_member_ids": ["unknown"],
            },
            [person],
        )


async def test_location_health_alerts_and_restore(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.5, -122.6)
    manager = await setup_manager(hass, [person])
    await manager.async_add_alert(
        {
            "name": "Stale",
            "member_id": person.id,
            "alert_type": "location_unavailable",
            "unavailable_minutes": 5,
            "recipient_member_ids": [person.id],
        },
        [person],
    )
    await manager.async_add_alert(
        {
            "name": "Restored",
            "member_id": person.id,
            "alert_type": "location_restored",
            "unavailable_minutes": 5,
            "recipient_member_ids": [person.id],
        },
        [person],
    )
    now = datetime.now(UTC)
    hass.states.async_set("device_tracker.phone", "unavailable", {})
    await manager.async_evaluate_member(person, [person], options(), now)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=6))
    assert any("unavailable" in call["message"].lower() for call in notifications)
    set_location(hass, 45.5, -122.6)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=7))
    assert any("resumed" in call["message"].lower() for call in notifications)


def test_midnight_crossing_window_uses_previous_weekday() -> None:
    rule = AlertRule(
        id="alert_1",
        name="Night",
        member_id="member_1",
        alert_type="location_unavailable",
        days=["mon"],
        active_start="22:00",
        active_end="02:00",
        recipient_member_ids=["member_1"],
    )
    tuesday_1am = datetime(2026, 1, 6, 1, 0, tzinfo=UTC)  # Tuesday
    assert within_active_window(rule, tuesday_1am) is True
    monday_11pm = datetime(2026, 1, 5, 23, 0, tzinfo=UTC)
    assert within_active_window(rule, monday_11pm) is True
    tuesday_3am = datetime(2026, 1, 6, 3, 0, tzinfo=UTC)
    assert within_active_window(rule, tuesday_3am) is False


def test_history_retention_and_clear(hass: HomeAssistant) -> None:
    store = AlertStore(hass, "history_test")
    assert store.history == []
    store.clear_history()
    assert store.history == []


async def test_scheduled_arrival_and_departure_fire_once_per_occurrence(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    local_now = dt_util.now()
    scheduled = (local_now - timedelta(minutes=1)).strftime("%H:%M")
    now = datetime.now(UTC)
    await add_rule(
        manager,
        [person],
        place.id,
        "scheduled_arrival",
        scheduled_time=scheduled,
        grace_minutes=0,
        cooldown_minutes=0,
    )
    await manager.async_evaluate_member(person, [person], options(), now)
    assert len(notifications) == 1
    assert "has not arrived at School" in notifications[0]["message"]
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=1))
    assert len(notifications) == 1


async def test_scheduled_departure_reports_still_present(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.5001, -122.6001)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    local_now = dt_util.now()
    scheduled = (local_now - timedelta(minutes=1)).strftime("%H:%M")
    await add_rule(
        manager,
        [person],
        place.id,
        "scheduled_departure",
        scheduled_time=scheduled,
        grace_minutes=0,
        cooldown_minutes=0,
    )
    await manager.async_evaluate_member(person, [person], options(), datetime.now(UTC))
    assert len(notifications) == 1
    assert "has not left School" in notifications[0]["message"]


async def test_weekday_exclusion_prevents_scheduled_alert(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    local_now = dt_util.now()
    scheduled = (local_now - timedelta(minutes=1)).strftime("%H:%M")
    today = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"][local_now.weekday()]
    other_days = [day for day in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"] if day != today]
    await add_rule(
        manager,
        [person],
        place.id,
        "scheduled_arrival",
        scheduled_time=scheduled,
        days=other_days,
        cooldown_minutes=0,
    )
    await manager.async_evaluate_member(person, [person], options(), datetime.now(UTC))
    assert notifications == []


async def test_notification_cooldown_suppresses_repeated_rule(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    rule = await add_rule(manager, [person], place.id, "arrival", cooldown_minutes=60)
    now = datetime.now(UTC)
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(person, [person], options(), now)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=1))
    assert len(notifications) == 1
    rule.last_triggered_at = now.isoformat()
    set_location(hass, 45.4, -122.7)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=2))
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=3))
    assert len(notifications) == 1


def test_overlapping_zones_prefer_smallest_containing_zone() -> None:
    from custom_components.xlab_family_locator.state import find_zone

    zones = [
        {"id": "zone.large", "name": "Large", "lat": 45.5, "lng": -122.6, "radiusMeters": 1000},
        {"id": "zone.small", "name": "Small", "lat": 45.5, "lng": -122.6, "radiusMeters": 100},
    ]
    assert find_zone(45.5, -122.6, zones)["id"] == "zone.small"


def test_dst_transition_time_window_remains_local() -> None:
    from zoneinfo import ZoneInfo

    rule = AlertRule(
        id="alert_dst",
        name="DST",
        member_id="member_1",
        alert_type="location_unavailable",
        days=["sun"],
        active_start="00:00",
        active_end="23:59",
        recipient_member_ids=["member_1"],
    )
    before = datetime(2026, 3, 8, 1, 30, tzinfo=ZoneInfo("America/New_York"))
    after = datetime(2026, 3, 8, 3, 30, tzinfo=ZoneInfo("America/New_York"))
    assert within_active_window(rule, before) is True
    assert within_active_window(rule, after) is True


async def test_scheduled_unknown_location_does_not_claim_absence(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    local_now = dt_util.now()
    scheduled = (local_now - timedelta(minutes=1)).strftime("%H:%M")
    await add_rule(
        manager,
        [person],
        place.id,
        "scheduled_departure",
        scheduled_time=scheduled,
        grace_minutes=0,
        cooldown_minutes=0,
    )
    hass.states.async_set("device_tracker.phone", "unknown", {})
    await manager.async_evaluate_member(person, [person], options(), datetime.now(UTC))
    assert len(notifications) == 1
    message = notifications[0]["message"].lower()
    assert "could not be confirmed" in message
    assert "has not left" not in message


async def test_alert_creation_requires_participant_consent(hass: HomeAssistant) -> None:
    person = member(consent_given=False)
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    with pytest.raises(AlertValidationError):
        await manager.async_add_alert(
            {
                "name": "No consent",
                "member_id": person.id,
                "alert_type": "arrival",
                "place_id": place.id,
                "recipient_member_ids": [person.id],
            },
            [person],
        )


async def test_notification_privacy_can_hide_place_names(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    await add_rule(manager, [person], place.id, "arrival")
    now = datetime.now(UTC)
    set_location(hass, 45.5001, -122.6001)
    privacy_options = options(alert_include_place_names=False)
    await manager.async_evaluate_member(person, [person], privacy_options, now)
    await manager.async_evaluate_member(
        person, [person], privacy_options, now + timedelta(seconds=1)
    )
    assert notifications
    assert "School" not in notifications[0]["message"]
    assert "a saved place" in notifications[0]["message"]
    assert notifications[0]["data"]["url"] == "/xlab-family-locator"


def test_alert_history_clear_and_retention(hass: HomeAssistant) -> None:
    from datetime import timedelta as _timedelta

    from custom_components.xlab_family_locator.alerts import AlertEvent

    store = AlertStore(hass, "history_clear")
    rule = AlertRule(
        id="alert_hist",
        name="Hist",
        member_id="member_1",
        alert_type="arrival",
        place_id=None,
        recipient_member_ids=["member_1"],
    )
    recent = AlertEvent.create(alert=rule, result="sent", place_name="School")
    old = AlertEvent.create(alert=rule, result="failed", place_name="School")
    old.occurred_at = (datetime.now(UTC) - _timedelta(days=100)).isoformat()
    store.add_history(recent)
    store.add_history(old)
    store.purge_history(30)
    assert len(store.history) == 1
    assert store.clear_history() == 1
    assert store.history == []
