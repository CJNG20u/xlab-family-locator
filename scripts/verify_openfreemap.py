#!/usr/bin/env python3
"""Verify the OpenFreeMap styles and a real vector tile are reachable."""

from __future__ import annotations

import json
import math
import sys
import urllib.request

STYLES = {
    "dark": "https://tiles.openfreemap.org/styles/dark",
    "light": "https://tiles.openfreemap.org/styles/liberty",
}
BERLIN = (52.52, 13.405, 14)
TIMEOUT = 30


def fetch(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "xlab-family-locator-map-verification/0.1.2"},
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        if response.status != 200:
            raise RuntimeError(f"{url} returned HTTP {response.status}")
        return response.read()


def tile_xyz(lat: float, lon: float, zoom: int) -> tuple[int, int, int]:
    count = 2**zoom
    x = int((lon + 180) / 360 * count)
    lat_rad = math.radians(lat)
    y = int((1 - math.log(math.tan(lat_rad) + 1 / math.cos(lat_rad)) / math.pi) / 2 * count)
    return zoom, x, y


def main() -> None:
    for name, style_url in STYLES.items():
        style = json.loads(fetch(style_url))
        if style.get("version") != 8:
            raise RuntimeError(f"{name}: unexpected style version")
        if not style.get("sources") or not style.get("layers"):
            raise RuntimeError(f"{name}: style is missing sources or layers")
        sources = style["sources"]
        vector_sources = [source for source in sources.values() if source.get("type") == "vector"]
        if not vector_sources:
            raise RuntimeError(f"{name}: no vector source")

        tilejson_url = vector_sources[0].get("url")
        if not tilejson_url:
            raise RuntimeError(f"{name}: vector source has no TileJSON URL")
        tilejson = json.loads(fetch(tilejson_url))
        attribution = tilejson.get("attribution", "")
        if "OpenStreetMap" not in attribution or "OpenMapTiles" not in attribution:
            raise RuntimeError(f"{name}: missing OSM/OpenMapTiles attribution")

        templates = tilejson.get("tiles") or []
        if not templates:
            raise RuntimeError(f"{name}: TileJSON has no tiles")
        z, x, y = tile_xyz(*BERLIN)
        tile_url = templates[0].replace("{z}", str(z)).replace("{x}", str(x)).replace("{y}", str(y))
        tile = fetch(tile_url)
        if len(tile) < 1_000:
            raise RuntimeError(f"{name}: sample vector tile looks empty")

        sprite = style.get("sprite")
        glyphs = style.get("glyphs")
        if sprite:
            fetch(sprite + ".json")
        if glyphs:
            fetch(
                glyphs.replace("{fontstack}", "Noto%20Sans%20Regular").replace("{range}", "0-255")
            )

        print(
            f"{name}: style OK · {len(style['layers'])} layers · "
            f"tile {len(tile)} bytes · attribution OK"
        )

    print("OpenFreeMap provider verification passed")


if __name__ == "__main__":
    try:
        main()
    except Exception as err:
        print(f"ERROR: {err}")
        sys.exit(1)
