"""Optional routing provider safety tests."""

from __future__ import annotations

import pytest
from custom_components.xlab_family_locator.const import DEFAULT_OPTIONS
from custom_components.xlab_family_locator.routing import RoutingManager, RoutingUnavailable
from homeassistant.core import HomeAssistant


async def test_routing_disabled_and_consent_required(hass: HomeAssistant) -> None:
    manager = RoutingManager(hass)
    with pytest.raises(RoutingUnavailable):
        await manager.async_route((45.5, -122.6), (45.4, -122.5), dict(DEFAULT_OPTIONS))
    options = {
        **DEFAULT_OPTIONS,
        "routing_provider": "osrm",
        "routing_url": "https://router.example.test",
        "routing_consent": False,
    }
    assert manager.status(options)["available"] is False
    with pytest.raises(RoutingUnavailable):
        await manager.async_route((45.5, -122.6), (45.4, -122.5), options)


async def test_routing_rejects_invalid_or_credentialed_url(hass: HomeAssistant) -> None:
    manager = RoutingManager(hass)
    base = {
        **DEFAULT_OPTIONS,
        "routing_provider": "osrm",
        "routing_consent": True,
    }
    for url in (
        "ftp://router.example.test",
        "https://user:secret@router.example.test",
        "not-a-url",
    ):
        with pytest.raises(RoutingUnavailable):
            await manager.async_route(
                (45.5, -122.6),
                (45.4, -122.5),
                {**base, "routing_url": url},
            )


async def test_routing_status_reports_configuration(hass: HomeAssistant) -> None:
    manager = RoutingManager(hass)
    options = {
        **DEFAULT_OPTIONS,
        "routing_provider": "valhalla",
        "routing_url": "https://valhalla.example.test",
        "routing_consent": True,
    }
    status = manager.status(options)
    assert status["provider"] == "valhalla"
    assert status["available"] is True
    assert status["consent"] is True
