"""Native Home Assistant sidebar panel registration."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import (
    DOMAIN,
    PANEL_ICON,
    PANEL_MODULE_FILE,
    PANEL_STATIC_URL,
    PANEL_URL_PATH,
    PANEL_WEBCOMPONENT,
    VERSION,
)

_LOGGER = logging.getLogger(__name__)

_FRONTEND_DIR = Path(__file__).parent / "frontend"
_STATIC_REGISTERED = f"{DOMAIN}_static_registered"


async def async_register_static_path(hass: HomeAssistant) -> None:
    """Serve the locally bundled panel assets exactly once."""
    if hass.data.get(_STATIC_REGISTERED):
        return
    if not (_FRONTEND_DIR / PANEL_MODULE_FILE).is_file():
        _LOGGER.error(
            "The xLab Family Locator frontend bundle is missing. "
            "Reinstall the integration or build the frontend."
        )
        return
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                PANEL_STATIC_URL,
                str(_FRONTEND_DIR),
                cache_headers=False,
            )
        ]
    )
    hass.data[_STATIC_REGISTERED] = True


async def async_register_panel(hass: HomeAssistant) -> None:
    """Register the native sidebar panel."""
    if not (_FRONTEND_DIR / PANEL_MODULE_FILE).is_file():
        _LOGGER.warning(
            "Frontend bundle missing; the xLab Family Locator sidebar panel "
            "was not registered. Build the frontend before installing."
        )
        return
    panels = hass.data.get(frontend.DATA_PANELS, {})
    if PANEL_URL_PATH in panels:
        return
    await panel_custom.async_register_panel(
        hass,
        webcomponent_name=PANEL_WEBCOMPONENT,
        frontend_url_path=PANEL_URL_PATH,
        sidebar_title="xLab Family Locator",
        sidebar_icon=PANEL_ICON,
        module_url=f"{PANEL_STATIC_URL}/{PANEL_MODULE_FILE}?v={VERSION}",
        config={"version": VERSION},
        embed_iframe=False,
        require_admin=False,
        handle_safe_area=True,
    )


def async_unregister_panel(hass: HomeAssistant) -> None:
    """Remove the panel when the config entry unloads."""
    if PANEL_URL_PATH in hass.data.get(frontend.DATA_PANELS, {}):
        frontend.async_remove_panel(hass, PANEL_URL_PATH)
