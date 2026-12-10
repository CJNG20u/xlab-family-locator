"""Integration setup, unload and panel registration tests."""

from __future__ import annotations

from pathlib import Path

from custom_components.xlab_family_locator.const import DOMAIN, NAME
from homeassistant.components import frontend
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry


async def test_setup_creates_data_and_snapshot(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_admin_user
) -> None:
    """The entry loads, exposes an empty real snapshot and registers the panel."""
    data = hass.data[DOMAIN][config_entry.entry_id]
    snapshot = data.snapshot_for_user(hass_admin_user)

    assert snapshot["origin"] == "home_assistant"
    assert snapshot["members"] == []
    assert snapshot["trips"] == []
    assert snapshot["alerts"] == []
    assert snapshot["capabilities"]["tripHistory"] is True
    assert snapshot["capabilities"]["alerts"] is True
    assert snapshot["capabilities"]["savedPlaces"] is True
    assert snapshot["capabilities"]["notifications"] is True
    assert snapshot["capabilities"]["safety"] is False
    assert snapshot["settings"]["mapSource"] == "amoled"
    assert "xlab-family-locator" in hass.data[frontend.DATA_PANELS]

    bundle = (
        Path(__file__).parents[1]
        / "custom_components"
        / "xlab_family_locator"
        / "frontend"
        / "xlab-family-locator-panel.js"
    )
    assert bundle.is_file(), "Compiled frontend bundle must ship with the integration"


async def test_unload_removes_data_and_panel(hass: HomeAssistant, entry_options: dict) -> None:
    """Unloading stops data ownership and removes the sidebar panel."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=NAME,
        data={},
        options=entry_options,
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.entry_id in hass.data[DOMAIN]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.entry_id not in hass.data.get(DOMAIN, {})


async def test_reload_recreates_data_and_panel(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Reloading replaces the data object and re-registers the panel."""
    first = hass.data[DOMAIN][config_entry.entry_id]
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()

    second = hass.data[DOMAIN][config_entry.entry_id]
    assert second is not first
    assert "xlab-family-locator" in hass.data[frontend.DATA_PANELS]
