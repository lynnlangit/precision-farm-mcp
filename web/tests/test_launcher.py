"""The desktop icon (farm_web.launcher): one small file per system that
opens Precision Farm with a double-click."""

import os
import stat

from farm_web import launcher


def test_mac_icon_runs_the_app_from_this_folder(tmp_path):
    assert not launcher.exists("mac", tmp_path)
    message = launcher.create("mac", tmp_path)
    path = tmp_path / "Precision Farm.command"
    assert launcher.exists("mac", tmp_path) and "your desktop" in message
    text = path.read_text()
    assert text.startswith("#!/bin/bash")
    assert f'cd "{launcher.REPO_ROOT}"' in text and "run --project web farm-web" in text
    assert os.stat(path).st_mode & stat.S_IXUSR  # double-clickable


def test_windows_icon_keeps_the_window_open_on_a_problem(tmp_path):
    launcher.create("windows", tmp_path)
    raw = (tmp_path / "Precision Farm.bat").read_bytes()
    assert b"\r\n" in raw and b'cd /d "' in raw and b"if errorlevel 1 pause" in raw


def test_linux_icon_goes_in_the_apps_list_and_on_the_desktop(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher.Path, "home", lambda: tmp_path)
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    message = launcher.create("linux", desktop)
    entry = tmp_path / ".local/share/applications/precision-farm.desktop"
    assert entry.exists() and (desktop / "precision-farm.desktop").exists()
    assert "desktop and your apps list" in message
    text = entry.read_text()
    assert "Terminal=true" in text and "Name=Precision Farm" in text
    assert launcher.exists("linux")


def test_the_uv_path_is_written_in_full():
    text = launcher.script("mac", uv="/Users/someone/.local/bin/uv")
    assert '"/Users/someone/.local/bin/uv" run --project web farm-web' in text
