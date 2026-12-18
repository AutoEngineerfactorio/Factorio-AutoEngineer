"""Save requests may not be mistaken for durable save completion."""
import sys
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from factorio_session import GameSession


def test_request_does_not_count_as_completed_save():
    session = object.__new__(GameSession)
    session.owned_alive = Mock(return_value=True)
    session.send_registered_command = Mock(return_value={"status": "requested", "completed": False})
    assert session.request_save() is False

def test_registered_save_command_exists():
    src = (Path(__file__).resolve().parents[1] /
           "factorio-mod/autoengineer-input_2.1.25/control.lua").read_text()
    assert 'commands.add_command("autoengineer-save"' in src

def test_durable_save_accepts_a_updated_valid_zip(tmp_path):
    import os
    import zipfile
    from unittest.mock import Mock

    active = tmp_path / "disposable.zip"
    with zipfile.ZipFile(active, "w") as archive:
        archive.writestr("level.dat", b"a" * 4096)
    before = active.stat().st_mtime_ns
    session = object.__new__(GameSession)
    session._loaded_save = active
    session.owned_alive = Mock(return_value=True)

    def request(command):
        assert command == "/autoengineer-save"
        with zipfile.ZipFile(active, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("level.dat", b"b" * 4096)
        os.utime(active, ns=(before + 2_000_000_000, before + 2_000_000_000))
        return {"status": "requested", "completed": False}

    session.send_registered_command = request
    assert session.request_save() is True
