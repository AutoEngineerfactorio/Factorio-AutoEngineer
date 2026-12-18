"""Isolated Factorio catalog server lifecycle; never adopts other game instances."""
from __future__ import annotations

import json
import subprocess
import time
import zipfile
from pathlib import Path

import psutil
from launcher_services import Rcon

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".local/qt-interactive-catalog-session"
RECORD = WORK / "server.json"
EXE = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Factorio\bin\x64\factorio.exe")
PORT, RPORT = 34214, 27214


class ServerControlError(RuntimeError):
    pass


def _record():
    return json.loads(RECORD.read_text(encoding="utf-8"))


def owned_server():
    data = _record()
    proc = psutil.Process(int(data["pid"]))
    args = proc.cmdline()
    if (proc.name().lower() != "factorio.exe"
            or "--start-server" not in args or "--config" not in args
            or "--port" not in args
            or args[args.index("--port") + 1] != str(PORT)
            or Path(args[args.index("--config") + 1]).resolve()
            != (WORK / "config.ini").resolve()
            or Path(args[args.index("--start-server") + 1]).resolve()
            != Path(data["save"]).resolve()
            or Path(data["save"]).resolve().parent != WORK.resolve()):
        raise ServerControlError("Server ownership validation failed")
    return data, proc, args


def is_running():
    try:
        owned_server()
        return True
    except (OSError, ValueError, KeyError, IndexError, psutil.Error,
            ServerControlError):
        return False


def command(value):
    data, _, _ = owned_server()
    client = Rcon(data["rcon_port"],
                  (WORK / "rcon-secret.txt").read_text(encoding="utf-8"))
    try:
        return str(client.command(value))
    finally:
        client.close()


def save_now():
    data, _, _ = owned_server()
    target = Path(data["save"])
    before = target.stat().st_mtime_ns
    response = command("/autoengineer-save")
    if '"requested"' not in response:
        raise ServerControlError("Save request rejected: " + response[:160])
    deadline = time.monotonic() + 45
    previous, stable = None, 0
    while time.monotonic() < deadline:
        owned_server()
        try:
            stat = target.stat()
            signature = (stat.st_mtime_ns, stat.st_size)
            if stat.st_mtime_ns > before and stat.st_size > 1024 and zipfile.is_zipfile(target):
                stable = stable + 1 if previous == signature else 1
                if stable >= 2:
                    return "Saved and verified " + target.name
                previous = signature
        except OSError:
            stable = 0
        time.sleep(0.5)
    raise ServerControlError("Save not verified: server left running")


def stop_server():
    _, proc, _ = owned_server()
    saved = save_now()
    command("/quit")
    try:
        proc.wait(timeout=20)
    except psutil.TimeoutExpired as exc:
        raise ServerControlError("Quit not confirmed; no forced kill") from exc
    return saved + "; server stopped"


def start_server(save=None):
    if is_running():
        raise ServerControlError("Catalog server is already running")
    if any(p.info.get("name", "").lower() == "factorio.exe"
           and "--start-server" in (p.info.get("cmdline") or [])
           and str(WORK / "config.ini") in (p.info.get("cmdline") or [])
           for p in psutil.process_iter(["name", "cmdline"])):
        raise ServerControlError("Existing isolated server has an unknown owner")
    data = _record()
    source = Path(save).resolve() if save else Path(data["save"]).resolve()
    if source.parent != (WORK / "saves").resolve() and source != (WORK / "catalog-disposable.zip").resolve():
        raise ServerControlError("Only isolated catalog saves may be loaded")
    if not source.is_file() or not zipfile.is_zipfile(source):
        raise ServerControlError("Invalid isolated save")
    args = [str(EXE), "--config", str(WORK / "config.ini"),
            "--mod-directory", str(data["mod_directory"]), "--start-server",
            str(source), "--server-settings", str(WORK / "server-settings.json"),
            "--port", str(PORT), "--rcon-bind", f"127.0.0.1:{RPORT}",
            "--rcon-password", (WORK / "rcon-secret.txt").read_text(encoding="utf-8")]
    with (WORK / "server.log").open("ab") as log:
        proc = subprocess.Popen(args, cwd=str(EXE.parent), stdout=log,
                                stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    data.update(pid=proc.pid, save=str(source), game_port=PORT, rcon_port=RPORT)
    RECORD.write_text(json.dumps(data, indent=2), encoding="utf-8")
    for _ in range(35):
        if proc.poll() is not None:
            raise ServerControlError("Game exited on startup; inspect server.log")
        try:
            command("/autoengineer-observe status")
            return "Server started: 127.0.0.1:34214"
        except (OSError, ValueError, ConnectionError, psutil.Error):
            time.sleep(1)
    raise ServerControlError("Server started but RCON not ready")


def restart_server():
    data, _, _ = owned_server()
    save = data["save"]
    stop_server()
    return start_server(save)
