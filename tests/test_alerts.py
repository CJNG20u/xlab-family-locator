"""Synthetic smart-alert, geofence and notification tests."""

from __future__ import annotations

import asyncio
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
        force_update=True,
    )


async def evaluate_fix(
    hass: HomeAssistant,
    manager: AlertManager,
    person: MemberConfig,
    people: list[MemberConfig],
    now: datetime,
    *,
    lat: float,
    lng: float,
    accuracy: float = 10,
    opts: dict[str, Any] | None = None,
) -> None:
    set_location(hass, lat, lng, accuracy)
    await manager.async_evaluate_member(person, people, opts or options(), now)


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


def seed_membership(
    manager: AlertManager,
    person: MemberConfig,
    place: CustomPlace,
    *,
    inside: bool,
    when: datetime | None = None,
) -> None:
    stamp = (when or (datetime.now(UTC) - timedelta(hours=1))).isoformat()
    runtime = manager.store.runtime_for_member(person.id)
    memberships = runtime.setdefault("memberships", {})
    memberships[place.id] = {
        "inside": inside,
        "candidate": None,
        "candidate_since": None,
        "candidate_samples": 0,
        "last_seen": stamp,
        "last_fix_iso": None,
        "last_changed_at": stamp,
    }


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
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=1))
    assert len(notifications) == 1
    assert "arrived at School" in notifications[0]["message"]

    set_location(hass, 45.4, -122.7)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=2))
    set_location(hass, 45.4, -122.7)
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
    set_location(hass, 45.5001, -122.6001)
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
    manager._started_at = datetime.now(UTC) - timedelta(hours=1)
    place = await add_place(manager)
    seed_membership(manager, person, place, inside=False)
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
    manager._started_at = datetime.now(UTC) - timedelta(hours=1)
    place = await add_place(manager)
    seed_membership(manager, person, place, inside=True)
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
    manager._started_at = datetime.now(UTC) - timedelta(hours=1)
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
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=1))
    assert len(notifications) == 1
    rule.last_triggered_at = now.isoformat()
    set_location(hass, 45.4, -122.7)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(seconds=2))
    set_location(hass, 45.4, -122.7)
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
    manager._started_at = datetime.now(UTC) - timedelta(hours=1)
    place = await add_place(manager)
    seed_membership(manager, person, place, inside=False)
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
    await manager.async_evaluate_member(
        person, [person], options(), datetime.now(UTC) + timedelta(minutes=11)
    )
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
    set_location(hass, 45.5001, -122.6001)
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


async def test_overlapping_geofences_track_membership_independently(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.55, -122.65)
    manager = await setup_manager(hass, [person])
    large = await manager.async_add_place(
        {
            "name": "Large",
            "lat": 45.5,
            "lng": -122.6,
            "radius_meters": 500,
            "icon": "mdi:map-marker",
        }
    )
    small = await manager.async_add_place(
        {
            "name": "Small",
            "lat": 45.5,
            "lng": -122.6,
            "radius_meters": 100,
            "icon": "mdi:map-marker",
        }
    )
    await add_rule(manager, [person], large.id, "arrival")
    await add_rule(manager, [person], large.id, "departure")
    await add_rule(manager, [person], small.id, "arrival")
    await add_rule(manager, [person], small.id, "departure")
    now = datetime.now(UTC)
    set_location(hass, 45.502, -122.602)  # inside large, outside small
    for offset in (0, 1):
        await evaluate_fix(
            hass,
            manager,
            person,
            [person],
            now + timedelta(seconds=offset),
            lat=45.502,
            lng=-122.602,
        )
    assert [call["message"].rsplit(" at ", 1)[0] for call in notifications] == [
        "Rosy arrived at Large"
    ]

    set_location(hass, 45.5, -122.6)  # enters small; remains inside large
    for offset in (2, 3):
        await evaluate_fix(
            hass,
            manager,
            person,
            [person],
            now + timedelta(seconds=offset),
            lat=45.5,
            lng=-122.6,
        )
    assert [call["message"].rsplit(" at ", 1)[0] for call in notifications] == [
        "Rosy arrived at Large",
        "Rosy arrived at Small",
    ]

    set_location(hass, 45.55, -122.65)
    for offset in (4, 5):
        await evaluate_fix(
            hass,
            manager,
            person,
            [person],
            now + timedelta(seconds=offset),
            lat=45.55,
            lng=-122.65,
        )
    assert [call["message"].rsplit(" at ", 1)[0] for call in notifications] == [
        "Rosy arrived at Large",
        "Rosy arrived at Small",
        "Rosy left Large",
        "Rosy left Small",
    ]


async def test_stale_gps_during_dwell_requires_fresh_evidence(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person], alert_geofence_dwell_minutes=2)
    place = await add_place(manager)
    await add_rule(manager, [person], place.id, "arrival")
    now = datetime.now(UTC)
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(
        person, [person], options(alert_geofence_dwell_minutes=2), now
    )
    hass.states.async_set("device_tracker.phone", "unavailable", {})
    await manager.async_evaluate_member(
        person,
        [person],
        options(alert_geofence_dwell_minutes=2),
        now + timedelta(minutes=1),
    )
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(
        person,
        [person],
        options(alert_geofence_dwell_minutes=2),
        now + timedelta(minutes=2),
    )
    assert notifications == []
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(
        person,
        [person],
        options(alert_geofence_dwell_minutes=2),
        now + timedelta(minutes=5),
    )
    assert len(notifications) == 1


async def test_location_health_rearms_after_recovery(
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
            "cooldown_minutes": 0,
            "recipient_member_ids": [person.id],
        },
        [person],
    )
    now = datetime.now(UTC)
    hass.states.async_set("device_tracker.phone", "unavailable", {})
    await manager.async_evaluate_member(person, [person], options(), now)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=6))
    assert len(notifications) == 1
    set_location(hass, 45.5, -122.6)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=7))
    hass.states.async_set("device_tracker.phone", "unavailable", {})
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=8))
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=14))
    assert len(notifications) == 2


async def test_location_restored_rule_works_without_unavailable_rule(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.5, -122.6)
    manager = await setup_manager(hass, [person])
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
    assert notifications == []
    set_location(hass, 45.5, -122.6)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=7))
    assert len(notifications) == 1
    assert "resumed" in notifications[0]["message"]


async def test_stale_threshold_uses_actual_last_gps_update(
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
            "unavailable_minutes": 15,
            "recipient_member_ids": [person.id],
        },
        [person],
    )
    set_location(hass, 45.5, -122.6)
    now = datetime.now(UTC)
    # The tracker state is old by 20 minutes even though staleness was only
    # observed on this evaluation.
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=20))
    assert len(notifications) == 1
    assert "not updated for 20 minutes" in notifications[0]["message"]


async def test_scheduled_after_reload_does_not_claim_missed_arrival(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    seed_membership(manager, person, place, inside=False)
    local_now = dt_util.now()
    scheduled = (local_now - timedelta(minutes=1)).strftime("%H:%M")
    await add_rule(
        manager,
        [person],
        place.id,
        "scheduled_arrival",
        scheduled_time=scheduled,
        grace_minutes=0,
        cooldown_minutes=0,
    )
    await manager.async_evaluate_member(person, [person], options(), datetime.now(UTC))
    assert len(notifications) == 1
    message = notifications[0]["message"].lower()
    assert "reloaded after the scheduled time" in message
    assert "has not arrived" not in message


async def test_consent_revoked_during_delivery_stops_pending_recipients(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = member()
    first = member(id="recipient_1", name="Recipient One")
    second = member(id="recipient_2", name="Recipient Two")
    people = [target, first, second]
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, people)
    manager._started_at = datetime.now(UTC) - timedelta(hours=1)
    manager.bind_member_provider(lambda: people)
    place = await add_place(manager)
    rule = await add_rule(
        manager,
        people,
        place.id,
        "arrival",
        recipient_member_ids=[first.id, second.id],
    )
    sends: list[str] = []

    async def send_and_revoke(_hass, recipient, **_kwargs):
        sends.append(recipient.id)
        target.sharing_enabled = False
        return True, None

    monkeypatch.setattr(
        alert_manager_module,
        "async_send_companion_notification",
        send_and_revoke,
    )
    now = datetime.now(UTC)
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(target, people, options(), now)
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(target, people, options(), now + timedelta(seconds=1))
    assert sends == [first.id]
    assert manager.store.history[0].result == "partial"
    assert "Authorization revoked" in (manager.store.history[0].failure_reason or "")
    assert manager.store.get_alert(rule.id) is not None


async def test_test_notification_rechecks_consent(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.5, -122.6)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    rule = await add_rule(manager, [person], place.id, "arrival")
    person.sharing_enabled = False
    with pytest.raises(AlertValidationError):
        await manager.async_test_notification(rule.id, [person], options())
    assert notifications == []


async def test_invalid_numeric_and_schedule_inputs_are_rejected(
    hass: HomeAssistant,
) -> None:
    person = member()
    manager = await setup_manager(hass, [person])
    for payload in (
        {"name": "NaN", "lat": float("nan"), "lng": 0, "radius_meters": 100},
        {"name": "Inf", "lat": 0, "lng": 0, "radius_meters": float("inf")},
        {"name": "Bad lat", "lat": 91, "lng": 0, "radius_meters": 100},
        {"name": "Bad lng", "lat": 0, "lng": 181, "radius_meters": 100},
        {"name": "Bad radius", "lat": 0, "lng": 0, "radius_meters": 5},
    ):
        with pytest.raises(AlertValidationError):
            await manager.async_add_place(payload)
    place = await add_place(manager)
    base = {
        "name": "Bad alert",
        "member_id": person.id,
        "alert_type": "low_battery",
        "recipient_member_ids": [person.id],
    }
    with pytest.raises(AlertValidationError):
        await manager.async_add_alert({**base, "battery_threshold": 15.5}, [person])
    with pytest.raises(AlertValidationError):
        await manager.async_add_alert({**base, "cooldown_minutes": float("nan")}, [person])
    with pytest.raises(AlertValidationError):
        await manager.async_add_alert(
            {
                "name": "Bad schedule",
                "member_id": person.id,
                "alert_type": "scheduled_arrival",
                "place_id": place.id,
                "scheduled_time": "25:00",
                "recipient_member_ids": [person.id],
            },
            [person],
        )
    with pytest.raises(AlertValidationError):
        await manager.async_add_alert({**base, "grace_minutes": -1}, [person])


async def test_scheduled_grace_and_exception_are_respected(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    manager._started_at = datetime.now(UTC) - timedelta(hours=1)
    place = await add_place(manager)
    seed_membership(manager, person, place, inside=False)
    local_now = dt_util.now()
    scheduled_dt = local_now - timedelta(minutes=2)
    scheduled = scheduled_dt.strftime("%H:%M")
    await add_rule(
        manager,
        [person],
        place.id,
        "scheduled_arrival",
        scheduled_time=scheduled,
        grace_minutes=5,
        cooldown_minutes=0,
    )
    await manager.async_evaluate_member(person, [person], options(), datetime.now(UTC))
    assert notifications == []
    await manager.async_evaluate_member(
        person, [person], options(), datetime.now(UTC) + timedelta(minutes=4)
    )
    assert len(notifications) == 1

    notifications.clear()
    today = local_now.date().isoformat()
    await manager.async_add_alert(
        {
            "name": "Exception",
            "member_id": person.id,
            "alert_type": "scheduled_arrival",
            "place_id": place.id,
            "scheduled_time": scheduled,
            "exception_dates": [today],
            "recipient_member_ids": [person.id],
            "cooldown_minutes": 0,
        },
        [person],
    )
    await manager.async_evaluate_member(
        person, [person], options(), datetime.now(UTC) + timedelta(minutes=10)
    )
    assert notifications == []


async def test_repeated_same_fix_never_counts_as_new_dwell_sample(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.4, -122.7)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    await add_rule(manager, [person], place.id, "arrival")
    now = datetime.now(UTC)
    set_location(hass, 45.5001, -122.6001)
    for offset in (0, 1, 2, 3, 4):
        # Unrelated battery/timer evaluations reuse the same GPS timestamp.
        if offset:
            set_battery(hass, 50 - offset)
        await manager.async_evaluate_member(
            person, [person], options(), now + timedelta(minutes=offset)
        )
    assert notifications == []
    set_location(hass, 45.5001, -122.6001)
    await manager.async_evaluate_member(person, [person], options(), now + timedelta(minutes=5))
    assert len(notifications) == 1


async def test_scheduled_alerts_use_each_overlapping_place_independently(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.5, -122.6)
    manager = await setup_manager(hass, [person])
    manager._started_at = datetime.now(UTC) - timedelta(hours=1)
    large = await manager.async_add_place(
        {
            "name": "Large",
            "lat": 45.5,
            "lng": -122.6,
            "radius_meters": 500,
            "icon": "mdi:map-marker",
        }
    )
    small = await manager.async_add_place(
        {
            "name": "Small",
            "lat": 45.5,
            "lng": -122.6,
            "radius_meters": 100,
            "icon": "mdi:map-marker",
        }
    )
    seed_membership(manager, person, large, inside=True)
    seed_membership(manager, person, small, inside=True)
    local_now = dt_util.now()
    scheduled = (local_now - timedelta(minutes=1)).strftime("%H:%M")
    await add_rule(
        manager,
        [person],
        large.id,
        "scheduled_arrival",
        scheduled_time=scheduled,
        grace_minutes=0,
        cooldown_minutes=0,
    )
    await add_rule(
        manager,
        [person],
        large.id,
        "scheduled_departure",
        scheduled_time=scheduled,
        grace_minutes=0,
        cooldown_minutes=0,
    )
    await manager.async_evaluate_member(person, [person], options(), datetime.now(UTC))
    assert len(notifications) == 1
    assert "has not left Large" in notifications[0]["message"]


async def test_concurrent_rule_evaluation_is_serialized(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    person = member()
    set_location(hass, 45.5, -122.6)
    manager = await setup_manager(hass, [person])
    manager._started_at = datetime.now(UTC) - timedelta(hours=1)
    place = await add_place(manager)
    rule = await add_rule(manager, [person], place.id, "arrival")
    sends: list[str] = []

    async def slow_send(_hass, recipient, **_kwargs):
        await asyncio.sleep(0)
        sends.append(recipient.id)
        return True, None

    monkeypatch.setattr(alert_manager_module, "async_send_companion_notification", slow_send)
    now = datetime.now(UTC)
    await asyncio.gather(
        manager._fire_rule(
            rule,
            person,
            [person],
            manager.all_places(),
            options(),
            now,
            bypass_cooldown=True,
        ),
        manager._fire_rule(
            rule,
            person,
            [person],
            manager.all_places(),
            options(),
            now,
            bypass_cooldown=True,
        ),
    )
    assert sends == [person.id]


async def test_rule_paused_between_evaluation_and_send_is_not_delivered(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    person = member()
    set_location(hass, 45.5, -122.6)
    manager = await setup_manager(hass, [person])
    place = await add_place(manager)
    rule = await add_rule(manager, [person], place.id, "arrival")
    await manager.async_set_alert_paused(rule.id, True)
    result = await manager._fire_rule(
        rule,
        person,
        [person],
        manager.all_places(),
        options(),
        datetime.now(UTC),
        bypass_cooldown=True,
    )
    assert result == "skipped"
    assert notifications == []
