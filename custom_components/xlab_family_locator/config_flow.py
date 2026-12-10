"""Graphical configuration and options flows for xLab Family Locator."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_ALLOW_NON_ADMIN_VIEWERS,
    CONF_EXTERNAL_TILES_CONSENT,
    CONF_MAP_ATTRIBUTION,
    CONF_MAP_SOURCE,
    CONF_MAP_TILE_URL,
    CONF_STALE_AFTER_MINUTES,
    DEFAULT_ALLOW_NON_ADMIN_VIEWERS,
    DEFAULT_EXTERNAL_TILES_CONSENT,
    DEFAULT_MAP_ATTRIBUTION,
    DEFAULT_MAP_SOURCE,
    DEFAULT_MAP_TILE_URL,
    DEFAULT_OPTIONS,
    DEFAULT_STALE_AFTER_MINUTES,
    DOMAIN,
    MAP_SOURCE_AMOLED,
    MAP_SOURCE_OPENFREEMAP_DARK,
    MAP_SOURCES,
    MAX_STALE_AFTER_MINUTES,
    MIN_STALE_AFTER_MINUTES,
    NAME,
)


def _options_schema(options: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_STALE_AFTER_MINUTES,
                default=options.get(CONF_STALE_AFTER_MINUTES, DEFAULT_STALE_AFTER_MINUTES),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=MIN_STALE_AFTER_MINUTES,
                    max=MAX_STALE_AFTER_MINUTES,
                    step=1,
                    mode=selector.NumberSelectorMode.BOX,
                    unit_of_measurement="min",
                )
            ),
            vol.Optional(
                CONF_ALLOW_NON_ADMIN_VIEWERS,
                default=options.get(CONF_ALLOW_NON_ADMIN_VIEWERS, DEFAULT_ALLOW_NON_ADMIN_VIEWERS),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_MAP_SOURCE,
                default=options.get(CONF_MAP_SOURCE, DEFAULT_MAP_SOURCE),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(
                            value="openfreemap_dark",
                            label="OpenFreeMap Dark (recommended)",
                        ),
                        selector.SelectOptionDict(
                            value="openfreemap_light",
                            label="OpenFreeMap Light",
                        ),
                        selector.SelectOptionDict(
                            value="local_tiles",
                            label="Self-hosted map tiles",
                        ),
                        selector.SelectOptionDict(
                            value="amoled",
                            label="Offline AMOLED · no basemap",
                        ),
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_MAP_TILE_URL,
                default=options.get(CONF_MAP_TILE_URL, DEFAULT_MAP_TILE_URL),
            ): selector.TextSelector(
                selector.TextSelectorConfig(
                    type=selector.TextSelectorType.URL,
                )
            ),
            vol.Optional(
                CONF_MAP_ATTRIBUTION,
                default=options.get(CONF_MAP_ATTRIBUTION, DEFAULT_MAP_ATTRIBUTION),
            ): selector.TextSelector(),
            vol.Optional(
                CONF_EXTERNAL_TILES_CONSENT,
                default=options.get(CONF_EXTERNAL_TILES_CONSENT, DEFAULT_EXTERNAL_TILES_CONSENT),
            ): selector.BooleanSelector(),
        }
    )


class XLabFamilyLocatorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial graphical setup."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Create the single integration entry."""
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")

        if user_input is not None:
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()
            external_tiles = bool(user_input.get(CONF_EXTERNAL_TILES_CONSENT, False))
            options = {
                **DEFAULT_OPTIONS,
                CONF_STALE_AFTER_MINUTES: user_input.get(
                    CONF_STALE_AFTER_MINUTES, DEFAULT_STALE_AFTER_MINUTES
                ),
                CONF_ALLOW_NON_ADMIN_VIEWERS: user_input.get(
                    CONF_ALLOW_NON_ADMIN_VIEWERS, DEFAULT_ALLOW_NON_ADMIN_VIEWERS
                ),
                CONF_MAP_SOURCE: (
                    MAP_SOURCE_OPENFREEMAP_DARK if external_tiles else MAP_SOURCE_AMOLED
                ),
                CONF_EXTERNAL_TILES_CONSENT: external_tiles,
            }
            return self.async_create_entry(title=NAME, data={}, options=options)

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_STALE_AFTER_MINUTES,
                    default=DEFAULT_STALE_AFTER_MINUTES,
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=MIN_STALE_AFTER_MINUTES,
                        max=MAX_STALE_AFTER_MINUTES,
                        step=1,
                        mode=selector.NumberSelectorMode.BOX,
                        unit_of_measurement="min",
                    )
                ),
                vol.Optional(
                    CONF_ALLOW_NON_ADMIN_VIEWERS,
                    default=DEFAULT_ALLOW_NON_ADMIN_VIEWERS,
                ): selector.BooleanSelector(),
                vol.Optional(
                    CONF_EXTERNAL_TILES_CONSENT,
                    default=DEFAULT_EXTERNAL_TILES_CONSENT,
                ): selector.BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return XLabFamilyLocatorOptionsFlow()


class XLabFamilyLocatorOptionsFlow(OptionsFlow):
    """Edit privacy, freshness and map source options."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Manage integration options."""
        if user_input is not None:
            if user_input.get(CONF_MAP_SOURCE) not in MAP_SOURCES:
                return self.async_show_form(
                    step_id="init",
                    data_schema=_options_schema({**self.config_entry.options, **user_input}),
                    errors={CONF_MAP_SOURCE: "invalid_map_source"},
                )
            if user_input.get(CONF_MAP_SOURCE) != MAP_SOURCE_AMOLED and not user_input.get(
                CONF_EXTERNAL_TILES_CONSENT, False
            ):
                return self.async_show_form(
                    step_id="init",
                    data_schema=_options_schema({**self.config_entry.options, **user_input}),
                    errors={CONF_EXTERNAL_TILES_CONSENT: "external_tiles_consent_required"},
                )
            if (
                user_input.get(CONF_MAP_SOURCE) == "local_tiles"
                and not str(user_input.get(CONF_MAP_TILE_URL, "")).strip()
            ):
                return self.async_show_form(
                    step_id="init",
                    data_schema=_options_schema({**self.config_entry.options, **user_input}),
                    errors={CONF_MAP_TILE_URL: "tile_url_required"},
                )
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=_options_schema(dict(self.config_entry.options)),
        )
