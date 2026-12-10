"""Persistence for custom places, alert rules, runtime state and history."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .alerts import AlertEvent, AlertRule, AlertValidationError, CustomPlace
from .const import (
    ALERT_HISTORY_MAX_ENTRIES,
    DEFAULT_SAFETY_CANCELLATION_SECONDS,
    DEFAULT_SAFETY_ENABLED,
    DEFAULT_SAFETY_INCLUDE_LOCATION,
    SAFETY_HISTORY_MAX_ENTRIES,
    STORAGE_KEY,
    STORAGE_VERSION,
)
from .safety import SafetyEvent, SafetyValidationError

_LOGGER = logging.getLogger(__name__)


class AlertStore:
    """Separate local store for alert configuration and bounded history."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass,
            STORAGE_VERSION,
            f"{STORAGE_KEY}.alerts.{entry_id}",
        )
        self.places: list[CustomPlace] = []
        self.alerts: list[AlertRule] = []
        self.history: list[AlertEvent] = []
        self.safety_events: list[SafetyEvent] = []
        self.safety_settings: dict[str, Any] = {
            "enabled": DEFAULT_SAFETY_ENABLED,
            "contact_member_ids": [],
            "include_location": DEFAULT_SAFETY_INCLUDE_LOCATION,
            "cancellation_seconds": DEFAULT_SAFETY_CANCELLATION_SECONDS,
        }
        self.runtime: dict[str, Any] = {
            "zone_state": {},
            "rule_state": {},
            "member_health": {},
        }

    async def async_load(self) -> None:
        data = await self._store.async_load()
        if not isinstance(data, dict):
            return
        self.places = []
        for raw in data.get("places") or []:
            if not isinstance(raw, dict):
                continue
            try:
                self.places.append(CustomPlace.from_dict(raw))
            except AlertValidationError:
                _LOGGER.warning("Ignoring invalid stored custom place")
        self.alerts = []
        for raw in data.get("alerts") or []:
            if not isinstance(raw, dict):
                continue
            try:
                self.alerts.append(AlertRule.from_dict(raw))
            except AlertValidationError:
                _LOGGER.warning("Ignoring invalid stored alert rule")
        self.history = []
        for raw in data.get("history") or []:
            if not isinstance(raw, dict):
                continue
            self.history.append(AlertEvent.from_dict(raw))
        self.safety_events = []
        for raw in data.get("safety_events") or []:
            if not isinstance(raw, dict):
                continue
            try:
                self.safety_events.append(SafetyEvent.from_dict(raw))
            except SafetyValidationError:
                _LOGGER.warning("Ignoring invalid stored safety event")
        safety_settings = data.get("safety_settings")
        if isinstance(safety_settings, dict):
            self.safety_settings.update(safety_settings)
        runtime = data.get("runtime")
        if isinstance(runtime, dict):
            for key in ("zone_state", "rule_state", "member_health"):
                value = runtime.get(key)
                if isinstance(value, dict):
                    self.runtime[key] = value

    def _as_dict(self) -> dict[str, Any]:
        return {
            "version": STORAGE_VERSION,
            "places": [place.to_dict() for place in self.places],
            "alerts": [alert.to_dict() for alert in self.alerts],
            "history": [event.to_dict() for event in self.history],
            "safety_events": [event.to_dict() for event in self.safety_events],
            "safety_settings": self.safety_settings,
            "runtime": self.runtime,
        }

    async def async_save(self) -> None:
        await self._store.async_save(self._as_dict())

    def async_delay_save(self) -> None:
        self._store.async_delay_save(self._as_dict, 1.0)

    async def async_remove(self) -> None:
        await self._store.async_remove()

    def get_place(self, place_id: str) -> CustomPlace | None:
        return next((place for place in self.places if place.id == place_id), None)

    def add_place(self, place: CustomPlace) -> None:
        self.places.append(place)

    def replace_place(self, place: CustomPlace) -> None:
        self.places = [place if item.id == place.id else item for item in self.places]

    def remove_place(self, place_id: str) -> bool:
        before = len(self.places)
        self.places = [place for place in self.places if place.id != place_id]
        removed = len(self.places) != before
        if removed:
            self.alerts = [alert for alert in self.alerts if alert.place_id != place_id]
        return removed

    def get_alert(self, alert_id: str) -> AlertRule | None:
        return next((alert for alert in self.alerts if alert.id == alert_id), None)

    def add_alert(self, alert: AlertRule) -> None:
        self.alerts.append(alert)

    def replace_alert(self, alert: AlertRule) -> None:
        self.alerts = [alert if item.id == alert.id else item for item in self.alerts]

    def remove_alert(self, alert_id: str) -> bool:
        before = len(self.alerts)
        self.alerts = [alert for alert in self.alerts if alert.id != alert_id]
        self.runtime["rule_state"].pop(alert_id, None)
        return len(self.alerts) != before

    def add_history(self, event: AlertEvent) -> None:
        self.history.insert(0, event)
        self.history = self.history[:ALERT_HISTORY_MAX_ENTRIES]

    def purge_history(self, retention_days: int) -> None:
        cutoff = datetime.now(UTC) - timedelta(days=max(1, retention_days))
        kept: list[AlertEvent] = []
        for event in self.history:
            try:
                occurred = datetime.fromisoformat(event.occurred_at)
            except ValueError:
                continue
            if occurred.tzinfo is None:
                occurred = occurred.replace(tzinfo=UTC)
            if occurred >= cutoff:
                kept.append(event)
        self.history = kept[:ALERT_HISTORY_MAX_ENTRIES]

    def clear_history(self) -> int:
        count = len(self.history)
        self.history = []
        return count

    def add_safety_event(self, event: SafetyEvent) -> None:
        self.safety_events.insert(0, event)
        self.safety_events = self.safety_events[:SAFETY_HISTORY_MAX_ENTRIES]

    def get_safety_event(self, event_id: str) -> SafetyEvent | None:
        return next((event for event in self.safety_events if event.id == event_id), None)

    def clear_safety_history(self) -> int:
        count = len(self.safety_events)
        self.safety_events = []
        return count

    def purge_safety_history(self, retention_days: int) -> None:
        cutoff = datetime.now(UTC) - timedelta(days=max(1, retention_days))
        kept: list[SafetyEvent] = []
        for event in self.safety_events:
            try:
                occurred = datetime.fromisoformat(event.created_at)
            except ValueError:
                continue
            if occurred.tzinfo is None:
                occurred = occurred.replace(tzinfo=UTC)
            if occurred >= cutoff:
                kept.append(event)
        self.safety_events = kept[:SAFETY_HISTORY_MAX_ENTRIES]

    def runtime_for_alert(self, alert_id: str) -> dict[str, Any]:
        state = self.runtime["rule_state"].get(alert_id)
        if not isinstance(state, dict):
            state = {}
            self.runtime["rule_state"][alert_id] = state
        return state

    def runtime_for_member(self, member_id: str) -> dict[str, Any]:
        state = self.runtime["zone_state"].get(member_id)
        if not isinstance(state, dict):
            state = {}
            self.runtime["zone_state"][member_id] = state
        return state

    def health_for_member(self, member_id: str) -> dict[str, Any]:
        state = self.runtime["member_health"].get(member_id)
        if not isinstance(state, dict):
            state = {}
            self.runtime["member_health"][member_id] = state
        return state
