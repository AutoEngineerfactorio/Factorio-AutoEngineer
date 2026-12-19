"""Let the generator build its own database and dataset, with nobody clicking.

Every item is generated at several rates on every belt.  Each attempt, built or
refused, goes into a private SQLite database, and the current ones are written
out as a JSON-lines dataset together with your ratings.  An attempt is keyed by
a hash of the generator code and of the game data, so a rerun skips the work
that is already finished while a changed generator tries everything again.
``--watch`` repeats whenever the game export or the generator changes, in a new
process, so edited code is actually loaded.

A built layout is *not* a proven one: nothing here runs it in the game, and
every record says so.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from blueprint_document import decode
from blueprint_rows import load_catalog
from blueprint_training import (
    TRAINING_HOME,
    TrainingStore,
    build,
    catalog_for,
    items_in,
    training_catalog,
)
from blueprint_verify import layout_id, verify

SETS = ("Vanilla", "Space Age", "Mods")
RATES = (15.0, 30.0, 60.0, 120.0)
#: The code that decides what a layout looks like.  A change here means every
#: attempt has to be made again.
GENERATOR_FILES = ("blueprint_rows.py", "blueprint_training.py", "blueprint_encoder.py",
                   "blueprint_dataset.py")
#: What is kept of a finished attempt in the exported dataset.
KEPT = ("blueprint", "stages", "inputs", "outputs", "modules", "warnings", "not_verified")
SCHEMA = """CREATE TABLE IF NOT EXISTS attempts (
    generator TEXT, catalog TEXT, item_set TEXT, item TEXT, per_minute REAL, belt TEXT,
    status TEXT, reason TEXT, entities INTEGER, width INTEGER, height INTEGER,
    machines INTEGER, result TEXT, game_version TEXT, created TEXT,
    PRIMARY KEY (generator, catalog, item_set, item, per_minute, belt))"""


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def generator_id() -> str:
    """Change whenever the code that makes layouts changes."""
    here = Path(__file__).resolve().parent
    return _hash(b"".join((here / name).read_bytes() for name in GENERATOR_FILES))


def latest_export(root: Path | None = None) -> Path:
    """Return the newest finished catalog export of the game."""
    base = Path(root or Path(os.environ.get("APPDATA", "")) /
                "Factorio/script-output/autoengineer/catalog")
    finished = list(base.glob("*/g*/complete.json"))
    if not finished:
        raise FileNotFoundError(f"no finished catalog export under {base}; "
                                "load a save with the mod and let it write its pages")
    return max(finished, key=lambda path: path.stat().st_mtime).parent


def check_catalog(catalog: Mapping[str, Any]) -> None:
    """Refuse data from the old mod, which would record every item as impossible."""
    poles = [row for row in catalog.get("infrastructure") or () if row.get("type") == "electric-pole"]
    if not any(row.get("supply_area_distance") for row in poles):
        raise ValueError("this export has no power pole reach; quit Factorio completely, "
                         "start it again, load your save, then run this again")


def _row(result: Mapping[str, Any]) -> tuple:
    """Return status, reason, sizes and the stored JSON of one attempt."""
    if result.get("status") != "ok":
        return "refused", result.get("reason"), None, None, None, None, None
    entities = decode(result["blueprint"])["blueprint"]["entities"]
    xs = [entity["position"]["x"] for entity in entities]
    ys = [entity["position"]["y"] for entity in entities]
    kept = {key: result.get(key) for key in KEPT}
    if not kept.get("not_verified"):
        # A layout that was never run in the game is never called proven.
        kept["not_verified"] = "Generated from observed data; not yet built and measured in a game."
    # Width and height span entity centres, so large machines add a tile or two.
    return ("built", None, len(entities), int(max(xs) - min(xs)) + 1, int(max(ys) - min(ys)) + 1,
            sum(stage["count"] for stage in result.get("stages") or ()), json.dumps(kept))


def generate_all(catalog: Mapping[str, Any], database: Path, *, sets: Sequence[str] = SETS,
                 rates: Iterable[float] = RATES, items: Sequence[str] | None = None,
                 generator: str | None = None) -> dict[str, int]:
    """Attempt every missing layout and return how many were added."""
    check_catalog(catalog)
    catalog = training_catalog(catalog)
    fingerprint = _hash(json.dumps(catalog, sort_keys=True).encode())
    generator = generator or generator_id()
    belts = sorted(row["name"] for row in catalog.get("infrastructure") or ()
                   if row.get("type") == "transport-belt")
    counts = {"built": 0, "refused": 0, "skipped": 0}
    database.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database, timeout=300)
    try:
        connection.execute(SCHEMA)
        done = set(connection.execute(
            "SELECT item_set, item, per_minute, belt FROM attempts WHERE generator=? AND catalog=?",
            (generator, fingerprint)))
        for chosen in sets:
            parts = catalog_for(catalog, chosen)
            usable = [belt for belt in belts
                      if any(row.get("name") == belt for row in parts.get("infrastructure") or ())]
            for item in items_in(catalog, chosen):
                if items is not None and item not in items:
                    continue
                for rate in rates:
                    for belt in usable:
                        if (chosen, item, float(rate), belt) in done:
                            counts["skipped"] += 1
                            continue
                        if (counts["built"] + counts["refused"]) % 50 == 0:
                            connection.commit()     # never hold the database for long
                        status, *rest = _row(build(parts, item, rate, belt))
                        counts[status] += 1
                        connection.execute(
                            "INSERT INTO attempts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (generator, fingerprint, chosen, item, float(rate), belt, status, *rest,
                             catalog.get("game_version"),
                             datetime.now(timezone.utc).isoformat(timespec="seconds")))
                connection.commit()                 # an interrupted run keeps its work
        # Remember which data the newest run used, for the export.
        connection.execute("CREATE TABLE IF NOT EXISTS current (generator TEXT, catalog TEXT)")
        connection.execute("DELETE FROM current")
        connection.execute("INSERT INTO current VALUES (?,?)", (generator, fingerprint))
        connection.commit()
    finally:
        connection.close()
    return counts


def export(database: Path, target: Path, ratings: TrainingStore) -> int:
    """Write the newest run as JSON lines, adding your verdict where it applies."""
    connection = sqlite3.connect(database, timeout=300)
    connection.row_factory = sqlite3.Row
    target.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    try:
        tested = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name='tests'").fetchone() is not None
        tests = {row["layout"]: {key: row[key] for key in
                                 ("verdict", "reason", "measured", "game_version")}
                 for row in (connection.execute("SELECT * FROM tests") if tested else ())}
        rows = connection.execute(
            "SELECT a.* FROM attempts a JOIN current c USING (generator, catalog) "
            "ORDER BY item_set, item, per_minute, belt")
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent,
                                         suffix=".tmp", delete=False) as file:
            for row in rows:
                record = dict(row)
                record.update(json.loads(record.pop("result") or "{}"))
                rating = ratings.get(record["item"])
                # A verdict belongs to the exact layout you looked at, no other.
                if record.get("blueprint") and rating.get("generated") == record["blueprint"]:
                    record["rating"] = {key: rating.get(key) for key in ("verdict", "reason", "notes")}
                if record.get("blueprint") and tested:
                    test = tests.get(layout_id(record["blueprint"]))
                    if test:
                        record["game_test"] = test
                file.write(json.dumps(record) + "\n")
                written += 1
        os.replace(file.name, target)
    finally:
        connection.close()
    return written


def _run_once(args: argparse.Namespace) -> None:
    folder = args.catalog or latest_export()
    database = args.home / "dataset.sqlite"
    counts = generate_all(load_catalog(folder), database, sets=args.sets, rates=args.rates)
    if args.test:
        verify(database)
    written = export(database, args.home / "dataset.jsonl", TrainingStore(args.home))
    print(f"built {counts['built']}, refused {counts['refused']}, already had {counts['skipped']}; "
          f"{written} rows in {args.home / 'dataset.jsonl'}", flush=True)


def watch_state(folder: Path, generator: str) -> tuple:
    """Return what the watcher looks at: the export, its time and the generator."""
    marker = folder / "complete.json"
    return (str(folder), marker.stat().st_mtime if marker.is_file() else 0.0, generator)


def watch_command(args: argparse.Namespace) -> list[str]:
    """Return the command that does the work in a new process."""
    command = [sys.executable, str(Path(__file__).resolve()),
               "--home", str(args.home), "--sets", *args.sets,
               "--rates", *map(str, args.rates)]
    if args.catalog:
        command += ["--catalog", str(args.catalog)]
    if args.test:
        command.append("--test")
    return command


def watch_step(args: argparse.Namespace, seen: tuple | None, launch) -> tuple:
    """Do one watch step: run the work when the export or the generator changed."""
    folder = args.catalog or latest_export()
    state = watch_state(folder, generator_id())
    if state != seen:
        launch(watch_command(args))
    return state


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the blueprint database and dataset.")
    parser.add_argument("--catalog", type=Path, help="one export folder; default: the newest")
    parser.add_argument("--home", type=Path, default=TRAINING_HOME)
    parser.add_argument("--sets", nargs="*", default=list(SETS), choices=SETS)
    parser.add_argument("--rates", nargs="*", type=float, default=list(RATES))
    parser.add_argument("--watch", action="store_true",
                        help="repeat when the game data or the generator changes")
    parser.add_argument("--test", action="store_true",
                        help="also test new layouts in the separate copy of Factorio")
    args = parser.parse_args(argv)
    if not args.watch:
        try:
            _run_once(args)
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
            print(f"Not run: {error}", file=sys.stderr)
            return 1
        return 0
    seen: tuple | None = None
    print("Watching. Close this window or press Ctrl+C to stop.", flush=True)
    while True:
        try:
            seen = watch_step(args, seen,
                              lambda command: subprocess.run(command, check=False))
        except OSError as error:
            print(f"Waiting: {error}", flush=True)
        time.sleep(60)


if __name__ == "__main__":
    raise SystemExit(main())
