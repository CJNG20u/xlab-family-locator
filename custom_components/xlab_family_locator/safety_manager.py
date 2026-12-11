"""Manual SOS, safety check-ins, acknowledgments and safety history."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .alert_store import AlertStore
from .companion import async_send_companion_notification
from .const import (
    ALERT_TITLE,
    CONF_STALE_AFTER_MINUTES,
    DEFAULT_STALE_AFTER_MINUTES,
    PANEL_URL_PATH,
    SAFETY_ACTION_PREFIX,
    SAFETY_EVENT_TYPES,
)
from .models import MemberConfig
from .safety import SafetyEvent, SafetyValidationError
from .state import member_payload

_LOGGER = logging.getLogger(__name__)


class SafetyManager:
    """Own manual safety events and their notification lifecycle."""

    def __init__(self, hass: HomeAssistant, store: AlertStore) -> None:
        self.hass = hass
        self.store = store
        self._member_provider: Callable[[], list[MemberConfig]] | None = None
        self._pending_tasks: dict[str, asyncio.Task[None]] = {}
        self._dispatch_locks: dict[str, asyncio.Lock] = {}

    def bind_member_provider(self, provider: Callable[[], list[MemberConfig]]) -> None:
        self._member_provider = provider

    def _members(self, fallback: list[MemberConfig]) -> list[MemberConfig]:
        return self._member_provider() if self._member_provider is not None else fallback

    @property
    def settings(self) -> dict[str, Any]:
        return self.store.safety_settings

    def _contact_payloads(self) -> list[dict[str, Any]]:
        members = self._members([])
        contacts = set(self.settings.get("contact_member_ids") or [])
        result: list[dict[str, Any]] = []
        for member in members:
            if member.id not in contacts:
                continue
            from .companion import resolve_notify_target

            target = resolve_notify_target(self.hass, member)
            result.append(
                {
                    "memberId": member.id,
                    "name": member.name,
                    "platform": member.platform,
                    "deviceModel": member.device_model,
                    "available": target is not None,
                    "reason": None
                    if target is not None
                    else "No available official Companion notify target.",
                }
            )
        return result

    def status_payload(self) -> dict[str, Any]:
        active = [
            event
            for event in self.store.safety_events
            if event.status in ("pending", "active", "acknowledged")
        ]
        return {
            "enabled": bool(self.settings.get("enabled", False)),
            "settings": {
                "enabled": bool(self.settings.get("enabled", False)),
                "contactMemberIds": list(self.settings.get("contact_member_ids") or []),
                "includeLocation": bool(self.settings.get("include_location", True)),
                "cancellationSeconds": int(self.settings.get("cancellation_seconds", 10)),
            },
            "activeEvents": [event.to_payload() for event in active],
            "contacts": self._contact_payloads(),
            "stats": {
                "active": len(active),
                "acknowledged": sum(1 for event in active if event.status == "acknowledged"),
                "resolved": sum(
                    1 for event in self.store.safety_events if event.status == "resolved"
                ),
            },
        }

    async def async_update_settings(
        self, data: dict[str, Any], members: list[MemberConfig]
    ) -> dict[str, Any]:
        member_ids = {member.id for member in members}
        contacts = data.get("contact_member_ids", self.settings.get("contact_member_ids", []))
        if not isinstance(contacts, list):
            raise SafetyValidationError("contact_member_ids must be a list")
        cleaned_contacts: list[str] = []
        for item in contacts:
            if not isinstance(item, str) or item not in member_ids:
                raise SafetyValidationError("Unknown safety contact member")
            if item not in cleaned_contacts:
                cleaned_contacts.append(item)
        enabled = bool(data.get("enabled", self.settings.get("enabled", False)))
        include_location = bool(
            data.get("include_location", self.settings.get("include_location", True))
        )
        try:
            cancellation = int(
                data.get(
                    "cancellation_seconds",
                    self.settings.get("cancellation_seconds", 10),
                )
            )
        except (TypeError, ValueError) as err:
            raise SafetyValidationError("cancellation_seconds must be an integer") from err
        if not 0 <= cancellation <= 60:
            raise SafetyValidationError("cancellation_seconds is out of range")
        self.store.safety_settings.update(
            {
                "enabled": enabled,
                "contact_member_ids": cleaned_contacts,
                "include_location": include_location,
                "cancellation_seconds": cancellation,
            }
        )
        await self.store.async_save()
        return self.status_payload()

    async def async_trigger(
        self,
        event_type: str,
        member_id: str,
        message: str,
        members: list[MemberConfig],
        options: dict[str, Any],
        now: datetime | None = None,
    ) -> dict[str, Any]:
        if not self.settings.get("enabled", False):
            raise SafetyValidationError("Safety Center is disabled")
        if event_type not in SAFETY_EVENT_TYPES:
            raise SafetyValidationError("Unsupported safety event type")
        if event_type == "sos":
            for existing in self.store.safety_events:
                if (
                    existing.member_id == member_id
                    and existing.event_type == "sos"
                    and existing.status in ("pending", "active", "acknowledged")
                ):
                    raise SafetyValidationError(
                        "An SOS is already pending or active for this participant"
                    )
        now = now or datetime.now(UTC)
        live_members = self._members(members)
        member = next((item for item in live_members if item.id == member_id), None)
        if member is None or not member.consent_given:
            raise SafetyValidationError("Participant consent is required")
        payload = member_payload(
            self.hass,
            member,
            zones=[],
            stale_after_minutes=int(
                options.get(CONF_STALE_AFTER_MINUTES, DEFAULT_STALE_AFTER_MINUTES)
            ),
            now=now,
        )
        location = payload.get("location")
        accuracy = None if location is None else location.get("accuracyMeters")
        age_minutes = None
        updated = payload.get("locationUpdatedIso")
        if updated:
            try:
                age_minutes = max(
                    0,
                    int((now - datetime.fromisoformat(updated)).total_seconds() / 60),
                )
            except ValueError:
                age_minutes = None
        include_location = bool(self.settings.get("include_location", True))
        label = None
        if include_location and member.sharing_enabled and location is not None:
            label = (
                payload.get("zoneName")
                or payload.get("addressLabel")
                or payload.get("locationLabel")
                or "Last known location"
            )
        event = SafetyEvent.create(
            event_type=event_type,
            member_id=member.id,
            message=message,
            location_label=label,
            location_age_minutes=age_minutes,
            accuracy_meters=accuracy,
            battery_percent=payload.get("batteryPercent"),
        )
        contact_ids = set(self.settings.get("contact_member_ids") or [])
        recipients = [
            item
            for item in live_members
            if item.id in contact_ids and item.id != member.id and item.consent_given
        ]
        event.recipient_member_ids = [item.id for item in recipients]
        if not recipients:
            event.status = "active"
            event.notification_result = "failed"
            event.failure_reason = "No other authorized safety contacts configured"
            self.store.add_safety_event(event)
            await self.store.async_save()
            return event.to_payload()

        cancellation = int(self.settings.get("cancellation_seconds", 0) or 0)
        event.dispatch_at = (now + timedelta(seconds=cancellation)).isoformat()
        event.status = "pending"
        event.notification_result = "pending"
        self.store.add_safety_event(event)
        await self.store.async_save()
        if cancellation <= 0:
            await self._dispatch_event(event.id, members, options, now)
        else:
            task = asyncio.create_task(
                self._dispatch_after(event.id, cancellation, members, options, now)
            )
            self._pending_tasks[event.id] = task
        stored = self.store.get_safety_event(event.id) or event
        return stored.to_payload()

    async def _dispatch_after(
        self,
        event_id: str,
        delay: int,
        members: list[MemberConfig],
        options: dict[str, Any],
        now: datetime,
    ) -> None:
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        self._pending_tasks.pop(event_id, None)
        await self._dispatch_event(event_id, members, options, now)

    async def _dispatch_event(
        self,
        event_id: str,
        members: list[MemberConfig],
        options: dict[str, Any],
        now: datetime,
        recovery_note: str | None = None,
    ) -> None:
        lock = self._dispatch_locks.setdefault(event_id, asyncio.Lock())
        async with lock:
            event = self.store.get_safety_event(event_id)
            if event is None or event.status != "pending":
                return
            live_members = self._members(members)
            sender = next((item for item in live_members if item.id == event.member_id), None)
            if sender is None or not sender.consent_given:
                event.status = "cancelled"
                event.notification_result = "failed"
                event.failure_reason = "Participant consent revoked before dispatch"
                await self.store.async_save()
                return
            contacts = set(self.settings.get("contact_member_ids") or [])
            recipients = [
                item
                for item in live_members
                if item.id in event.recipient_member_ids
                and item.id in contacts
                and item.consent_given
            ]
            if not recipients:
                event.status = "active"
                event.notification_result = "failed"
                event.failure_reason = "No authorized safety contacts remain"
                await self.store.async_save()
                return
            sent = 0
            failures: list[str] = []
            text = self._message(event, sender, now)
            delivered_recipients: list[str] = []
            for recipient in event.recipient_member_ids:
                current_event = self.store.get_safety_event(event_id)
                if current_event is None or current_event.status != "pending":
                    failures.append("Safety event cancelled before delivery")
                    break
                live_sender = next(
                    (
                        item
                        for item in self._members(members)
                        if item.id == event.member_id and item.consent_given
                    ),
                    None,
                )
                if live_sender is None:
                    failures.append("Sender consent revoked before delivery")
                    break
                live = next(
                    (
                        item
                        for item in self._members(members)
                        if item.id == recipient
                        and item.id in (self.settings.get("contact_member_ids") or [])
                        and item.consent_given
                    ),
                    None,
                )
                if live is None:
                    failures.append("Recipient removed or consent revoked")
                    continue
                ok, reason = await async_send_companion_notification(
                    self.hass,
                    live,
                    title=ALERT_TITLE,
                    message=text,
                    data=self._notification_data(event),
                )
                if ok:
                    sent += 1
                    delivered_recipients.append(live.id)
                else:
                    failures.append(reason or "Notification failed")
            current_event = self.store.get_safety_event(event_id) or event
            if current_event.status == "cancelled":
                current_event.notification_result = (
                    "sent" if sent == len(recipients) else "partial" if sent else "failed"
                )
                current_event.failure_reason = "; ".join(failures or ["Cancelled during dispatch"])[
                    :240
                ]
                current_event.recipient_member_ids = delivered_recipients
                self._dispatch_locks.pop(event_id, None)
                await self.store.async_save()
                return
            event = current_event
            event.status = "active"
            event.notification_result = (
                "sent" if sent == len(recipients) else "partial" if sent else "failed"
            )
            notes = list(failures)
            if recovery_note and not notes:
                notes.append(recovery_note)
            event.failure_reason = "; ".join(notes)[:240] if notes else None
            event.recipient_member_ids = delivered_recipients
            self._dispatch_locks.pop(event_id, None)
            await self.store.async_save()

    async def async_recover_pending(
        self, members: list[MemberConfig], options: dict[str, Any]
    ) -> None:
        now = datetime.now(UTC)
        for event in list(self.store.safety_events):
            if event.status != "pending":
                continue
            dispatch_at = event.dispatch_at
            if not dispatch_at:
                try:
                    dispatch_at = (
                        datetime.fromisoformat(event.created_at)
                        + timedelta(seconds=int(self.settings.get("cancellation_seconds", 0) or 0))
                    ).isoformat()
                except ValueError:
                    dispatch_at = now.isoformat()
            try:
                due = datetime.fromisoformat(dispatch_at)
            except ValueError:
                due = now
            remaining = (due - now).total_seconds()
            if remaining > 0:
                task = asyncio.create_task(
                    self._dispatch_after(event.id, int(remaining), members, options, now)
                )
                self._pending_tasks[event.id] = task
            else:
                await self._dispatch_event(
                    event.id,
                    members,
                    options,
                    now,
                    recovery_note=("Recovered after restart; cancellation window had expired"),
                )

    async def async_stop(self) -> None:
        tasks = list(self._pending_tasks.values())
        for task in tasks:
            task.cancel()
        self._pending_tasks.clear()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await self.store.async_save()

    async def async_test_notification(self, members: list[MemberConfig]) -> dict[str, Any]:
        contacts = [
            item
            for item in self._members(members)
            if item.id in (self.settings.get("contact_member_ids") or []) and item.consent_given
        ]
        if not contacts:
            return {
                "result": "failed",
                "sent": 0,
                "requested": 0,
                "failureReasons": ["No authorized safety contacts configured"],
            }
        sent = 0
        failures: list[str] = []
        for contact in contacts:
            ok, reason = await async_send_companion_notification(
                self.hass,
                contact,
                title=ALERT_TITLE,
                message="xLab Safety Center test notification.",
                data={"url": f"/{PANEL_URL_PATH}", "clickAction": f"/{PANEL_URL_PATH}"},
            )
            if ok:
                sent += 1
            else:
                failures.append(reason or "Notification failed")
        return {
            "result": "sent" if sent == len(contacts) else "partial" if sent else "failed",
            "sent": sent,
            "requested": len(contacts),
            "failureReasons": failures,
        }

    async def async_acknowledge(
        self, event_id: str, actor: str, device_id: str | None = None
    ) -> SafetyEvent:
        event = self.store.get_safety_event(event_id)
        if event is None:
            raise KeyError("safety_event_not_found")
        if event.status in ("resolved", "cancelled"):
            raise SafetyValidationError("Safety event is already closed")
        actor_id = f"device:{device_id}" if device_id else str(actor)
        if actor_id not in event.acknowledged_by:
            event.acknowledged_by.append(actor_id)
            event.acknowledged_at = datetime.now(UTC).isoformat()
            event.status = "acknowledged"
            await self.store.async_save()
        return event

    async def async_cancel(self, event_id: str, actor: str) -> SafetyEvent:
        return await self._close(event_id, "cancelled", actor, None)

    async def async_resolve(
        self, event_id: str, actor: str, note: str | None = None
    ) -> SafetyEvent:
        return await self._close(event_id, "resolved", actor, note)

    async def _close(self, event_id: str, status: str, actor: str, note: str | None) -> SafetyEvent:
        event = self.store.get_safety_event(event_id)
        if event is None:
            raise KeyError("safety_event_not_found")
        if event.status in ("resolved", "cancelled"):
            raise SafetyValidationError("Safety event is already closed")
        event.status = status
        task = self._pending_tasks.pop(event_id, None)
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        lock = self._dispatch_locks.get(event_id)
        if lock is not None:
            async with lock:
                pass
            self._dispatch_locks.pop(event_id, None)
        event.resolved_at = datetime.now(UTC).isoformat()
        event.resolved_by = str(actor)
        event.resolution_note = note[:240] if note else None
        await self.store.async_save()
        return event

    async def async_notification_action(self, action: str, device_id: str | None) -> bool:
        if not action.startswith(SAFETY_ACTION_PREFIX):
            return False
        event_id = action[len(SAFETY_ACTION_PREFIX) :]
        if not event_id or not device_id:
            return False
        event = self.store.get_safety_event(event_id)
        if event is None:
            return False
        member = next(
            (
                item
                for item in self._members([])
                if item.device_id == device_id and item.id in event.recipient_member_ids
            ),
            None,
        )
        if member is None:
            return False
        await self.async_acknowledge(event_id, "companion_action", device_id)
        return True

    def history_payload(self, offset: int = 0, limit: int = 50) -> dict[str, Any]:
        offset = max(0, offset)
        limit = min(max(1, limit), 100)
        return {
            "events": [
                event.to_payload() for event in self.store.safety_events[offset : offset + limit]
            ],
            "total": len(self.store.safety_events),
            "offset": offset,
            "limit": limit,
        }

    async def async_clear_history(self) -> int:
        count = self.store.clear_safety_history()
        await self.store.async_save()
        return count

    async def async_member_removed(self, member_id: str) -> None:
        if member_id in (self.settings.get("contact_member_ids") or []):
            self.settings["contact_member_ids"] = [
                item for item in self.settings.get("contact_member_ids") or [] if item != member_id
            ]
            await self.store.async_save()

    async def async_purge(self, retention_days: int) -> None:
        self.store.purge_safety_history(retention_days)
        await self.store.async_save()

    def _message(self, event: SafetyEvent, member: MemberConfig, now: datetime) -> str:
        first = (member.name.split(" ", 1)[0] or member.name).strip()
        clock = dt_util.as_local(now).strftime("%I:%M %p").lstrip("0")
        if event.event_type == "sos":
            base = f"{first} sent an SOS at {clock}."
        elif event.event_type == "checkin_ok":
            base = f"{first} is OK (safety check-in at {clock})."
        elif event.event_type == "checkin_arrived":
            base = f"{first} arrived safely at {clock}."
        elif event.event_type == "checkin_help":
            base = f"{first} needs assistance (safety check-in at {clock})."
        else:
            base = f"{first} asked to be contacted (safety check-in at {clock})."
        if event.location_label:
            age = (
                f", {event.location_age_minutes} min old"
                if event.location_age_minutes is not None
                else ""
            )
            accuracy = (
                f", {event.accuracy_meters:.0f} m accuracy"
                if event.accuracy_meters is not None
                else ""
            )
            base += f" Last location: {event.location_label}{age}{accuracy}."
        if event.battery_percent is not None:
            base += f" Battery: {event.battery_percent}%."
        return base

    def _notification_data(self, event: SafetyEvent) -> dict[str, Any]:
        path = f"/{PANEL_URL_PATH}"
        return {
            "url": path,
            "clickAction": path,
            "actions": [
                {
                    "action": f"{SAFETY_ACTION_PREFIX}{event.id}",
                    "title": "Acknowledge safety alert",
                }
            ],
        }
