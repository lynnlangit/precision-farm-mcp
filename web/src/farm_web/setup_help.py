"""Step-by-step help under each setup step, for someone who has never
opened a terminal.

Each step has a short numbered list. Where Mac, Windows and Linux differ,
there is one list per system: the page shows this computer's (the app runs
on the same computer as the browser, so the server's system is the
farmer's) and folds the other two away. The help under the step that's
current opens by itself; the others stay folded.
"""

from __future__ import annotations

import platform
from html import escape

from farm_host.farms import REPO_ROOT

SYSTEMS = {"mac": "Mac", "windows": "Windows", "linux": "Linux"}


def this_system() -> str:
    name = platform.system()
    return {"Darwin": "mac", "Windows": "windows"}.get(name, "linux")


def _cmd(text: str) -> str:
    """A command to type, with a Copy button beside it."""
    return (
        f'<span class="pf-cmd"><code>{escape(text)}</code>'
        f'<button type="button" class="pf-copy" data-copy="{escape(text, quote=True)}">'
        "Copy</button></span>"
    )


_EASIEST = (
    "Easiest: click <strong>Add a desktop icon</strong> at the bottom of this page. Next "
    "time, double-click the <strong>Precision Farm</strong> icon. Or, by hand:"
)


def _open_app_again(system: str) -> list[str]:
    folder = str(REPO_ROOT)
    go_to_folder = _cmd(f'cd "{folder}"')
    start = _cmd("uv run --project web farm-web")
    if system == "mac":
        return [
            _EASIEST,
            "Open the <strong>Terminal</strong> app: hold <kbd>⌘ Command</kbd> and press "
            "<kbd>Space</kbd>, type <strong>Terminal</strong>, then press <kbd>Return</kbd>. "
            "A plain window opens where you type instructions for the computer.",
            f"Click <strong>Copy</strong> here: {go_to_folder} Click in the Terminal window, "
            "press <kbd>⌘ Command</kbd> + <kbd>V</kbd> to paste it, then press <kbd>Return</kbd>.",
            f"Do the same with this one: {start} After a moment this page opens in your "
            "web browser.",
            "Leave the Terminal window open while you use Precision Farm (you can move it "
            "out of the way). When you're done, close it.",
        ]
    if system == "windows":
        return [
            _EASIEST,
            "Open <strong>PowerShell</strong>: click the <strong>Start</strong> button, type "
            "<strong>PowerShell</strong>, then press <kbd>Enter</kbd>. A plain window opens "
            "where you type instructions for the computer.",
            f"Click <strong>Copy</strong> here: {go_to_folder} Right-click inside the "
            "PowerShell window to paste it, then press <kbd>Enter</kbd>.",
            f"Do the same with this one: {start} After a moment this page opens in your "
            "web browser.",
            "Leave the PowerShell window open while you use Precision Farm (you can minimise "
            "it). When you're done, close it.",
        ]
    return [
        _EASIEST,
        "Open the <strong>Terminal</strong> app: on most computers, press <kbd>Ctrl</kbd> + "
        "<kbd>Alt</kbd> + <kbd>T</kbd>. A plain window opens where you type instructions "
        "for the computer.",
        f"Click <strong>Copy</strong> here: {go_to_folder} Click in the Terminal window, "
        "press <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>V</kbd> to paste it, then press "
        "<kbd>Enter</kbd>.",
        f"Do the same with this one: {start} After a moment this page opens in your web "
        "browser.",
        "Leave the Terminal window open while you use Precision Farm. When you're done, "
        "close it.",
    ]


def _install_ollama(system: str) -> list[str]:
    if system == "mac":
        return [
            '<a href="https://ollama.com/download/mac" target="_blank" rel="noopener">'
            "Click here to download Ollama for Mac</a>. It opens in a new tab.",
            "When the download finishes, open your <strong>Downloads</strong> folder (click "
            "the Finder face in the Dock, then <strong>Downloads</strong> on the left) and "
            "double-click the Ollama file.",
            "If it asks, drag Ollama into <strong>Applications</strong>. Then open it. If "
            "your Mac asks whether you're sure you want to open it, click "
            "<strong>Open</strong>.",
            "Click through its welcome screens. A small llama picture appears in the bar "
            "along the top of your screen: that means it's running.",
            "Come back to this page and click <strong>I've installed Ollama</strong> below.",
        ]
    if system == "windows":
        return [
            '<a href="https://ollama.com/download/windows" target="_blank" rel="noopener">'
            "Click here to download Ollama for Windows</a>. It opens in a new tab.",
            "When the download finishes, open <strong>OllamaSetup</strong> (click it at the "
            "top or bottom of your browser, or find it in your <strong>Downloads</strong> "
            "folder).",
            "Click <strong>Install</strong>. If Windows asks whether to allow the app to "
            "make changes, click <strong>Yes</strong>.",
            "A small llama picture appears by the clock in the bottom-right corner (click "
            "the <strong>^</strong> arrow there if you don't see it): that means it's "
            "running.",
            "Come back to this page and click <strong>I've installed Ollama</strong> below.",
        ]
    return [
        "Open the <strong>Terminal</strong> app: on most computers, press <kbd>Ctrl</kbd> + "
        "<kbd>Alt</kbd> + <kbd>T</kbd>.",
        "Click <strong>Copy</strong> here: "
        + _cmd("curl -fsSL https://ollama.com/install.sh | sh")
        + " Click in the Terminal window, press <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + "
        "<kbd>V</kbd> to paste it, then press <kbd>Enter</kbd>.",
        "If it asks for your password, type the one you use to log in to this computer "
        "and press <kbd>Enter</kbd>. Nothing appears as you type; that's normal.",
        "When it says it's finished, come back to this page and click <strong>I've "
        "installed Ollama</strong> below.",
    ]


def _start_ollama(system: str) -> list[str]:
    if system == "mac":
        open_it = (
            "hold <kbd>⌘ Command</kbd> and press <kbd>Space</kbd>, type "
            "<strong>Ollama</strong>, then press <kbd>Return</kbd>. A small llama picture "
            "appears in the bar along the top of your screen."
        )
    elif system == "windows":
        open_it = (
            "click the <strong>Start</strong> button, type <strong>Ollama</strong>, then "
            "press <kbd>Enter</kbd>. A small llama picture appears by the clock in the "
            "bottom-right corner."
        )
    else:
        open_it = (
            "open the <strong>Terminal</strong> app (<kbd>Ctrl</kbd> + <kbd>Alt</kbd> + "
            "<kbd>T</kbd>), paste " + _cmd("ollama serve") + " and press <kbd>Enter</kbd>. "
            "Leave that window open."
        )
    return [
        "Click <strong>Start Ollama</strong> below. It usually starts within a few seconds.",
        f"If it doesn't, start it yourself: {open_it}",
        "This page notices by itself once Ollama is running.",
    ]


def _same_everywhere(key: str) -> list[str]:
    return {
        "model": [
            "Click the <strong>Download</strong> button below. It's a big download (about "
            "3.3 GB): around 5 minutes on fast internet, up to an hour on a slow connection. "
            "The bar shows how far along it is and about how long is left.",
            "Keep this page open and the computer on (plug a laptop in). You can carry on "
            "with the next step while it downloads.",
            "It needs about 4 GB of free space; the page checks before it starts. If it "
            "stops part-way, click <strong>Try again</strong>: it carries on from where it "
            "stopped.",
        ],
        "tools": [
            "Make sure this computer is connected to the internet.",
            "Click <strong>Install the tools</strong> below. It downloads the add-ons "
            "Precision Farm needs (not Ollama or its model: those are the next steps). "
            "About a minute; the bar shows how far along it is.",
            "Everything stays inside the Precision Farm folder. Nothing else on the "
            "computer is changed.",
            "If it stops part-way, check the internet connection, then click <strong>Try "
            "again</strong>: it keeps what it already installed.",
        ],
        "farm1a": [
            "Nothing to click: this starts by itself once the tools are installed.",
            "It writes ten years of made-up records for an example farm (Farm 1A), then "
            "starts the tools that look things up in them. Nothing of yours is read or "
            "changed.",
            "It doesn't need the internet. The first time takes about a minute; after "
            "that it's ready in seconds.",
            "If it fails, click <strong>Try again</strong>.",
        ],
        "farm1b": [
            "Click <strong>Make Farm 1B's records</strong> below.",
            "It's the same example farm as Farm 1A, with the kind of mistakes real records "
            "have, put there on purpose. A few seconds.",
        ],
        "questions": [
            "Click <strong>Start the questions</strong> below. They come one at a time, each "
            "with the tool's best guess.",
            "If the guess is right, click <strong>Yes</strong>.",
            "Watch for a ⚠ warning: that guess may be wrong. Pick the right field under "
            "<strong>No, it's:</strong>. In this example, 'Hom Corner' is Home Quarter.",
            "Not sure? Click <strong>No</strong> (or <strong>None of these</strong>). It "
            "stops without guessing and keeps your other answers; start again whenever "
            "you like.",
        ],
    }[key]


# Steps whose help differs by system, and how to get it.
_PER_SYSTEM = {
    "uv": _open_app_again,
    "ollama_install": _install_ollama,
    "ollama_start": _start_ollama,
}
_SUMMARY = {"uv": "How to open Precision Farm again next time"}


def help_key(step_key: str, title: str) -> str:
    """Which help a step gets: Ollama's depends on whether it's installed."""
    if step_key == "ollama":
        return "ollama_install" if title.startswith("Install") else "ollama_start"
    return step_key


def _ol(items: list[str]) -> str:
    return '<ol class="pf-help-steps">' + "".join(f"<li>{i}</li>" for i in items) + "</ol>"


def help_html(key: str, open_now: bool, system: str | None = None) -> str:
    """The folded help under one step: open when it's the current step."""
    system = system or this_system()
    summary = _SUMMARY.get(key, "Step-by-step help")
    if key in _PER_SYSTEM:
        make = _PER_SYSTEM[key]
        others = [s for s in SYSTEMS if s != system]
        other_html = "".join(
            f'<p class="pf-help-os">On {SYSTEMS[s]}</p>{_ol(make(s))}' for s in others
        )
        body = (
            f'<p class="pf-help-os">On this {SYSTEMS[system]}</p>{_ol(make(system))}'
            f'<details class="pf-help-other" data-help="{key}-other"><summary>Using '
            f"{' or '.join(SYSTEMS[s] for s in others)} instead?</summary>{other_html}</details>"
        )
    else:
        body = _ol(_same_everywhere(key))
    return (
        f'<details class="pf-help" data-help="{key}"{" open" if open_now else ""}>'
        f"<summary>{summary}</summary>{body}</details>"
    )
