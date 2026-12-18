"""Farm 2 in the grower web app, Johnson Farm: a different farm (its own
fields near Minot, spring wheat, canola and soybeans, 2018-2025, clean
records). Tool level, no model (test_eval_nl.py asks the same questions in
plain English).

The point growers see: the same question on Farm 1A and Farm 2 gets two
different answers, because each comes from that farm's own records -- and a
Farm 1 field asked of Farm 2 is refused.

Needs Farm 2's data and mappings (and Farm 1A's for the comparison);
skipped otherwise:

    uv run --project generator python -m farm_data_gen.cli --farm johnson --out data/johnson
    uv run --project host farm-ingest --auto-approve-synthetic-only \\
        --data-dir data/johnson --confirm-store data/confirmed_mappings_johnson.json
"""

import json

import pytest

from farm_host.cli import _tool_args
from farm_host.eval_key import JOHNSON_EVALS
from farm_host.farms import FARMS, seasons_for
from farm_host.mcp_client import MCPFleet
from farm_host.therefore import build_therefore_line
from farm_model.narrator import template_answer
from farm_model.query_schema import QueryObject

JOHNSON, FARM1A = FARMS["johnson"], FARMS["farm1a"]

pytestmark = pytest.mark.skipif(
    not (JOHNSON.data_dir / "ground_truth.json").is_file() or not JOHNSON.confirm_store.is_file(),
    reason="Farm 2 (Johnson Farm) data not generated/ingested (see this file's docstring)",
)


async def _ask(farm, server: str, tool: str, **args) -> dict:
    async with MCPFleet([server], env_overrides=farm.server_env()) as fleet:
        return (await fleet.call(server, tool, **args)).data


def test_johnson_farm_is_a_different_farm():
    gt = json.loads((JOHNSON.data_dir / "ground_truth.json").read_text())
    assert gt["generator"]["farm"] == "johnson"
    assert gt["generator"]["seasons"] == seasons_for("johnson") == list(range(2018, 2026))
    names = {f["display_name_by_season"]["2025"] for f in gt["canonical_fields"].values()}
    assert "Pothole Half" in names and "East 80" not in names


@pytest.mark.parametrize("ev", JOHNSON_EVALS, ids=lambda e: e.id)
async def test_answer_key_matches_the_records(ev):
    """Every Farm 2 answer-key figure is in the code-written lead or the
    Therefore line, read straight from the records."""
    query = QueryObject(intent=ev.intent, **ev.args)
    assert _tool_args(query) == ev.args
    payload = await _ask(JOHNSON, ev.server, ev.tool, **ev.args)
    if ev.refusal_code:
        assert payload.get("code") == ev.refusal_code
        return
    assert "error" not in payload, payload
    lead = template_answer(ev.question, payload)
    therefore = build_therefore_line(payload) or ""
    for figure in ev.contains:
        assert figure in lead, (figure, lead)
    if ev.therefore:
        assert ev.therefore in therefore, therefore


@pytest.mark.skipif(not FARM1A.confirm_store.is_file(), reason="Farm 1A not ingested")
async def test_same_question_two_farms_two_answers():
    args = {"seasons": [2021, 2022, 2023, 2024, 2025]}
    farm1 = await _ask(FARM1A, "report-export", "which_fields_made_money", **args)
    farm2 = await _ask(JOHNSON, "report-export", "which_fields_made_money", **args)
    names1 = {r["display_name"] for r in farm1["results"]}
    names2 = {r["display_name"] for r in farm2["results"]}
    assert names1 and names2 and not names1 & names2
