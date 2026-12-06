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


def test_mac_icon_opens_a_clean_titled_window():
    text = launcher.script("mac", uv="uv")
    assert "]0;Precision Farm" in text  # Terminal's window title
    assert text.index("clear") < text.index("farm-web")


def test_mac_icon_gets_the_precision_farm_picture(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(launcher.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(launcher.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    launcher.create("mac", tmp_path)
    (picture,) = [c for c in calls if c[0] == "osascript"]
    assert picture[-2:] == [str(launcher.ICON), str(tmp_path / "Precision Farm.command")]
    assert launcher.ICON.exists()


def test_an_icon_from_an_older_version_is_outdated(tmp_path):
    assert not launcher.outdated("mac", tmp_path)  # none yet
    launcher.create("mac", tmp_path)
    assert not launcher.outdated("mac", tmp_path)
    (tmp_path / "Precision Farm.command").write_text("#!/bin/bash\nuv run --project web farm-web\n")
    assert launcher.outdated("mac", tmp_path)
