"""Manual SOS, check-in and safety history tests."""

from __future__ import annotations

from typing import Any

import pytest
from custom_components.xlab_family_locator import safety_manager as safety_manager_module
from custom_components.xlab_family_locator.alert_store import AlertStore
from custom_components.xlab_family_locator.const import DEFAULT_OPTIONS, SAFETY_ACTION_PREFIX
from custom_components.xlab_family_locator.models import MemberConfig
from custom_components.xlab_family_locator.safety import SafetyValidationError
from custom_components.xlab_family_locator.safety_manager import SafetyManager
from homeassistant.core import HomeAssistant


def person(member_id: str = "member_1", name: str = "Rosy Example") -> MemberConfig:
    return MemberConfig(
        id=member_id,
        name=name,
        role="member",
        platform="android",
        device_model="Test Phone",
        tracker_entity_id=f"device_tracker.{member_id}",
        battery_entity_id=f"sensor.{member_id}_battery",
        consent_given=True,
        sharing_enabled=True,
    )


def set_location(hass: HomeAssistant, member_id: str = "member_1") -> None:
    hass.states.async_set(
        f"device_tracker.{member_id}",
        "not_home",
        {"latitude": 45.5, "longitude": -122.6, "gps_accuracy": 15},
        force_update=True,
    )
    hass.states.async_set(
        f"sensor.{member_id}_battery",
        "42",
        {"unit_of_measurement": "%", "device_class": "battery"},
    )


async def setup(
    hass: HomeAssistant, people: list[MemberConfig]
) -> tuple[SafetyManager, AlertStore]:
    store = AlertStore(hass, "safety_test")
    manager = SafetyManager(hass, store)
    manager.bind_member_provider(lambda: people)
    await manager.async_update_settings(
        {
            "enabled": True,
            "contact_member_ids": [people[-1].id],
            "cancellation_seconds": 0,
        },
        people,
    )
    return manager, store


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

    monkeypatch.setattr(safety_manager_module, "async_send_companion_notification", fake_send)
    return calls


async def test_sos_notifies_contacts_without_coordinates(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    first = person()
    contact = person("contact_1", "Contact One")
    contact.device_id = "device_1"
    set_location(hass)
    set_location(hass, "contact_1")
    manager, store = await setup(hass, [first, contact])
    event = await manager.async_trigger(
        "sos", first.id, "Need help", [first, contact], dict(DEFAULT_OPTIONS)
    )
    assert event["eventType"] == "sos"
    assert event["notificationResult"] == "sent"
    assert notifications[0]["recipient"] == contact.id
    assert "45.5" not in notifications[0]["message"]
    assert "latitude" not in str(event).lower()
    assert notifications[0]["data"]["actions"][0]["action"].startswith(SAFETY_ACTION_PREFIX)
    assert store.safety_events[0].location_label is not None


async def test_checkin_and_acknowledgment_replay_prevention(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    first = person()
    contact = person("contact_1", "Contact One")
    contact.device_id = "device_1"
    set_location(hass)
    set_location(hass, "contact_1")
    manager, _ = await setup(hass, [first, contact])
    event = await manager.async_trigger(
        "checkin_help", first.id, "", [first, contact], dict(DEFAULT_OPTIONS)
    )
    action = f"{SAFETY_ACTION_PREFIX}{event['id']}"
    assert await manager.async_notification_action(action, "device_1") is True
    assert await manager.async_notification_action(action, "device_1") is True
    stored = manager.store.get_safety_event(event["id"])
    assert stored is not None
    assert len(stored.acknowledged_by) == 1
    assert stored.status == "acknowledged"
    assert await manager.async_notification_action("invalid", "device_1") is False


async def test_cancel_and_resolve_close_events_once(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    first = person()
    contact = person("contact_1", "Contact One")
    contact.device_id = "device_1"
    set_location(hass)
    set_location(hass, "contact_1")
    manager, _ = await setup(hass, [first, contact])
    event = await manager.async_trigger(
        "sos", first.id, "", [first, contact], dict(DEFAULT_OPTIONS)
    )
    await manager.async_acknowledge(event["id"], "admin")
    resolved = await manager.async_resolve(event["id"], "admin", "checked in")
    assert resolved.status == "resolved"
    with pytest.raises(SafetyValidationError):
        await manager.async_cancel(event["id"], "admin")


async def test_safety_requires_consent_and_enabled_contacts(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    first = person()
    contact = person("contact_1", "Contact One")
    contact.device_id = "device_1"
    set_location(hass)
    set_location(hass, "contact_1")
    manager, _ = await setup(hass, [first, contact])
    await manager.async_update_settings({"enabled": False}, [first, contact])
    with pytest.raises(SafetyValidationError):
        await manager.async_trigger("sos", first.id, "", [first, contact], dict(DEFAULT_OPTIONS))
    await manager.async_update_settings(
        {"enabled": True, "contact_member_ids": [contact.id]}, [first, contact]
    )
    revoked = person()
    revoked.consent_given = False
    manager._member_provider = lambda: [revoked, contact]
    with pytest.raises(SafetyValidationError):
        await manager.async_trigger(
            "sos", revoked.id, "", [revoked, contact], dict(DEFAULT_OPTIONS)
        )


async def test_safety_history_and_settings_are_local(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    first = person()
    contact = person("contact_1", "Contact One")
    contact.device_id = "device_1"
    set_location(hass)
    set_location(hass, "contact_1")
    manager, store = await setup(hass, [first, contact])
    for event_type in ("checkin_ok", "checkin_arrived"):
        await manager.async_trigger(
            event_type, first.id, "", [first, contact], dict(DEFAULT_OPTIONS)
        )
    history = manager.history_payload(0, 10)
    assert history["total"] == 2
    assert manager.status_payload()["enabled"] is True
    assert manager.status_payload()["settings"]["contactMemberIds"] == [contact.id]
    await manager.async_update_settings({"include_location": False}, [first, contact])
    assert store.safety_settings["include_location"] is False


async def test_sos_cancellation_window_and_duplicate_prevention(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    first = person()
    contact = person("contact_1", "Contact One")
    contact.device_id = "device_1"
    set_location(hass)
    set_location(hass, "contact_1")
    manager, _ = await setup(hass, [first, contact])
    await manager.async_update_settings(
        {
            "enabled": True,
            "contact_member_ids": [contact.id],
            "cancellation_seconds": 30,
        },
        [first, contact],
    )
    event = await manager.async_trigger(
        "sos", first.id, "", [first, contact], dict(DEFAULT_OPTIONS)
    )
    assert event["status"] == "pending"
    assert notifications == []
    with pytest.raises(SafetyValidationError):
        await manager.async_trigger("sos", first.id, "", [first, contact], dict(DEFAULT_OPTIONS))
    cancelled = await manager.async_cancel(event["id"], "admin")
    assert cancelled.status == "cancelled"
    assert notifications == []


async def test_pending_sos_is_recovered_after_reload(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    first = person()
    contact = person("contact_1", "Contact One")
    contact.device_id = "device_1"
    set_location(hass)
    set_location(hass, "contact_1")
    manager, _ = await setup(hass, [first, contact])
    await manager.async_update_settings(
        {
            "enabled": True,
            "contact_member_ids": [contact.id],
            "cancellation_seconds": 30,
        },
        [first, contact],
    )
    event = await manager.async_trigger(
        "sos", first.id, "", [first, contact], dict(DEFAULT_OPTIONS)
    )
    await manager.async_stop()
    reloaded_store = AlertStore(hass, "safety_test")
    await reloaded_store.async_load()
    reloaded = SafetyManager(hass, reloaded_store)
    reloaded.bind_member_provider(lambda: [first, contact])
    await reloaded.async_recover_pending([first, contact], dict(DEFAULT_OPTIONS))
    stored = reloaded.store.get_safety_event(event["id"])
    assert stored is not None
    assert stored.status == "pending"
    assert notifications == []
    await reloaded.async_stop()


async def test_recipient_removed_during_dispatch_is_not_notified(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = person()
    first_contact = person("contact_1", "Contact One")
    second_contact = person("contact_2", "Contact Two")
    set_location(hass)
    set_location(hass, "contact_1")
    set_location(hass, "contact_2")
    manager, _ = await setup(hass, [first, first_contact, second_contact])
    await manager.async_update_settings(
        {
            "enabled": True,
            "contact_member_ids": [first_contact.id, second_contact.id],
            "cancellation_seconds": 0,
        },
        [first, first_contact, second_contact],
    )
    sends: list[str] = []

    async def remove_second(_hass, recipient, **_kwargs):
        sends.append(recipient.id)
        manager.store.safety_settings["contact_member_ids"] = [first_contact.id]
        return True, None

    monkeypatch.setattr(safety_manager_module, "async_send_companion_notification", remove_second)
    event = await manager.async_trigger(
        "sos", first.id, "", [first, first_contact, second_contact], dict(DEFAULT_OPTIONS)
    )
    assert sends == [first_contact.id]
    assert event["notificationResult"] == "partial"


async def test_sender_consent_revoked_mid_dispatch_stops_delivery(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    sender = person()
    first = person("contact_1", "Contact One")
    second = person("contact_2", "Contact Two")
    set_location(hass)
    set_location(hass, "contact_1")
    set_location(hass, "contact_2")
    manager, _ = await setup(hass, [sender, first, second])
    await manager.async_update_settings(
        {
            "enabled": True,
            "contact_member_ids": [first.id, second.id],
            "cancellation_seconds": 0,
        },
        [sender, first, second],
    )
    sends: list[str] = []

    async def revoke_sender(_hass, recipient, **_kwargs):
        sends.append(recipient.id)
        sender.consent_given = False
        return True, None

    monkeypatch.setattr(safety_manager_module, "async_send_companion_notification", revoke_sender)
    event = await manager.async_trigger(
        "sos", sender.id, "", [sender, first, second], dict(DEFAULT_OPTIONS)
    )
    assert sends == [first.id]
    assert event["notificationResult"] == "partial"


async def test_unauthorized_device_cannot_acknowledge_event(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    sender = person()
    contact = person("contact_1", "Contact One")
    contact.device_id = "device_1"
    outsider = person("outsider", "Outsider")
    outsider.device_id = "device_outsider"
    set_location(hass)
    set_location(hass, "contact_1")
    set_location(hass, "outsider")
    manager, _ = await setup(hass, [sender, contact, outsider])
    await manager.async_update_settings(
        {
            "enabled": True,
            "contact_member_ids": [contact.id],
            "cancellation_seconds": 0,
        },
        [sender, contact, outsider],
    )
    event = await manager.async_trigger(
        "sos", sender.id, "", [sender, contact, outsider], dict(DEFAULT_OPTIONS)
    )
    action = f"{SAFETY_ACTION_PREFIX}{event['id']}"
    assert await manager.async_notification_action(action, "device_outsider") is False
    stored = manager.store.get_safety_event(event["id"])
    assert stored is not None and stored.status == "active"


async def test_expired_pending_event_is_dispatched_with_recovery_note(
    hass: HomeAssistant, notifications: list[dict[str, Any]]
) -> None:
    sender = person()
    contact = person("contact_1", "Contact One")
    contact.device_id = "device_1"
    set_location(hass)
    set_location(hass, "contact_1")
    manager, store = await setup(hass, [sender, contact])
    await manager.async_update_settings(
        {
            "enabled": True,
            "contact_member_ids": [contact.id],
            "cancellation_seconds": 0,
        },
        [sender, contact],
    )
    from datetime import UTC, timedelta
    from datetime import datetime as _dt

    from custom_components.xlab_family_locator.safety import SafetyEvent

    event = SafetyEvent.create(event_type="sos", member_id=sender.id)
    event.status = "pending"
    event.notification_result = "pending"
    event.recipient_member_ids = [contact.id]
    event.dispatch_at = (_dt.now(UTC) - timedelta(minutes=1)).isoformat()
    store.add_safety_event(event)
    await manager.async_recover_pending([sender, contact], dict(DEFAULT_OPTIONS))
    stored = store.get_safety_event(event.id)
    assert stored is not None
    assert stored.status == "active"
    assert "cancellation window had expired" in (stored.failure_reason or "")
    assert notifications
