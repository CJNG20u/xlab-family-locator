"""Release guard tests for unauthorized reference images."""

from __future__ import annotations

import importlib.util
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "verify_release", ROOT / "scripts" / "verify_release.py"
)
assert SPEC and SPEC.loader
VERIFY_RELEASE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFY_RELEASE)


def test_repository_contains_no_known_reference_images() -> None:
    VERIFY_RELEASE.validate_reference_images()


def test_release_archive_rejects_screenshot_paths(tmp_path: Path) -> None:
    archive = tmp_path / "release.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("docs/screenshots/reference.png", b"not-a-real-image")
    with pytest.raises(SystemExit):
        VERIFY_RELEASE.validate_release_archive(archive)


def test_release_archive_rejects_unexpected_images(tmp_path: Path) -> None:
    archive = tmp_path / "release.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("xlab_family_locator/frontend/leak.png", b"png")
    with pytest.raises(SystemExit):
        VERIFY_RELEASE.validate_release_archive(archive)


def test_release_archive_allows_only_brand_images(tmp_path: Path) -> None:
    archive = tmp_path / "release.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("xlab_family_locator/brand/icon.png", b"brand-icon")
        bundle.writestr("xlab_family_locator/manifest.json", b"{}")
    VERIFY_RELEASE.validate_release_archive(archive)


def test_repository_scan_rejects_root_level_reference_filename(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(VERIFY_RELEASE, "ROOT", tmp_path)
    (tmp_path / "Screenshot_20261210-leak.png").write_bytes(b"not-a-real-image")
    with pytest.raises(SystemExit):
        VERIFY_RELEASE.validate_reference_images()


def test_repository_scan_rejects_reference_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(VERIFY_RELEASE, "ROOT", tmp_path)
    (tmp_path / "docs" / "screenshots").mkdir(parents=True)
    with pytest.raises(SystemExit):
        VERIFY_RELEASE.validate_reference_images()
