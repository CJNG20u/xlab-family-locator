"""Live data coordinator for xLab Family Locator."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_time_interval

from .auth import can_view
from .models import MemberConfig, MemberValidationError, validate_settings_patch
from .state import build_snapshot
from .store import FamilyLocatorStore

_LOGGER = logging.getLogger(__name__)

_DEBOUNCE_SECONDS = 0.75


class FamilyLocatorData:
    """Own enrolled members and notify connection-scoped subscribers.

    No sensitive data is broadcast over the Home Assistant event bus. The
    only fan-out is an in-process listener list owned by WebSocket
    subscriptions, which rechecks authorization before every send.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        store: FamilyLocatorStore,
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.store = store
        self._listeners: set[Callable[[], None]] = set()
        self._unsub_state: Callable[[], None] | None = None
        self._unsub_tick: Callable[[], None] | None = None
        self._cancel_debounce: Callable[[], None] | None = None
        self._stopped = False
        self._tracked: set[str] = set()

    @property
    def options(self) -> dict[str, Any]:
        """Return the current config entry options merged with defaults."""
        from .const import DEFAULT_OPTIONS

        return {**DEFAULT_OPTIONS, **dict(self.entry.options)}

    async def async_start(self) -> None:
        """Start listening for mapped entity and zone state changes."""
        await self.store.async_load()
        self._refresh_tracked_entities()
        self._unsub_state = self.hass.bus.async_listen(
            EVENT_STATE_CHANGED, self._handle_state_changed
        )
        self._unsub_tick = async_track_time_interval(
            self.hass,
            self._handle_tick,
            timedelta(seconds=60),
            name="xlab_family_locator_freshness",
        )

    async def async_stop(self) -> None:
        """Stop listeners and flush stored configuration."""
        self._stopped = True
        if self._cancel_debounce is not None:
            self._cancel_debounce()
            self._cancel_debounce = None
        if self._unsub_state is not None:
            self._unsub_state()
            self._unsub_state = None
        if self._unsub_tick is not None:
            self._unsub_tick()
            self._unsub_tick = None
        self._listeners.clear()
        await self.store.async_save()

    @callback
    def _refresh_tracked_entities(self) -> None:
        """Rebuild the small set of entities that can change a snapshot."""
        tracked = {"zone.home"}
        for state in self.hass.states.async_all("zone"):
            tracked.add(state.entity_id)
        for member in self.store.members:
            tracked.update(member.entity_ids)
        self._tracked = tracked

    @property
    def tracked_entity_ids(self) -> set[str]:
        """Return the cached set of relevant entity IDs."""
        return set(self._tracked)

    @callback
    def _handle_state_changed(self, event: Event) -> None:
        """Schedule a debounced snapshot refresh for relevant entities."""
        if self._stopped:
            return
        entity_id = event.data.get("entity_id")
        if entity_id and entity_id.startswith("zone."):
            self._refresh_tracked_entities()
        if entity_id not in self._tracked:
            return
        if self._cancel_debounce is not None:
            self._cancel_debounce()
        self._cancel_debounce = async_call_later(
            self.hass, _DEBOUNCE_SECONDS, self._notify_listeners
        )

    @callback
    def _handle_tick(self, _now: Any) -> None:
        """Refresh freshness while clients are connected."""
        if self._stopped or not self._listeners:
            return
        self._notify_listeners()

    @callback
    def _notify_listeners(self, _now: Any = None) -> None:
        """Notify all connection-scoped listeners."""
        self._cancel_debounce = None
        if self._stopped:
            return
        for listener in list(self._listeners):
            try:
                listener()
            except Exception:
                _LOGGER.exception("Error notifying a family locator subscriber")
                self._listeners.discard(listener)

    @callback
    def async_notify(self) -> None:
        """Schedule an immediate notification (used after config changes)."""
        self._notify_listeners()

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Register a listener and return its removal callback."""
        self._listeners.add(listener)

        @callback
        def remove() -> None:
            self._listeners.discard(listener)

        return remove

    def snapshot_for_user(self, user: Any) -> dict[str, Any]:
        """Build an authorized snapshot for a Home Assistant user."""
        return build_snapshot(
            self.hass,
            self.store.members,
            unit_system=self.store.unit_system,
            show_place_geofences=self.store.show_place_geofences,
            show_accuracy=self.store.show_accuracy,
            options=self.options,
            viewer_is_admin=bool(user is not None and user.is_admin),
        )

    def can_view(self, user: Any) -> bool:
        """Check read access for the given user."""
        return can_view(user, self.options)

    def _validate_entities(self, entity_ids: set[str]) -> None:
        for entity_id in entity_ids:
            if self.hass.states.get(entity_id) is None:
                raise MemberValidationError(f"Entity not found: {entity_id}")

    async def async_add_member(self, payload: dict[str, Any]) -> MemberConfig:
        """Validate and enroll a member with explicit consent."""
        member = MemberConfig.create(payload, existing=self.store.members)
        self._validate_entities(member.entity_ids)
        self.store.add_member(member)
        self._refresh_tracked_entities()
        await self.store.async_save()
        self.async_notify()
        return member

    async def async_update_member(self, member_id: str, payload: dict[str, Any]) -> MemberConfig:
        """Validate and apply a partial member update."""
        current = self.store.get_member(member_id)
        if current is None:
            raise KeyError("member_not_found")
        updated = current.apply_update(payload, existing=self.store.members)
        self._validate_entities({entity_id for entity_id in updated.entity_ids if entity_id})
        self.store.replace_member(updated)
        self._refresh_tracked_entities()
        await self.store.async_save()
        self.async_notify()
        return updated

    async def async_remove_member(self, member_id: str) -> bool:
        """Remove an enrolled member and their configuration."""
        removed = self.store.remove_member(member_id)
        if removed:
            self._refresh_tracked_entities()
            await self.store.async_save()
            self.async_notify()
        return removed

    async def async_set_sharing(self, member_id: str, enabled: bool) -> None:
        """Pause or resume integration-level location sharing."""
        current = self.store.get_member(member_id)
        if current is None:
            raise KeyError("member_not_found")
        updated = current.apply_update({"sharing_enabled": enabled}, existing=self.store.members)
        self.store.replace_member(updated)
        self._refresh_tracked_entities()
        await self.store.async_save()
        self.async_notify()

    async def async_update_settings(self, patch: dict[str, Any]) -> None:
        """Validate and apply display settings."""
        validated = validate_settings_patch(patch)
        if "unit_system" in validated:
            self.store.unit_system = str(validated["unit_system"])
        if "show_place_geofences" in validated:
            self.store.show_place_geofences = bool(validated["show_place_geofences"])
        if "show_accuracy" in validated:
            self.store.show_accuracy = bool(validated["show_accuracy"])
        self.store.async_delay_save()
        self.async_notify()

    @callback
    def async_options_updated(self) -> None:
        """Refresh subscribers after the options flow changed entry options."""
        self.async_notify()
