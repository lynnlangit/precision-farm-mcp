"""A Precision Farm icon on the desktop: double-click it to open the app,
instead of typing two commands into a terminal.

One small file per system, written by the setup page's "Add a desktop icon"
button. It opens a terminal window that runs `uv run --project web
farm-web` in this folder (the same two commands the help shows), and the
app opens the browser. If the app is already running, farm-web just opens
the browser on it again.

    Mac      ~/Desktop/Precision Farm.command
    Windows  <Desktop>\\Precision Farm.bat
    Linux    ~/.local/share/applications/precision-farm.desktop (the apps
             list), copied to the desktop folder too when there is one
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path

from farm_host.farms import REPO_ROOT

NAME = "Precision Farm"
ICON = Path(__file__).resolve().parent / "static" / "icon.png"

# Mac: put the Precision Farm picture on the icon file, with the AppKit call
# Finder's "Get Info > paste a picture" uses. osascript ships with every Mac.
_SET_ICON_JS = (
    'ObjC.import("AppKit");'
    "function run(argv) {"
    " return $.NSWorkspace.sharedWorkspace.setIconForFileOptions("
    "$.NSImage.alloc.initWithContentsOfFile(argv[0]), argv[1], 0); }"
)


def _uv() -> str:
    """uv's full path, so the icon works even where the terminal it opens
    wouldn't find uv by name."""
    return os.environ.get("UV") or shutil.which("uv") or "uv"


def _system() -> str:
    return {"Darwin": "mac", "Windows": "windows"}.get(platform.system(), "linux")


def desktop_dir(system: str | None = None) -> Path | None:
    """This user's desktop folder, or None if there isn't one."""
    system = system or _system()
    if system == "windows":
        try:  # the real one, even when OneDrive has moved it
            import ctypes

            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0:
                return Path(buf.value)
        except (AttributeError, OSError):
            pass
    elif system == "linux":
        try:
            out = subprocess.run(
                ["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=5
            ).stdout.strip()
            if out and Path(out).is_dir() and Path(out) != Path.home():
                return Path(out)
        except (OSError, subprocess.TimeoutExpired):
            pass
    desktop = Path.home() / "Desktop"
    return desktop if desktop.is_dir() else None


def launcher_path(system: str | None = None, desktop: Path | None = None) -> Path | None:
    """Where the icon goes (or went) on this computer."""
    system = system or _system()
    if system == "linux":
        return Path.home() / ".local" / "share" / "applications" / "precision-farm.desktop"
    desktop = desktop or desktop_dir(system)
    if desktop is None:
        return None
    return desktop / (f"{NAME}.command" if system == "mac" else f"{NAME}.bat")


def exists(system: str | None = None, desktop: Path | None = None) -> bool:
    path = launcher_path(system, desktop)
    return path is not None and path.exists()


def outdated(system: str | None = None, desktop: Path | None = None) -> bool:
    """Is there an icon from an older version (different contents)? The
    main page offers to update it."""
    system = system or _system()
    path = launcher_path(system, desktop)
    if path is None or not path.exists():
        return False
    try:
        return path.read_text(encoding="utf-8") != script(system)
    except (OSError, UnicodeDecodeError):
        return False


def script(system: str, repo: Path = REPO_ROOT, uv: str | None = None) -> str:
    """The icon file's contents."""
    uv = uv or _uv()
    if system == "mac":
        return (
            "#!/bin/bash\n"
            "# Opens Precision Farm. Made by its setup page; delete it any time.\n"
            # Window title, and a clean window: no "Last login" or the
            # command Terminal typed, only the app's own plain message.
            f"printf '\\033]0;{NAME}\\007'\n"
            "clear\n"
            f'cd "{repo}" || exit 1\n'
            f'"{uv}" run --project web farm-web\n'
        )
    if system == "windows":
        return (
            "@echo off\r\n"
            "rem Opens Precision Farm. Made by its setup page; delete it any time.\r\n"
            f'cd /d "{repo}" || exit /b 1\r\n'
            f'"{uv}" run --project web farm-web\r\n'
            # If it stops with a message, keep the window open to read it.
            "if errorlevel 1 pause\r\n"
        )
    icon = ICON
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={NAME}\n"
        "Comment=Ask your own field records\n"
        f"Exec=sh -c 'cd \"{repo}\" && \"{uv}\" run --project web farm-web'\n"
        "Terminal=true\n"
        "Categories=Office;\n"
        + (f"Icon={icon}\n" if icon.exists() else "")
    )


def create(system: str | None = None, desktop: Path | None = None) -> str:
    """Makes the icon and says, for the page, where to find it."""
    system = system or _system()
    desktop = desktop or desktop_dir(system)
    path = launcher_path(system, desktop)
    if path is None:
        raise RuntimeError("Couldn't find this computer's desktop folder.")
    path.parent.mkdir(parents=True, exist_ok=True)
    text = script(system)
    # newline="" keeps the Windows file's \r\n as written.
    path.write_text(text, encoding="utf-8", newline="")
    path.chmod(0o755)
    if system == "mac" and shutil.which("xattr"):
        # A file this app writes shouldn't be marked as downloaded, but if
        # it is, the Mac would refuse to open it with a scary warning.
        # (xattr is on every Mac; the check lets the Mac icon be written
        # and tested on Linux and Windows too.)
        subprocess.run(
            ["xattr", "-d", "com.apple.quarantine", str(path)], capture_output=True, check=False
        )
    if system == "mac" and shutil.which("osascript") and ICON.exists():
        # Best effort: without it the icon is a plain page, and still works.
        try:
            subprocess.run(
                ["osascript", "-l", "JavaScript", "-e", _SET_ICON_JS, str(ICON), str(path)],
                capture_output=True, check=False, timeout=15,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
    if system != "linux":
        return f"Added <strong>{NAME}</strong> to your desktop."
    # Linux: it's in the apps list; a copy on the desktop too, if there is one.
    where = "your apps list"
    if desktop is not None:
        copy = desktop / "precision-farm.desktop"
        copy.write_text(text, encoding="utf-8")
        copy.chmod(0o755)
        try:  # GNOME: let it be double-clicked without "Allow Launching"
            subprocess.run(
                ["gio", "set", str(copy), "metadata::trusted", "true"],
                capture_output=True, timeout=5,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
        where = "your desktop and your apps list"
    return f"Added <strong>{NAME}</strong> to {where}."
