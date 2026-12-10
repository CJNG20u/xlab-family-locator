"""Local configuration storage for xLab Family Locator."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    DEFAULT_SHOW_ACCURACY,
    DEFAULT_SHOW_PLACE_GEOFENCES,
    DEFAULT_UNIT_SYSTEM,
    DOMAIN,
    STORAGE_KEY,
    STORAGE_VERSION,
)
from .models import MemberConfig, MemberValidationError

_LOGGER = logging.getLogger(__name__)


class FamilyLocatorStore:
    """Persist only enrollment, consent and display settings.

    Live GPS coordinates, battery levels and speeds are deliberately never
    stored here. This avoids duplicating sensitive Recorder data.
    """

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{STORAGE_KEY}.{entry_id}"
        )
        self.members: list[MemberConfig] = []
        self.unit_system: str = DEFAULT_UNIT_SYSTEM
        self.show_place_geofences: bool = DEFAULT_SHOW_PLACE_GEOFENCES
        self.show_accuracy: bool = DEFAULT_SHOW_ACCURACY

    async def async_load(self) -> None:
        """Load stored configuration, ignoring malformed entries safely."""
        data = await self._store.async_load()
        if not isinstance(data, dict):
            return

        raw_members = data.get("members")
        if isinstance(raw_members, list):
            members: list[MemberConfig] = []
            for raw in raw_members:
                if not isinstance(raw, dict):
                    continue
                try:
                    members.append(MemberConfig.from_dict(raw))
                except MemberValidationError as err:
                    _LOGGER.warning("Ignoring invalid stored member: %s", err)
            self.members = members

        settings = data.get("settings")
        if isinstance(settings, dict):
            if settings.get("unit_system") in (
                "home_assistant",
                "metric",
                "imperial",
            ):
                self.unit_system = settings["unit_system"]
            if isinstance(settings.get("show_place_geofences"), bool):
                self.show_place_geofences = settings["show_place_geofences"]
            if isinstance(settings.get("show_accuracy"), bool):
                self.show_accuracy = settings["show_accuracy"]

    def _as_dict(self) -> dict[str, Any]:
        return {
            "version": STORAGE_VERSION,
            "members": [member.to_dict() for member in self.members],
            "settings": {
                "unit_system": self.unit_system,
                "show_place_geofences": self.show_place_geofences,
                "show_accuracy": self.show_accuracy,
            },
        }

    async def async_save(self) -> None:
        """Write configuration immediately."""
        await self._store.async_save(self._as_dict())

    def async_delay_save(self) -> None:
        """Debounce frequent settings writes."""
        self._store.async_delay_save(self._as_dict, 1.0)

    async def async_remove(self) -> None:
        """Remove the store when the config entry is deleted."""
        await self._store.async_remove()

    def get_member(self, member_id: str) -> MemberConfig | None:
        """Return one enrolled member."""
        return next((member for member in self.members if member.id == member_id), None)

    def add_member(self, member: MemberConfig) -> None:
        """Add an enrolled member."""
        self.members.append(member)

    def replace_member(self, member: MemberConfig) -> None:
        """Replace an enrolled member by ID."""
        self.members = [
            member if existing.id == member.id else existing for existing in self.members
        ]

    def remove_member(self, member_id: str) -> bool:
        """Remove a member. Returns whether anything was removed."""
        before = len(self.members)
        self.members = [member for member in self.members if member.id != member_id]
        return len(self.members) != before


def storage_key(entry_id: str) -> str:
    """Expose the concrete storage key for tests and diagnostics."""
    return f"{DOMAIN}.{STORAGE_KEY}.{entry_id}"
