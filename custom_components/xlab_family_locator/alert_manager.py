"""Event-driven smart alert and geofence engine."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .alert_store import AlertStore
from .alerts import (
    AlertEvent,
    AlertRule,
    AlertValidationError,
    CustomPlace,
    scheduled_occurrence_allowed,
    within_active_window,
)
from .companion import async_send_companion_notification, resolve_notify_target
from .const import (
    ALERT_HISTORY_RESULT_VALUES,
    ALERT_TITLE,
    CONF_ALERT_GEOFENCE_DWELL_MINUTES,
    CONF_ALERT_HISTORY_RETENTION_DAYS,
    CONF_ALERT_INCLUDE_PLACE_NAMES,
    CONF_ALERT_MAX_ACCURACY_METERS,
    CONF_STALE_AFTER_MINUTES,
    DEFAULT_ALERT_GEOFENCE_DWELL_MINUTES,
    DEFAULT_ALERT_HISTORY_RETENTION_DAYS,
    DEFAULT_ALERT_INCLUDE_PLACE_NAMES,
    DEFAULT_ALERT_MAX_ACCURACY_METERS,
    DEFAULT_STALE_AFTER_MINUTES,
    PANEL_URL_PATH,
    SCHEDULED_ALERT_TYPES,
)
from .models import MemberConfig
from .state import haversine_meters, member_payload, zone_payloads

_LOGGER = logging.getLogger(__name__)

MAX_SCHEDULE_LATENESS = timedelta(hours=6)
SCHEDULED_EVIDENCE_WAIT = timedelta(minutes=10)
BATTERY_RECOVERY_MARGIN = 5


class AlertManager:
    """Own alert configuration, evaluation and notification delivery."""

    def __init__(self, hass: HomeAssistant, store: AlertStore) -> None:
        self.hass = hass
        self.store = store
        self._member_provider: Callable[[], list[MemberConfig]] | None = None
        self._started_at = datetime.now(UTC)
        self._inflight_rules: set[str] = set()
        self._trip_provider: Callable[[], list[Any]] | None = None

    def bind_member_provider(self, provider: Callable[[], list[MemberConfig]]) -> None:
        """Bind a live member lookup for pre-delivery authorization checks."""
        self._member_provider = provider

    def bind_trip_provider(self, provider: Callable[[], list[Any]]) -> None:
        self._trip_provider = provider

    def _live_members(self, fallback: list[MemberConfig]) -> list[MemberConfig]:
        return self._member_provider() if self._member_provider is not None else fallback

    @property
    def custom_places(self) -> list[dict[str, Any]]:
        return [place.to_payload() for place in self.store.places]

    def all_places(self) -> list[dict[str, Any]]:
        places: list[dict[str, Any]] = []
        for zone in zone_payloads(self.hass):
            zone = dict(zone)
            zone["source"] = "ha_zone"
            zone["readOnly"] = True
            zone.setdefault("icon", "mdi:home" if zone["category"] == "home" else "mdi:map-marker")
            places.append(zone)
        places.extend(self.custom_places)
        return places

    async def async_start(self, members: list[MemberConfig], options: dict[str, Any]) -> None:
        self._started_at = datetime.now(UTC)
        await self.store.async_load()
        self.store.purge_history(
            int(
                options.get(
                    CONF_ALERT_HISTORY_RETENTION_DAYS,
                    DEFAULT_ALERT_HISTORY_RETENTION_DAYS,
                )
            )
        )
        member_ids = {member.id for member in members}
        kept: list[AlertRule] = []
        for rule in self.store.alerts:
            if rule.member_id not in member_ids:
                continue
            rule.recipient_member_ids = [
                item for item in rule.recipient_member_ids if item in member_ids
            ]
            if not rule.recipient_member_ids:
                rule.paused = True
            kept.append(rule)
        self.store.alerts = kept
        self._baseline_members(members, options)
        await self.store.async_save()

    async def async_stop(self) -> None:
        await self.store.async_save()

    async def async_apply_options(self, options: dict[str, Any]) -> None:
        self.store.purge_history(
            int(
                options.get(
                    CONF_ALERT_HISTORY_RETENTION_DAYS,
                    DEFAULT_ALERT_HISTORY_RETENTION_DAYS,
                )
            )
        )
        await self.store.async_save()

    def _baseline_members(self, members: list[MemberConfig], options: dict[str, Any]) -> None:
        """Initialize confirmed zones without firing alerts after restart."""
        places = self.all_places()
        now = datetime.now(UTC)
        stale_after = int(options.get(CONF_STALE_AFTER_MINUTES, DEFAULT_STALE_AFTER_MINUTES))
        for member in members:
            payload = member_payload(
                self.hass,
                member,
                zones=places,
                stale_after_minutes=stale_after,
                now=now,
            )
            zone = self.store.runtime_for_member(member.id)
            zone["initialized"] = True
            zone["last_location_iso"] = payload.get("locationUpdatedIso")
            memberships: dict[str, Any] = {}
            location = payload.get("location")
            for place in places:
                inside = False
                if location is not None:
                    inside = haversine_meters(
                        float(location["lat"]),
                        float(location["lng"]),
                        float(place["lat"]),
                        float(place["lng"]),
                    ) <= float(place["radiusMeters"])
                memberships[str(place["id"])] = {
                    "inside": inside,
                    "candidate": None,
                    "candidate_since": None,
                    "candidate_samples": 0,
                    "last_seen": now.isoformat(),
                    "last_fix_iso": payload.get("locationUpdatedIso"),
                    "last_changed_at": now.isoformat(),
                }
            zone["memberships"] = memberships
            zone.pop("confirmed_place_id", None)
            zone.pop("candidate_place_id", None)
            zone.pop("candidate_since", None)
            health = self.store.health_for_member(member.id)
            health["bad_since"] = None
            health["unavailable_alerted"] = False

    async def async_add_place(self, data: dict[str, Any]) -> CustomPlace:
        place = CustomPlace.create(data)
        self.store.add_place(place)
        await self.store.async_save()
        return place

    async def async_update_place(self, place_id: str, data: dict[str, Any]) -> CustomPlace:
        current = self.store.get_place(place_id)
        if current is None:
            raise KeyError("place_not_found")
        place = current.apply_update(data)
        self.store.replace_place(place)
        await self.store.async_save()
        return place

    async def async_remove_place(self, place_id: str) -> bool:
        removed = self.store.remove_place(place_id)
        if removed:
            await self.store.async_save()
        return removed

    def _place_ids(self) -> set[str]:
        return {place["id"] for place in self.all_places()}

    def _member_ids(self, members: list[MemberConfig]) -> set[str]:
        return {member.id for member in members}

    async def async_add_alert(self, data: dict[str, Any], members: list[MemberConfig]) -> AlertRule:
        target = next((item for item in members if item.id == data.get("member_id")), None)
        if target is None or not target.consent_given:
            raise AlertValidationError("Participant consent is required for alerts")
        if not target.sharing_enabled:
            data = {**data, "paused": True}
        rule = AlertRule.create(
            data,
            member_ids=self._member_ids(members),
            place_ids=self._place_ids(),
        )
        self.store.add_alert(rule)
        await self.store.async_save()
        return rule

    async def async_update_alert(
        self, alert_id: str, data: dict[str, Any], members: list[MemberConfig]
    ) -> AlertRule:
        current = self.store.get_alert(alert_id)
        if current is None:
            raise KeyError("alert_not_found")
        target_id = data.get("member_id", current.member_id)
        target = next((item for item in members if item.id == target_id), None)
        if target is None or not target.consent_given:
            raise AlertValidationError("Participant consent is required for alerts")
        rule = current.apply_update(
            data,
            member_ids=self._member_ids(members),
            place_ids=self._place_ids(),
        )
        self.store.replace_alert(rule)
        await self.store.async_save()
        return rule

    async def async_remove_alert(self, alert_id: str) -> bool:
        removed = self.store.remove_alert(alert_id)
        if removed:
            await self.store.async_save()
        return removed

    async def async_set_alert_paused(self, alert_id: str, paused: bool) -> AlertRule:
        current = self.store.get_alert(alert_id)
        if current is None:
            raise KeyError("alert_not_found")
        rule = current.apply_update(
            {"paused": paused},
            member_ids=self._member_ids_from_alert(current),
            place_ids=self._place_ids(),
        )
        self.store.replace_alert(rule)
        await self.store.async_save()
        return rule

    def _member_ids_from_alert(self, rule: AlertRule) -> set[str]:
        return {rule.member_id, *rule.recipient_member_ids}

    async def async_member_removed(self, member_id: str) -> None:
        """Remove rules for a removed member and drop them as recipient."""
        changed = False
        kept: list[AlertRule] = []
        for rule in self.store.alerts:
            if rule.member_id == member_id:
                self.store.runtime["rule_state"].pop(rule.id, None)
                changed = True
                continue
            if member_id in rule.recipient_member_ids:
                rule.recipient_member_ids = [
                    item for item in rule.recipient_member_ids if item != member_id
                ]
                if not rule.recipient_member_ids:
                    rule.paused = True
                changed = True
            kept.append(rule)
        self.store.alerts = kept
        self.store.runtime["zone_state"].pop(member_id, None)
        self.store.runtime["member_health"].pop(member_id, None)
        if changed:
            await self.store.async_save()

    async def async_member_permissions_changed(self, member: MemberConfig) -> None:
        """Pause target-member alerts when consent or sharing is withdrawn."""
        if member.consent_given and member.sharing_enabled:
            return
        changed = False
        for rule in self.store.alerts:
            if rule.member_id == member.id and not rule.paused:
                rule.paused = True
                rule.updated_at = datetime.now(UTC).isoformat()
                changed = True
        if changed:
            await self.store.async_save()

    async def async_evaluate_all(
        self, members: list[MemberConfig], options: dict[str, Any]
    ) -> None:
        now = datetime.now(UTC)
        for member in members:
            try:
                await self.async_evaluate_member(member, members, options, now)
            except Exception:
                _LOGGER.exception("Alert evaluation failed for one member")

    async def async_evaluate_member(
        self,
        member: MemberConfig,
        members: list[MemberConfig],
        options: dict[str, Any],
        now: datetime | None = None,
    ) -> None:
        now = now or datetime.now(UTC)
        stale_after = int(options.get(CONF_STALE_AFTER_MINUTES, DEFAULT_STALE_AFTER_MINUTES))
        places = self.all_places()
        payload = member_payload(
            self.hass,
            member,
            zones=places,
            stale_after_minutes=stale_after,
            now=now,
        )
        await self._evaluate_geofence(member, payload, members, places, options, now)
        await self._evaluate_health(member, payload, members, places, options, now)
        await self._evaluate_battery(member, payload, members, places, options, now)
        await self._evaluate_speed(member, payload, members, places, options, now)
        await self._evaluate_extended_stay(member, payload, members, places, options, now)
        await self._evaluate_scheduled(member, payload, members, places, options, now)

    async def _evaluate_geofence(
        self,
        member: MemberConfig,
        payload: dict[str, Any],
        members: list[MemberConfig],
        places: list[dict[str, Any]],
        options: dict[str, Any],
        now: datetime,
    ) -> None:
        runtime = self.store.runtime_for_member(member.id)
        memberships = runtime.get("memberships")
        if not isinstance(memberships, dict):
            runtime["memberships"] = {}
            memberships = runtime["memberships"]
        if not runtime.get("initialized"):
            runtime["initialized"] = True
            for place in places:
                location = payload.get("location")
                inside = False
                if location is not None:
                    inside = haversine_meters(
                        float(location["lat"]),
                        float(location["lng"]),
                        float(place["lat"]),
                        float(place["lng"]),
                    ) <= float(place["radiusMeters"])
                memberships[str(place["id"])] = {
                    "inside": inside,
                    "candidate": None,
                    "candidate_since": None,
                    "candidate_samples": 0,
                    "last_seen": now.isoformat(),
                }
            return

        active_place_ids = {str(place["id"]) for place in places}
        for place_id in list(memberships):
            if place_id not in active_place_ids:
                memberships.pop(place_id, None)

        location = payload.get("location")
        quality = payload.get("signalQuality")
        if location is None or quality != "live":
            self._clear_geofence_candidates(memberships)
            return
        raw_accuracy = location.get("accuracyMeters")
        if raw_accuracy is None:
            # Missing accuracy is not evidence of a precise boundary crossing.
            self._clear_geofence_candidates(memberships)
            return
        accuracy = float(raw_accuracy)
        max_accuracy = float(
            options.get(CONF_ALERT_MAX_ACCURACY_METERS, DEFAULT_ALERT_MAX_ACCURACY_METERS)
        )
        if accuracy > max_accuracy:
            self._clear_geofence_candidates(memberships)
            return

        last_iso = payload.get("locationUpdatedIso")
        if not last_iso:
            self._clear_geofence_candidates(memberships)
            return
        previous_iso = runtime.get("last_location_iso")
        if previous_iso:
            try:
                if datetime.fromisoformat(last_iso) < datetime.fromisoformat(previous_iso):
                    return
            except ValueError:
                pass
        runtime["last_location_iso"] = last_iso

        dwell = int(
            options.get(
                CONF_ALERT_GEOFENCE_DWELL_MINUTES,
                DEFAULT_ALERT_GEOFENCE_DWELL_MINUTES,
            )
        )
        max_candidate_gap = max(300, dwell * 120)
        for place in places:
            place_id = str(place["id"])
            distance = haversine_meters(
                float(location["lat"]),
                float(location["lng"]),
                float(place["lat"]),
                float(place["lng"]),
            )
            radius = float(place["radiusMeters"])
            exit_buffer = max(15.0, min(60.0, radius * 0.1))
            inside_now = distance <= radius + accuracy
            outside_now = distance > radius + exit_buffer + accuracy
            membership = memberships.setdefault(
                place_id,
                {
                    "inside": False,
                    "candidate": None,
                    "candidate_since": None,
                    "candidate_samples": 0,
                    "last_seen": now.isoformat(),
                    "last_fix_iso": None,
                    "last_changed_at": now.isoformat(),
                },
            )
            inside = bool(membership.get("inside"))

            if inside_now == inside or (not inside_now and not outside_now):
                membership["candidate"] = None
                membership["candidate_since"] = None
                membership["candidate_samples"] = 0
                membership["last_fix_iso"] = last_iso
                membership["last_seen"] = now.isoformat()
                continue

            desired = inside_now
            same_fix = membership.get("last_fix_iso") == last_iso
            if membership.get("candidate") != desired:
                membership["candidate"] = desired
                membership["candidate_since"] = now.isoformat()
                membership["candidate_samples"] = 1
                membership["last_fix_iso"] = last_iso
                membership["last_seen"] = now.isoformat()
                continue

            try:
                last_seen = datetime.fromisoformat(str(membership.get("last_seen")))
            except (TypeError, ValueError):
                last_seen = now
            if (now - last_seen).total_seconds() > max_candidate_gap:
                membership["candidate_since"] = now.isoformat()
                membership["candidate_samples"] = 1
                membership["last_fix_iso"] = last_iso
                membership["last_seen"] = now.isoformat()
                continue
            if not same_fix:
                membership["candidate_samples"] = int(membership.get("candidate_samples") or 0) + 1
                membership["last_fix_iso"] = last_iso
            membership["last_seen"] = now.isoformat()
            try:
                candidate_since = datetime.fromisoformat(str(membership["candidate_since"]))
            except (TypeError, ValueError):
                membership["candidate_since"] = now.isoformat()
                continue
            if (
                membership["candidate_samples"] < 2
                or (now - candidate_since).total_seconds() < dwell * 60
            ):
                continue

            membership["inside"] = desired
            membership["candidate"] = None
            membership["candidate_since"] = None
            membership["candidate_samples"] = 0
            membership["last_changed_at"] = now.isoformat()
            self.store.async_delay_save()
            if desired:
                await self._fire_place_rules(
                    "arrival", place_id, member, members, places, options, now
                )
            else:
                await self._fire_place_rules(
                    "departure", place_id, member, members, places, options, now
                )

    @staticmethod
    def _clear_geofence_candidates(memberships: dict[str, Any]) -> None:
        for membership in memberships.values():
            if isinstance(membership, dict):
                membership["candidate"] = None
                membership["candidate_since"] = None
                membership["candidate_samples"] = 0
                membership["last_fix_iso"] = None

    async def _fire_place_rules(
        self,
        alert_type: str,
        place_id: str,
        member: MemberConfig,
        members: list[MemberConfig],
        places: list[dict[str, Any]],
        options: dict[str, Any],
        now: datetime,
    ) -> None:
        for rule in self.store.alerts:
            if (
                rule.alert_type == alert_type
                and rule.member_id == member.id
                and rule.place_id == place_id
            ):
                await self._fire_rule(rule, member, members, places, options, now)

    async def _evaluate_health(
        self,
        member: MemberConfig,
        payload: dict[str, Any],
        members: list[MemberConfig],
        places: list[dict[str, Any]],
        options: dict[str, Any],
        now: datetime,
    ) -> None:
        health = self.store.health_for_member(member.id)
        quality = payload.get("signalQuality")
        updated = payload.get("locationUpdatedIso")
        age_minutes: float | None = None
        if updated:
            try:
                age_minutes = max(
                    0.0,
                    (now - datetime.fromisoformat(updated)).total_seconds() / 60,
                )
            except ValueError:
                age_minutes = None

        bad = quality in ("unavailable", "unknown", "stale")
        if not bad:
            await self._recover_health(member, members, places, options, now)
            return

        if age_minutes is None:
            if health.get("bad_since") is None:
                health["bad_since"] = now.isoformat()
                self.store.async_delay_save()
                return
            try:
                bad_since = datetime.fromisoformat(str(health["bad_since"]))
            except ValueError:
                health["bad_since"] = now.isoformat()
                return
            age_minutes = max(0.0, (now - bad_since).total_seconds() / 60)

        for rule in self.store.alerts:
            if rule.member_id != member.id:
                continue
            threshold = rule.unavailable_minutes or 30
            state = self.store.runtime_for_alert(rule.id)
            if rule.alert_type == "location_unavailable":
                if age_minutes >= threshold and not state.get("location_active"):
                    result = await self._fire_rule(
                        rule,
                        member,
                        members,
                        places,
                        options,
                        now,
                        message_override=self._health_message(
                            member, quality, age_minutes, threshold
                        ),
                    )
                    if result != "skipped":
                        state["location_active"] = True
                        health["unavailable_alerted"] = True
            elif rule.alert_type == "location_restored" and age_minutes >= threshold:
                state["restored_armed"] = True

    async def _recover_health(
        self,
        member: MemberConfig,
        members: list[MemberConfig],
        places: list[dict[str, Any]],
        options: dict[str, Any],
        now: datetime,
    ) -> None:
        health = self.store.health_for_member(member.id)
        health["bad_since"] = None
        for rule in self.store.alerts:
            if rule.member_id != member.id:
                continue
            state = self.store.runtime_for_alert(rule.id)
            if rule.alert_type == "location_unavailable":
                state["location_active"] = False
            elif rule.alert_type == "location_restored" and state.get("restored_armed"):
                state["restored_armed"] = False
                await self._fire_rule(
                    rule,
                    member,
                    members,
                    places,
                    options,
                    now,
                    message_override=(
                        f"{self._first_name(member)}'s location updates have resumed."
                    ),
                )
        health["unavailable_alerted"] = False
        self.store.async_delay_save()

    async def _evaluate_battery(
        self,
        member: MemberConfig,
        payload: dict[str, Any],
        members: list[MemberConfig],
        places: list[dict[str, Any]],
        options: dict[str, Any],
        now: datetime,
    ) -> None:
        battery = payload.get("batteryPercent")
        charging = payload.get("isCharging")
        for rule in self.store.alerts:
            if rule.member_id != member.id:
                continue
            threshold = rule.battery_threshold or 15
            state = self.store.runtime_for_alert(rule.id)
            if rule.alert_type == "low_battery":
                if battery is None:
                    continue
                if charging is True or battery > threshold + BATTERY_RECOVERY_MARGIN:
                    state["battery_active"] = False
                    continue
                if battery <= threshold and not state.get("battery_active"):
                    result = await self._fire_rule(
                        rule,
                        member,
                        members,
                        places,
                        options,
                        now,
                        message_override=(
                            f"{self._first_name(member)}'s phone battery is below {threshold}%."
                        ),
                    )
                    if result != "skipped":
                        state["battery_active"] = True
                continue
            if rule.alert_type == "battery_recovered":
                if battery is None:
                    continue
                if battery <= threshold:
                    state["battery_recovered_armed"] = True
                elif (
                    charging is True or battery > threshold + BATTERY_RECOVERY_MARGIN
                ) and state.get("battery_recovered_armed"):
                    state["battery_recovered_armed"] = False
                    await self._fire_rule(
                        rule,
                        member,
                        members,
                        places,
                        options,
                        now,
                        message_override=(
                            f"{self._first_name(member)}'s phone battery has recovered above {threshold}%."
                        ),
                    )
                continue
            if rule.alert_type in ("charging_started", "charging_stopped"):
                if charging is None:
                    continue
                previous = state.get("last_charging")
                state["last_charging"] = charging
                if previous is None:
                    continue
                started = charging is True and previous is False
                stopped = charging is False and previous is True
                if (rule.alert_type == "charging_started" and started) or (
                    rule.alert_type == "charging_stopped" and stopped
                ):
                    await self._fire_rule(
                        rule,
                        member,
                        members,
                        places,
                        options,
                        now,
                        message_override=(
                            f"{self._first_name(member)}'s phone "
                            + ("started charging." if started else "stopped charging.")
                        ),
                    )

    async def _evaluate_speed(
        self,
        member: MemberConfig,
        payload: dict[str, Any],
        members: list[MemberConfig],
        places: list[dict[str, Any]],
        options: dict[str, Any],
        now: datetime,
    ) -> None:
        speed = payload.get("speedMph")
        source = payload.get("speedSource")
        for rule in self.store.alerts:
            if rule.alert_type != "speed_threshold" or rule.member_id != member.id:
                continue
            threshold = float(rule.speed_threshold_mph or 25)
            state = self.store.runtime_for_alert(rule.id)
            if (
                speed is None
                or source is None
                or payload.get("signalQuality") != "live"
                or speed < threshold
            ):
                state["speed_active"] = False
                continue
            if not state.get("speed_active"):
                result = await self._fire_rule(
                    rule,
                    member,
                    members,
                    places,
                    options,
                    now,
                    message_override=(
                        f"{self._first_name(member)} exceeded {threshold:.0f} mph "
                        f"(reported {speed:.0f} mph; evidence may be approximate)."
                    ),
                )
                if result != "skipped":
                    state["speed_active"] = True

    async def _evaluate_extended_stay(
        self,
        member: MemberConfig,
        payload: dict[str, Any],
        members: list[MemberConfig],
        places: list[dict[str, Any]],
        options: dict[str, Any],
        now: datetime,
    ) -> None:
        memberships = self.store.runtime_for_member(member.id).get("memberships", {})
        for rule in self.store.alerts:
            if rule.alert_type != "extended_stay" or rule.member_id != member.id:
                continue
            state = self.store.runtime_for_alert(rule.id)
            membership = memberships.get(rule.place_id, {}) if isinstance(memberships, dict) else {}
            if not isinstance(membership, dict) or not membership.get("inside"):
                state["stay_active"] = False
                continue
            try:
                since = datetime.fromisoformat(str(membership.get("last_changed_at")))
            except (TypeError, ValueError):
                continue
            if (now - since).total_seconds() / 60 >= (rule.stay_minutes or 60) and not state.get(
                "stay_active"
            ):
                place = self._find_place(places, rule.place_id)
                place_name = place["name"] if place else "a saved place"
                result = await self._fire_rule(
                    rule,
                    member,
                    members,
                    places,
                    options,
                    now,
                    message_override=(
                        f"{self._first_name(member)} has been at {place_name} for "
                        f"{rule.stay_minutes or 60} minutes."
                    ),
                )
                if result != "skipped":
                    state["stay_active"] = True

    async def _evaluate_trip_rules(
        self,
        member: MemberConfig,
        members: list[MemberConfig],
        places: list[dict[str, Any]],
        options: dict[str, Any],
        now: datetime,
    ) -> None:
        if self._trip_provider is None:
            return
        trips = [
            trip for trip in self._trip_provider() if getattr(trip, "member_id", None) == member.id
        ]
        runtime = self.store.runtime_for_member(member.id)
        known = set(runtime.get("known_trip_ids") or [])
        first_run = not runtime.get("trip_ids_initialized")
        runtime["trip_ids_initialized"] = True
        if first_run:
            runtime["known_trip_ids"] = [trip.id for trip in trips]
            return
        for trip in trips:
            if trip.id in known:
                continue
            for rule in self.store.alerts:
                if rule.member_id != member.id:
                    continue
                if rule.alert_type == "trip_started" and trip.status == "active":
                    await self._fire_rule(
                        rule,
                        member,
                        members,
                        places,
                        options,
                        now,
                        message_override=(f"{self._first_name(member)} started a trip."),
                    )
                elif rule.alert_type == "trip_completed" and trip.status == "completed":
                    await self._fire_rule(
                        rule,
                        member,
                        members,
                        places,
                        options,
                        now,
                        message_override=(
                            f"{self._first_name(member)} completed a trip "
                            f"({trip.duration_minutes:.0f} min)."
                        ),
                    )
            known.add(trip.id)
        runtime["known_trip_ids"] = sorted(known)

    async def _evaluate_scheduled(
        self,
        member: MemberConfig,
        payload: dict[str, Any],
        members: list[MemberConfig],
        places: list[dict[str, Any]],
        options: dict[str, Any],
        now: datetime,
    ) -> None:
        local_now = dt_util.as_local(now)
        for rule in self.store.alerts:
            if rule.alert_type not in SCHEDULED_ALERT_TYPES or rule.member_id != member.id:
                continue
            if not rule.scheduled_time or not scheduled_occurrence_allowed(rule, local_now):
                continue
            hour, minute = (int(part) for part in rule.scheduled_time.split(":"))
            scheduled = local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if local_now < scheduled + timedelta(minutes=rule.grace_minutes):
                continue
            if local_now - scheduled > MAX_SCHEDULE_LATENESS:
                continue
            key = f"{local_now.date().isoformat()}T{rule.scheduled_time}"
            state = self.store.runtime_for_alert(rule.id)
            if state.get("last_schedule_key") == key:
                continue
            quality = payload.get("signalQuality")
            if quality in ("unavailable", "unknown", "stale") and local_now < scheduled + max(
                timedelta(minutes=rule.grace_minutes),
                SCHEDULED_EVIDENCE_WAIT,
            ):
                # Wait briefly for a fresh fix before deciding.
                continue
            started_local = dt_util.as_local(self._started_at)
            restarted_after_schedule = started_local > scheduled + timedelta(
                minutes=rule.grace_minutes
            )
            place = self._find_place(places, rule.place_id)
            place_name = place["name"] if place else "the selected place"
            include_place = bool(
                options.get(
                    CONF_ALERT_INCLUDE_PLACE_NAMES,
                    DEFAULT_ALERT_INCLUDE_PLACE_NAMES,
                )
            )
            display_place = place_name if include_place else "a saved place"
            memberships = self.store.runtime_for_member(member.id).get("memberships", {})
            membership = memberships.get(rule.place_id, {}) if isinstance(memberships, dict) else {}
            incoming = bool(
                membership.get("inside", False) if isinstance(membership, dict) else False
            )
            evidence_time: datetime | None = None
            if isinstance(membership, dict) and membership.get("last_changed_at"):
                try:
                    evidence_time = datetime.fromisoformat(str(membership["last_changed_at"]))
                except ValueError:
                    evidence_time = None
            evidence_at_deadline = (
                evidence_time is not None and dt_util.as_local(evidence_time) <= scheduled
            )
            if restarted_after_schedule:
                message = (
                    f"{self._first_name(member)}'s arrival or departure at "
                    f"{display_place} by {self._clock(scheduled)} could not be "
                    "confirmed because xLab was reloaded after the scheduled time."
                )
            elif quality in ("unavailable", "unknown", "stale"):
                action = (
                    "arrival at" if rule.alert_type == "scheduled_arrival" else "departure from"
                )
                message = (
                    f"{self._first_name(member)}'s location is unavailable, so "
                    f"{action} {display_place} by {self._clock(scheduled)} could not be confirmed."
                )
            elif not evidence_at_deadline:
                message = (
                    f"{self._first_name(member)}'s location evidence at "
                    f"{self._clock(scheduled)} was insufficient to confirm arrival or "
                    f"departure at {display_place}."
                )
            elif rule.alert_type == "scheduled_arrival":
                if incoming:
                    state["last_schedule_key"] = key
                    self.store.async_delay_save()
                    continue
                message = (
                    f"{self._first_name(member)} has not arrived at {display_place} by "
                    f"{self._clock(scheduled)}."
                )
            else:
                if not incoming:
                    state["last_schedule_key"] = key
                    self.store.async_delay_save()
                    continue
                message = (
                    f"{self._first_name(member)} has not left {display_place} by "
                    f"{self._clock(scheduled)}."
                )
            result = await self._fire_rule(
                rule,
                member,
                members,
                places,
                options,
                now,
                message_override=message,
                bypass_cooldown=True,
            )
            if result != "skipped":
                state["last_schedule_key"] = key

    async def _fire_rule(
        self,
        rule: AlertRule,
        member: MemberConfig,
        members: list[MemberConfig],
        places: list[dict[str, Any]],
        options: dict[str, Any],
        now: datetime,
        *,
        message_override: str | None = None,
        bypass_cooldown: bool = False,
    ) -> str:
        current_rule = self.store.get_alert(rule.id)
        if current_rule is None or current_rule.paused:
            return "skipped"
        if current_rule.id in self._inflight_rules:
            return "skipped"
        self._inflight_rules.add(current_rule.id)
        try:
            return await self._fire_rule_impl(
                current_rule,
                member,
                members,
                places,
                options,
                now,
                message_override=message_override,
                bypass_cooldown=bypass_cooldown,
            )
        finally:
            self._inflight_rules.discard(current_rule.id)

    async def _fire_rule_impl(
        self,
        rule: AlertRule,
        member: MemberConfig,
        members: list[MemberConfig],
        places: list[dict[str, Any]],
        options: dict[str, Any],
        now: datetime,
        *,
        message_override: str | None = None,
        bypass_cooldown: bool = False,
    ) -> str:
        if rule.paused:
            return "skipped"
        local_now = dt_util.as_local(now)
        if not within_active_window(rule, local_now):
            return "skipped"
        if rule.last_triggered_at and not bypass_cooldown:
            try:
                elapsed = (now - datetime.fromisoformat(rule.last_triggered_at)).total_seconds()
            except ValueError:
                elapsed = 1e9
            if elapsed < rule.cooldown_minutes * 60:
                return "skipped"
        live_members = self._live_members(members)
        live_member = next((item for item in live_members if item.id == member.id), None)
        if (
            live_member is None
            or live_member.consent_given is False
            or live_member.sharing_enabled is False
        ):
            return "skipped"
        member = live_member

        place = self._find_place(places, rule.place_id)
        place_name = place["name"] if place else None
        include_place = bool(
            options.get(CONF_ALERT_INCLUDE_PLACE_NAMES, DEFAULT_ALERT_INCLUDE_PLACE_NAMES)
        )
        message = message_override or self._default_message(
            rule, member, place_name, local_now, include_place
        )
        sent = 0
        failures: list[str] = []
        for recipient_id in rule.recipient_member_ids:
            live_members = self._live_members(members)
            live_rule = self.store.get_alert(rule.id)
            live_member = next((item for item in live_members if item.id == member.id), None)
            if (
                live_rule is None
                or live_rule.paused
                or live_member is None
                or live_member.consent_given is False
                or live_member.sharing_enabled is False
            ):
                failures.append("Authorization revoked before delivery")
                break
            recipient = next((item for item in live_members if item.id == recipient_id), None)
            if recipient is None or not recipient.consent_given:
                failures.append("Recipient unavailable")
                continue
            ok, reason = await async_send_companion_notification(
                self.hass,
                recipient,
                title=ALERT_TITLE,
                message=message,
                data=self._notification_data(),
            )
            if ok:
                sent += 1
            else:
                failures.append(reason or "Notification failed")

        if sent == len(rule.recipient_member_ids):
            result = "sent"
        elif sent > 0:
            result = "partial"
        else:
            result = "failed"
        if result not in ALERT_HISTORY_RESULT_VALUES:
            result = "failed"

        final_rule = self.store.get_alert(rule.id) or rule
        event = AlertEvent.create(
            alert=final_rule,
            result=result,
            place_name=place_name,
            failure_reason=("; ".join(failures)[:240] if failures else None),
            notification_result=result,
        )
        self.store.add_history(event)
        final_rule.last_triggered_at = now.isoformat()
        final_rule.updated_at = now.isoformat()
        self.store.async_delay_save()
        return result

    def _default_message(
        self,
        rule: AlertRule,
        member: MemberConfig,
        place_name: str | None,
        now: datetime,
        include_place: bool,
    ) -> str:
        first = self._first_name(member)
        place = place_name if include_place else "a saved place"
        if not place:
            place = "a saved place"
        if rule.alert_type == "arrival":
            return f"{first} arrived at {place} at {self._clock(now)}."
        if rule.alert_type == "departure":
            return f"{first} left {place} at {self._clock(now)}."
        if rule.alert_type == "scheduled_arrival":
            return f"{first} has not arrived at {place} by {self._clock(now)}."
        if rule.alert_type == "scheduled_departure":
            return f"{first} has not left {place} by {self._clock(now)}."
        if rule.alert_type == "low_battery":
            return f"{first}'s phone battery is below {rule.battery_threshold}%."
        if rule.alert_type == "location_unavailable":
            return f"{first}'s location has not updated recently."
        return f"{first}'s location updates have resumed."

    def _health_message(
        self,
        member: MemberConfig,
        quality: str | None,
        age_minutes: float | None,
        threshold: int,
    ) -> str:
        first = self._first_name(member)
        if quality == "stale" and age_minutes is not None:
            return f"{first}'s location has not updated for {int(age_minutes)} minutes."
        return f"{first}'s location is currently unavailable."

    def _find_place(
        self, places: list[dict[str, Any]], place_id: str | None
    ) -> dict[str, Any] | None:
        if not place_id:
            return None
        return next((place for place in places if place["id"] == place_id), None)

    def _first_name(self, member: MemberConfig) -> str:
        return member.name.split(" ", 1)[0] or member.name

    def _clock(self, value: datetime) -> str:
        local = dt_util.as_local(value)
        return local.strftime("%I:%M %p").lstrip("0")

    def _notification_data(self) -> dict[str, Any]:
        path = f"/{PANEL_URL_PATH}"
        return {"url": path, "clickAction": path}

    def notification_targets(self, members: list[MemberConfig]) -> list[dict[str, Any]]:
        targets: list[dict[str, Any]] = []
        for member in members:
            target = resolve_notify_target(self.hass, member)
            targets.append(
                {
                    "memberId": member.id,
                    "name": member.name,
                    "platform": member.platform,
                    "deviceModel": member.device_model,
                    "available": target is not None,
                    "reason": None
                    if target is not None
                    else "No available official Companion notify target. Open the Companion app, enable notifications, and reload the integration.",
                    "consentGiven": member.consent_given,
                }
            )
        return targets

    def history_payload(self, offset: int = 0, limit: int = 50) -> dict[str, Any]:
        offset = max(0, offset)
        limit = min(max(1, limit), 100)
        entries = self.store.history[offset : offset + limit]
        today = dt_util.now().date()
        triggered_today = 0
        for event in self.store.history:
            try:
                occurred = dt_util.as_local(datetime.fromisoformat(event.occurred_at))
            except ValueError:
                continue
            if occurred.date() == today and event.result in ("sent", "partial", "failed"):
                triggered_today += 1
        return {
            "events": [event.to_payload() for event in entries],
            "total": len(self.store.history),
            "offset": offset,
            "limit": limit,
            "stats": {
                "activeAlerts": sum(1 for rule in self.store.alerts if not rule.paused),
                "pausedAlerts": sum(1 for rule in self.store.alerts if rule.paused),
                "triggeredToday": triggered_today,
            },
        }

    async def async_clear_history(self) -> int:
        count = self.store.clear_history()
        await self.store.async_save()
        return count

    async def async_test_notification(
        self,
        alert_id: str,
        members: list[MemberConfig],
        options: dict[str, Any],
    ) -> dict[str, Any]:
        rule = self.store.get_alert(alert_id)
        if rule is None:
            raise KeyError("alert_not_found")
        live_members = self._live_members(members)
        member = next((item for item in live_members if item.id == rule.member_id), None)
        if member is None:
            raise KeyError("member_not_found")
        if not member.consent_given or not member.sharing_enabled:
            raise AlertValidationError("Participant consent or sharing is currently disabled")
        sent = 0
        failures: list[str] = []
        message = f"Test notification for {rule.name}."
        for recipient_id in rule.recipient_member_ids:
            live_members = self._live_members(members)
            live_rule = self.store.get_alert(rule.id)
            live_member = next((item for item in live_members if item.id == rule.member_id), None)
            if (
                live_rule is None
                or live_rule.paused
                or live_member is None
                or not live_member.consent_given
                or not live_member.sharing_enabled
            ):
                failures.append("Authorization revoked before delivery")
                break
            recipient = next((item for item in live_members if item.id == recipient_id), None)
            if recipient is None or not recipient.consent_given:
                failures.append("Recipient unavailable")
                continue
            ok, reason = await async_send_companion_notification(
                self.hass,
                recipient,
                title=ALERT_TITLE,
                message=message,
                data=self._notification_data(),
            )
            if ok:
                sent += 1
            else:
                failures.append(reason or "Notification failed")
        result = (
            "sent" if sent == len(rule.recipient_member_ids) else "partial" if sent else "failed"
        )
        event = AlertEvent.create(
            alert=rule,
            result=result,
            place_name=self._find_place(self.all_places(), rule.place_id)["name"]
            if rule.place_id and self._find_place(self.all_places(), rule.place_id)
            else None,
            failure_reason="; ".join(failures)[:240] if failures else None,
            notification_result=result,
        )
        self.store.add_history(event)
        await self.store.async_save()
        return {
            "result": result,
            "sent": sent,
            "failed": len(failures),
            "failureReasons": failures,
            "requested": len(rule.recipient_member_ids),
        }
