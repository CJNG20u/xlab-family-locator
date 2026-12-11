"""Optional administrator-configured road routing providers."""

from __future__ import annotations

import asyncio
import math
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_ROUTING_CONSENT,
    CONF_ROUTING_PROVIDER,
    CONF_ROUTING_TIMEOUT,
    CONF_ROUTING_URL,
    ROUTING_CACHE_SECONDS,
    ROUTING_MIN_INTERVAL_SECONDS,
    ROUTING_PROVIDERS,
)


class RoutingUnavailable(Exception):
    """Raised when routing is disabled, unavailable or not consented."""


@dataclass(slots=True)
class RoutingResult:
    provider: str
    distance_miles: float
    duration_minutes: float
    coordinates: list[list[float]]

    def to_payload(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "distanceMiles": round(self.distance_miles, 2),
            "durationMinutes": round(self.duration_minutes, 1),
            "coordinates": self.coordinates,
            "estimated": True,
        }


class RoutingManager:
    """Small cached, rate-limited OSRM/Valhalla client."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._cache: dict[tuple[Any, ...], tuple[float, RoutingResult]] = {}
        self._last_request = 0.0
        self._semaphore = asyncio.Semaphore(2)
        self._max_cache_entries = 64

    def status(self, options: dict[str, Any]) -> dict[str, Any]:
        provider = str(options.get(CONF_ROUTING_PROVIDER, "disabled"))
        url = str(options.get(CONF_ROUTING_URL, "")).strip()
        consent = bool(options.get(CONF_ROUTING_CONSENT, False))
        return {
            "provider": provider,
            "configured": provider != "disabled" and bool(url),
            "consent": consent,
            "available": provider != "disabled" and bool(url) and consent,
            "url": url,
        }

    async def async_route(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float],
        options: dict[str, Any],
    ) -> RoutingResult:
        status = self.status(options)
        if not status["available"]:
            raise RoutingUnavailable("Road routing is disabled or has not been explicitly enabled.")
        provider = str(status["provider"])
        url = _validate_url(str(status["url"]))
        key = (
            provider,
            url,
            round(origin[0], 4),
            round(origin[1], 4),
            round(destination[0], 4),
            round(destination[1], 4),
        )
        self._purge_cache()
        cached = self._cache.get(key)
        if cached and time.monotonic() - cached[0] < ROUTING_CACHE_SECONDS:
            return cached[1]
        if time.monotonic() - self._last_request < ROUTING_MIN_INTERVAL_SECONDS:
            raise RoutingUnavailable("Routing requests are rate-limited. Try again shortly.")
        self._last_request = time.monotonic()
        request_seconds = int(options.get(CONF_ROUTING_TIMEOUT, 10))

        if provider not in ROUTING_PROVIDERS or provider == "disabled":
            raise RoutingUnavailable("Unsupported routing provider")
        async with self._semaphore:
            try:
                if provider == "osrm":
                    result = await self._osrm(url, origin, destination, request_seconds)
                else:
                    result = await self._valhalla(url, origin, destination, request_seconds)
            except (TimeoutError, OSError, ValueError) as err:
                raise RoutingUnavailable(f"Routing provider failed: {err}") from err
        _validate_result(result)
        self._purge_cache()
        if len(self._cache) >= self._max_cache_entries:
            oldest = min(self._cache, key=lambda item: self._cache[item][0])
            self._cache.pop(oldest, None)
        self._cache[key] = (time.monotonic(), result)
        return result

    def _purge_cache(self) -> None:
        cutoff = time.monotonic() - ROUTING_CACHE_SECONDS
        for key in [key for key, value in self._cache.items() if value[0] < cutoff]:
            self._cache.pop(key, None)

    async def _osrm(
        self,
        base: str,
        origin: tuple[float, float],
        destination: tuple[float, float],
        request_seconds: int,
    ) -> RoutingResult:
        endpoint = (
            f"{base.rstrip('/')}/route/v1/driving/"
            f"{origin[1]},{origin[0]};{destination[1]},{destination[0]}"
            "?overview=full&geometries=geojson&steps=false"
        )
        session = async_get_clientsession(self.hass)
        async with session.get(endpoint, timeout=request_seconds) as response:
            response.raise_for_status()
            data = await response.json()
        route = (data.get("routes") or [None])[0]
        if not isinstance(route, dict):
            raise RoutingUnavailable("Routing provider returned no route")
        coordinates = _clean_coordinates((route.get("geometry") or {}).get("coordinates") or [])
        return RoutingResult(
            provider="osrm",
            distance_miles=float(route.get("distance") or 0) / 1609.344,
            duration_minutes=float(route.get("duration") or 0) / 60,
            coordinates=coordinates,
        )

    async def _valhalla(
        self,
        base: str,
        origin: tuple[float, float],
        destination: tuple[float, float],
        request_seconds: int,
    ) -> RoutingResult:
        endpoint = f"{base.rstrip('/')}/route"
        payload = {
            "locations": [
                {"lat": origin[0], "lon": origin[1]},
                {"lat": destination[0], "lon": destination[1]},
            ],
            "costing": "auto",
            "units": "miles",
            "directions_options": {"units": "miles"},
        }
        session = async_get_clientsession(self.hass)
        async with session.post(endpoint, json=payload, timeout=request_seconds) as response:
            response.raise_for_status()
            data = await response.json()
        trip = data.get("trip")
        if not isinstance(trip, dict):
            raise RoutingUnavailable("Routing provider returned no trip")
        return _parse_valhalla_trip(trip)


def _parse_valhalla_trip(trip: dict[str, Any]) -> RoutingResult:
    """Parse a Valhalla trip using its declared output units."""
    summary = trip.get("summary")
    if not isinstance(summary, dict):
        raise RoutingUnavailable("Routing provider returned no trip summary")
    try:
        length = float(summary.get("length"))
        seconds = float(summary.get("time"))
    except (TypeError, ValueError) as err:
        raise RoutingUnavailable("Routing provider returned invalid measurements") from err
    units = str(trip.get("units") or "").lower()
    if units in ("miles", "mile", "mi", "imperial"):
        distance_miles = length
    elif units in ("kilometers", "kilometres", "km", "metric"):
        distance_miles = length * 0.621371
    else:
        raise RoutingUnavailable("Routing provider did not declare output units")
    coordinates: list[list[float]] = []
    for leg in trip.get("legs") or []:
        if not isinstance(leg, dict):
            continue
        shape = leg.get("shape")
        if isinstance(shape, str) and shape:
            try:
                coordinates.extend(_decode_polyline(shape))
            except (IndexError, ValueError) as err:
                raise RoutingUnavailable("Routing provider returned malformed geometry") from err
    return RoutingResult(
        provider="valhalla",
        distance_miles=distance_miles,
        duration_minutes=seconds / 60,
        coordinates=coordinates,
    )


def _clean_coordinates(values: Any) -> list[list[float]]:
    coordinates: list[list[float]] = []
    for point in values or []:
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            continue
        try:
            lng = float(point[0])
            lat = float(point[1])
        except (TypeError, ValueError):
            continue
        if math.isfinite(lng) and math.isfinite(lat) and -180 <= lng <= 180 and -90 <= lat <= 90:
            coordinates.append([lng, lat])
    return coordinates


def _validate_result(result: RoutingResult) -> None:
    if (
        not math.isfinite(result.distance_miles)
        or not math.isfinite(result.duration_minutes)
        or result.distance_miles < 0
        or result.duration_minutes < 0
    ):
        raise RoutingUnavailable("Routing provider returned invalid measurements")
    for coordinate in result.coordinates:
        if (
            len(coordinate) != 2
            or not math.isfinite(coordinate[0])
            or not math.isfinite(coordinate[1])
            or not -180 <= coordinate[0] <= 180
            or not -90 <= coordinate[1] <= 90
        ):
            raise RoutingUnavailable("Routing provider returned invalid coordinates")


def _validate_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise RoutingUnavailable("Routing URL must be an http(s) URL")
    if parsed.username or parsed.password:
        raise RoutingUnavailable("Credentials must not be embedded in the routing URL")
    return value


def _decode_polyline(value: str) -> list[list[float]]:
    """Decode a Valhalla precision-6 polyline to [lng, lat] coordinates."""
    index = 0
    lat = 0
    lng = 0
    coordinates: list[list[float]] = []
    while index < len(value):
        shift = 0
        result = 0
        while True:
            byte = ord(value[index]) - 63
            index += 1
            result |= (byte & 0x1F) << shift
            shift += 5
            if byte < 0x20:
                break
        lat += ~(result >> 1) if result & 1 else result >> 1
        shift = 0
        result = 0
        while True:
            byte = ord(value[index]) - 63
            index += 1
            result |= (byte & 0x1F) << shift
            shift += 5
            if byte < 0x20:
                break
        lng += ~(result >> 1) if result & 1 else result >> 1
        coordinates.extend(_clean_coordinates([[lng / 1e6, lat / 1e6]]))
    return coordinates
