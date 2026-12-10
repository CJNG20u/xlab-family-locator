"""Live data coordinator for xLab Family Locator."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import math
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_time_interval

from .alert_manager import AlertManager
from .alert_store import AlertStore
from .auth import can_view, is_active_admin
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
    CONF_ROUTING_PROVIDER,
    CONF_TRIP_AUTO_LOCATION_REFRESH,
    DEFAULT_OPTIONS,
    DOMAIN,
    LEGACY_MAP_SOURCE_CARTO,
    LOCATION_REQUEST_MAX_PER_HOUR,
    LOCATION_REQUEST_MIN_INTERVAL_SECONDS,
    LOCATION_REQUEST_WINDOW_SECONDS,
    MAP_SOURCE_AMOLED,
    MAP_SOURCE_OPENFREEMAP_DARK,
    MAP_SOURCES,
    OPENFREEMAP_ATTRIBUTION,
    TRIP_AUTO_LOCATION_REFRESH_INTERVAL_SECONDS,
    VERSION,
)
from .history import recorder_is_available
from .models import MemberConfig, MemberValidationError, validate_settings_patch
from .routing import RoutingManager, RoutingUnavailable
from .safety_manager import SafetyManager
from .state import build_snapshot, member_payload
from .store import FamilyLocatorStore
from .trip_export import export_csv, export_gpx
from .trip_manager import TripManager
from .trip_store import TripStore
from .trips import TripSample, TripSettings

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
        self._unsub_safety_action: Callable[[], None] | None = None
        self._unsub_tick: Callable[[], None] | None = None
        self._cancel_debounce: Callable[[], None] | None = None
        self._stopped = False
        self._tracked: set[str] = set()
        self._location_requests: dict[str, list[float]] = {}
        self._trip_store = TripStore(hass, entry.entry_id)
        self.trip_manager = TripManager(hass, self._trip_store)
        self._alert_store = AlertStore(hass, entry.entry_id)
        self.alert_manager = AlertManager(hass, self._alert_store)
        self.alert_manager.bind_member_provider(lambda: self.store.members)
        self.alert_manager.bind_trip_provider(lambda: self.trip_manager.store.trips)
        self.safety_manager = SafetyManager(hass, self._alert_store)
        self.safety_manager.bind_member_provider(lambda: self.store.members)
        self.routing_manager = RoutingManager(hass)
        self._alert_eval_cancel: Callable[[], None] | None = None
        self._alert_eval_task: Any = None
        self._recover_task: Any = None
        self._auto_refresh_task: Any = None
        self._auto_refresh_last: dict[str, float] = {}

    @property
    def trip_settings(self) -> TripSettings:
        """Return trip thresholds and retention from entry options."""
        return TripSettings.from_options(self.options)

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
        await self.trip_manager.async_load(self.trip_settings)
        await self.alert_manager.async_start(self.store.members, self.options)
        await self.safety_manager.async_purge(
            int(self.options.get("alert_history_retention_days", 90))
        )
        await self.safety_manager.async_recover_pending(self.store.members, self.options)
        self._unsub_safety_action = self.hass.bus.async_listen(
            "mobile_app_notification_action", self._handle_safety_action
        )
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
        self._recover_task = self.hass.async_create_task(self._async_recover_trips())

    async def async_stop(self) -> None:
        """Stop listeners and flush stored configuration."""
        self._stopped = True
        if self._cancel_debounce is not None:
            self._cancel_debounce()
            self._cancel_debounce = None
        if self._unsub_state is not None:
            self._unsub_state()
            self._unsub_state = None
        if self._unsub_safety_action is not None:
            self._unsub_safety_action()
            self._unsub_safety_action = None
        if self._unsub_tick is not None:
            self._unsub_tick()
            self._unsub_tick = None
        if self._alert_eval_cancel is not None:
            self._alert_eval_cancel()
            self._alert_eval_cancel = None
        for task in (self._recover_task, self._auto_refresh_task, self._alert_eval_task):
            if task is not None and not task.done():
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
        self._listeners.clear()
        await self.trip_manager.async_save()
        await self.alert_manager.async_stop()
        await self.safety_manager.async_stop()
        await self.store.async_save()

    @callback
    def _handle_safety_action(self, event: Event) -> None:
        """Handle a Companion actionable notification acknowledgement."""
        action = event.data.get("action") if isinstance(event.data, dict) else None
        if not isinstance(action, str):
            return
        device_id = event.data.get("device_id") if isinstance(event.data, dict) else None
        self.hass.async_create_task(
            self.safety_manager.async_notification_action(
                action, device_id if isinstance(device_id, str) else None
            )
        )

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
        tracker_ids = {
            member.tracker_entity_id: member
            for member in self.store.members
            if member.sharing_enabled
        }
        member = tracker_ids.get(entity_id) if entity_id else None
        if member is not None:
            now = datetime.now(UTC)
            payload = member_payload(
                self.hass,
                member,
                zones=self.alert_manager.all_places(),
                stale_after_minutes=int(self.options.get("stale_after_minutes", 15)),
                now=now,
            )
            location = payload.get("location")
            if location is not None:
                self.trip_manager.record_live_sample(
                    member.id,
                    TripSample(
                        timestamp=now,
                        lat=float(location["lat"]),
                        lng=float(location["lng"]),
                        accuracy_m=location.get("accuracyMeters"),
                        speed_mph=payload.get("speedMph"),
                        speed_source=payload.get("speedSource"),
                        activity=payload.get("activityLabel"),
                        zone_id=payload.get("zoneId"),
                        zone_name=payload.get("zoneName"),
                        address_label=payload.get("addressLabel"),
                        address_street=payload.get("addressStreet"),
                    ),
                    self.trip_settings,
                )
        self._schedule_alert_evaluation()
        if self._cancel_debounce is not None:
            self._cancel_debounce()
        self._cancel_debounce = async_call_later(
            self.hass, _DEBOUNCE_SECONDS, self._notify_listeners
        )

    @callback
    def _schedule_alert_evaluation(self) -> None:
        """Debounce alert evaluation after relevant state changes."""
        if self._stopped:
            return
        if self._alert_eval_cancel is not None:
            self._alert_eval_cancel()
        self._alert_eval_cancel = async_call_later(self.hass, 1.0, self._run_alert_evaluation)

    @callback
    def _run_alert_evaluation(self, _now: Any = None) -> None:
        self._alert_eval_cancel = None
        if self._stopped:
            return
        if self._alert_eval_task is not None and not self._alert_eval_task.done():
            return
        self._alert_eval_task = self.hass.async_create_task(
            self.alert_manager.async_evaluate_all(self.store.members, self.options)
        )

    @callback
    def _handle_tick(self, _now: Any) -> None:
        """Evaluate time-based alerts and refresh connected snapshots."""
        if self._stopped:
            return
        # Re-resolve native address sensors in case Geocoded Location was
        # enabled after the member was enrolled.
        self._refresh_tracked_entities()
        self._run_alert_evaluation()
        if not self._listeners:
            return
        self._notify_listeners()
        if self.options.get(CONF_TRIP_AUTO_LOCATION_REFRESH) and (
            self._auto_refresh_task is None or self._auto_refresh_task.done()
        ):
            self._auto_refresh_task = self.hass.async_create_task(
                self._async_auto_refresh_active_trips()
            )

    async def _async_auto_refresh_active_trips(self) -> None:
        """Optionally request a native fix for active trips, rate-limited."""
        if self._stopped:
            return
        now = time.monotonic()
        for trip in self.trip_manager.snapshot_payload():
            member = self.store.get_member(str(trip.get("memberId")))
            if member is None or not member.sharing_enabled:
                continue
            last = self._auto_refresh_last.get(member.id, 0.0)
            if now - last < TRIP_AUTO_LOCATION_REFRESH_INTERVAL_SECONDS:
                continue
            try:
                await self.async_request_location_update(member.id)
            except (LocationRequestRateLimited, LocationRequestUnavailable):
                continue
            self._auto_refresh_last[member.id] = now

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
        snapshot = build_snapshot(
            self.hass,
            self.store.members,
            unit_system=self.store.unit_system,
            show_place_geofences=self.store.show_place_geofences,
            show_accuracy=self.store.show_accuracy,
            options=self.options,
            viewer_is_admin=bool(user is not None and user.is_admin),
            extra_places=self.alert_manager.custom_places,
        )
        snapshot["alerts"] = (
            [rule.to_payload() for rule in self._alert_store.alerts]
            if bool(user is not None and user.is_admin)
            else []
        )
        visible_trips = [
            trip
            for trip in self.trip_manager.snapshot_payload()
            if self.can_view_history(user, trip["memberId"])
        ]
        snapshot["trips"] = visible_trips
        active_ids = {
            trip["memberId"]: trip["id"] for trip in visible_trips if trip.get("status") == "active"
        }
        for member in snapshot["members"]:
            member["activeTripId"] = active_ids.get(member["id"])
        return snapshot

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
        self._schedule_alert_evaluation()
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
        self.trip_manager.invalidate_cache()
        await self.alert_manager.async_member_permissions_changed(updated)
        self._refresh_tracked_entities()
        await self.store.async_save()
        self.async_notify()
        return updated

    async def async_remove_member(self, member_id: str) -> bool:
        """Remove an enrolled member and their configuration."""
        removed = self.store.remove_member(member_id)
        if removed:
            self.trip_manager.purge_member(member_id)
            await self.alert_manager.async_member_removed(member_id)
            await self.safety_manager.async_member_removed(member_id)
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
        self.trip_manager.invalidate_cache()
        await self.alert_manager.async_member_permissions_changed(updated)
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

    def can_view_history(self, user: Any, member_id: str) -> bool:
        """Check per-member history authorization."""
        if user is None or not getattr(user, "is_active", False):
            return False
        if user.is_admin:
            return True
        if not self.can_view(user):
            return False
        member = self.store.get_member(member_id)
        if member is None or not member.history_shared:
            return False
        # An explicit participant restriction always wins over the general
        # viewer switch. Otherwise any viewer could bypass it by relying on
        # ``trip_history_visibility=viewers``.
        if member.history_user_id:
            return member.history_user_id == user.id
        return self.options.get("trip_history_visibility") == "viewers"

    def _history_scope(self, user: Any, member: MemberConfig) -> str:
        """Return an authorization context for cache isolation."""
        admin = bool(user is not None and getattr(user, "is_admin", False))
        viewer_id = getattr(user, "id", None) if not admin else "admin"
        return "|".join(
            (
                str(viewer_id),
                "admin" if admin else "viewer",
                str(member.history_shared),
                str(member.history_user_id),
                str(self.options.get("trip_history_visibility")),
            )
        )

    async def async_query_trips(
        self,
        user: Any,
        *,
        member_id: str | None,
        start: datetime,
        end: datetime,
        offset: int,
        limit: int,
    ) -> dict[str, Any]:
        """Query authorized trip history for one member or all visible members."""
        if member_id is not None:
            member = self.store.get_member(member_id)
            if member is None:
                raise KeyError("member_not_found")
            if not self.can_view_history(user, member_id):
                raise PermissionError("history_unauthorized")
            result = await self.trip_manager.async_query_member(
                member,
                start,
                end,
                self.trip_settings,
                auth_scope=self._history_scope(user, member),
            )
            # Recorder access is asynchronous. Re-check before returning so a
            # permission revoked during the query cannot leak history.
            if not self.can_view_history(user, member_id):
                raise PermissionError("history_unauthorized")
            self.async_notify()
            return result.payload(offset, limit)

        visible = [
            member for member in self.store.members if self.can_view_history(user, member.id)
        ]
        if not visible:
            return {
                "trips": [],
                "total": 0,
                "totalDistanceMiles": 0.0,
                "totalDistanceAvailable": False,
                "totalRecordedDistanceMiles": 0.0,
                "totalEstimatedDistanceMiles": 0.0,
                "totalDistancePartial": False,
                "distanceUnavailableTripCount": 0,
                "totalDurationMinutes": 0.0,
                "offset": max(0, offset),
                "limit": min(max(1, limit), 100),
                "recorderAvailable": recorder_is_available(self.hass),
                "message": "No member history is available to this user.",
                "truncated": False,
                "addressAvailable": False,
                "source": "integration_store",
            }
        all_trips: list[Any] = []
        messages: list[str] = []
        recorder_available = True
        truncated = False
        address_available = False
        source = "recorder"
        for member in visible:
            result = await self.trip_manager.async_query_member(
                member,
                start,
                end,
                self.trip_settings,
                auth_scope=self._history_scope(user, member),
            )
            if not self.can_view_history(user, member.id):
                continue
            all_trips.extend(result.trips)
            if result.message:
                messages.append(f"{member.name}: {result.message}")
            recorder_available = recorder_available and result.recorder_available
            truncated = truncated or result.truncated
            address_available = address_available or result.address_available
            if result.source == "integration_store":
                source = "integration_store"
        # Final re-check after every asynchronous Recorder call.
        all_trips = [trip for trip in all_trips if self.can_view_history(user, trip.member_id)]
        all_trips.sort(key=lambda trip: trip.started_at, reverse=True)
        total = len(all_trips)
        page = all_trips[max(0, offset) : max(0, offset) + min(max(1, limit), 100)]
        return {
            "trips": [trip.to_payload() for trip in page],
            "total": total,
            "totalDistanceMiles": round(
                sum(trip.distance_miles for trip in all_trips if trip.distance_available),
                2,
            ),
            "totalDurationMinutes": round(sum(trip.duration_minutes for trip in all_trips), 1),
            "offset": max(0, offset),
            "limit": min(max(1, limit), 100),
            "recorderAvailable": recorder_available,
            "message": " ".join(messages) if messages else None,
            "truncated": truncated,
            "addressAvailable": address_available,
            "source": source,
        }

    async def async_export_diagnostics(self, user: Any) -> dict[str, Any]:
        """Return a privacy-safe diagnostic JSON document."""
        if not is_active_admin(user):
            raise PermissionError("diagnostics_unauthorized")
        members: list[dict[str, Any]] = []
        for member in self.store.members:
            diag = await self.trip_manager.async_member_diagnostics(
                member,
                self.trip_settings,
                int(self.options.get("stale_after_minutes", 15)),
            )
            members.append(
                {
                    "platform": diag.get("platform"),
                    "deviceModel": diag.get("deviceModel"),
                    "trackerEntityId": diag.get("trackerEntityId"),
                    "recorderAvailable": diag.get("recorderAvailable"),
                    "freshness": diag.get("freshness"),
                    "lastGpsUpdateIso": diag.get("lastGpsUpdateIso"),
                    "accuracyMeters": diag.get("accuracyMeters"),
                    "notificationAvailable": diag.get("notificationAvailable"),
                    "capabilities": diag.get("capabilities"),
                    "missingCapabilities": diag.get("missingCapabilities"),
                    "acceptedSamples": diag.get("acceptedSamples"),
                    "rejectedSamples": diag.get("rejectedSamples"),
                    "rejectionReasons": diag.get("rejectionReasons"),
                }
            )
        payload = {
            "integration": {
                "domain": DOMAIN,
                "version": VERSION,
                "homeAssistantVersion": self.hass.config.version,
            },
            "generatedAtIso": datetime.now(UTC).isoformat(),
            "members": members,
            "routing": {
                "provider": self.options.get(CONF_ROUTING_PROVIDER, "disabled"),
                "available": self.routing_manager.status(self.options)["available"],
            },
        }
        import json

        return {
            "filename": f"xlab-diagnostics-{datetime.now(UTC).strftime('%Y%m%d-%H%M')}.json",
            "mime": "application/json",
            "content": json.dumps(payload, indent=2),
        }

    async def async_route_to_place(
        self, user: Any, member_id: str, place_id: str
    ) -> dict[str, Any]:
        """Return an optional estimated road route to a place."""
        if not self.can_view(user):
            raise PermissionError("route_unauthorized")
        member = self.store.get_member(member_id)
        if member is None:
            raise KeyError("member_not_found")
        if not member.sharing_enabled:
            raise RoutingUnavailable("Location sharing is paused for this member")
        places = self.alert_manager.all_places()
        place = next((item for item in places if item["id"] == place_id), None)
        if place is None:
            raise KeyError("place_not_found")
        payload = member_payload(
            self.hass,
            member,
            zones=places,
            stale_after_minutes=int(self.options.get("stale_after_minutes", 15)),
            now=datetime.now(UTC),
        )
        location = payload.get("location")
        if not location:
            raise RoutingUnavailable("No current location is available")
        result = await self.routing_manager.async_route(
            (float(location["lat"]), float(location["lng"])),
            (float(place["lat"]), float(place["lng"])),
            self.options,
        )
        return {
            **result.to_payload(),
            "memberId": member_id,
            "placeId": place_id,
            "placeName": place["name"],
        }

    async def async_remove_trips(self, trip_ids: list[str]) -> int:
        """Delete selected integration-owned trip records."""
        removed = self.trip_manager.remove_trips(set(trip_ids))
        self.async_notify()
        return removed

    async def async_export_trips(
        self,
        user: Any,
        *,
        member_id: str | None,
        start: datetime,
        end: datetime,
        fmt: str,
    ) -> dict[str, Any]:
        """Export authorized trip history locally as CSV or GPX."""
        visible = [
            member
            for member in self.store.members
            if self.can_view_history(user, member.id)
            and (member_id is None or member.id == member_id)
        ]
        if member_id is not None and not visible:
            raise PermissionError("history_unauthorized")
        trips: list[Any] = []
        for member in visible:
            result = await self.trip_manager.async_query_member(
                member,
                start,
                end,
                self.trip_settings,
                auth_scope=self._history_scope(user, member) + "|export",
            )
            if self.can_view_history(user, member.id):
                trips.extend(result.trips)
        trips.sort(key=lambda trip: trip.started_at)
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M")
        if fmt == "gpx":
            content = export_gpx(trips, visible)
            mime = "application/gpx+xml"
            filename = f"xlab-trips-{stamp}.gpx"
        else:
            content = export_csv(trips, visible)
            mime = "text/csv"
            filename = f"xlab-trips-{stamp}.csv"
        return {
            "filename": filename,
            "mime": mime,
            "content": content,
            "tripCount": len(trips),
        }

    async def async_purge_member_trips(self, member_id: str) -> int:
        """Remove integration-owned trip records for one member."""
        removed = self.trip_manager.purge_member(member_id)
        self.async_notify()
        return removed

    async def async_member_diagnostics(self, user: Any, member_id: str) -> dict[str, Any]:
        """Return privacy-safe tracking diagnostics for an administrator."""
        if not is_active_admin(user):
            raise PermissionError("diagnostics_unauthorized")
        member = self.store.get_member(member_id)
        if member is None:
            raise KeyError("member_not_found")
        return await self.trip_manager.async_member_diagnostics(
            member,
            self.trip_settings,
            int(self.options.get("stale_after_minutes", 15)),
        )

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

    async def _async_recover_trips(self) -> None:
        """Recover recent ongoing/completed trips after reload."""
        try:
            await self.trip_manager.async_recover_recent(self.store.members, self.trip_settings)
            self.async_notify()
        except Exception:
            return

    @callback
    def async_options_updated(self) -> None:
        """Refresh subscribers after the options flow changed entry options."""
        self.trip_manager.apply_settings(self.trip_settings)
        self.trip_manager.invalidate_cache()
        self.hass.async_create_task(self.alert_manager.async_apply_options(self.options))
        self._schedule_alert_evaluation()
        self.async_notify()


class LocationRequestRateLimited(Exception):
    """Raised when a location request is rate-limited."""

    def __init__(self, retry_after: int) -> None:
        super().__init__(f"Try again in {retry_after} seconds")
        self.retry_after = retry_after


class LocationRequestUnavailable(Exception):
    """Raised when a location request cannot be delivered."""
