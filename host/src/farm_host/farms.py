"""The example farms the grower web app can switch between.

Farm 2, Johnson Farm, is a different farm: its own eight fields near Minot,
spring wheat, canola and soybeans, 2018-2025, clean records. Asking it the
same question as Farm 1 gets a different answer, because the answer comes
from its records.

Farm 1A and Farm 1B are the same twelve fields over the same ten seasons, from the same
seed, so every true profit figure is identical. Only the record keeping
differs:

- Farm 1A, clean records: what the farm's files look like when nothing went
  wrong. Every record agrees with every other.
- Farm 1B, messy records: the default data/synthetic/ farm, with the mistakes
  real records have -- a mistyped seed cost, yield monitors out of
  calibration, a GPS dropout, a field name spelled five ways, a cost tab in
  total dollars instead of $/ac, and more (see data/synthetic/README.md).

Asking the same question of both farms shows what the checks are for: on
Farm 1A they pass quietly; on Farm 1B they catch the problems.

A farm is only a data directory plus its confirmed-mappings file; the MCP
servers read both from FARM_DATA_DIR / FARM_CONFIRM_STORE, so switching farms
means talking to servers started with a different environment.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = REPO_ROOT / "data"
# Every question, lookup and confirmation, for both farms.
DEFAULT_AUDIT_LOG = DATA_ROOT / "audit.jsonl"


@dataclasses.dataclass(frozen=True)
class Farm:
    key: str
    name: str  # "Farm 1A"
    records: str  # "clean records"
    data_dir: Path
    confirm_store: Path
    generate_cmd: str
    ingest_cmd: str
    seasons: tuple[int, ...] = tuple(range(2016, 2026))  # the years its records cover

    @property
    def label(self) -> str:
        return f"{self.name} · {self.records}"

    def server_env(self) -> dict[str, str]:
        return {
            "FARM_DATA_DIR": str(self.data_dir),
            "FARM_CONFIRM_STORE": str(self.confirm_store),
        }


FARMS: dict[str, Farm] = {
    "farm1a": Farm(
        key="farm1a",
        name="Farm 1A",
        records="clean records",
        data_dir=DATA_ROOT / "synthetic-clean",
        confirm_store=DATA_ROOT / "confirmed_mappings_clean.json",
        generate_cmd=(
            "uv run --project generator python -m farm_data_gen.cli "
            "--seed 42 --clean --out data/synthetic-clean"
        ),
        ingest_cmd=(
            "uv run --project host farm-ingest --auto-approve-synthetic-only "
            "--data-dir data/synthetic-clean --confirm-store data/confirmed_mappings_clean.json"
        ),
    ),
    "farm1b": Farm(
        key="farm1b",
        name="Farm 1B",
        records="messy records",
        data_dir=DATA_ROOT / "synthetic",
        confirm_store=DATA_ROOT / "confirmed_mappings.json",
        generate_cmd="uv run --project generator python -m farm_data_gen.cli --seed 42 --out data/synthetic",
        ingest_cmd="uv run --project host farm-ingest --auto-approve-synthetic-only",
    ),
    # A different farm: its own fields, crops (spring wheat, canola,
    # soybeans) and seasons (2018-2025), near Minot. Clean records. Its key
    # is "johnson", never "farm2", which older logs use for Farm 1B.
    "johnson": Farm(
        key="johnson",
        name="Farm 2",
        records="Johnson Farm",
        data_dir=DATA_ROOT / "johnson",
        confirm_store=DATA_ROOT / "confirmed_mappings_johnson.json",
        generate_cmd=(
            "uv run --project generator python -m farm_data_gen.cli --farm johnson --out data/johnson"
        ),
        ingest_cmd=(
            "uv run --project host farm-ingest --auto-approve-synthetic-only "
            "--data-dir data/johnson --confirm-store data/confirmed_mappings_johnson.json"
        ),
        seasons=tuple(range(2018, 2026)),
    ),
}

DEFAULT_FARM = "farm1a"

# The keys these farms had before Farm 2 (a different farm) was planned:
# question logs (data/audit.jsonl) written before the rename still carry them.
LEGACY_FARM_KEYS = {"farm1": "farm1a", "farm2": "farm1b"}


def seasons_for(farm: str | None) -> list[int]:
    """The years a farm's records cover; Farm 1's when no farm is named."""
    return list(FARMS[farm_key(farm)].seasons if farm_key(farm) in FARMS else FARMS[DEFAULT_FARM].seasons)


def farm_key(value: str | None) -> str | None:
    """A farm key as logged, with a pre-rename key mapped to today's."""
    return LEGACY_FARM_KEYS.get(value, value) if value else value

# The command-line tools (farm-cli, farm-ingest, farm-preflight, farm-metrics)
# default to Farm 1B, the data the eval questions are written against.
DEFAULT_DATA_DIR = FARMS["farm1b"].data_dir
DEFAULT_CONFIRM_STORE = FARMS["farm1b"].confirm_store
