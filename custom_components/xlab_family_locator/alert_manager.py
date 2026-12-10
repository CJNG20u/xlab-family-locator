"""Event-driven smart alert and geofence engine."""

from __future__ import annotations

import logging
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
from .state import member_payload, zone_payloads

_LOGGER = logging.getLogger(__name__)

MAX_SCHEDULE_LATENESS = timedelta(hours=6)
BATTERY_RECOVERY_MARGIN = 5


class AlertManager:
    """Own alert configuration, evaluation and notification delivery."""

    def __init__(self, hass: HomeAssistant, store: AlertStore) -> None:
        self.hass = hass
        self.store = store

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
            zone["confirmed_place_id"] = payload.get("zoneId")
            zone["candidate_place_id"] = None
            zone["candidate_since"] = None
            zone["last_location_iso"] = payload.get("locationUpdatedIso")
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
        location = payload.get("location")
        runtime = self.store.runtime_for_member(member.id)
        if not runtime.get("initialized"):
            runtime["initialized"] = True
            runtime["confirmed_place_id"] = payload.get("zoneId")
            runtime["candidate_place_id"] = None
            runtime["candidate_since"] = None
            return
        if location is None or payload.get("signalQuality") != "live":
            return
        accuracy = location.get("accuracyMeters")
        max_accuracy = float(
            options.get(CONF_ALERT_MAX_ACCURACY_METERS, DEFAULT_ALERT_MAX_ACCURACY_METERS)
        )
        if accuracy is not None and accuracy > max_accuracy:
            return

        last_iso = payload.get("locationUpdatedIso")
        previous_iso = runtime.get("last_location_iso")
        if last_iso and previous_iso:
            try:
                if datetime.fromisoformat(last_iso) < datetime.fromisoformat(previous_iso):
                    return
            except ValueError:
                pass
        runtime["last_location_iso"] = last_iso

        current_place = payload.get("zoneId")
        confirmed = runtime.get("confirmed_place_id")
        if current_place == confirmed:
            runtime["candidate_place_id"] = None
            runtime["candidate_since"] = None
            return

        if runtime.get("candidate_place_id") != current_place:
            runtime["candidate_place_id"] = current_place
            runtime["candidate_since"] = now.isoformat()
            return

        dwell = int(
            options.get(
                CONF_ALERT_GEOFENCE_DWELL_MINUTES,
                DEFAULT_ALERT_GEOFENCE_DWELL_MINUTES,
            )
        )
        try:
            candidate_since = datetime.fromisoformat(str(runtime["candidate_since"]))
        except (TypeError, ValueError):
            runtime["candidate_since"] = now.isoformat()
            return
        if (now - candidate_since).total_seconds() < dwell * 60:
            return

        runtime["confirmed_place_id"] = current_place
        runtime["candidate_place_id"] = None
        runtime["candidate_since"] = None
        self.store.async_delay_save()
        if confirmed:
            await self._fire_place_rules(
                "departure", str(confirmed), member, members, places, options, now
            )
        if current_place:
            await self._fire_place_rules(
                "arrival", str(current_place), member, members, places, options, now
            )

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
        age_minutes: float | None = None
        updated = payload.get("locationUpdatedIso")
        if updated:
            try:
                age_minutes = max(
                    0.0,
                    (now - datetime.fromisoformat(updated)).total_seconds() / 60,
                )
            except ValueError:
                age_minutes = None
        bad = quality in ("unavailable", "unknown") or (
            quality == "stale" and age_minutes is not None
        )
        if bad and health.get("bad_since") is None:
            health["bad_since"] = now.isoformat()
        if not bad:
            was_alerted = bool(health.get("unavailable_alerted"))
            health["bad_since"] = None
            health["unavailable_alerted"] = False
            if was_alerted:
                for rule in self.store.alerts:
                    if rule.alert_type == "location_restored" and rule.member_id == member.id:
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
            return

        try:
            bad_since = datetime.fromisoformat(str(health.get("bad_since")))
        except (TypeError, ValueError):
            health["bad_since"] = now.isoformat()
            return
        bad_minutes = (now - bad_since).total_seconds() / 60
        for rule in self.store.alerts:
            if rule.alert_type != "location_unavailable" or rule.member_id != member.id:
                continue
            threshold = rule.unavailable_minutes or 30
            state = self.store.runtime_for_alert(rule.id)
            if bad_minutes >= threshold and not state.get("location_active"):
                state["location_active"] = True
                health["unavailable_alerted"] = True
                await self._fire_rule(
                    rule,
                    member,
                    members,
                    places,
                    options,
                    now,
                    message_override=self._health_message(member, quality, age_minutes, threshold),
                )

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
            if rule.alert_type != "low_battery" or rule.member_id != member.id:
                continue
            threshold = rule.battery_threshold or 15
            state = self.store.runtime_for_alert(rule.id)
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
            place = self._find_place(places, rule.place_id)
            place_name = place["name"] if place else "the selected place"
            include_place = bool(
                options.get(
                    CONF_ALERT_INCLUDE_PLACE_NAMES,
                    DEFAULT_ALERT_INCLUDE_PLACE_NAMES,
                )
            )
            display_place = place_name if include_place else "a saved place"
            incoming = payload.get("zoneId") == rule.place_id
            quality = payload.get("signalQuality")
            if quality in ("unavailable", "unknown", "stale"):
                action = (
                    "arrival at" if rule.alert_type == "scheduled_arrival" else "departure from"
                )
                message = (
                    f"{self._first_name(member)}'s location is unavailable, so "
                    f"{action} {display_place} by {self._clock(scheduled)} could not be confirmed."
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
        if member.consent_given is False or member.sharing_enabled is False:
            return "skipped"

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
            recipient = next((item for item in members if item.id == recipient_id), None)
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

        event = AlertEvent.create(
            alert=rule,
            result=result,
            place_name=place_name,
            failure_reason=("; ".join(failures)[:240] if failures else None),
            notification_result=result,
        )
        self.store.add_history(event)
        rule.last_triggered_at = now.isoformat()
        rule.updated_at = now.isoformat()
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
        member = next((item for item in members if item.id == rule.member_id), None)
        if member is None:
            raise KeyError("member_not_found")
        sent = 0
        failures: list[str] = []
        message = f"Test notification for {rule.name}."
        for recipient_id in rule.recipient_member_ids:
            recipient = next((item for item in members if item.id == recipient_id), None)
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
