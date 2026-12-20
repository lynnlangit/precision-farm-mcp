"""The ingest half of the ingest/query split (see farm_core.pipeline and
farm_core.governance.ConfirmationGate): the one place a human is actually
asked to confirm a naming-drift alias, identity event, or column mapping.
Run this once after generating/receiving new data; every MCP server (and
farm-cli) then reuses whatever it persisted and refuses, rather than
guessing, at anything this command hasn't confirmed.

    uv run --project host farm-ingest
    uv run --project host farm-ingest --recheck   # re-ask already-confirmed keys
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from farm_core import confirm, governance
from farm_core.audit import AuditLog
from farm_core.pipeline import build_farm_snapshot

from .farms import DEFAULT_AUDIT_LOG, DEFAULT_CONFIRM_STORE, DEFAULT_DATA_DIR, FARMS

# The example farms the generator writes (Farm 1B messy, Farm 1A clean,
# Farm 2 Johnson Farm): the only places --auto-approve-synthetic-only will run.
SYNTHETIC_DATA_DIRS = tuple(farm.data_dir for farm in FARMS.values())

# The generator's fingerprint of every file it wrote (farm_data_gen.writer.
# MANIFEST_NAME; the two packages don't import each other, so the name is
# kept in both). Being in the right folder isn't enough: the Farmer Guide has
# growers put their own records in data/synthetic/, so the files themselves
# must still be the generator's, unchanged (issue #88).
MANIFEST_NAME = "generated_files.json"


def _counting(gate: governance.ConfirmationGate) -> tuple[confirm.ConfirmFn, dict[str, int]]:
    counts = {"approved": 0, "refused": 0, "total": 0}

    def wrapped(request: confirm.ConfirmationRequest) -> confirm.ConfirmationResponse:
        response = gate(request)
        counts["total"] += 1
        counts["approved" if response.approved else "refused"] += 1
        return response

    return wrapped, counts


class SyntheticDataRequired(Exception):
    """Raised by run_ingest when --auto-approve-synthetic-only is requested
    against a data_dir outside the example farms' folders, or one whose files
    are no longer exactly what the generator wrote. Auto-approval is only safe
    where every answer is already known (the example data): DEF-ALIASTIE
    exists specifically to prove auto-approval gives a confidently wrong
    answer on real records, so this flag must never reach a farmer's own
    data even if they pass --data-dir themselves.
    """


def _files_in(data_dir: Path) -> set[str]:
    """Every file under data_dir, as manifest keys. Dot-files such as macOS's
    .DS_Store are skipped: nothing reads them as records."""
    return {
        path.relative_to(data_dir).as_posix()
        for path in data_dir.rglob("*")
        if path.is_file()
        and path.name != MANIFEST_NAME
        and not any(part.startswith(".") for part in path.relative_to(data_dir).parts)
    }


def not_generated_example(data_dir: Path) -> str:
    """Why data_dir isn't untouched generated example data, or "" if it is:
    it must hold the generator's manifest, and exactly the files the manifest
    lists, each byte-for-byte as written."""
    manifest_path = data_dir / MANIFEST_NAME
    try:
        listed: dict[str, str] = json.loads(manifest_path.read_text(encoding="utf-8"))["files"]
    except (OSError, ValueError, KeyError, TypeError):
        return f"it has no readable {MANIFEST_NAME} from the example-data generator"
    present = _files_in(data_dir)
    if extra := sorted(present - set(listed)):
        return f"it holds files the generator didn't write ({', '.join(extra[:3])})"
    if missing := sorted(set(listed) - present):
        return f"files the generator wrote are gone ({', '.join(missing[:3])})"
    changed = sorted(
        name
        for name, digest in listed.items()
        if hashlib.sha256((data_dir / name).read_bytes()).hexdigest() != digest
    )
    if changed:
        return f"files have changed since the generator wrote them ({', '.join(changed[:3])})"
    return ""


def run_ingest(
    data_dir: Path,
    confirm_store: Path,
    audit_log: AuditLog,
    recheck: bool = False,
    auto_approve_synthetic_only: bool = False,
) -> dict[str, int]:
    if auto_approve_synthetic_only:
        if not any(data_dir.resolve().is_relative_to(d.resolve()) for d in SYNTHETIC_DATA_DIRS):
            raise SyntheticDataRequired(
                f"--auto-approve-synthetic-only refuses to run against {data_dir} -- "
                "it only ever auto-approves the example data under "
                f"{' or '.join(str(d) for d in SYNTHETIC_DATA_DIRS)}. "
                "Run farm-ingest without this flag for your own data."
            )
        if reason := not_generated_example(data_dir):
            raise SyntheticDataRequired(
                f"--auto-approve-synthetic-only refuses to run against {data_dir}: {reason}. "
                "It only auto-approves example records exactly as the generator wrote them. "
                "If these are your own records, run farm-ingest without this flag so a "
                "person confirms each name and column. If they are the example records, "
                "delete the folder and generate it again."
            )
        confirm_fn_for_gate = confirm.auto_approve
    else:
        confirm_fn_for_gate = confirm.interactive_confirm

    gate = governance.ConfirmationGate(confirm_store, confirm_fn_for_gate, audit_log, recheck=recheck)
    confirm_fn, counts = _counting(gate)

    try:
        snapshot = build_farm_snapshot(data_dir, confirm_fn=confirm_fn)
    except confirm.ConfirmationRejected as e:
        print(f"\nIngest stopped: {e}")
        print(f"({counts['approved']} confirmed, {counts['refused']} refused before this)")
        raise SystemExit(1) from e

    print(
        f"\nIngested {len(snapshot.source_files)} source file(s), "
        f"{len(snapshot.profit_records)} field/season profit records."
    )
    print(f"Confirmation decisions this run: {counts['approved']} approved, {counts['refused']} refused.")
    print(f"Persisted to {confirm_store}")
    return counts


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="farm-ingest",
        description="Confirm every naming-drift alias, identity event, and column "
        "mapping for a data directory, once, interactively. MCP servers and "
        "farm-cli read only what this persists -- they never prompt.",
    )
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--confirm-store", type=Path, default=DEFAULT_CONFIRM_STORE)
    parser.add_argument("--audit-log", type=Path, default=DEFAULT_AUDIT_LOG)
    parser.add_argument(
        "--recheck",
        action="store_true",
        help="Re-ask every already-confirmed key too, instead of only new ones. "
        "A correction is appended as a new version, not overwritten.",
    )
    parser.add_argument(
        "--auto-approve-synthetic-only",
        action="store_true",
        help="Skip the interactive prompts and approve every proposal automatically. "
        "Only for the example farms' generated records, unchanged (data/synthetic/, "
        "data/synthetic-clean/ or data/johnson/) -- for workshop/demo setup and CI, never "
        "for your own data. Refuses (non-zero exit) against any other --data-dir, and "
        "against one of those whose files differ from what the generator wrote.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    audit_log = AuditLog(args.audit_log)
    try:
        run_ingest(
            args.data_dir,
            args.confirm_store,
            audit_log,
            recheck=args.recheck,
            auto_approve_synthetic_only=args.auto_approve_synthetic_only,
        )
    except SyntheticDataRequired as e:
        print(f"\n{e}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
