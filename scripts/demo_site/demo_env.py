"""The demo's own copy of the two example farms, the same on every computer.

The demo reads farms from demo/.build/data, never from data/, so building it
can't touch a developer's own farm folders, and every build, on any
computer, reads exactly the same records: the generator's seed-42 farms,
with every name and mapping auto-approved (example data only). Same
records, same prompts, so Gemma's recorded replies (gemma_replay) match.

use_demo_farms() points farm_host.farms.FARMS at that copy, in this process.
"""

from __future__ import annotations

import dataclasses
import os
import shutil
import subprocess
import sys

from farm_host.farms import FARMS, REPO_ROOT

BUILD = REPO_ROOT / "demo" / ".build"
DATA = BUILD / "data"

# key -> (folder, generator flags)
_FARMS = {
    "farm1a": ("synthetic-clean", ["--clean"]),
    "farm1b": ("synthetic", []),
    "johnson": ("johnson", ["--farm", "johnson"]),
}


def demo_farm(key: str):
    folder, _ = _FARMS[key]
    return dataclasses.replace(
        FARMS[key],
        data_dir=DATA / folder,
        confirm_store=DATA / f"confirmed_mappings_{key}.json",
    )


def use_demo_farms() -> None:
    """Every farm lookup in this process reads the demo's copy."""
    for key in _FARMS:
        FARMS[key] = demo_farm(key)


def farm_roots() -> tuple[str, ...]:
    """The folders the farms are read from, as prompts may name them."""
    return tuple(str(demo_farm(k).data_dir) for k in _FARMS) + (str(DATA),)


def _uv() -> str:
    return os.environ.get("UV") or shutil.which("uv") or "uv"


def _run(args: list[str]) -> None:
    print("  $", " ".join(str(a) for a in args), flush=True)
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}  # each project's own
    subprocess.run([_uv(), *map(str, args)], cwd=REPO_ROOT, check=True, env=env)


def sync_tools() -> None:
    """Install every tool the app starts (the generator and the MCP
    servers), as the app's setup page does, so the app opens straight to
    asking and its servers can start offline."""
    from farm_web.setup import TOOL_PROJECTS

    for project in TOOL_PROJECTS:
        _run(["sync", "--quiet", "--project", project])


def prepare_farms(fresh: bool = False) -> None:
    """Generate and auto-approve every farm under demo/.build/data, unless
    they're already there."""
    if fresh and DATA.exists():
        shutil.rmtree(DATA)
    for key, (folder, flags) in _FARMS.items():
        farm = demo_farm(key)
        if farm.confirm_store.is_file() and (farm.data_dir / "boundaries").is_dir():
            continue
        print(f"Making {farm.name} ({farm.records}) in {farm.data_dir.relative_to(REPO_ROOT)}")
        if farm.data_dir.exists():
            shutil.rmtree(farm.data_dir)
        farm.confirm_store.unlink(missing_ok=True)
        _run(["run", "--project", "generator", "python", "-m", "farm_data_gen.cli",
              "--seed", "42", *flags, "--out", farm.data_dir])
        approve_generated(farm.data_dir, farm.confirm_store)


def approve_generated(data_dir, confirm_store) -> None:
    """Confirm every name and mapping in example records this module just
    generated, as `farm-ingest --auto-approve-synthetic-only` does for
    data/synthetic*. That flag refuses any other folder so auto-approval can
    never reach a farmer's own records; this does the same, for its own
    folder only, through the same confirmation gate."""
    from farm_core import confirm, governance
    from farm_core.audit import AuditLog
    from farm_core.pipeline import build_farm_snapshot

    if not data_dir.resolve().is_relative_to(DATA.resolve()):
        raise SystemExit(f"refusing to auto-approve {data_dir}: not demo example data")
    audit = AuditLog(BUILD / "ingest-audit.jsonl")
    gate = governance.ConfirmationGate(confirm_store, confirm.auto_approve, audit)
    snapshot = build_farm_snapshot(data_dir, confirm_fn=gate)
    print(f"  confirmed {len(snapshot.source_files)} files and tabs")


if __name__ == "__main__":
    prepare_farms(fresh="--fresh" in sys.argv)
