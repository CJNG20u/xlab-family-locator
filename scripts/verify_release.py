#!/usr/bin/env python3
"""Validate the installable HACS integration artifact before release."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = ROOT / "custom_components" / "xlab_family_locator"
FRONTEND = INTEGRATION / "frontend"
BUNDLE = FRONTEND / "xlab-family-locator-panel.js"
WORKER = FRONTEND / "maplibre-gl-worker.mjs"

REFERENCE_IMAGE_SHA256 = {
    "b01cd4566163956297023ec8fed1e588feb3b0509965e18ecf9f9b5f64937cef",
    "69788c68998c58660a8495cc60c7fc5cc31e4899598b308123d1339c780a3b59",
    "45e7c837908bbd62d9f95eadd4fe0a181c77eac7f9e5cd81361addf94841367a",
    "41d7fff1f3c41547f1bf1726e1e6105f4b7233fe4efb0a5f0cd0fd8aaf93e893",
    "e6144edeb6e79db51e2ffeed4a92a2cdc6a054e97a83a310fa40bcbc3ff2e797",
    "f58d0a40fa3f13a923a7f8c8078da7a61a858625155382681fa00b075b6e352a",
    "d1aa633d60a15fe54075828a1e9b1e7c991da65999bad8dedb97e23c94f9620b",
}
REFERENCE_IMAGE_NAME_MARKERS = ("Screenshot_20261210-",)
REFERENCE_IMAGE_PATHS = ("docs/screenshots",)
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
ARCHIVE_ALLOWED_IMAGES = {
    "xlab_family_locator/brand/icon.png",
    "xlab_family_locator/brand/icon@2x.png",
}
IGNORED_WALK_DIRS = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
    "dist",
}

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


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_reference_images() -> None:
    """Reject known private reference images, duplicates and publication paths."""
    for relative in REFERENCE_IMAGE_PATHS:
        if (ROOT / relative).exists():
            fail(f"forbidden reference-image directory present: {relative}")

    for directory in ROOT.rglob("*"):
        if not directory.is_dir():
            continue
        if any(part in IGNORED_WALK_DIRS for part in directory.parts):
            continue
        for path in directory.iterdir():
            if not path.is_file():
                continue
            name = path.name
            if any(marker in name for marker in REFERENCE_IMAGE_NAME_MARKERS):
                fail(f"forbidden reference-image filename present: {path.relative_to(ROOT)}")
            if (
                path.suffix.lower() in IMAGE_SUFFIXES
                and sha256_file(path) in REFERENCE_IMAGE_SHA256
            ):
                fail(f"forbidden reference image present: {path.relative_to(ROOT)}")


def validate_release_archive(archive: Path) -> None:
    if not archive.is_file():
        fail(f"release archive not found: {archive}")
    with zipfile.ZipFile(archive) as bundle:
        for info in bundle.infolist():
            if info.is_dir():
                continue
            entry = info.filename
            if any(path in entry for path in REFERENCE_IMAGE_PATHS):
                fail(f"release archive contains forbidden path: {entry}")
            if any(marker in entry for marker in REFERENCE_IMAGE_NAME_MARKERS):
                fail(f"release archive contains forbidden filename: {entry}")
            suffix = Path(entry).suffix.lower()
            if suffix not in IMAGE_SUFFIXES:
                continue
            if entry not in ARCHIVE_ALLOWED_IMAGES:
                fail(f"release archive contains unexpected image: {entry}")
            if sha256_bytes(bundle.read(info)) in REFERENCE_IMAGE_SHA256:
                fail(f"release archive contains a known reference image: {entry}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate the integration and an optional release ZIP."
    )
    parser.add_argument(
        "--archive",
        type=Path,
        help="package archive to inspect for forbidden reference images",
    )
    args = parser.parse_args()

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

    validate_reference_images()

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

    if args.archive:
        validate_release_archive(args.archive)

    print("Release artifact validation passed")
    print(f"  manifest version : {manifest['version']}")
    print(f"  panel bundle     : {BUNDLE.stat().st_size / 1024:.0f} KiB")
    print(f"  MapLibre worker  : {WORKER.stat().st_size / 1024:.0f} KiB")
    if args.archive:
        print(f"  release archive  : {args.archive} (clean)")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as err:
        print(f"ERROR: {err}")
        sys.exit(1)
