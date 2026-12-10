"""Alert rules, custom places and alert history models."""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from typing import Any

from .const import (
    ALERT_HISTORY_RESULT_VALUES,
    ALERT_TYPES,
    PLACE_ALERT_TYPES,
    PLACE_RADIUS_MAX,
    PLACE_RADIUS_MIN,
    SCHEDULED_ALERT_TYPES,
    WEEKDAYS,
)

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class AlertValidationError(ValueError):
    """Raised when alert or custom place input is invalid."""


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _text(value: object, name: str, *, max_length: int, required: bool = True) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise AlertValidationError(f"{name} must be a string")
    cleaned = value.strip()
    if required and not cleaned:
        raise AlertValidationError(f"{name} is required")
    if len(cleaned) > max_length:
        raise AlertValidationError(f"{name} is too long")
    return cleaned


def _number(value: object, name: str, minimum: float, maximum: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as err:
        raise AlertValidationError(f"{name} must be a number") from err
    if not math.isfinite(number):
        raise AlertValidationError(f"{name} must be finite")
    if number < minimum or number > maximum:
        raise AlertValidationError(f"{name} is out of range")
    return number


def _integer(value: object, name: str, minimum: int, maximum: int) -> int:
    number = _number(value, name, minimum, maximum)
    if not number.is_integer():
        raise AlertValidationError(f"{name} must be a whole number")
    return int(number)


def _time(value: object, name: str, *, required: bool) -> str | None:
    if value in (None, ""):
        if required:
            raise AlertValidationError(f"{name} is required")
        return None
    if not isinstance(value, str) or not TIME_RE.match(value):
        raise AlertValidationError(f"{name} must use HH:MM")
    return value


def _days(value: object) -> list[str]:
    if value is None:
        return list(WEEKDAYS)
    if not isinstance(value, list) or not value:
        raise AlertValidationError("days must contain at least one weekday")
    result: list[str] = []
    for item in value:
        if item not in WEEKDAYS:
            raise AlertValidationError("days contains an invalid weekday")
        if item not in result:
            result.append(str(item))
    return result


def _ids(value: object, name: str, allowed: set[str], *, required: bool) -> list[str]:
    if value is None:
        value = []
    if not isinstance(value, list):
        raise AlertValidationError(f"{name} must be a list")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or item not in allowed:
            raise AlertValidationError(f"{name} contains an unknown identifier")
        if item not in result:
            result.append(item)
    if required and not result:
        raise AlertValidationError(f"{name} must contain at least one recipient")
    return result


def _dates(value: object) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise AlertValidationError("exception_dates must be a list")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or not DATE_RE.match(item):
            raise AlertValidationError("exception_dates must use YYYY-MM-DD")
        try:
            date.fromisoformat(item)
        except ValueError as err:
            raise AlertValidationError("exception_dates contains an invalid date") from err
        if item not in result:
            result.append(item)
    return result


def _icon(value: object) -> str:
    icon = _text(value or "mdi:map-marker", "icon", max_length=64)
    if not icon.startswith("mdi:"):
        raise AlertValidationError("icon must be an mdi: icon")
    return icon


@dataclass(slots=True)
class CustomPlace:
    """Integration-owned place. Native HA zones are never mutated."""

    id: str
    name: str
    lat: float
    lng: float
    radius_meters: float
    icon: str = "mdi:map-marker"
    description: str = ""
    created_at: str = field(default_factory=now_iso)
    updated_at: str = field(default_factory=now_iso)

    @classmethod
    def create(cls, data: dict[str, Any]) -> CustomPlace:
        lat = _number(data.get("lat"), "lat", -90, 90)
        lng = _number(data.get("lng"), "lng", -180, 180)
        radius = _number(
            data.get("radius_meters", 100),
            "radius_meters",
            PLACE_RADIUS_MIN,
            PLACE_RADIUS_MAX,
        )
        return cls(
            id=f"place_{uuid.uuid4().hex[:16]}",
            name=_text(data.get("name"), "name", max_length=64),
            lat=round(lat, 6),
            lng=round(lng, 6),
            radius_meters=round(radius),
            icon=_icon(data.get("icon")),
            description=_text(
                data.get("description", ""),
                "description",
                max_length=240,
                required=False,
            ),
        )

    def apply_update(self, data: dict[str, Any]) -> CustomPlace:
        return CustomPlace(
            id=self.id,
            name=_text(data.get("name", self.name), "name", max_length=64),
            lat=round(
                _number(data.get("lat", self.lat), "lat", -90, 90),
                6,
            ),
            lng=round(
                _number(data.get("lng", self.lng), "lng", -180, 180),
                6,
            ),
            radius_meters=round(
                _number(
                    data.get("radius_meters", self.radius_meters),
                    "radius_meters",
                    PLACE_RADIUS_MIN,
                    PLACE_RADIUS_MAX,
                )
            ),
            icon=_icon(data.get("icon", self.icon)),
            description=_text(
                data.get("description", self.description),
                "description",
                max_length=240,
                required=False,
            ),
            created_at=self.created_at,
            updated_at=now_iso(),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CustomPlace:
        created = data.get("created_at")
        return cls(
            id=_text(data.get("id"), "id", max_length=64),
            name=_text(data.get("name"), "name", max_length=64),
            lat=round(_number(data.get("lat"), "lat", -90, 90), 6),
            lng=round(_number(data.get("lng"), "lng", -180, 180), 6),
            radius_meters=round(
                _number(
                    data.get("radius_meters"),
                    "radius_meters",
                    PLACE_RADIUS_MIN,
                    PLACE_RADIUS_MAX,
                )
            ),
            icon=_icon(data.get("icon")),
            description=_text(
                data.get("description", ""),
                "description",
                max_length=240,
                required=False,
            ),
            created_at=str(created) if created else now_iso(),
            updated_at=str(data.get("updated_at") or created or now_iso()),
        )

    def to_payload(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": "custom",
            "address": self.description,
            "lat": self.lat,
            "lng": self.lng,
            "radiusMeters": self.radius_meters,
            "haZoneEntityId": None,
            "passive": False,
            "readOnly": False,
            "source": "custom",
            "icon": self.icon,
            "description": self.description,
            "createdAtIso": self.created_at,
            "updatedAtIso": self.updated_at,
        }


@dataclass(slots=True)
class AlertRule:
    """One locally stored alert rule."""

    id: str
    name: str
    member_id: str
    alert_type: str
    place_id: str | None = None
    scheduled_time: str | None = None
    battery_threshold: int | None = None
    unavailable_minutes: int | None = None
    speed_threshold_mph: float | None = None
    stay_minutes: int | None = None
    days: list[str] = field(default_factory=lambda: list(WEEKDAYS))
    active_start: str | None = None
    active_end: str | None = None
    grace_minutes: int = 0
    cooldown_minutes: int = 30
    exception_dates: list[str] = field(default_factory=list)
    recipient_member_ids: list[str] = field(default_factory=list)
    paused: bool = False
    last_triggered_at: str | None = None
    created_at: str = field(default_factory=now_iso)
    updated_at: str = field(default_factory=now_iso)

    @classmethod
    def create(
        cls,
        data: dict[str, Any],
        *,
        member_ids: set[str],
        place_ids: set[str],
    ) -> AlertRule:
        return cls._build(
            data,
            member_ids=member_ids,
            place_ids=place_ids,
            rule_id=f"alert_{uuid.uuid4().hex[:16]}",
            created_at=now_iso(),
            last_triggered_at=None,
        )

    def apply_update(
        self, data: dict[str, Any], *, member_ids: set[str], place_ids: set[str]
    ) -> AlertRule:
        merged = self.to_dict()
        merged.update(data)
        return self._build(
            merged,
            member_ids=member_ids,
            place_ids=place_ids,
            rule_id=self.id,
            created_at=self.created_at,
            last_triggered_at=self.last_triggered_at,
        )

    @classmethod
    def _build(
        cls,
        data: dict[str, Any],
        *,
        member_ids: set[str],
        place_ids: set[str],
        rule_id: str,
        created_at: str,
        last_triggered_at: str | None,
    ) -> AlertRule:
        alert_type = str(data.get("alert_type") or data.get("triggerType") or "")
        if alert_type not in ALERT_TYPES:
            raise AlertValidationError("alert_type is not supported")
        member_id = _text(data.get("member_id") or data.get("memberId"), "member_id", max_length=64)
        if member_id not in member_ids:
            raise AlertValidationError("member_id is not an enrolled participant")

        place_id = data.get("place_id") or data.get("placeId")
        if alert_type in PLACE_ALERT_TYPES:
            place_id = _text(place_id, "place_id", max_length=128)
            if place_id not in place_ids:
                raise AlertValidationError("place_id is not an available place")
        else:
            place_id = None

        scheduled_time = data.get("scheduled_time") or data.get("scheduledTime")
        if alert_type in SCHEDULED_ALERT_TYPES:
            scheduled_time = _time(scheduled_time, "scheduled_time", required=True)
        else:
            scheduled_time = None

        battery_threshold: int | None = None
        unavailable_minutes: int | None = None
        speed_threshold_mph: float | None = None
        stay_minutes: int | None = None
        if alert_type in ("low_battery", "battery_recovered"):
            battery_threshold = _integer(
                data.get("battery_threshold", 15), "battery_threshold", 1, 100
            )
        if alert_type in ("location_unavailable", "location_restored"):
            unavailable_minutes = _integer(
                data.get("unavailable_minutes", 30),
                "unavailable_minutes",
                5,
                1440,
            )
        if alert_type == "speed_threshold":
            speed_threshold_mph = _number(
                data.get("speed_threshold_mph", 25),
                "speed_threshold_mph",
                1,
                140,
            )
        if alert_type == "extended_stay":
            stay_minutes = _integer(data.get("stay_minutes", 60), "stay_minutes", 5, 1440)

        active_start = _time(data.get("active_start"), "active_start", required=False)
        active_end = _time(data.get("active_end"), "active_end", required=False)
        if bool(active_start) != bool(active_end):
            raise AlertValidationError("active_start and active_end must both be set")

        recipients = _ids(
            data.get("recipient_member_ids", data.get("recipientMemberIds")),
            "recipient_member_ids",
            member_ids,
            required=True,
        )
        return cls(
            id=rule_id,
            name=_text(data.get("name"), "name", max_length=100),
            member_id=member_id,
            alert_type=alert_type,
            place_id=place_id,
            scheduled_time=scheduled_time,
            battery_threshold=battery_threshold,
            unavailable_minutes=unavailable_minutes,
            speed_threshold_mph=speed_threshold_mph,
            stay_minutes=stay_minutes,
            days=_days(data.get("days")),
            active_start=active_start,
            active_end=active_end,
            grace_minutes=int(_number(data.get("grace_minutes", 0), "grace_minutes", 0, 240)),
            cooldown_minutes=int(
                _number(data.get("cooldown_minutes", 30), "cooldown_minutes", 0, 1440)
            ),
            exception_dates=_dates(data.get("exception_dates")),
            recipient_member_ids=recipients,
            paused=bool(data.get("paused", False)),
            last_triggered_at=last_triggered_at,
            created_at=created_at,
            updated_at=now_iso(),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AlertRule:
        member_id = str(data.get("member_id") or "")
        recipients = [
            str(item) for item in data.get("recipient_member_ids") or [] if isinstance(item, str)
        ]
        return cls._build(
            data,
            member_ids={member_id, *recipients},
            place_ids={str(data.get("place_id"))} if data.get("place_id") else set(),
            rule_id=_text(data.get("id"), "id", max_length=64),
            created_at=str(data.get("created_at") or now_iso()),
            last_triggered_at=(
                str(data["last_triggered_at"]) if data.get("last_triggered_at") else None
            ),
        )

    def to_payload(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "memberId": self.member_id,
            "triggerType": self.alert_type,
            "alertType": self.alert_type,
            "placeId": self.place_id,
            "scheduledTime": self.scheduled_time,
            "batteryThreshold": self.battery_threshold,
            "unavailableMinutes": self.unavailable_minutes,
            "speedThresholdMph": self.speed_threshold_mph,
            "stayMinutes": self.stay_minutes,
            "days": self.days,
            "activeStart": self.active_start,
            "activeEnd": self.active_end,
            "graceMinutes": self.grace_minutes,
            "cooldownMinutes": self.cooldown_minutes,
            "exceptionDates": self.exception_dates,
            "recipientMemberIds": self.recipient_member_ids,
            "paused": self.paused,
            "lastTriggeredIso": self.last_triggered_at,
            "createdAtIso": self.created_at,
            "updatedAtIso": self.updated_at,
        }


@dataclass(slots=True)
class AlertEvent:
    """Locally stored alert history entry without raw coordinates."""

    id: str
    alert_id: str
    alert_type: str
    member_id: str
    occurred_at: str
    place_id: str | None
    place_name: str | None
    result: str
    failure_reason: str | None = None
    recipient_member_ids: list[str] = field(default_factory=list)
    notification_result: str | None = None

    @classmethod
    def create(
        cls,
        *,
        alert: AlertRule,
        result: str,
        place_name: str | None,
        failure_reason: str | None = None,
        notification_result: str | None = None,
    ) -> AlertEvent:
        if result not in ALERT_HISTORY_RESULT_VALUES:
            result = "skipped"
        return cls(
            id=f"event_{uuid.uuid4().hex[:16]}",
            alert_id=alert.id,
            alert_type=alert.alert_type,
            member_id=alert.member_id,
            occurred_at=now_iso(),
            place_id=alert.place_id,
            place_name=place_name,
            result=result,
            failure_reason=failure_reason,
            recipient_member_ids=list(alert.recipient_member_ids),
            notification_result=notification_result,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AlertEvent:
        return cls(
            id=str(data.get("id") or f"event_{uuid.uuid4().hex[:16]}"),
            alert_id=str(data.get("alert_id") or ""),
            alert_type=str(data.get("alert_type") or ""),
            member_id=str(data.get("member_id") or ""),
            occurred_at=str(data.get("occurred_at") or now_iso()),
            place_id=str(data["place_id"]) if data.get("place_id") else None,
            place_name=str(data["place_name"]) if data.get("place_name") else None,
            result=str(data.get("result") or "skipped"),
            failure_reason=(str(data["failure_reason"]) if data.get("failure_reason") else None),
            recipient_member_ids=[
                str(item)
                for item in data.get("recipient_member_ids") or []
                if isinstance(item, str)
            ],
            notification_result=(
                str(data["notification_result"]) if data.get("notification_result") else None
            ),
        )

    def to_payload(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "alertId": self.alert_id,
            "alertType": self.alert_type,
            "memberId": self.member_id,
            "occurredAtIso": self.occurred_at,
            "placeId": self.place_id,
            "placeName": self.place_name,
            "result": self.result,
            "failureReason": self.failure_reason,
            "recipientMemberIds": self.recipient_member_ids,
            "notificationResult": self.notification_result,
        }


def within_active_window(rule: AlertRule, now: datetime) -> bool:
    """Return whether local time/day is inside the rule's optional window."""
    if rule.exception_dates and now.date().isoformat() in rule.exception_dates:
        return False
    if not rule.active_start or not rule.active_end:
        return WEEKDAYS[now.weekday()] in rule.days
    start = _minutes(rule.active_start)
    end = _minutes(rule.active_end)
    current = now.hour * 60 + now.minute
    weekday = now.weekday()
    weekday_key = WEEKDAYS[weekday]
    if start <= end:
        return weekday_key in rule.days and start <= current <= end
    if current >= start:
        return weekday_key in rule.days
    if current <= end:
        previous = WEEKDAYS[(weekday - 1) % 7]
        return previous in rule.days
    return False


def scheduled_occurrence_allowed(rule: AlertRule, now: datetime) -> bool:
    if now.date().isoformat() in rule.exception_dates:
        return False
    return WEEKDAYS[now.weekday()] in rule.days and within_active_window(rule, now)


def _minutes(value: str) -> int:
    hour, minute = value.split(":", 1)
    return int(hour) * 60 + int(minute)
