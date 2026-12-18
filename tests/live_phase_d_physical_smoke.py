"""Isolated Factorio 2.1.23 Phase D physical placement smoke.

Copies an existing disposable pY save. No Steam process interaction.
This is a bounded live entity placement smoke, NOT production-chain acceptance.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
from launcher_services import Rcon  # noqa: E402
from live_phase_d_fluid_segments import verify_fluid_segments  # noqa: E402
from live_phase_d_generated_blueprint import place_generated  # noqa: E402
from live_phase_d_production_probe import measure_production  # noqa: E402
from live_phase_d_py_multi import verify_observed_multi_placement  # noqa: E402
from live_phase_d_py_production import test_py_multi_crafting  # noqa: E402

EXE = Path(os.environ.get(
    "AUTOENGINEER_DISPOSABLE_FACTORIO_EXE",
    r"D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\bin\x64\factorio.exe"))
CONFIG = ROOT / ".local/factorio-profiles/pyanodons-2-1-23/config/config.ini"
MODS = ROOT / ".local/mod-test-mods/2.1.23"
SAVE = ROOT / ".local/factorio-profiles/pyanodons-2-1-23/saves/phase-d-fresh-disposable.zip"
SETTINGS = ROOT / ".local/launcher-profiles/2.1.23/server-settings.json"


def port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> int:
    if not all(p.exists() for p in (EXE, CONFIG, SAVE, SETTINGS)):
        raise RuntimeError("Isolated Factorio installation or disposable save missing")
    work = ROOT / ".local/phase-d-physical-smoke" / datetime.now().strftime("%Y%m%d-%H%M%S")
    work.mkdir(parents=True)
    # Never rewrite an installed game/profile configuration. The binary's
    # matching base mod must be read from that binary's own data directory.
    # Explicitly copy the settings into the disposable test workspace.
    isolated_config = work / "config.ini"
    binary_data = EXE.parent.parent.parent / "data"
    if not (binary_data / "base" / "info.json").is_file():
        raise RuntimeError("Test executable has no matching base data directory")
    original_config = CONFIG.read_text(encoding="utf-8")
    copied_config, changes = re.subn(
        r"(?m)^read-data=.*$", lambda _: "read-data=" + str(binary_data),
        original_config, count=1)
    if changes != 1:
        raise RuntimeError("Isolated test config has no read-data declaration")
    isolated_config.write_text(copied_config, encoding="utf-8")
    save = work / "copied-disposable.zip"
    shutil.copy2(SAVE, save)
    isolated_settings = work / "server-settings.json"
    server_options = json.loads(SETTINGS.read_text(encoding="utf-8"))
    server_options["auto_pause"] = False
    isolated_settings.write_text(
        json.dumps(server_options, indent=2), encoding="utf-8")
    password = secrets.token_urlsafe(30)
    rport, game_port = port(), port()
    while game_port == rport:
        game_port = port()
    version_reply = subprocess.run(
        [str(EXE), "--version"], capture_output=True, text=True,
        check=True, timeout=15).stdout
    match = re.search(r"Version:\s+(\d+\.\d+\.\d+)", version_reply)
    if match is None:
        raise RuntimeError("Disposable game binary version not identified")
    report = {"source_save": str(SAVE), "copy": str(save),
              "game_version": match.group(1),
              "test": "physical_prototype_placement_smoke",
              "actual_recipe_production": "not_verified",
              "generated_factory_blueprint_placement": "not_verified",
              "steam_session_modified": False, "errors": []}
    process = None
    rcon = None
    try:
        with (work / "factorio.log").open("wb") as log:
            process = subprocess.Popen([
                str(EXE), "--config", str(isolated_config),
                "--mod-directory", str(MODS),
                "--start-server", str(save), "--server-settings", str(isolated_settings),
                "--port", str(game_port), "--rcon-bind", f"127.0.0.1:{rport}",
                "--rcon-password", password],
                cwd=str(EXE.parent), stdout=log, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 175
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("Isolated Factorio exited before RCON became ready")
            try:
                rcon = Rcon(rport, password)
                break
            except (OSError, ValueError, ConnectionError, TimeoutError):
                time.sleep(2)
        if rcon is None:
            raise RuntimeError("Isolated Factorio RCON startup timeout")
        rcon.sock.settimeout(30)
        gate = "/c rcon.print('AE_PHASE_D_GATE')"
        response = str(rcon.command(gate))
        if "AE_PHASE_D_GATE" not in response:
            response = str(rcon.command(gate))
        if "AE_PHASE_D_GATE" not in response:
            raise RuntimeError("Creative console permission gate not confirmed")
        if "--long-transfer-only" in sys.argv:
            from live_phase_d_inserter_transfer import verify_long_handed
            report["long_reach_transfer"] = verify_long_handed(rcon)
            print("LONG REACH LIVE:", report["long_reach_transfer"], flush=True)
            return 0 if report["long_reach_transfer"]["transferred"] else 1
        if "--ports-only" in sys.argv:
            query = (
                "/c local p=prototypes.entity['inserter'];"
                "local a=p.inserter_pickup_position;"
                "local b=p.inserter_drop_position;"
                "rcon.print('AE_PORTS:'..helpers.table_to_json({"
                "pickup={x=a.x or a[1],y=a.y or a[2]},"
                "drop={x=b.x or b[1],y=b.y or b[2]}}))")
            reply = str(rcon.command(query))
            if "AE_PORTS:" not in reply:
                raise RuntimeError("Inserter prototype port probe failed: " + reply[:200])
            ports = json.loads(reply.split("AE_PORTS:", 1)[1])
            report["inserter_ports"] = ports
            print("INSERTER PORTS:", ports, flush=True)
            return 0 if ports["pickup"]["y"] < 0 and ports["drop"]["y"] > 0 else 1
        if "--ghost-only" in sys.argv:
            reply = str(rcon.command(
                "/c local s=game.surfaces['ae-phase-d-physical-smoke'] "
                "or game.create_surface('ae-phase-d-physical-smoke',{water=0});"
                "rcon.print('AE_GHOST_ONLY_SURFACE')"))
            if "AE_GHOST_ONLY_SURFACE" not in reply:
                raise RuntimeError("Disposable ghost surface unavailable")
            report["generated_blueprint"] = place_generated(rcon)
            print("BLUEPRINT GHOST ACCEPTANCE:",
                  report["generated_blueprint"], flush=True)
            return 0 if report["generated_blueprint"]["ghost_placement_complete"] else 1
        if "--fluid-only" in sys.argv:
            reply = str(rcon.command(
                "/c local s=game.surfaces['ae-phase-d-physical-smoke'] "
                "or game.create_surface('ae-phase-d-physical-smoke',{water=0});"
                "rcon.print('AE_FLUID_ONLY_SURFACE')"))
            if "AE_FLUID_ONLY_SURFACE" not in reply:
                raise RuntimeError("Disposable fluid surface unavailable")
            report["fluid_network"] = verify_fluid_segments(rcon)
            print("FLUID NETWORK LIVE:", report["fluid_network"], flush=True)
            return 0 if report["fluid_network"]["physically_connected"] else 1
        if "--multi-only" in sys.argv:
            reply = str(rcon.command(
                "/c local s=game.surfaces['ae-phase-d-physical-smoke'] "
                "or game.create_surface('ae-phase-d-physical-smoke',{water=0});"
                "rcon.print('AE_MULTI_ONLY_SURFACE')"))
            if "AE_MULTI_ONLY_SURFACE" not in reply:
                raise RuntimeError("Disposable multi-material surface unavailable")
            report["observed_multi_material"] = verify_observed_multi_placement(rcon)
            print("MULTI-MATERIAL LIVE PLACEMENT:",
                  report["observed_multi_material"], flush=True)
            report["observed_multi_production"] = test_py_multi_crafting(rcon)
            print("MULTI-MATERIAL CRAFTING:",
                  report["observed_multi_production"], flush=True)
            return 0 if (report["observed_multi_material"]["placement_complete"]
                         and report["observed_multi_production"]["byproduct_stored"]
                         and report["observed_multi_production"]["product_stored"]) else 1
        # A new disposable surface avoids touching pre-existing factory entities.
        lua = (
            "local ok,reason=pcall(function() "
            "local s=game.surfaces['ae-phase-d-physical-smoke'] "
            "or game.create_surface('ae-phase-d-physical-smoke',{water=0});"
            "s.request_to_generate_chunks({0,0},2);s.force_generate_chunk_requests();"
            "local names={'transport-belt','pipe','small-electric-pole',"
            "'electric-energy-interface','assembling-machine-1'};"
            "local positions={{0,0},{5,0},{10,0},{10,4},{14,4}};"
            "local counts={};"
            "for i,name in ipairs(names) do "
            "local e=s.create_entity{name=name,position=positions[i],"
            "force=game.forces.player};"
            "counts[name]=(e and e.valid) and 1 or 0;"
            "if e and name=='electric-energy-interface' then "
            "e.power_production=10000000;e.power_usage=0 end end;"
            "rcon.print('AE_PHASE_D_CREATED:'..helpers.table_to_json(counts)) "
            "end);"
            "if not ok then rcon.print('AE_PHASE_D_ERROR:'..tostring(reason)) end"
        )
        response = str(rcon.command("/c " + lua))
        if "AE_PHASE_D_CREATED:" not in response:
            raise RuntimeError("Creative entity placement failed: " + response[:220])
        counts = json.loads(response.split("AE_PHASE_D_CREATED:", 1)[1])
        report["placed_prototypes"] = counts
        report["placement_complete"] = all(v == 1 for v in counts.values())
        print("LIVE PHYSICAL PLACEMENT:", counts, flush=True)
        report["generated_blueprint"] = place_generated(rcon)
        report["generated_factory_blueprint_placement"] = (
            "physically_placed" if report["generated_blueprint"]["placement_complete"]
            else "incomplete")
        print("GENERATED BLUEPRINT:", report["generated_blueprint"], flush=True)
        if report["generated_blueprint"]["placement_complete"]:
            report["live_production"] = measure_production(rcon, seconds=10)
            print("LIVE PRODUCTION:", report["live_production"], flush=True)
        report["observed_multi_material"] = verify_observed_multi_placement(rcon)
        print("MULTI-MATERIAL LIVE PLACEMENT:", report["observed_multi_material"], flush=True)
        if report["observed_multi_material"]["placement_complete"]:
            report["observed_multi_production"] = test_py_multi_crafting(rcon)
            print("MULTI-MATERIAL CRAFTING:", report["observed_multi_production"], flush=True)
    except Exception as exc:
        report["errors"].append(f"{type(exc).__name__}: {str(exc)[:350]}")
        print("SMOKE BLOCKED:", report["errors"][-1], flush=True)
    finally:
        if rcon is not None:
            rcon.close()
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                report["errors"].append("Owned isolated server did not exit promptly")
        (work / "result.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("EVIDENCE:", work / "result.json", flush=True)
    return 0 if (report.get("placement_complete")
                 and report.get("generated_blueprint", {}).get("placement_complete")
                 and report.get("live_production", {}).get("production_observed")
                 and not report["errors"]) else 1


if __name__ == "__main__":
    sys.exit(main())
