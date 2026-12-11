"""Manual safety event models and validation."""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

from .const import SAFETY_EVENT_TYPES


class SafetyValidationError(ValueError):
    """Raised when a safety event or setting is invalid."""


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(slots=True)
class SafetyEvent:
    """Locally stored manual safety event without raw coordinates."""

    id: str
    event_type: str
    member_id: str
    created_at: str
    status: str = "active"
    message: str = ""
    location_label: str | None = None
    location_age_minutes: int | None = None
    accuracy_meters: float | None = None
    battery_percent: int | None = None
    notification_result: str = "pending"
    failure_reason: str | None = None
    recipient_member_ids: list[str] = field(default_factory=list)
    acknowledged_by: list[str] = field(default_factory=list)
    acknowledged_at: str | None = None
    resolved_at: str | None = None
    resolved_by: str | None = None
    resolution_note: str | None = None
    dispatch_at: str | None = None

    @classmethod
    def create(
        cls,
        *,
        event_type: str,
        member_id: str,
        message: str = "",
        location_label: str | None = None,
        location_age_minutes: int | None = None,
        accuracy_meters: float | None = None,
        battery_percent: int | None = None,
    ) -> SafetyEvent:
        if event_type not in SAFETY_EVENT_TYPES:
            raise SafetyValidationError("Unsupported safety event type")
        if not member_id:
            raise SafetyValidationError("member_id is required")
        return cls(
            id=f"safety_{uuid.uuid4().hex[:16]}",
            event_type=event_type,
            member_id=member_id,
            created_at=now_iso(),
            message=message[:240],
            location_label=location_label[:160] if location_label else None,
            location_age_minutes=location_age_minutes,
            accuracy_meters=accuracy_meters,
            battery_percent=battery_percent,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SafetyEvent:
        event_type = str(data.get("event_type") or "")
        if event_type not in SAFETY_EVENT_TYPES:
            raise SafetyValidationError("Unsupported safety event type")
        return cls(
            id=str(data.get("id") or f"safety_{uuid.uuid4().hex[:16]}"),
            event_type=event_type,
            member_id=str(data.get("member_id") or ""),
            created_at=str(data.get("created_at") or now_iso()),
            status=str(data.get("status") or "active"),
            message=str(data.get("message") or "")[:240],
            location_label=(
                str(data["location_label"])[:160] if data.get("location_label") else None
            ),
            location_age_minutes=_optional_int(data.get("location_age_minutes")),
            accuracy_meters=_optional_float(data.get("accuracy_meters")),
            battery_percent=_optional_int(data.get("battery_percent")),
            notification_result=str(data.get("notification_result") or "pending"),
            recipient_member_ids=[
                str(item)
                for item in data.get("recipient_member_ids") or []
                if isinstance(item, str)
            ],
            failure_reason=(
                str(data["failure_reason"])[:240] if data.get("failure_reason") else None
            ),
            acknowledged_by=[
                str(item) for item in data.get("acknowledged_by") or [] if isinstance(item, str)
            ],
            acknowledged_at=(str(data["acknowledged_at"]) if data.get("acknowledged_at") else None),
            resolved_at=(str(data["resolved_at"]) if data.get("resolved_at") else None),
            resolved_by=(str(data["resolved_by"]) if data.get("resolved_by") else None),
            resolution_note=(
                str(data["resolution_note"])[:240] if data.get("resolution_note") else None
            ),
        )

    def to_payload(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "eventType": self.event_type,
            "memberId": self.member_id,
            "createdAtIso": self.created_at,
            "status": self.status,
            "message": self.message,
            "locationLabel": self.location_label,
            "locationAgeMinutes": self.location_age_minutes,
            "accuracyMeters": self.accuracy_meters,
            "batteryPercent": self.battery_percent,
            "notificationResult": self.notification_result,
            "failureReason": self.failure_reason,
            "recipientMemberIds": self.recipient_member_ids,
            "acknowledgedBy": self.acknowledged_by,
            "acknowledgedAtIso": self.acknowledged_at,
            "resolvedAtIso": self.resolved_at,
            "resolvedBy": self.resolved_by,
            "resolutionNote": self.resolution_note,
            "dispatchAtIso": self.dispatch_at,
        }


def _optional_int(value: object) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _optional_float(value: object) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None
