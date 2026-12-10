"""Tests for member validation, consent and non-persistence of GPS."""

from __future__ import annotations

import pytest
from custom_components.xlab_family_locator.models import (
    MemberConfig,
    MemberValidationError,
    validate_settings_patch,
)


def member_input(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "name": "Alex Doe",
        "role": "member",
        "platform": "ios",
        "device_model": "iPhone",
        "tracker_entity_id": "device_tracker.alex_iphone",
        "battery_entity_id": "sensor.alex_iphone_battery_level",
        "charging_entity_id": None,
        "activity_entity_id": None,
        "speed_entity_id": None,
        "consent_given": True,
    }
    data.update(overrides)
    return data


def test_consent_is_required() -> None:
    with pytest.raises(MemberValidationError, match="consent"):
        MemberConfig.create(member_input(consent_given=False), existing=[])


def test_invalid_tracker_domain_rejected() -> None:
    with pytest.raises(MemberValidationError, match="unsupported domain"):
        MemberConfig.create(member_input(tracker_entity_id="sensor.not_a_tracker"), existing=[])


def test_duplicate_tracker_rejected() -> None:
    first = MemberConfig.create(member_input(), existing=[])
    with pytest.raises(MemberValidationError, match="already enrolled"):
        MemberConfig.create(member_input(name="Other Person"), existing=[first])


def test_update_validation_and_duplicate_tracker() -> None:
    first = MemberConfig.create(member_input(), existing=[])
    second = MemberConfig.create(
        member_input(name="Second Person", tracker_entity_id="device_tracker.second"),
        existing=[first],
    )
    with pytest.raises(MemberValidationError, match="already enrolled"):
        second.apply_update(
            {"tracker_entity_id": "device_tracker.alex_iphone"}, existing=[first, second]
        )

    updated = second.apply_update(
        {"name": " Second Renamed ", "sharing_enabled": False}, existing=[first, second]
    )
    assert updated.name == "Second Renamed"
    assert updated.sharing_enabled is False


def test_settings_patch_is_strict() -> None:
    assert validate_settings_patch({"unit_system": "metric"}) == {"unit_system": "metric"}
    with pytest.raises(MemberValidationError, match="Unsupported"):
        validate_settings_patch({"allow_non_admin_viewers": True})
    with pytest.raises(MemberValidationError):
        validate_settings_patch({"unit_system": "yards"})


def test_member_serialization_contains_no_coordinates() -> None:
    member = MemberConfig.create(member_input(), existing=[])
    serialized = member.to_dict()
    text = str(serialized).lower()
    assert "latitude" not in text
    assert "longitude" not in text
    assert "gps" not in text.replace("battery", "")
    assert serialized["consent_given"] is True
    assert serialized["tracker_entity_id"] == "device_tracker.alex_iphone"
