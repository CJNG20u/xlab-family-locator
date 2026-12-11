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


def test_routing_rejects_invalid_coordinates_and_measurements() -> None:
    from custom_components.xlab_family_locator.routing import (
        RoutingResult,
        _clean_coordinates,
        _validate_result,
    )

    cleaned = _clean_coordinates([[float("nan"), 0], [0, 0], [200, 0], [10, 20], ["bad", 1]])
    assert cleaned == [[0.0, 0.0], [10.0, 20.0]]
    with pytest.raises(RoutingUnavailable):
        _validate_result(
            RoutingResult(
                provider="osrm",
                distance_miles=float("inf"),
                duration_minutes=10,
                coordinates=[],
            )
        )
    with pytest.raises(RoutingUnavailable):
        _validate_result(
            RoutingResult(
                provider="osrm",
                distance_miles=1,
                duration_minutes=10,
                coordinates=[[999, 0]],
            )
        )


async def test_routing_cache_is_bounded_and_expires(hass: HomeAssistant) -> None:
    import time

    from custom_components.xlab_family_locator.routing import RoutingResult

    manager = RoutingManager(hass)
    manager._max_cache_entries = 2
    manager._cache[("old",)] = (time.monotonic() - 9999, RoutingResult("osrm", 1, 2, []))
    manager._purge_cache()
    assert manager._cache == {}
    for index in range(3):
        manager._cache[(index,)] = (
            time.monotonic(),
            RoutingResult("osrm", 1, 2, []),
        )
    manager._purge_cache()
    assert len(manager._cache) == 3


def test_valhalla_distance_units_and_malformed_shape() -> None:
    from custom_components.xlab_family_locator.routing import (
        RoutingUnavailable,
        _parse_valhalla_trip,
    )

    miles = _parse_valhalla_trip(
        {
            "units": "miles",
            "summary": {"length": 8.4, "time": 1080},
            "legs": [],
        }
    )
    assert miles.distance_miles == pytest.approx(8.4)
    assert miles.duration_minutes == pytest.approx(18)

    kilometers = _parse_valhalla_trip(
        {
            "units": "kilometers",
            "summary": {"length": 10, "time": 600},
            "legs": [],
        }
    )
    assert kilometers.distance_miles == pytest.approx(6.21371)

    from custom_components.xlab_family_locator.routing import _validate_result

    with pytest.raises(RoutingUnavailable):
        _validate_result(
            _parse_valhalla_trip(
                {
                    "units": "kilometers",
                    "summary": {"length": float("nan"), "time": 600},
                    "legs": [],
                }
            )
        )
