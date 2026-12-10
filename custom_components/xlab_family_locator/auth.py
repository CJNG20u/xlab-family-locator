"""Authorization helpers for the xLab Family Locator integration."""

from __future__ import annotations

from typing import Any

from homeassistant.auth.models import User
from homeassistant.core import HomeAssistant

from .const import CONF_ALLOW_NON_ADMIN_VIEWERS, DEFAULT_ALLOW_NON_ADMIN_VIEWERS, DOMAIN


def is_active_admin(user: User | None) -> bool:
    """Return whether the user is an active administrator."""
    return user is not None and user.is_active and user.is_admin


def can_view(user: User | None, options: dict[str, Any]) -> bool:
    """Return whether the authenticated user may read family locations.

    By default only active Home Assistant administrators may read the
    snapshot. The integration option may explicitly opt in to allowing
    other authenticated, active users.
    """
    if user is None or not user.is_active:
        return False
    if user.is_admin:
        return True
    return bool(options.get(CONF_ALLOW_NON_ADMIN_VIEWERS, DEFAULT_ALLOW_NON_ADMIN_VIEWERS))


def get_loaded_data(hass: HomeAssistant) -> Any:
    """Return the loaded integration data, if any.

    Single-config-entry is enforced by the manifest, so there is at most one
    active data object. Returning None lets every command fail closed after
    the integration has been unloaded.
    """
    entries = hass.data.get(DOMAIN)
    if not isinstance(entries, dict):
        return None
    return next(iter(entries.values()), None)
