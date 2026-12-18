"""Index local Factorio blueprint collections, without granting training rights."""
import base64
import hashlib
import json
import re
import zlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [ROOT / ".local/blueprint-library",
           ROOT / ".local/factorio-training/community-sources"]
DEST = ROOT / ".local/factorio-training/community-index"
PATTERN = re.compile(r"(?<![A-Za-z0-9+/])0[A-Za-z0-9+/=]{100,}")


def decode(value):
    compressed = base64.b64decode(value[1:], validate=True)
    inflater = zlib.decompressobj()
    raw = inflater.decompress(compressed, 8_000_001)
    if len(raw) > 8_000_000 or not inflater.eof:
        raise ValueError("Oversize or incomplete blueprint")
    return json.loads(raw)


def expand(node, lineage=()):
    if not isinstance(node, dict) or len(lineage) > 12:
        return
    if isinstance(node.get("blueprint"), dict):
        yield lineage, node["blueprint"]
    if isinstance(node.get("blueprint_book"), dict):
        for entry in node["blueprint_book"].get("blueprints", [])[:5000]:
            if isinstance(entry, dict):
                yield from expand(entry, (*lineage, entry.get("index")))


def build():
    found = {}
    stats = Counter()
    DEST.mkdir(parents=True, exist_ok=True)
    for folder in SOURCES:
        if not folder.exists():
            continue
        for path in folder.rglob("*"):
            if not path.is_file() or ".git" in path.parts:
                continue
            if path.suffix.lower() not in (".txt", ".json", ".bp", ".blueprint"):
                continue
            if path.stat().st_size > 16_000_000:
                stats["oversized_files"] += 1
                continue
            try:
                content = path.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError):
                continue
            candidates = []
            if path.suffix.lower() == ".json":
                try:
                    candidates.append(json.loads(content))
                except ValueError:
                    pass
            for match in PATTERN.finditer(content):
                try:
                    candidates.append(decode(match.group()))
                except (ValueError, zlib.error, json.JSONDecodeError):
                    stats["bad_strings"] += 1
            for obj in candidates:
                for lineage, bp in expand(obj):
                    if not isinstance(bp.get("entities", []), list):
                        continue
                    canonical = json.dumps(bp, sort_keys=True, separators=(",", ":"))
                    key = hashlib.sha256(canonical.encode()).hexdigest()
                    if key in found:
                        stats["duplicates"] += 1
                        continue
                    found[key] = {"id": key, "label": bp.get("label", ""),
                                  "entity_count": len(bp.get("entities", [])),
                                  "version": bp.get("version"),
                                  "source": str(path.relative_to(ROOT)),
                                  "book_path": lineage,
                                  "license_status": "review_required",
                                  "training_allowed": False,
                                  "verified_in_game": False}
                    (DEST / (key + ".json")).write_text(canonical, encoding="utf-8")
    with (DEST / "index.jsonl").open("w", encoding="utf-8") as out:
        for item in found.values():
            out.write(json.dumps(item, ensure_ascii=False) + "\n")
    report = {"unique_blueprints": len(found), **stats,
              "training_allowed": 0, "license_review_required": len(found)}
    (DEST / "manifest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
