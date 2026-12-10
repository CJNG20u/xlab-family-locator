"""Graphical configuration and options flows for xLab Family Locator."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    ALERT_ACCURACY_MAX_METERS,
    ALERT_ACCURACY_MIN_METERS,
    ALERT_GEOFENCE_DWELL_MINUTES_MAX,
    ALERT_GEOFENCE_DWELL_MINUTES_MIN,
    ALERT_HISTORY_RETENTION_OPTIONS,
    CONF_ALERT_GEOFENCE_DWELL_MINUTES,
    CONF_ALERT_HISTORY_RETENTION_DAYS,
    CONF_ALERT_INCLUDE_PLACE_NAMES,
    CONF_ALERT_MAX_ACCURACY_METERS,
    CONF_ALLOW_NON_ADMIN_VIEWERS,
    CONF_EXTERNAL_TILES_CONSENT,
    CONF_MAP_ATTRIBUTION,
    CONF_MAP_SOURCE,
    CONF_MAP_TILE_URL,
    CONF_ROUTING_CONSENT,
    CONF_ROUTING_PROVIDER,
    CONF_ROUTING_TIMEOUT,
    CONF_ROUTING_URL,
    CONF_STALE_AFTER_MINUTES,
    CONF_TRIP_AUTO_LOCATION_REFRESH,
    CONF_TRIP_HISTORY_VISIBILITY,
    CONF_TRIP_MAX_ACCURACY_METERS,
    CONF_TRIP_MAX_GAP_MINUTES,
    CONF_TRIP_MIN_DISTANCE_MILES,
    CONF_TRIP_MIN_MOVEMENT_MINUTES,
    CONF_TRIP_RETENTION_DAYS,
    CONF_TRIP_STATIONARY_MINUTES,
    DEFAULT_ALERT_GEOFENCE_DWELL_MINUTES,
    DEFAULT_ALERT_HISTORY_RETENTION_DAYS,
    DEFAULT_ALERT_INCLUDE_PLACE_NAMES,
    DEFAULT_ALERT_MAX_ACCURACY_METERS,
    DEFAULT_ALLOW_NON_ADMIN_VIEWERS,
    DEFAULT_EXTERNAL_TILES_CONSENT,
    DEFAULT_MAP_ATTRIBUTION,
    DEFAULT_MAP_SOURCE,
    DEFAULT_MAP_TILE_URL,
    DEFAULT_OPTIONS,
    DEFAULT_ROUTING_CONSENT,
    DEFAULT_ROUTING_PROVIDER,
    DEFAULT_ROUTING_TIMEOUT,
    DEFAULT_ROUTING_URL,
    DEFAULT_STALE_AFTER_MINUTES,
    DEFAULT_TRIP_AUTO_LOCATION_REFRESH,
    DEFAULT_TRIP_HISTORY_VISIBILITY,
    DEFAULT_TRIP_MAX_ACCURACY_METERS,
    DEFAULT_TRIP_MAX_GAP_MINUTES,
    DEFAULT_TRIP_MIN_DISTANCE_MILES,
    DEFAULT_TRIP_MIN_MOVEMENT_MINUTES,
    DEFAULT_TRIP_RETENTION_DAYS,
    DEFAULT_TRIP_STATIONARY_MINUTES,
    DOMAIN,
    MAP_SOURCE_AMOLED,
    MAP_SOURCE_OPENFREEMAP_DARK,
    MAP_SOURCES,
    MAX_STALE_AFTER_MINUTES,
    MIN_STALE_AFTER_MINUTES,
    NAME,
    TRIP_RETENTION_DAYS_OPTIONS,
)


def _number_selector(
    *, minimum: float, maximum: float, step: float, unit: str
) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=step,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement=unit,
        )
    )


def _options_schema(options: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_STALE_AFTER_MINUTES,
                default=options.get(CONF_STALE_AFTER_MINUTES, DEFAULT_STALE_AFTER_MINUTES),
            ): _number_selector(
                minimum=MIN_STALE_AFTER_MINUTES, maximum=MAX_STALE_AFTER_MINUTES, step=1, unit="min"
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
                selector.TextSelectorConfig(type=selector.TextSelectorType.URL)
            ),
            vol.Optional(
                CONF_MAP_ATTRIBUTION,
                default=options.get(CONF_MAP_ATTRIBUTION, DEFAULT_MAP_ATTRIBUTION),
            ): selector.TextSelector(),
            vol.Optional(
                CONF_EXTERNAL_TILES_CONSENT,
                default=options.get(CONF_EXTERNAL_TILES_CONSENT, DEFAULT_EXTERNAL_TILES_CONSENT),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_TRIP_MIN_DISTANCE_MILES,
                default=options.get(CONF_TRIP_MIN_DISTANCE_MILES, DEFAULT_TRIP_MIN_DISTANCE_MILES),
            ): _number_selector(minimum=0.02, maximum=25, step=0.01, unit="mi"),
            vol.Optional(
                CONF_TRIP_MIN_MOVEMENT_MINUTES,
                default=options.get(
                    CONF_TRIP_MIN_MOVEMENT_MINUTES,
                    DEFAULT_TRIP_MIN_MOVEMENT_MINUTES,
                ),
            ): _number_selector(minimum=0.5, maximum=120, step=0.5, unit="min"),
            vol.Optional(
                CONF_TRIP_STATIONARY_MINUTES,
                default=options.get(CONF_TRIP_STATIONARY_MINUTES, DEFAULT_TRIP_STATIONARY_MINUTES),
            ): _number_selector(minimum=1, maximum=240, step=1, unit="min"),
            vol.Optional(
                CONF_TRIP_MAX_ACCURACY_METERS,
                default=options.get(
                    CONF_TRIP_MAX_ACCURACY_METERS,
                    DEFAULT_TRIP_MAX_ACCURACY_METERS,
                ),
            ): _number_selector(minimum=10, maximum=1000, step=5, unit="m"),
            vol.Optional(
                CONF_TRIP_MAX_GAP_MINUTES,
                default=options.get(CONF_TRIP_MAX_GAP_MINUTES, DEFAULT_TRIP_MAX_GAP_MINUTES),
            ): _number_selector(minimum=2, maximum=240, step=1, unit="min"),
            vol.Optional(
                CONF_TRIP_RETENTION_DAYS,
                default=str(options.get(CONF_TRIP_RETENTION_DAYS, DEFAULT_TRIP_RETENTION_DAYS)),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[str(days) for days in TRIP_RETENTION_DAYS_OPTIONS],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_ALERT_INCLUDE_PLACE_NAMES,
                default=options.get(
                    CONF_ALERT_INCLUDE_PLACE_NAMES,
                    DEFAULT_ALERT_INCLUDE_PLACE_NAMES,
                ),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_ALERT_GEOFENCE_DWELL_MINUTES,
                default=options.get(
                    CONF_ALERT_GEOFENCE_DWELL_MINUTES,
                    DEFAULT_ALERT_GEOFENCE_DWELL_MINUTES,
                ),
            ): _number_selector(
                minimum=ALERT_GEOFENCE_DWELL_MINUTES_MIN,
                maximum=ALERT_GEOFENCE_DWELL_MINUTES_MAX,
                step=1,
                unit="min",
            ),
            vol.Optional(
                CONF_ALERT_MAX_ACCURACY_METERS,
                default=options.get(
                    CONF_ALERT_MAX_ACCURACY_METERS,
                    DEFAULT_ALERT_MAX_ACCURACY_METERS,
                ),
            ): _number_selector(
                minimum=ALERT_ACCURACY_MIN_METERS,
                maximum=ALERT_ACCURACY_MAX_METERS,
                step=5,
                unit="m",
            ),
            vol.Optional(
                CONF_ALERT_HISTORY_RETENTION_DAYS,
                default=str(
                    options.get(
                        CONF_ALERT_HISTORY_RETENTION_DAYS,
                        DEFAULT_ALERT_HISTORY_RETENTION_DAYS,
                    )
                ),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[str(days) for days in ALERT_HISTORY_RETENTION_OPTIONS],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_TRIP_AUTO_LOCATION_REFRESH,
                default=options.get(
                    CONF_TRIP_AUTO_LOCATION_REFRESH,
                    DEFAULT_TRIP_AUTO_LOCATION_REFRESH,
                ),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_ROUTING_PROVIDER,
                default=options.get(CONF_ROUTING_PROVIDER, DEFAULT_ROUTING_PROVIDER),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value="disabled", label="Disabled"),
                        selector.SelectOptionDict(value="osrm", label="OSRM"),
                        selector.SelectOptionDict(value="valhalla", label="Valhalla"),
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_ROUTING_URL,
                default=options.get(CONF_ROUTING_URL, DEFAULT_ROUTING_URL),
            ): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.URL)
            ),
            vol.Optional(
                CONF_ROUTING_CONSENT,
                default=options.get(CONF_ROUTING_CONSENT, DEFAULT_ROUTING_CONSENT),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_ROUTING_TIMEOUT,
                default=options.get(CONF_ROUTING_TIMEOUT, DEFAULT_ROUTING_TIMEOUT),
            ): _number_selector(minimum=3, maximum=30, step=1, unit="s"),
            vol.Optional(
                CONF_TRIP_HISTORY_VISIBILITY,
                default=options.get(CONF_TRIP_HISTORY_VISIBILITY, DEFAULT_TRIP_HISTORY_VISIBILITY),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value="admins", label="Administrators only"),
                        selector.SelectOptionDict(
                            value="viewers",
                            label="All authorized viewers with member history sharing",
                        ),
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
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
                ): _number_selector(
                    minimum=MIN_STALE_AFTER_MINUTES,
                    maximum=MAX_STALE_AFTER_MINUTES,
                    step=1,
                    unit="min",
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
    """Edit privacy, freshness, map and trip options."""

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
