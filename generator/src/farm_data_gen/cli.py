"""Single CLI entry point for the synthetic farm data generator.

uv run python -m farm_data_gen.cli --seed 42 --fields 12 --seasons 10 --out data/synthetic
uv run python -m farm_data_gen.cli --seed 42 --clean --out data/synthetic-clean   # Farm 1A
uv run python -m farm_data_gen.cli --farm johnson --out data/johnson               # Farm 2
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path

from .as_applied import build_as_applied_files
from .boundaries import build_boundaries_by_season
from .config import SimConfig
from .profiles import PROFILES
from .cost_ledger import build_cost_ledger_workbook
from .defects import plan_defects
from .eval_questions import render_eval_questions
from .farm import build_farm
from .ground_truth import build_ground_truth
from .readme import render_readme
from .robot_weeding import build_robot_weeding_files, robot_ground_truth
from .scale_tickets import build_scale_tickets_by_season
from .weather import build_soil_awc_csv, build_weather_csv_by_season
from . import writer
from .writer import write_text
from .yield_monitor import build_yield_monitor_files

# docs/EVAL_QUESTIONS.md is a top-level repo doc, not a generated-data
# artifact under --out, so it needs a real repo-root path rather than one
# relative to cwd -- a bare "docs/..." path scatters a stray copy wherever
# the process happens to be running from (tests included).
_REPO_ROOT = Path(__file__).resolve().parents[3]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="farm-data-gen",
        description="Deterministic synthetic data generator for Precision Farm MCP.",
    )
    parser.add_argument("--seed", type=int, default=42, help="Master RNG seed (default: 42)")
    parser.add_argument(
        "--fields", type=int, default=12, help="Number of root fields (default: 12, min 10)"
    )
    parser.add_argument(
        "--seasons", type=int, default=10, help="Number of seasons starting 2016 (default: 10)"
    )
    parser.add_argument("--out", type=Path, default=Path("data/synthetic"), help="Output directory")
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Same farm with clean record keeping: no record-keeping defects "
        "(Farm 1A in the web app; write it to data/synthetic-clean)",
    )
    parser.add_argument(
        "--farm",
        choices=sorted(PROFILES),
        default="farm1",
        help="Which farm: farm1 (Farm 1A/1B in the web app, default) or johnson "
        "(Farm 2, Johnson Farm: its own fields, crops and years; write it to data/johnson)",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Optional JSON file overriding SimConfig fields (e.g. yield/cost ranges)",
    )
    return parser.parse_args(argv)


def build_config(args: argparse.Namespace) -> SimConfig:
    profile = PROFILES[args.farm]
    if profile:
        # A profile fixes its own fields and seasons; --fields/--seasons/--clean
        # are Farm 1's knobs.
        config = SimConfig(**{**profile, "random_seed": args.seed})
    else:
        config = SimConfig(
            random_seed=args.seed,
            num_fields=args.fields,
            num_seasons=args.seasons,
            clean_records=args.clean,
        )
    if args.config is not None:
        overrides = json.loads(args.config.read_text(encoding="utf-8"))
        valid_fields = {f.name for f in dataclasses.fields(SimConfig)}
        unknown = set(overrides) - valid_fields
        if unknown:
            raise ValueError(f"Unknown SimConfig field(s) in --config: {sorted(unknown)}")
        config = config.with_overrides(**overrides)
    return config


def generate(config: SimConfig, out_dir: Path) -> dict:
    # Every file this run writes, for the manifest written last.
    written: list[Path] = []

    def write_json(path: Path, obj: object) -> None:
        writer.write_json(path, obj)
        written.append(path)

    def write_text(path: Path, text: str) -> None:
        writer.write_text(path, text)
        written.append(path)

    def write_workbook(path: Path, wb) -> None:
        writer.write_workbook(path, wb)
        written.append(path)

    farm = build_farm(config)
    plan = plan_defects(farm)

    boundaries_by_season = build_boundaries_by_season(farm)
    for season, geojson in boundaries_by_season.items():
        write_json(out_dir / "boundaries" / f"field_boundaries_{season}.geojson", geojson)

    scale_tickets_by_season = build_scale_tickets_by_season(farm)
    for season, csv_text in scale_tickets_by_season.items():
        write_text(out_dir / "scale_tickets" / f"scale_tickets_{season}.csv", csv_text)

    weather_by_season_csv = build_weather_csv_by_season(farm)
    for season, csv_text in weather_by_season_csv.items():
        write_text(out_dir / "weather" / f"weather_{season}.csv", csv_text)
    write_text(out_dir / "weather" / "soil_awc.csv", build_soil_awc_csv(farm))

    yield_monitor_files, ym_defects = build_yield_monitor_files(farm, plan)
    for _key, (filename, csv_text) in sorted(yield_monitor_files.items()):
        write_text(out_dir / "yield_monitor" / filename, csv_text)

    as_applied_files, aa_defects = build_as_applied_files(farm, plan)
    for _season, (filename, csv_text) in sorted(as_applied_files.items()):
        write_text(out_dir / "as_applied" / filename, csv_text)

    robot_files, robot_defects = build_robot_weeding_files(farm)
    for _season, (filename, csv_text) in sorted(robot_files.items()):
        write_text(out_dir / "robot_weeding" / filename, csv_text)

    cost_wb, cl_defects = build_cost_ledger_workbook(farm, plan)
    write_workbook(out_dir / "cost_ledger.xlsx", cost_wb)

    ground_truth = build_ground_truth(
        farm, plan, ym_defects + aa_defects + cl_defects + robot_defects
    )
    ground_truth["weeding_robot"] = robot_ground_truth(farm, robot_files)
    write_json(out_dir / "ground_truth.json", ground_truth)

    write_text(out_dir / "README.md", render_readme(config, ground_truth))

    # Last: a fingerprint of every file above, so farm-ingest's
    # --auto-approve-synthetic-only can tell untouched example records from
    # real ones dropped into the same folder (issue #88).
    writer.write_manifest(out_dir, written)

    return ground_truth


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        config = build_config(args)
        ground_truth = generate(config, args.out)
        # docs/EVAL_QUESTIONS.md is a top-level repo doc, not part of --out's
        # generated-data tree -- only written by the CLI entry point, never
        # by generate() itself (which tests call directly against a tmp_path
        # out_dir and must have no side effect outside it).
        # The doc's answer key is the messy farm's (Farm 1B): its questions
        # are about the defects the clean farm doesn't have.
        if not config.clean_records and config.farm_key == "farm1":
            write_text(
                _REPO_ROOT / "docs" / "EVAL_QUESTIONS.md", render_eval_questions(ground_truth, args.out)
            )
    except (ValueError, AssertionError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"Generated {config.num_seasons} seasons of synthetic farm data in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
