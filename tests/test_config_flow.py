"""Config flow and options flow tests."""

from __future__ import annotations

from custom_components.xlab_family_locator.const import (
    CONF_ALLOW_NON_ADMIN_VIEWERS,
    CONF_MAP_SOURCE,
    CONF_STALE_AFTER_MINUTES,
    DOMAIN,
    NAME,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry


async def test_user_flow_creates_single_entry(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "http", {})

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] == "form"
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_STALE_AFTER_MINUTES: 20, CONF_ALLOW_NON_ADMIN_VIEWERS: False},
    )
    await hass.async_block_till_done()

    assert result["type"] == "create_entry"
    assert result["title"] == NAME
    assert result["options"][CONF_STALE_AFTER_MINUTES] == 20

    second = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert second["type"] == "abort"
    assert second["reason"] in ("already_configured", "single_instance_allowed")


async def test_options_flow_updates_privacy_and_map(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["type"] == "form"
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_STALE_AFTER_MINUTES: 30,
            CONF_ALLOW_NON_ADMIN_VIEWERS: True,
            CONF_MAP_SOURCE: "amoled",
            "map_tile_url": "",
            "map_attribution": "",
        },
    )
    await hass.async_block_till_done()

    assert result["type"] == "create_entry"
    assert config_entry.options[CONF_STALE_AFTER_MINUTES] == 30
    assert config_entry.options[CONF_ALLOW_NON_ADMIN_VIEWERS] is True


async def test_options_flow_requires_local_tile_url(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_STALE_AFTER_MINUTES: 15,
            CONF_ALLOW_NON_ADMIN_VIEWERS: False,
            CONF_MAP_SOURCE: "local_tiles",
            "map_tile_url": "   ",
            "map_attribution": "",
            "external_tiles_consent": True,
        },
    )

    assert result["type"] == "form"
    assert result["errors"] == {"map_tile_url": "tile_url_required"}


async def test_user_flow_can_opt_into_openfreemap_streets(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "http", {})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_STALE_AFTER_MINUTES: 15,
            CONF_ALLOW_NON_ADMIN_VIEWERS: False,
            "external_tiles_consent": True,
        },
    )
    await hass.async_block_till_done()

    assert result["type"] == "create_entry"
    assert result["options"][CONF_MAP_SOURCE] == "openfreemap_dark"
    assert result["options"]["external_tiles_consent"] is True


async def test_options_flow_requires_explicit_tile_consent(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_STALE_AFTER_MINUTES: 15,
            CONF_ALLOW_NON_ADMIN_VIEWERS: False,
            CONF_MAP_SOURCE: "openfreemap_dark",
            "map_tile_url": "",
            "map_attribution": "© OpenStreetMap contributors · OpenMapTiles · OpenFreeMap",
            "external_tiles_consent": False,
        },
    )
    assert result["type"] == "form"
    assert result["errors"] == {"external_tiles_consent": "external_tiles_consent_required"}


async def test_options_flow_updates_trip_thresholds_and_visibility(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_STALE_AFTER_MINUTES: 15,
            CONF_ALLOW_NON_ADMIN_VIEWERS: True,
            CONF_MAP_SOURCE: "amoled",
            "map_tile_url": "",
            "map_attribution": "",
            "trip_min_distance_miles": 0.5,
            "trip_min_movement_minutes": 3,
            "trip_stationary_minutes": 12,
            "trip_max_accuracy_meters": 150,
            "trip_max_gap_minutes": 45,
            "trip_history_retention_days": "30",
            "trip_history_visibility": "viewers",
            "trip_auto_location_refresh": True,
        },
    )
    await hass.async_block_till_done()

    assert result["type"] == "create_entry"
    assert config_entry.options["trip_min_distance_miles"] == 0.5
    assert config_entry.options["trip_min_movement_minutes"] == 3
    assert config_entry.options["trip_stationary_minutes"] == 12
    assert config_entry.options["trip_max_accuracy_meters"] == 150
    assert config_entry.options["trip_max_gap_minutes"] == 45
    assert config_entry.options["trip_history_retention_days"] == "30"
    assert config_entry.options["trip_history_visibility"] == "viewers"
    assert config_entry.options["trip_auto_location_refresh"] is True
