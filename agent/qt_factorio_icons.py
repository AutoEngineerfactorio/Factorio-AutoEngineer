"""Bounded Factorio icon resolver for offline blueprint preview.

Icons are visual approximations of entity appearance, not entity sprites.
Only files from the configured local Factorio install or mod pack are used.
"""
from __future__ import annotations

import json
import zipfile
from functools import lru_cache
from importlib import import_module
from pathlib import Path

QPixmap = import_module("PySide6.QtGui").QPixmap

PROJECT = Path(__file__).resolve().parents[1]
PROFILES = PROJECT / ".local" / "factorio-profiles"


@lru_cache(maxsize=4)
def profile_assets(identifier: str) -> tuple[Path, Path] | None:
    if not identifier or "/" in identifier or "\\" in identifier:
        return None
    try:
        profile = json.loads(
            (PROFILES / identifier / "profile.json").read_text(encoding="utf-8"))
        root = Path(profile["installation_root"]).resolve()
        mods = Path(profile["mods_directory"]).resolve()
        if not (root / "data" / "base").is_dir() or not mods.is_dir():
            return None
        return root, mods
    except (OSError, KeyError, ValueError, TypeError):
        return None


@lru_cache(maxsize=1024)
def icon_bytes(identifier: str, name: str) -> bytes | None:
    """Resolve icon by exact prototype filename, without arbitrary path reads."""
    if not name or len(name) > 150 or any(c in name for c in "/\\:"):
        return None
    assets = profile_assets(identifier)
    if assets is None:
        return None
    root, mods = assets
    # Core game/mods first; loose mod folders, then packed mod ZIPs.
    for folder in (root / "data" / "base", root / "data" / "space-age",
                   root / "data" / "quality", root / "data" / "elevated-rails",
                   root / "data" / "recycler"):
        icon = folder / "graphics" / "icons" / (name + ".png")
        if icon.is_file() and icon.stat().st_size <= 2_000_000:
            return icon.read_bytes()
    for folder in sorted(mods.iterdir()):
        if folder.is_dir():
            icon = folder / "graphics" / "icons" / (name + ".png")
            if icon.is_file() and icon.stat().st_size <= 2_000_000:
                return icon.read_bytes()
        elif folder.suffix.lower() == ".zip":
            try:
                with zipfile.ZipFile(folder) as archive:
                    matches = [info for info in archive.infolist()
                               if info.filename.endswith("/graphics/icons/" + name + ".png")
                               and info.file_size <= 2_000_000]
                    if matches:
                        return archive.read(matches[0])
            except (OSError, zipfile.BadZipFile, RuntimeError):
                continue
    return None


def icon_pixmap(identifier: str, name: str):
    data = icon_bytes(identifier, name)
    if data is None:
        return None
    pixmap = QPixmap()
    return pixmap if pixmap.loadFromData(data, "PNG") and not pixmap.isNull() else None
