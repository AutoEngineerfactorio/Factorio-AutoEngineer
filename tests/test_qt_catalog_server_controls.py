"""Isolated catalog server lifecycle safety contract."""
import sys
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import qt_catalog_server as server


def test_running_server_is_verified():
    with patch.object(server, "owned_server", return_value=({}, Mock(), [])):
        assert server.is_running()


def test_start_cannot_take_over_running_server():
    with patch.object(server, "is_running", return_value=True):
        with pytest.raises(server.ServerControlError, match="already running"):
            server.start_server()


def test_ownership_refuses_different_config():
    fake = Mock()
    fake.name.return_value = "factorio.exe"
    fake.cmdline.return_value = [
        str(server.EXE), "--start-server", str(server.WORK / "catalog-disposable.zip"),
        "--config", "C:/other/config.ini", "--port", "34214"]
    with patch.object(server.psutil, "Process", return_value=fake):
        with pytest.raises(server.ServerControlError, match="ownership"):
            server.owned_server()


def test_rejected_save_does_not_quit():
    fake = Mock()
    fake.wait.return_value = 0
    with patch.object(server, "owned_server", return_value=({"save": "unused"}, fake, [])), \
         patch.object(server, "save_now", side_effect=server.ServerControlError("not verified")), \
         patch.object(server, "command") as send:
        with pytest.raises(server.ServerControlError):
            server.stop_server()
        send.assert_not_called()


def test_restart_does_not_launch_if_save_fails():
    fake = Mock()
    with patch.object(server, "owned_server", return_value=({"save": "unused"}, fake, [])), \
         patch.object(server, "stop_server", side_effect=server.ServerControlError("save failed")), \
         patch.object(server, "start_server") as launch:
        with pytest.raises(server.ServerControlError):
            server.restart_server()
        launch.assert_not_called()
