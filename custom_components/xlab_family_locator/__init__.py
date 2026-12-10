"""xLab Family Locator — privacy-first family location panel for Home Assistant."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .alert_store import AlertStore
from .const import (
    CONF_EXTERNAL_TILES_CONSENT,
    CONF_MAP_ATTRIBUTION,
    CONF_MAP_SOURCE,
    DOMAIN,
    LEGACY_MAP_SOURCE_CARTO,
    MAP_SOURCE_OPENFREEMAP_DARK,
    OPENFREEMAP_ATTRIBUTION,
)
from .coordinator import FamilyLocatorData
from .panel import (
    async_register_panel,
    async_register_static_path,
    async_unregister_panel,
)
from .store import FamilyLocatorStore
from .trip_store import TripStore
from .websocket_api import async_register_websocket_commands

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the authenticated WebSocket API and static panel assets."""
    hass.data.setdefault(DOMAIN, {})
    await async_register_static_path(hass)
    async_register_websocket_commands(hass)
    return True


def _migrate_legacy_carto_options(entry: ConfigEntry) -> dict[str, object] | None:
    """Replace the retired CARTO source and revoke its old tile consent."""
    if entry.options.get(CONF_MAP_SOURCE) != LEGACY_MAP_SOURCE_CARTO:
        return None
    return {
        **dict(entry.options),
        CONF_MAP_SOURCE: MAP_SOURCE_OPENFREEMAP_DARK,
        CONF_EXTERNAL_TILES_CONSENT: False,
        CONF_MAP_ATTRIBUTION: OPENFREEMAP_ATTRIBUTION,
    }


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up xLab Family Locator from a config entry."""
    if (migrated_options := _migrate_legacy_carto_options(entry)) is not None:
        hass.config_entries.async_update_entry(entry, options=migrated_options)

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
    trip_store = TripStore(hass, entry.entry_id)
    await trip_store.async_remove()
    alert_store = AlertStore(hass, entry.entry_id)
    await alert_store.async_remove()


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Push updated options to connected panels without reloading."""
    data = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if isinstance(data, FamilyLocatorData):
        data.async_options_updated()
