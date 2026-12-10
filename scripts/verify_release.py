#!/usr/bin/env python3
"""Validate the installable HACS integration artifact before release."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = ROOT / "custom_components" / "xlab_family_locator"
FRONTEND = INTEGRATION / "frontend"
BUNDLE = FRONTEND / "xlab-family-locator-panel.js"
WORKER = FRONTEND / "maplibre-gl-worker.mjs"

FORBIDDEN_BUNDLE_STRINGS = (
    "MockFamilyLocatorAdapter",
    "Demo Member",
    "Demo Dependent",
    "demo_member_1",
    "Demo Data",
    "@google/genai",
    "unpkg.com",
    "cdn.jsdelivr.net",
    "cdnjs.cloudflare.com",
    "cartocdn.com",
    "CARTO Dark Matter",
    "API KEY REQUIRED",
)


def fail(message: str) -> None:
    print(f"ERROR: {message}")
    raise SystemExit(1)


def main() -> None:
    manifest_path = INTEGRATION / "manifest.json"
    for required in (
        manifest_path,
        ROOT / "hacs.json",
        ROOT / "README.md",
        ROOT / "LICENSE",
        INTEGRATION / "translations" / "en.json",
        INTEGRATION / "translations" / "es.json",
        INTEGRATION / "brand" / "icon.png",
        BUNDLE,
        WORKER,
    ):
        if not required.is_file():
            fail(f"missing required artifact: {required.relative_to(ROOT)}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("domain") != "xlab_family_locator":
        fail("manifest domain mismatch")
    version = manifest.get("version")
    if not version:
        fail("manifest version is required")
    if manifest.get("config_flow") is not True:
        fail("manifest must enable config_flow")
    if manifest.get("single_config_entry") is not True:
        fail("manifest must enforce a single config entry")

    hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
    if hacs.get("name") != "xLab Family Locator":
        fail("hacs.json name mismatch")

    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    if package.get("version") != manifest["version"]:
        fail("package.json and manifest.json versions differ")

    bundle_text = BUNDLE.read_text(encoding="utf-8")
    for forbidden in FORBIDDEN_BUNDLE_STRINGS:
        if forbidden in bundle_text:
            fail(f"production bundle contains forbidden string: {forbidden}")

    if "maplibre-gl-worker.mjs" not in bundle_text:
        fail("bundle does not reference the local MapLibre worker")
    if "tiles.openfreemap.org/styles/dark" not in bundle_text:
        fail("bundle is missing the OpenFreeMap Dark style")
    if "tiles.openfreemap.org/styles/liberty" not in bundle_text:
        fail("bundle is missing the OpenFreeMap Light style")
    if "OpenMapTiles" not in bundle_text or "OpenFreeMap" not in bundle_text:
        fail("bundle is missing OpenFreeMap/OpenMapTiles attribution")

    if not re.search(r"safe-area-inset-bottom", bundle_text):
        fail("bundle is missing mobile safe-area CSS")
    if "100dvh" not in bundle_text:
        fail("bundle is missing dynamic viewport CSS")
    if "xlab-family-locator-panel" not in bundle_text:
        fail("bundle does not register the panel element")

    disallowed_files = list(INTEGRATION.rglob("node_modules"))
    if disallowed_files:
        fail("node_modules must not be shipped inside the integration")

    print("Release artifact validation passed")
    print(f"  manifest version : {manifest['version']}")
    print(f"  panel bundle     : {BUNDLE.stat().st_size / 1024:.0f} KiB")
    print(f"  MapLibre worker  : {WORKER.stat().st_size / 1024:.0f} KiB")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as err:
        print(f"ERROR: {err}")
        sys.exit(1)
