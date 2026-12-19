"""Test generated blueprints in a separate copy of Factorio, with nobody playing.

Each layout from the dataset is built on an empty surface and served only by
creative entities: an electric energy interface, infinity chests with loaders
and infinity pipes.  The measured rate is recorded in the dataset database.  A layout passes when the game places all of it, every pole is
on the network and the output reaches 95% of the requested rate.

The test copy is never the Steam installation and no save of yours is touched.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from blueprint_document import decode
from blueprint_training import TRAINING_HOME

GAME = Path(os.environ.get("AUTOENGINEER_TEST_GAME",
                           r"D:\AI\Factorio-Isolated-2.1.25\Factorio_2.1.25"))
SCRIPT = Path(__file__).resolve().parent / "data" / "blueprint_verify.lua"
DATA_SCRIPT = SCRIPT.with_name("blueprint_verify_data.lua")
DLC = ("elevated-rails", "quality", "recycler", "space-age")
ROW_WIDTH = 3000          # tiles; layouts are shelved in rows this wide
BATCH_AREA = 1_500_000    # tiles generated per game run
BATCH_JOBS = 120
GOOD = 0.95
# Test games run at once: a quarter of the processor threads, at most four,
# so the computer stays usable.
WORKERS = max(1, min(4, (os.cpu_count() or 4) // 4))
SCHEMA = """CREATE TABLE IF NOT EXISTS tests (
    layout TEXT, game_version TEXT, verdict TEXT, reason TEXT, measured REAL,
    requested REAL, detail TEXT, tested TEXT, PRIMARY KEY (layout, game_version))"""


def layout_id(blueprint: str) -> str:
    return hashlib.sha256(blueprint.encode("ascii")).hexdigest()[:20]


def job_for(record: Mapping[str, Any]) -> dict[str, Any]:
    """Turn one built dataset row into what the in-game script needs."""
    result = json.loads(record["result"])
    entities = decode(result["blueprint"])["blueprint"]["entities"]
    xs = [entity["position"]["x"] for entity in entities]
    ys = [entity["position"]["y"] for entity in entities]
    return {"id": layout_id(result["blueprint"]), "item": record["item"],
            # A megabase rate is several copies of one block; one is tested.
            "per_minute": record["per_minute"] / result.get("copies", 1),
            "blueprint": result["blueprint"],
            "expected": len(entities), "low_x": min(xs), "low_y": min(ys),
            "width": int(max(xs) - min(xs)) + 8, "height": int(max(ys) - min(ys)) + 8,
            "recipes": sorted({stage["recipe"] for stage in result.get("stages") or ()}),
            "inputs": result["inputs"], "outputs": result["outputs"]}


def batches(jobs: Sequence[Mapping[str, Any]]) -> list[list[dict[str, Any]]]:
    """Split jobs into game runs and give each a place that overlaps no other."""
    runs: list[list[dict[str, Any]]] = []
    x = y = shelf = area = 0
    for job in sorted(jobs, key=lambda job: (-job["height"], job["id"])):
        size = (job["width"] + 128) * (job["height"] + 128)
        if not runs or len(runs[-1]) >= BATCH_JOBS or area + size > BATCH_AREA:
            runs.append([])
            x = y = shelf = area = 0
        if x and x + job["width"] > ROW_WIDTH:
            x, y, shelf = 0, y + shelf + 96, 0
        runs[-1].append({**job, "at_x": x + job["width"] // 2, "at_y": y + job["height"] // 2})
        x += job["width"] + 96
        shelf = max(shelf, job["height"])
        area += size
    return runs


def verdict(job: Mapping[str, Any], result: Mapping[str, Any]) -> tuple[str, str | None]:
    """Judge one in-game result."""
    if result.get("error"):
        return "fail", str(result["error"])
    if result.get("placed") != job["expected"]:
        return "fail", f"the game placed {result.get('placed')} of {job['expected']} entities"
    if result.get("unconnected_poles"):
        return "fail", f"{result['unconnected_poles']} power poles are not connected"
    measured = result.get("per_minute") or 0
    if measured >= GOOD * job["per_minute"]:
        return "pass", None
    states = result.get("statuses") or {}
    worst = ", ".join(f"{count} {name}" for name, count in
                      sorted(states.items(), key=lambda pair: -pair[1])[:3])
    return "fail", f"made {measured:g} of {job['per_minute']:g} per minute; machines: {worst}"


def _launch(game: Path, work: Path, arguments: list[str]) -> None:
    command = [str(game / "bin" / "x64" / "factorio.exe"), "-c", str(work / "config.ini"),
               "--mod-directory", str(work / "mods"), *arguments]
    done = subprocess.run(command, capture_output=True, text=True, errors="replace",
                          timeout=1800, check=False)
    if done.returncode or "Error " in done.stdout:
        lines = [line for line in done.stdout.splitlines() if "rror" in line]
        raise RuntimeError("the test game failed: " + " | ".join(lines[:4]))


def run_game(jobs: Sequence[Mapping[str, Any]], game: Path = GAME) -> dict[str, Any]:
    """Run one batch and return what the in-game script wrote."""
    if "steamapps" in str(game).lower() or not (game / "bin" / "x64" / "factorio.exe").is_file():
        raise FileNotFoundError(f"no separate test copy of Factorio at {game}; "
                                "set AUTOENGINEER_TEST_GAME (never the Steam copy)")
    work = Path(tempfile.mkdtemp(prefix="ae-verify-"))
    try:
        mod = work / "mods" / "ae-verify"
        mod.mkdir(parents=True)
        (work / "config.ini").write_text(
            f"[path]\nread-data={(game / 'data').as_posix()}\nwrite-data={(work / 'data').as_posix()}\n",
            "utf-8")
        (mod / "info.json").write_text(json.dumps(
            {"name": "ae-verify", "version": "1.0.0", "title": "AutoEngineer blueprint test",
             "author": "AutoEngineer", "factorio_version": "2.1",
             "dependencies": ["base", *[f"? {name}" for name in DLC]]}), "utf-8")
        shutil.copyfile(SCRIPT, mod / "control.lua")
        shutil.copyfile(DATA_SCRIPT, mod / "data.lua")
        (mod / "jobs.lua").write_text("return [==[" + json.dumps(list(jobs)) + "]==]\n", "utf-8")
        enabled = ["base", "ae-verify", *[n for n in DLC if (game / "data" / n).is_dir()]]
        (work / "mods" / "mod-list.json").write_text(json.dumps(
            {"mods": [{"name": name, "enabled": True} for name in enabled]}), "utf-8")
        save = str(work / "test.zip")
        _launch(game, work, ["--create", save])
        # Thirty game minutes is the script's limit, plus room to set up.
        _launch(game, work, ["--benchmark", save, "--benchmark-ticks", str(30 * 3600 + 120),
                             "--disable-audio"])
        report = work / "data" / "script-output" / "ae_verify.json"
        if not report.is_file():
            raise RuntimeError("the test game wrote no results")
        return json.loads(report.read_text("utf-8"))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def pending(database: Path, items: Sequence[str] | None = None,
            limit: int | None = None) -> list[dict[str, Any]]:
    """Return the newest run's built layouts that have no test yet."""
    connection = sqlite3.connect(database, timeout=300)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute(SCHEMA)
        tested = {row[0] for row in connection.execute("SELECT layout FROM tests")}
        rows = connection.execute(
            "SELECT a.* FROM attempts a JOIN current c USING (generator, catalog) "
            "WHERE status='built' ORDER BY item, per_minute, belt")
        jobs: dict[str, dict[str, Any]] = {}
        for row in rows:
            if items and row["item"] not in items:
                continue
            # Reading a layout is slow; skip tested ones before doing it.
            if layout_id(json.loads(row["result"])["blueprint"]) not in tested:
                job = job_for(row)
                jobs.setdefault(job["id"], job)       # identical layouts are tested once
            if limit and len(jobs) >= limit:
                break
        return list(jobs.values())
    finally:
        connection.close()


def verify(database: Path, *, game: Path = GAME, items: Sequence[str] | None = None,
           limit: int | None = None, run=run_game, workers: int = WORKERS) -> dict[str, int]:
    """Test every untested layout, saving after each game run."""
    jobs = pending(database, items, limit)
    counts = {"pass": 0, "fail": 0}
    runs = batches(jobs)
    pool = ThreadPoolExecutor(max_workers=max(1, workers))
    try:
        waiting = {pool.submit(run, batch, game): batch for batch in runs}
        for number, finished in enumerate(as_completed(waiting), 1):
            batch, report = waiting[finished], finished.result()
            results = {result["id"]: result for result in report.get("results") or ()}
            connection = sqlite3.connect(database, timeout=300)
            try:
                for job in batch:
                    result = results.get(job["id"]) or {"error": "the game gave no result"}
                    outcome, reason = verdict(job, result)
                    counts[outcome] += 1
                    connection.execute(
                        "INSERT OR REPLACE INTO tests VALUES (?,?,?,?,?,?,?,?)",
                        (job["id"], report.get("game_version"), outcome, reason,
                         result.get("per_minute"), job["per_minute"], json.dumps(result),
                         datetime.now(timezone.utc).isoformat(timespec="seconds")))
                connection.commit()
            finally:
                connection.close()
            print(f"run {number} of {len(runs)}: {counts['pass']} passed, {counts['fail']} failed",
                  flush=True)
    finally:
        pool.shutdown(cancel_futures=True)     # after a failure, start no more
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Test the dataset's blueprints in a spare game.")
    parser.add_argument("--home", type=Path, default=TRAINING_HOME)
    parser.add_argument("--game", type=Path, default=GAME)
    parser.add_argument("--items", nargs="*")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--workers", type=int, default=WORKERS, help="test games run at once")
    args = parser.parse_args(argv)
    try:
        counts = verify(args.home / "dataset.sqlite", game=args.game, items=args.items,
                        limit=args.limit, workers=args.workers)
    except (OSError, RuntimeError, sqlite3.Error, subprocess.TimeoutExpired) as error:
        print(f"Not run: {error}", file=sys.stderr)
        return 1
    print(f"tested {sum(counts.values())}: {counts['pass']} passed, {counts['fail']} failed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
