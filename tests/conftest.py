"""Shared pytest fixtures for the xLab Family Locator integration."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

import pytest
from custom_components.xlab_family_locator.const import (
    DEFAULT_OPTIONS,
    DOMAIN,
    NAME,
)
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Enable loading custom integrations from the repository."""
    return None


@pytest.fixture
def entry_options() -> dict[str, Any]:
    """Return a copy of the default config entry options."""
    return dict(DEFAULT_OPTIONS)


@pytest.fixture
async def config_entry(
    hass: HomeAssistant, entry_options: dict[str, Any]
) -> AsyncGenerator[MockConfigEntry]:
    """Create and set up a config entry."""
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
    yield entry
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


@pytest.fixture
def tracker_attrs() -> dict[str, Any]:
    """Return realistic Companion device_tracker attributes without real data."""
    return {
        "source_type": "gps",
        "latitude": 45.5231,
        "longitude": -122.6819,
        "gps_accuracy": 12,
        "altitude": 40,
        "course": 90,
        "speed": 10,
        "friendly_name": "Test Phone",
    }
