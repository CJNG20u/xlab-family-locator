"""Live data coordinator for xLab Family Locator."""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_time_interval

from .auth import can_view
from .companion import (
    mobile_app_devices,
    resolve_address_entity,
    resolve_notify_service,
    resolve_notify_target,
)
from .const import (
    CONF_EXTERNAL_TILES_CONSENT,
    CONF_MAP_ATTRIBUTION,
    CONF_MAP_SOURCE,
    CONF_MAP_TILE_URL,
    DEFAULT_OPTIONS,
    LEGACY_MAP_SOURCE_CARTO,
    LOCATION_REQUEST_MAX_PER_HOUR,
    LOCATION_REQUEST_MIN_INTERVAL_SECONDS,
    LOCATION_REQUEST_WINDOW_SECONDS,
    MAP_SOURCE_AMOLED,
    MAP_SOURCE_OPENFREEMAP_DARK,
    MAP_SOURCES,
    OPENFREEMAP_ATTRIBUTION,
)
from .models import MemberConfig, MemberValidationError, validate_settings_patch
from .state import build_snapshot
from .store import FamilyLocatorStore

_LOGGER = logging.getLogger(__name__)

_DEBOUNCE_SECONDS = 0.25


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
        self._location_requests: dict[str, list[float]] = {}

    @property
    def options(self) -> dict[str, Any]:
        """Return current options, migrating prior explicit map choices."""
        options = {**DEFAULT_OPTIONS, **dict(self.entry.options)}
        if options.get(CONF_MAP_SOURCE) == LEGACY_MAP_SOURCE_CARTO:
            # CARTO required an API key and is no longer used. Treat the
            # migrated OpenFreeMap provider as a new external provider and
            # require fresh consent before any tile request.
            options[CONF_MAP_SOURCE] = MAP_SOURCE_OPENFREEMAP_DARK
            options[CONF_EXTERNAL_TILES_CONSENT] = False
            options[CONF_MAP_ATTRIBUTION] = OPENFREEMAP_ATTRIBUTION
        return options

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
            if address_entity_id := resolve_address_entity(self.hass, member):
                tracked.add(address_entity_id)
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
        # Re-resolve native address sensors in case Geocoded Location was
        # enabled after the member was enrolled.
        self._refresh_tracked_entities()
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

    def _apply_device_mapping(self, payload: dict[str, Any]) -> None:
        """Auto-fill native Companion sensors for a selected device."""
        device_id = payload.get("device_id")
        if not device_id or not isinstance(device_id, str):
            return
        device = next(
            (
                item
                for item in mobile_app_devices(self.hass, self.store.members)
                if item["deviceId"] == device_id
            ),
            None,
        )
        if device is None:
            raise MemberValidationError("Companion device not found")
        if not payload.get("tracker_entity_id"):
            payload["tracker_entity_id"] = device.get("trackerEntityId")
        for key, device_key in (
            ("battery_entity_id", "batteryEntityId"),
            ("charging_entity_id", "chargingEntityId"),
            ("activity_entity_id", "activityEntityId"),
            ("speed_entity_id", "speedEntityId"),
            ("address_entity_id", "addressEntityId"),
        ):
            if not payload.get(key) and device.get(device_key):
                payload[key] = device[device_key]
        if not payload.get("device_model") and device.get("model"):
            payload["device_model"] = device["model"]
        if device.get("platform") in ("android", "ios", "other"):
            payload["platform"] = device["platform"]

    def _validate_device_mapping(self, member: MemberConfig) -> None:
        """Ensure a native device ID matches the mapped tracker."""
        if not member.device_id:
            return
        entry = er.async_get(self.hass).async_get(member.tracker_entity_id)
        if entry is None:
            raise MemberValidationError("Mapped tracker entity is not registered")
        if entry.device_id and entry.device_id != member.device_id:
            raise MemberValidationError("Tracker does not belong to the selected Companion device")

    def _validate_entities(self, entity_ids: set[str]) -> None:
        for entity_id in entity_ids:
            if self.hass.states.get(entity_id) is None:
                raise MemberValidationError(f"Entity not found: {entity_id}")

    async def async_add_member(self, payload: dict[str, Any]) -> MemberConfig:
        """Validate and enroll a member with explicit consent."""
        payload = dict(payload)
        self._apply_device_mapping(payload)
        member = MemberConfig.create(payload, existing=self.store.members)
        self._validate_device_mapping(member)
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
        self._validate_device_mapping(updated)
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

    async def async_set_map_source(
        self,
        *,
        source: str,
        tile_url: str,
        attribution: str,
        external_tiles_consent: bool,
    ) -> None:
        """Update the map source with an explicit external-tile opt-in."""
        if source not in MAP_SOURCES:
            raise MemberValidationError("Unsupported map source")
        if source != MAP_SOURCE_AMOLED and not external_tiles_consent:
            raise MemberValidationError("External map tiles require explicit consent")
        if source == "local_tiles" and not all(
            token in tile_url for token in ("{z}", "{x}", "{y}")
        ):
            raise MemberValidationError(
                "A self-hosted tile URL must contain {z}, {x} and {y} placeholders"
            )
        options = {
            **dict(self.entry.options),
            CONF_MAP_SOURCE: source,
            CONF_MAP_TILE_URL: tile_url,
            CONF_MAP_ATTRIBUTION: (
                OPENFREEMAP_ATTRIBUTION if source.startswith("openfreemap_") else attribution
            ),
            CONF_EXTERNAL_TILES_CONSENT: external_tiles_consent,
        }
        self.hass.config_entries.async_update_entry(self.entry, options=options)
        self.async_notify()

    async def async_request_location_update(self, member_id: str) -> dict[str, Any]:
        """Ask a native Companion device for a location update, rate-limited."""
        member = self.store.get_member(member_id)
        if member is None:
            raise KeyError("member_not_found")
        if not member.sharing_enabled:
            raise LocationRequestUnavailable("Location sharing is paused for this member")

        now = time.monotonic()
        requests = [
            timestamp
            for timestamp in self._location_requests.get(member_id, [])
            if now - timestamp < LOCATION_REQUEST_WINDOW_SECONDS
        ]
        if requests:
            elapsed = now - requests[-1]
            if elapsed < LOCATION_REQUEST_MIN_INTERVAL_SECONDS:
                raise LocationRequestRateLimited(
                    math.ceil(LOCATION_REQUEST_MIN_INTERVAL_SECONDS - elapsed)
                )
        if len(requests) >= LOCATION_REQUEST_MAX_PER_HOUR:
            retry_after = math.ceil(LOCATION_REQUEST_WINDOW_SECONDS - (now - requests[0]))
            raise LocationRequestRateLimited(max(retry_after, 1))

        target = resolve_notify_target(self.hass, member)
        if target is None:
            raise LocationRequestUnavailable(
                "No native Companion notify target was found for this device"
            )

        sent = False
        if target["kind"] == "entity":
            try:
                await self.hass.services.async_call(
                    "notify",
                    "send_message",
                    {"message": "request_location_update"},
                    target={"entity_id": target["entity_id"]},
                    blocking=True,
                )
                sent = True
            except HomeAssistantError:
                sent = False
        if not sent:
            service = resolve_notify_service(self.hass, member)
            if service is None:
                raise LocationRequestUnavailable(
                    "The Companion notify target is not currently connected"
                )
            try:
                await self.hass.services.async_call(
                    "notify",
                    service,
                    {"message": "request_location_update"},
                    blocking=True,
                )
            except HomeAssistantError as err:
                raise LocationRequestUnavailable(
                    "The Companion notify target is not currently connected"
                ) from err

        requests.append(now)
        self._location_requests[member_id] = requests
        return {
            "requested": True,
            "memberId": member_id,
            "retryAfterSeconds": LOCATION_REQUEST_MIN_INTERVAL_SECONDS,
        }

    @callback
    def async_options_updated(self) -> None:
        """Refresh subscribers after the options flow changed entry options."""
        self.async_notify()


class LocationRequestRateLimited(Exception):
    """Raised when a location request is rate-limited."""

    def __init__(self, retry_after: int) -> None:
        super().__init__(f"Try again in {retry_after} seconds")
        self.retry_after = retry_after


class LocationRequestUnavailable(Exception):
    """Raised when a location request cannot be delivered."""
