"""Typed models and validation for xLab Family Locator."""

from __future__ import annotations

import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime

from .const import (
    ACCENT_COLORS,
    ACTIVITY_DOMAINS,
    ADDRESS_DOMAINS,
    BATTERY_DOMAINS,
    CHARGING_DOMAINS,
    PLATFORMS,
    ROLES,
    SPEED_DOMAINS,
    TRACKER_DOMAINS,
    UNIT_SYSTEMS,
)

ENTITY_ID_RE = re.compile(r"^(person|device_tracker|sensor|binary_sensor)\.[a-z0-9_]+$")
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class MemberValidationError(ValueError):
    """Raised when an enrolled member payload is not valid."""


def utc_now_iso() -> str:
    """Return the current UTC timestamp as an ISO string."""
    return datetime.now(UTC).isoformat()


def initials_for(name: str) -> str:
    """Derive up to two initials from a display name."""
    parts = [part for part in re.split(r"\s+", name.strip()) if part]
    if not parts:
        return "FM"
    return "".join(part[0] for part in parts[:2]).upper()


def _clean_text(value: object, *, field_name: str, max_length: int, required: bool = True) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise MemberValidationError(f"{field_name} must be a string")
    cleaned = value.strip()
    if required and not cleaned:
        raise MemberValidationError(f"{field_name} is required")
    if len(cleaned) > max_length:
        raise MemberValidationError(f"{field_name} is too long")
    return cleaned


def validate_entity_id(
    value: object, *, field_name: str, domains: tuple[str, ...], required: bool
) -> str | None:
    """Validate an entity ID and its domain."""
    if value in (None, ""):
        if required:
            raise MemberValidationError(f"{field_name} is required")
        return None
    if not isinstance(value, str) or not ENTITY_ID_RE.match(value):
        raise MemberValidationError(f"{field_name} is not a valid entity ID")
    if value.split(".", 1)[0] not in domains:
        raise MemberValidationError(f"{field_name} has an unsupported domain")
    return value


@dataclass(slots=True)
class MemberConfig:
    """Stored configuration for one enrolled family member.

    Only entity mappings and consent metadata are persisted. Live GPS
    coordinates, battery values and speed are always read from Home
    Assistant state and are never written to the integration store.
    """

    id: str
    name: str
    role: str
    platform: str
    device_model: str
    tracker_entity_id: str
    battery_entity_id: str | None = None
    charging_entity_id: str | None = None
    activity_entity_id: str | None = None
    speed_entity_id: str | None = None
    address_entity_id: str | None = None
    device_id: str | None = None
    history_shared: bool = True
    history_user_id: str | None = None
    accent_color: str = ACCENT_COLORS[0]
    sharing_enabled: bool = True
    consent_given: bool = True
    consent_at: str = field(default_factory=utc_now_iso)
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    @property
    def initials(self) -> str:
        return initials_for(self.name)

    @property
    def entity_ids(self) -> set[str]:
        """Return all mapped entity IDs."""
        return {
            entity_id
            for entity_id in (
                self.tracker_entity_id,
                self.battery_entity_id,
                self.charging_entity_id,
                self.activity_entity_id,
                self.speed_entity_id,
                self.address_entity_id,
            )
            if entity_id
        }

    def to_dict(self) -> dict[str, object]:
        """Serialize to a JSON-compatible dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> MemberConfig:
        """Load and validate a stored member."""
        member_id = _clean_text(data.get("id"), field_name="id", max_length=64)
        member = cls(
            id=member_id,
            name=_clean_text(data.get("name"), field_name="name", max_length=64),
            role=_validate_choice(data.get("role"), ROLES, "role"),
            platform=_validate_choice(data.get("platform"), PLATFORMS, "platform"),
            device_model=_clean_text(
                data.get("device_model"),
                field_name="device_model",
                max_length=64,
                required=False,
            ),
            tracker_entity_id=validate_entity_id(
                data.get("tracker_entity_id"),
                field_name="tracker_entity_id",
                domains=TRACKER_DOMAINS,
                required=True,
            )
            or "",
            battery_entity_id=validate_entity_id(
                data.get("battery_entity_id"),
                field_name="battery_entity_id",
                domains=BATTERY_DOMAINS,
                required=False,
            ),
            charging_entity_id=validate_entity_id(
                data.get("charging_entity_id"),
                field_name="charging_entity_id",
                domains=CHARGING_DOMAINS,
                required=False,
            ),
            activity_entity_id=validate_entity_id(
                data.get("activity_entity_id"),
                field_name="activity_entity_id",
                domains=ACTIVITY_DOMAINS,
                required=False,
            ),
            speed_entity_id=validate_entity_id(
                data.get("speed_entity_id"),
                field_name="speed_entity_id",
                domains=SPEED_DOMAINS,
                required=False,
            ),
            address_entity_id=validate_entity_id(
                data.get("address_entity_id"),
                field_name="address_entity_id",
                domains=ADDRESS_DOMAINS,
                required=False,
            ),
            device_id=_clean_text(
                data.get("device_id"),
                field_name="device_id",
                max_length=64,
                required=False,
            )
            or None,
            history_shared=bool(data.get("history_shared", True)),
            history_user_id=_clean_text(
                data.get("history_user_id"),
                field_name="history_user_id",
                max_length=64,
                required=False,
            )
            or None,
            accent_color=_validate_color(data.get("accent_color")),
            sharing_enabled=bool(data.get("sharing_enabled", True)),
            consent_given=bool(data.get("consent_given", False)),
            consent_at=_clean_text(
                data.get("consent_at"),
                field_name="consent_at",
                max_length=64,
                required=False,
            )
            or utc_now_iso(),
            created_at=_clean_text(
                data.get("created_at"),
                field_name="created_at",
                max_length=64,
                required=False,
            )
            or utc_now_iso(),
            updated_at=_clean_text(
                data.get("updated_at"),
                field_name="updated_at",
                max_length=64,
                required=False,
            )
            or utc_now_iso(),
        )
        if not member.consent_given:
            raise MemberValidationError("Participant consent is required")
        return member

    @classmethod
    def create(cls, data: dict[str, object], *, existing: list[MemberConfig]) -> MemberConfig:
        """Create a new member from a validated WebSocket payload."""
        if not bool(data.get("consent_given")):
            raise MemberValidationError("Participant consent is required")

        tracker = validate_entity_id(
            data.get("tracker_entity_id"),
            field_name="tracker_entity_id",
            domains=TRACKER_DOMAINS,
            required=True,
        )
        if any(member.tracker_entity_id == tracker for member in existing):
            raise MemberValidationError("That tracker is already enrolled")
        device_id = (
            _clean_text(
                data.get("device_id"),
                field_name="device_id",
                max_length=64,
                required=False,
            )
            or None
        )
        if device_id and any(member.device_id == device_id for member in existing):
            raise MemberValidationError("That Companion device is already enrolled")

        colors = ACCENT_COLORS
        used = {member.accent_color for member in existing}
        accent = next(
            (color for color in colors if color not in used),
            colors[len(existing) % len(colors)],
        )

        now = utc_now_iso()
        return cls(
            id=f"member_{uuid.uuid4().hex[:12]}",
            name=_clean_text(data.get("name"), field_name="name", max_length=64),
            role=_validate_choice(data.get("role"), ROLES, "role"),
            platform=_validate_choice(data.get("platform"), PLATFORMS, "platform"),
            device_model=_clean_text(
                data.get("device_model"),
                field_name="device_model",
                max_length=64,
                required=False,
            ),
            tracker_entity_id=tracker,
            battery_entity_id=validate_entity_id(
                data.get("battery_entity_id"),
                field_name="battery_entity_id",
                domains=BATTERY_DOMAINS,
                required=False,
            ),
            charging_entity_id=validate_entity_id(
                data.get("charging_entity_id"),
                field_name="charging_entity_id",
                domains=CHARGING_DOMAINS,
                required=False,
            ),
            activity_entity_id=validate_entity_id(
                data.get("activity_entity_id"),
                field_name="activity_entity_id",
                domains=ACTIVITY_DOMAINS,
                required=False,
            ),
            speed_entity_id=validate_entity_id(
                data.get("speed_entity_id"),
                field_name="speed_entity_id",
                domains=SPEED_DOMAINS,
                required=False,
            ),
            address_entity_id=validate_entity_id(
                data.get("address_entity_id"),
                field_name="address_entity_id",
                domains=ADDRESS_DOMAINS,
                required=False,
            ),
            device_id=_clean_text(
                data.get("device_id"),
                field_name="device_id",
                max_length=64,
                required=False,
            )
            or None,
            history_shared=bool(data.get("history_shared", True)),
            history_user_id=_clean_text(
                data.get("history_user_id"),
                field_name="history_user_id",
                max_length=64,
                required=False,
            )
            or None,
            accent_color=_validate_color(data.get("accent_color")) or accent,
            sharing_enabled=bool(data.get("sharing_enabled", True)),
            consent_given=True,
            consent_at=now,
            created_at=now,
            updated_at=now,
        )

    def apply_update(
        self,
        data: dict[str, object],
        *,
        existing: list[MemberConfig],
    ) -> MemberConfig:
        """Return a copy with a validated partial update applied."""
        updates: dict[str, object] = {}

        if "name" in data:
            updates["name"] = _clean_text(data["name"], field_name="name", max_length=64)
        if "role" in data:
            updates["role"] = _validate_choice(data["role"], ROLES, "role")
        if "platform" in data:
            updates["platform"] = _validate_choice(data["platform"], PLATFORMS, "platform")
        if "device_model" in data:
            updates["device_model"] = _clean_text(
                data["device_model"],
                field_name="device_model",
                max_length=64,
                required=False,
            )
        if "accent_color" in data:
            updates["accent_color"] = _validate_color(data["accent_color"])
        if "sharing_enabled" in data:
            updates["sharing_enabled"] = bool(data["sharing_enabled"])
        if "device_id" in data:
            updates["device_id"] = (
                _clean_text(
                    data["device_id"],
                    field_name="device_id",
                    max_length=64,
                    required=False,
                )
                or None
            )
        if "history_shared" in data:
            updates["history_shared"] = bool(data["history_shared"])
        if "history_user_id" in data:
            updates["history_user_id"] = (
                _clean_text(
                    data["history_user_id"],
                    field_name="history_user_id",
                    max_length=64,
                    required=False,
                )
                or None
            )

        for key, domains in (
            ("tracker_entity_id", TRACKER_DOMAINS),
            ("battery_entity_id", BATTERY_DOMAINS),
            ("charging_entity_id", CHARGING_DOMAINS),
            ("activity_entity_id", ACTIVITY_DOMAINS),
            ("speed_entity_id", SPEED_DOMAINS),
            ("address_entity_id", ADDRESS_DOMAINS),
        ):
            if key not in data:
                continue
            value = validate_entity_id(
                data[key],
                field_name=key,
                domains=domains,
                required=key == "tracker_entity_id",
            )
            if key == "tracker_entity_id" and any(
                member.id != self.id and member.tracker_entity_id == value for member in existing
            ):
                raise MemberValidationError("That tracker is already enrolled")
            updates[key] = value

        updates["updated_at"] = utc_now_iso()
        return MemberConfig(
            **{
                **self.to_dict(),
                **updates,
            }
        )


def _validate_choice(value: object, choices: tuple[str, ...], field_name: str) -> str:
    if not isinstance(value, str) or value not in choices:
        raise MemberValidationError(f"{field_name} is not supported")
    return value


def _validate_color(value: object) -> str:
    if value in (None, ""):
        return ACCENT_COLORS[0]
    if not isinstance(value, str) or not HEX_COLOR_RE.match(value):
        raise MemberValidationError("accent_color must be a hex color")
    return value.upper()


def validate_settings_patch(patch: object) -> dict[str, object]:
    """Validate the subset of settings that can be changed at runtime."""
    if not isinstance(patch, dict):
        raise MemberValidationError("settings must be an object")
    allowed = {"unit_system", "show_place_geofences", "show_accuracy"}
    if unknown := set(patch) - allowed:
        raise MemberValidationError(f"Unsupported setting: {min(unknown)}")
    result: dict[str, object] = {}
    if "unit_system" in patch:
        if patch["unit_system"] not in UNIT_SYSTEMS:
            raise MemberValidationError("unit_system is not supported")
        result["unit_system"] = patch["unit_system"]
    for key in ("show_place_geofences", "show_accuracy"):
        if key in patch:
            if not isinstance(patch[key], bool):
                raise MemberValidationError(f"{key} must be a boolean")
            result[key] = patch[key]
    return result
