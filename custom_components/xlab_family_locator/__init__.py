"""xLab Family Locator — privacy-first family location panel for Home Assistant."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .coordinator import FamilyLocatorData
from .panel import (
    async_register_panel,
    async_register_static_path,
    async_unregister_panel,
)
from .store import FamilyLocatorStore
from .websocket_api import async_register_websocket_commands

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the authenticated WebSocket API and static panel assets."""
    hass.data.setdefault(DOMAIN, {})
    await async_register_static_path(hass)
    async_register_websocket_commands(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up xLab Family Locator from a config entry."""
    store = FamilyLocatorStore(hass, entry.entry_id)
    data = FamilyLocatorData(hass, entry, store)
    await data.async_start()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = data
    await async_register_panel(hass)

    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the integration, stop listeners and remove the panel."""
    data: FamilyLocatorData | None = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if data is not None:
        await data.async_stop()
    async_unregister_panel(hass)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete locally stored enrollment and consent data."""
    store = FamilyLocatorStore(hass, entry.entry_id)
    await store.async_remove()


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Push updated options to connected panels without reloading."""
    data = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if isinstance(data, FamilyLocatorData):
        data.async_options_updated()
