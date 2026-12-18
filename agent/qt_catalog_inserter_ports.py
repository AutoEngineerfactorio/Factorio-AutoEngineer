"""Merge same-modpack runtime inserter ports into a historical recipe cache.

Only augment recorded inserter prototypes when the full mod signature and game
version match exactly. Never infer positions or certify a stale catalog live.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Mapping


def enrich_inserter_ports(frame: dict[str, Any], *, signature: str,
                          game_version: str | None,
                          evidence: Path) -> dict[str, Any]:
    """Return frame with measured ports, or the untouched frame on mismatch."""
    try:
        if not signature or not game_version:
            return frame
        doc = json.loads(evidence.read_text(encoding="utf-8"))
        if (doc.get("mod_signature") != signature
                or doc.get("game_version") != game_version):
            return frame
        rows = doc.get("inserters")
        caps = frame.get("capabilities")
        infra = caps.get("infrastructure") if isinstance(caps, dict) else None
        if (not isinstance(caps, dict)
                or not isinstance(rows, list) or not isinstance(infra, list)):
            return frame
        observed: dict[str, dict[str, Any]] = {}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("name"), str):
                return frame
            name = row["name"]
            if name in observed:
                return frame
            for key in ("pickup", "drop"):
                point = row.get(key)
                if (not isinstance(point, dict)
                        or any(type(point.get(axis)) not in (int, float)
                               or not math.isfinite(point[axis])
                               or abs(point[axis]) > 16.3
                               for axis in ("x", "y"))):
                    return frame
            observed[name] = row
        updated = []
        changed = False
        for row in infra:
            if not isinstance(row, Mapping):
                return frame
            if row.get("type") != "inserter" or row.get("name") not in observed:
                updated.append(row)
                continue
            source = observed[row["name"]]
            entry = dict(row)
            for field, key in (("inserter_pickup_position", "pickup"),
                               ("inserter_drop_position", "drop")):
                if not isinstance(entry.get(field), dict):
                    entry[field] = dict(source[key])
                    changed = True
            if ("allow_custom_vectors" not in entry
                    and type(source.get("custom")) is bool):
                entry["allow_custom_vectors"] = source["custom"]
                changed = True
            updated.append(entry)
        if not changed:
            return frame
        result = dict(frame)
        result["capabilities"] = dict(caps, infrastructure=updated)
        return result
    except (OSError, ValueError, TypeError, UnicodeError):
        return frame
