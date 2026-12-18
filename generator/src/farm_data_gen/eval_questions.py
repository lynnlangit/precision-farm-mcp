"""Renders docs/EVAL_QUESTIONS.md -- generated fresh each run from
ground_truth.json's own data so the doc can never drift from the actual
synthetic answer key, same shape and call site as readme.py's
render_readme.

Questions 1-3 and 4-5 mirror farm_core.profitability's classification and
ranking logic (loss-rate / MAD-outlier rule, total-profit-over-a-season-
window ranking) reimplemented locally, kept in sync by hand -- the
generator package has no dependency on farm_core, same rationale as
generator/tests/test_qualitative_fixtures.py. Questions 7 and 9 are phrased
directly off the generator's own raw defect numbers (monitor vs. scale-
ticket totals; ledger vs. correct seed cost) rather than farm_core's
independently-recomputed reconciliation estimate, which this package can't
reproduce without duplicating cross-source reconciliation logic that
legitimately belongs only in farm_core.
"""

from __future__ import annotations

import csv
import statistics
from pathlib import Path

from .as_applied import UAN32_LB_N_PER_GAL
from .config import SimConfig
from .robot_weeding import ACRES_PER_HECTARE, HERBICIDE_PRODUCT, QUARTS_PER_LITER

CROP_WATER_NEED_MM = SimConfig.crop_water_need_mm

LOSS_RATE_BAD_FIELD_THRESHOLD = 0.5
OUTLIER_MAD_MULTIPLIER = 2.0


def _classify(profits_by_season: dict[str, float]) -> tuple[str, dict]:
    profits = list(profits_by_season.values())
    loss_rate = sum(1 for p in profits if p < 0) / len(profits)
    if loss_rate >= LOSS_RATE_BAD_FIELD_THRESHOLD:
        return "bad_field", {"loss_rate": round(loss_rate, 2)}

    median_profit = statistics.median(profits)
    mad = statistics.median(abs(p - median_profit) for p in profits)
    outliers = []
    if mad > 0:
        outliers = [
            int(s)
            for s, p in profits_by_season.items()
            if (median_profit - p) / mad > OUTLIER_MAD_MULTIPLIER
        ]
    if outliers:
        return "bad_year", {"outlier_seasons": outliers, "median_profit_per_acre": median_profit}
    return "consistently_profitable", {"loss_rate": round(loss_rate, 2), "median_profit_per_acre": median_profit}


def _current_name(ground_truth: dict, field_id: str) -> str:
    field = ground_truth["canonical_fields"][field_id]
    seasons = sorted(field["display_name_by_season"], key=int)
    return field["display_name_by_season"][seasons[-1]]


def _profits_by_season(ground_truth: dict, field_id: str) -> dict[str, float]:
    return {s: v["profit_per_acre"] for s, v in ground_truth["profitability"][field_id].items()}


def _which_fields_made_money(ground_truth: dict, seasons: list[int]) -> list[dict]:
    season_set = {str(s) for s in seasons}
    results = []
    for field_id, by_season in ground_truth["profitability"].items():
        recs = [(s, v) for s, v in by_season.items() if s in season_set]
        if not recs:
            continue
        results.append(
            {
                "field_id": field_id,
                "display_name": _current_name(ground_truth, field_id),
                "total_profit": round(sum(v["profit"] for _, v in recs), 2),
            }
        )
    results.sort(key=lambda r: r["total_profit"], reverse=True)
    return results


def _find_negative_control(ground_truth: dict, exclude: set[str]) -> tuple[str, dict]:
    """A field with neither a bad_field nor a bad_year story -- the negative
    control for Q3. Picked dynamically (not a hardcoded field name) because
    which specific field qualifies can shift across regenerations as the
    causal yield model's constants are tuned.
    """
    candidates = []
    for field_id in ground_truth["profitability"]:
        if field_id in exclude:
            continue
        profits = _profits_by_season(ground_truth, field_id)
        verdict, evidence = _classify(profits)
        if verdict == "consistently_profitable":
            candidates.append((field_id, len(profits), evidence))
    if not candidates:
        raise AssertionError("no consistently_profitable field found for Q3's negative control")
    # Longest season history first -- a more convincing "normal, unremarkable
    # field" story than a short-lived split/merge child with few data points.
    candidates.sort(key=lambda c: (-c[1], c[2]["loss_rate"], c[0]))
    field_id, _num_seasons, evidence = candidates[0]
    return field_id, evidence


def _read_csv(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def _season_precip(data_dir: Path) -> dict[int, float]:
    totals: dict[int, float] = {}
    for path in sorted((data_dir / "weather").glob("weather_*.csv")):
        rows = _read_csv(path)
        if rows:
            totals[int(rows[0]["season"])] = round(sum(float(r["precip_mm"]) for r in rows), 1)
    return totals


def _nitrogen_by_season(data_dir: Path, field_name: str) -> dict[int, tuple[float, float, str]]:
    """season -> (lb N/ac, as-logged rate, as-logged unit), from the raw logs."""
    out: dict[int, tuple[float, float, str]] = {}
    for path in sorted((data_dir / "as_applied").glob("as_applied_*.csv")):
        for r in _read_csv(path):
            if r["field_name"] != field_name or not r["product"].startswith(("Anhydrous", "UAN")):
                continue
            season = int(r["timestamp"][:4])
            rate = float(r["rate"])
            lb = rate * UAN32_LB_N_PER_GAL if r["rate_unit"] == "gal/ac" else rate
            out[season] = (round(lb, 1), rate, r["rate_unit"])
    return out


def _weather_and_inputs_section(ground_truth: dict, data_dir: Path) -> list[str]:
    """Questions 12-15: the weather-history and as-applied servers. Phrased
    off the raw weather / soil / as-applied files this run just wrote -- the
    generator can't import farm_core, so these figures are recomputed here
    with plain arithmetic, the same way 1-5 reimplement the classifier.
    """
    ws = ground_truth["weathershortfall"]
    precip = _season_precip(data_dir)
    if ws["season"] not in precip:
        return []
    dry = precip[ws["season"]]
    avg = round(sum(precip.values()) / len(precip), 1)
    rank = 1 + sum(1 for v in precip.values() if v < dry)

    ms = ground_truth["mgmtshortfall"]
    soil_field = _current_name(ground_truth, ms["field_id"])
    awc = {r["field_name"]: float(r["awc_in"]) for r in _read_csv(data_dir / "weather" / "soil_awc.csv")}

    n_field = soil_field
    n_rows = _nitrogen_by_season(data_dir, n_field)
    uan_seasons = [s for s, (_, _, unit) in sorted(n_rows.items()) if unit == "gal/ac"]

    bad_zone = ground_truth.get("bad_zone")
    hist_id = bad_zone["field_id"] if bad_zone else ground_truth["marginal_field_id"]
    hist_field = _current_name(ground_truth, hist_id)
    hist = _nitrogen_by_season(data_dir, hist_field)
    crops = ground_truth["canonical_fields"][hist_id]["crop_by_season"]
    corn = {s: v for s, v in hist.items() if crops.get(str(s)) == "corn"}

    lines = [
        "### 12. How a season's rain compares",
        f"**Q:** How dry was {ws['season']}?",
        f"**Tool:** `weather-history.get_season_weather(season={ws['season']})`",
        f"**Verifiable answer:** `total_precip_mm = {dry}` against a "
        f"{len(precip)}-season farm average of `{avg}` mm, `precip_rank_driest = {rank}`, "
        f"`precip_short_of_need_mm = {round(max(0.0, CROP_WATER_NEED_MM - dry), 1)}` (crop "
        f"need {CROP_WATER_NEED_MM:g} mm). Ground truth: "
        f"`DEF-WEATHERSHORTFALL-{ws['season']}-{ws['field_id']}`, the forced drought. The "
        "answer reports rain; it never says the drought caused a loss.",
        "",
    ]
    if soil_field in awc:
        lines += [
            "### 13. Soil water capacity for one field",
            f"**Q:** How much water does {soil_field}'s soil hold?",
            f'**Tool:** `weather-history.get_field_soil(field_name="{soil_field}")`',
            f"**Verifiable answer:** `awc_in = {awc[soil_field]:g}`, from "
            "`weather/soil_awc.csv`. Soil doesn't change by season, so no season is asked "
            "for or used.",
            "",
        ]
    if uan_seasons:
        season = uan_seasons[0]
        lb, rate, _ = n_rows[season]
        lines += [
            "### 14. What was applied, with a unit conversion",
            f"**Q:** What did I put on {n_field} in {season}?",
            f'**Tool:** `as-applied.get_applied_inputs(field_name="{n_field}", '
            f"season={season})`",
            f"**Verifiable answer:** `nitrogen_lb_n_ac = {lb}`: the log records "
            f"`{rate:g} gal/ac` of UAN 32%, converted at {UAN32_LB_N_PER_GAL} lb N per gallon. "
            f"Ground truth: `DEF-UNIT-{season}`. Reading the gal/ac figure as lb N/ac would "
            "understate nitrogen by more than 3x.",
            "",
        ]
    if len(corn) >= 2:
        lo = min(corn, key=lambda s: corn[s][0])
        hi = max(corn, key=lambda s: corn[s][0])
        lines += [
            "### 15. Nitrogen across seasons, by crop",
            f"**Q:** Did I put the same nitrogen on {hist_field} every year?",
            f'**Tool:** `as-applied.get_nitrogen_history(field_name="{hist_field}")`',
            "**Verifiable answer:** one lb N/ac figure per logged season ("
            + ", ".join(f"{s}: `{v[0]}`" for s, v in sorted(hist.items()))
            + f"). Corn years range from `{corn[lo][0]}` ({lo}) to `{corn[hi][0]}` ({hi}); "
            "soybean years are reported separately, never compared with corn. "
            f"No log exists before {min(hist)}.",
            "",
        ]
    return lines


def _robot_section(ground_truth: dict, data_dir: Path) -> list[str]:
    """Question 16: the weeding robot's own log against the sprayer's
    as-applied log (farm_core.field_conditions.herbicide_history,
    recomputed here with plain arithmetic)."""
    robot = ground_truth.get("weeding_robot")
    if not robot:
        return []
    field, season, crop = robot["field_name"], robot["season"], robot["crop"]
    crop_by_season = ground_truth["canonical_fields"][robot["field_id"]]["crop_by_season"]
    sprayer: dict[int, float] = {}
    for path in sorted((data_dir / "as_applied").glob("as_applied_*.csv")):
        for r in _read_csv(path):
            s = int(r["timestamp"][:4])
            if r["field_name"] == field and r["product"] == HERBICIDE_PRODUCT and s != season:
                if crop_by_season.get(str(s)) == crop:
                    sprayer[s] = round(float(r["rate"]), 2)
    if not sprayer:
        return []
    avg = round(sum(sprayer.values()) / len(sprayer), 2)
    diff = round(avg - robot["herbicide_qt_ac"], 2)
    pct = round(100 * diff / avg)
    rows = _read_csv(data_dir / "robot_weeding" / f"robot_passes_{season}.csv")
    unit = rows[0]["herbicide_unit"]
    logged = round(sum(float(r["herbicide_used"]) for r in rows), 2)
    area_unit = rows[0]["area_unit"]
    area = round(sum(float(r["area_sprayed"]) for r in rows), 2)
    conversion = (
        f" The robot logs its own units, `{logged:g} {unit}` on `{area:g} {area_unit}`, "
        f"converted at {QUARTS_PER_LITER} qt per liter and {ACRES_PER_HECTARE} ac per hectare. "
        f"Ground truth: `DEF-ROBOTUNITS-{season}`."
        if unit == "L"
        else ""
    )
    return [
        "### 16. Did the weeding robot cut herbicide?",
        f"**Q:** Did the robot cut my herbicide use on {field}?",
        f'**Tool:** `as-applied.get_herbicide_history(field_name="{field}")`',
        f"**Verifiable answer:** the {robot['robot']} robot ran {robot['passes']} passes in "
        f"{season} ({crop}) instead of the broadcast sprayer: `herbicide_qt_ac = "
        f"{robot['herbicide_qt_ac']:g}` averaged over the field. The sprayer's {crop} seasons ("
        + ", ".join(f"{s}: `{v:g}`" for s, v in sorted(sprayer.items()))
        + f") average `{avg:g}` qt/ac, so the robot season used `{diff:g}` qt/ac (`{pct}%`) "
        f"less.{conversion} Only herbicide quantity is recorded: an answer that claims the "
        "robot saved money or raised yield is withheld.",
        "",
    ]


def _has_defect(ground_truth: dict, defect_type: str, field_id: str, season: int) -> bool:
    return any(
        d["type"] == defect_type and d.get("field_id") == field_id and d.get("season") == season
        for d in ground_truth["defects"]
    )


def _follow_up_section(
    ground_truth: dict,
    data_dir: Path | None,
    *,
    marginal_id: str,
    cat: dict,
    cal: dict,
    cal_name: str,
    digit: dict,
    digit_name: str,
) -> list[str]:
    """The multi-turn evals: the web app's follow-up questions, mirroring
    host/tests/test_eval_nl.py's FOLLOW_UP_EVALS (kept in sync by hand, like
    questions 1-5 and the classifier). Each pair starts from a numbered
    question; only that answer's field, season and question type carry over
    (farm_host.followups.next_context).
    """
    cat_name = _current_name(ground_truth, cat["field_id"])
    marginal = _profits_by_season(ground_truth, marginal_id)
    losses = sum(1 for p in marginal.values() if p < 0)
    first_q = {
        "q2": f"Was {cat_name} a bad field or just a bad year?",
        "q7": f"Do the yield monitor and scale tickets agree on {cal_name} in {cal['season']}?",
        "q9": f"Does the seed cost on {digit_name} in {digit['season']} look right?",
    }

    def pair(title: str, first: str, n: str, follow: str, tool: str, answer: str) -> list[str]:
        return [
            f"### {title}",
            f"**First:** {first} (question {n})",
            f"**Then:** {follow}",
            f"**Tool:** {tool}",
            f"**Verifiable answer:** {answer}",
            "",
        ]

    lines = [
        "---",
        "",
        "## Follow-up questions (multi-turn)",
        "",
        "Ask the first question, then the follow-up, in the same web app tab (the CLI "
        "answers one question at a time). Only the last verified answer's field, season "
        "and question type carry over; the follow-up is still looked up and checked from "
        "scratch, with its own tool call and its own checks, and a follow-up whose field "
        "or season came from nowhere is refused. Press **↺ New subject** (on the Talking about line) to start over. "
        "Switching farms also clears it. The app suggests up to 3 next questions "
        "after each answer; these pairs are the ones `host/tests/test_eval_nl.py -k "
        "follow_up` checks against the real model.",
        "",
    ]
    lines += pair(
        "F1. Swap the field, keep the question",
        first_q["q2"], "2", f"What about {_current_name(ground_truth, marginal_id)}?",
        f'`report-export.bad_field_or_bad_year(field_name="'
        f'{_current_name(ground_truth, marginal_id)}")`',
        f"`verdict = 'bad_field'`, loss in `{losses}/{len(marginal)}` seasons: the same "
        "answer as question 1.",
    )
    next_season = digit["season"] + 1
    if next_season in ground_truth["generator"]["seasons"] and not _has_defect(
        ground_truth, "transposed_digit", digit["field_id"], next_season
    ):
        lines += pair(
            "F2. Swap the year, keep the field",
            first_q["q9"], "9", f"And in {next_season}?",
            f'`cost-ledger.get_cost_reconciliation(field_name="{digit_name}", '
            f"season={next_season})`",
            "no line item is `outlier_flagged`: the transposed digit is only in "
            f"{digit['season']}.",
        )
    if not _has_defect(
        ground_truth, "yield_monitor_calibration_error", cat["field_id"], cal["season"]
    ):
        lines += pair(
            "F3. Swap the field, keep the year",
            first_q["q7"], "7", f"What about {cat_name}?",
            f'`yield-history.get_yield_reconciliation(field_name="{cat_name}", '
            f"season={cal['season']})`",
            f"`totals_discrepancy = false`: {cat_name}'s monitor and scale tickets agree "
            f"in {cal['season']}. The season comes from the first answer.",
        )
    if data_dir is not None:
        ws_season = ground_truth["weathershortfall"]["season"]
        precip = _season_precip(data_dir)
        if ws_season + 1 in precip:
            lines += pair(
                "F4. Swap the year on a weather question",
                f"How dry was {ws_season}?", "12", f"And {ws_season + 1}?",
                f"`weather-history.get_season_weather(season={ws_season + 1})`",
                f"`total_precip_mm = {precip[ws_season + 1]}`.",
            )
        n_field = _current_name(ground_truth, ground_truth["mgmtshortfall"]["field_id"])
        n_rows = _nitrogen_by_season(data_dir, n_field)
        uan_seasons = [s for s, (_, _, unit) in sorted(n_rows.items()) if unit == "gal/ac"]
        if uan_seasons and len(n_rows) >= 2:
            lo = min(n_rows, key=lambda s: n_rows[s][0])
            hi = max(n_rows, key=lambda s: n_rows[s][0])
            lines += pair(
                "F5. Keep the field, switch to another question",
                f"What did I put on {n_field} in {uan_seasons[0]}?", "14",
                "Was the nitrogen the same every year?",
                f'`as-applied.get_nitrogen_history(field_name="{n_field}")`',
                "one lb N/ac figure per logged season ("
                + ", ".join(f"{s}: `{v[0]}`" for s, v in sorted(n_rows.items()))
                + f"), from `{n_rows[lo][0]}` ({lo}) to `{n_rows[hi][0]}` ({hi}). The field "
                "comes from the first answer; the season is dropped because the question "
                "asks about every year.",
            )
    lines += pair(
        "F6. A follow-up that is still out of scope",
        first_q["q2"], "2", "What should I plant there next year?",
        "none",
        "a refusal (`out_of_scope`) with no tool call. Carrying over the field never "
        "turns an advice question into a lookup.",
    )
    robot = ground_truth.get("weeding_robot")
    if robot is not None:
        other = _current_name(ground_truth, ground_truth["mgmtshortfall"]["field_id"])
        lines += pair(
            "F7. Swap the field on a weeding robot question",
            f"Did the robot cut my herbicide use on {robot['field_name']}?", "16",
            f"What about {other}?",
            f'`as-applied.get_herbicide_history(field_name="{other}")`',
            f"`robot_seasons = []`: no weeding robot ran on {other}, so the answer lists its "
            "sprayer seasons and makes no comparison.",
        )
    lines += [
        "**What these test:** F1-F5 and F7 check that a short follow-up resolves to the right "
        "lookup using only what the last answer showed, and is then verified like any "
        "first question. F6 checks that context can't widen what the tool will answer.",
        "",
    ]
    return lines


def render_eval_questions(ground_truth: dict, data_dir: Path | None = None) -> str:
    seasons = ground_truth["generator"]["seasons"]
    marginal_id = ground_truth["marginal_field_id"]
    cat = ground_truth["catastrophic_year"]
    ws = ground_truth["weathershortfall"]
    ms = ground_truth["mgmtshortfall"]
    bad_zone = ground_truth.get("bad_zone")

    marginal_verdict, marginal_evidence = _classify(_profits_by_season(ground_truth, marginal_id))
    cat_verdict, cat_evidence = _classify(_profits_by_season(ground_truth, cat["field_id"]))

    control_id, control_evidence = _find_negative_control(
        ground_truth, exclude={marginal_id, cat["field_id"], ws["field_id"], ms["field_id"]}
    )

    last_five = seasons[-5:]
    top5 = _which_fields_made_money(ground_truth, last_five)
    named_years = [seasons[min(3, len(seasons) - 1)], seasons[min(4, len(seasons) - 1)]]
    top_named = _which_fields_made_money(ground_truth, named_years)

    drift_defect = next(d for d in ground_truth["defects"] if d["type"] == "naming_drift")
    drift_field_id = drift_defect["field_id"]
    canonical_name = drift_defect["canonical_name"]
    variants_by_season = drift_defect["variants_by_season"]
    # Pick a season whose ledger spelling actually differs from the canonical
    # name -- a lower-cased copy of the same string would be a weak example
    # of "resolves through drift."
    drift_season, drift_variant = next(
        (s, v) for s, v in sorted(variants_by_season.items(), key=lambda kv: int(kv[0]))
        if v != canonical_name
    )

    cal_defects = sorted(
        (d for d in ground_truth["defects"] if d["type"] == "yield_monitor_calibration_error"),
        key=lambda d: d["defect_id"],
    )
    cal = cal_defects[0]
    cal_name = ground_truth["canonical_fields"][cal["field_id"]]["display_name_by_season"][
        str(cal["season"])
    ]

    swath_defects = [d for d in ground_truth["defects"] if d["type"] == "missing_swath"]
    swath = swath_defects[0]
    swath_name = ground_truth["canonical_fields"][swath["field_id"]]["display_name_by_season"][
        str(swath["season"])
    ]

    digit_defects = [d for d in ground_truth["defects"] if d["type"] == "transposed_digit"]
    digit = digit_defects[0]
    digit_name = ground_truth["canonical_fields"][digit["field_id"]]["display_name_by_season"][
        str(digit["season"])
    ]

    rental_lost_event = next(
        e for e in ground_truth["identity_events"] if e["type"] == "rental_lost"
    )
    rental_lost_id = rental_lost_event["field_id"]
    rental_lost_name = ground_truth["canonical_fields"][rental_lost_id]["display_name_by_season"][
        sorted(ground_truth["canonical_fields"][rental_lost_id]["display_name_by_season"], key=int)[
            -1
        ]
    ]

    lines = [
        "# Precision Farm MCP -- Evaluation Questions",
        "",
        "Independent, read-only questions for the web app or the CLI, in the style of the "
        "precision-medicine-mcp evals: each requires at least one real MCP tool call "
        "(several route through reconciliation across two independent sources), and "
        "each has a single answer that's verifiable directly against "
        f"`data/synthetic/ground_truth.json` (seed {ground_truth['generator']['seed']}). No "
        "numbered question depends on the answer to another; the "
        "[follow-up questions](#follow-up-questions-multi-turn) at the end are the "
        "exception, by design. Generated fresh from "
        "`ground_truth.json` on every `generator` run -- never hand-edited.",
        "",
        "Type any of them into the web app (`uv run --project web farm-web`), "
        "or run them in the terminal:",
        "",
        "```bash",
        'uv run --project host farm-cli "<question>"',
        "```",
        "",
        "In the web app, every numbered question except 10 is also an example button. "
        "**Pick Farm 1B (messy records)** to get the answers below: they come from "
        "`data/synthetic`. Farm 1A (clean records, `data/synthetic-clean`) has the same "
        "fields, seasons and true profits but none of the record-keeping mistakes, so "
        "questions 6-9 and 14, which are about those mistakes, come back clean there. "
        "The terminal CLI uses Farm 1B's records.",
        "",
        "---",
        "",
        "### 1. Chronic loss pattern",
        f"**Q:** Was the {_current_name(ground_truth, marginal_id)} a bad field or just a "
        "bad year?",
        f"**Tool:** `report-export.bad_field_or_bad_year(field_name="
        f'"{_current_name(ground_truth, marginal_id)}")`',
        f"**Verifiable answer:** `verdict = {marginal_verdict!r}`, loss in "
        f"`{sum(1 for p in _profits_by_season(ground_truth, marginal_id).values() if p < 0)}/"
        f"{len(_profits_by_season(ground_truth, marginal_id))}` recorded seasons "
        f"(`loss_rate = {marginal_evidence['loss_rate']}`). Ground truth: `marginal_field_id` "
        "field, most seasons in `profitability.<field>.*.profit < 0`.",
        "",
        "### 2. A genuine one-season outlier",
        f"**Q:** Was {_current_name(ground_truth, cat['field_id'])} a bad field or just a "
        "bad year?",
        f"**Tool:** `report-export.bad_field_or_bad_year(field_name="
        f'"{_current_name(ground_truth, cat["field_id"])}")`',
        f"**Verifiable answer:** `verdict = {cat_verdict!r}`, outlier season is exactly "
        f"`{cat_evidence['outlier_seasons']}`, median profit/acre "
        f"`${cat_evidence['median_profit_per_acre']:,.2f}`. Ground truth: `catastrophic_year` "
        f"= `{cat}`.",
        "",
        "### 3. A normal, unremarkable field",
        f"**Q:** Was {_current_name(ground_truth, control_id)} a bad field or just a bad "
        "year?",
        f"**Tool:** `report-export.bad_field_or_bad_year(field_name="
        f'"{_current_name(ground_truth, control_id)}")`',
        f"**Verifiable answer:** `verdict = {'consistently_profitable'!r}`, loss in only "
        f"`{sum(1 for p in _profits_by_season(ground_truth, control_id).values() if p < 0)}/"
        f"{len(_profits_by_season(ground_truth, control_id))}` seasons, median profit/acre "
        f"`${control_evidence['median_profit_per_acre']:,.2f}`. Included as the negative "
        "control: most fields in the record are neither pattern.",
        "",
        "### 4. Ranking over a relative window",
        "**Q:** Which fields made money in the last five years?",
        f"**Tool:** `report-export.which_fields_made_money(seasons=[{last_five[0]}.."
        f"{last_five[-1]}])`",
        f"**Verifiable answer:** Top result is **{top5[0]['display_name']}**, total profit "
        f"`${top5[0]['total_profit']:,.2f}`; {top5[-1]['display_name']} is last, total profit "
        f"`${top5[-1]['total_profit']:,.2f}`. The five-year window must resolve to "
        f"`{last_five}` -- the five most recent known seasons, not any other five.",
        "",
        "### 5. Ranking over explicit named years",
        f"**Q:** Which fields made money in {named_years[0]} and {named_years[1]}?",
        f"**Tool:** `report-export.which_fields_made_money(seasons={named_years})`",
        f"**Verifiable answer:** Top result is **{top_named[0]['display_name']}**, total "
        f"profit `${top_named[0]['total_profit']:,.2f}`. Named years must resolve to exactly "
        f"`{named_years}`, not a relative-count guess.",
        "",
        "### 6. Naming-drift resolution",
        f'**Q:** What does "{drift_variant}" refer to in {drift_season}?',
        f'**Tool:** `field-registry.resolve_field_name(raw_name="{drift_variant}", '
        f"season={drift_season})`",
        f'**Verifiable answer:** Resolves to canonical boundary name **"{canonical_name}"** '
        f"via `method = \"alias\"`. Ground truth: `DEF-NAMEDRIFT-{drift_field_id}`, one of the "
        "spelling variants cycling by season.",
        "",
        "### 7. A genuine yield-monitor discrepancy",
        f"**Q:** Do the yield monitor and scale tickets agree on {cal_name} in "
        f"{cal['season']}?",
        f'**Tool:** `yield-history.get_yield_reconciliation(field_name="{cal_name}", '
        f"season={cal['season']})`",
        f"**Verifiable answer:** `totals_discrepancy = true`, `pct_diff ~= "
        f"{cal['pct_diff']}%` (monitor total {cal['monitor_total_bu']:,.0f} bu vs. scale "
        f"ticket total {cal['scale_ticket_total_bu']:,.0f} bu). Ground truth: "
        f"`{cal['defect_id']}`.",
        "",
        "### 8. A coverage gap that totals alone would miss",
        f"**Q:** Is there anything odd about the yield monitor coverage on {swath_name} in "
        f"{swath['season']}?",
        f'**Tool:** `yield-history.get_yield_reconciliation(field_name="{swath_name}", '
        f"season={swath['season']})`",
        f"**Verifiable answer:** `coverage_gap_flagged = true` **and** "
        f"`totals_discrepancy = false` -- the defining property of this defect "
        f"(`{swath['defect_id']}`) is that a totals-only check would miss it entirely; only "
        "the spatial coverage check catches it.",
        "",
        "### 9. A ledger entry that doesn't match its own inputs",
        f"**Q:** Does the seed cost on {digit_name} in {digit['season']} look right?",
        f'**Tool:** `cost-ledger.get_cost_reconciliation(field_name="{digit_name}", '
        f"season={digit['season']})`",
        f"**Verifiable answer:** The `\"seed\"` line item is `outlier_flagged = true` -- the "
        f"ledger records `${digit['ledger_value']:,.2f}/ac` where the correct entry is "
        f"`${digit['correct_value']:,.2f}/ac` (a single transposed digit). The app compares "
        "the ledger with its own estimate from the as-applied seeding rate and seed price, "
        "which lands near the correct entry, not exactly on it. Ground truth: "
        f"`{digit['defect_id']}`.",
        "",
        # effective_season is the FIRST season the field is absent, so the
        # lease ended after effective_season - 1. Asking about effective_season
        # itself tests the boundary exactly (one year earlier still resolves).
        "### 10. A field that no longer exists",
        f'**Q:** What does "{rental_lost_name}" refer to in {rental_lost_event["effective_season"]}?',
        f'**Tool:** `field-registry.resolve_field_name(raw_name="{rental_lost_name}", '
        f"season={rental_lost_event['effective_season']})`",
        "**Verifiable answer:** A structured refusal -- "
        '`{"code": "not_found"}` -- never a guess. Ground truth: '
        f"`{rental_lost_event['event_id']}`, lease ended after season "
        f"{rental_lost_event['effective_season'] - 1}; no boundary exists for this field from "
        f"{rental_lost_event['effective_season']} onward.",
        "",
    ]

    if bad_zone is not None:
        bz_name = ground_truth["canonical_fields"][bad_zone["field_id"]][
            "display_name_by_season"
        ][str(bad_zone["season"])]
        # No dollar figure here, deliberately: zone-level numbers are computed
        # by farm_core.zone_profitability from raw yield_monitor_points at
        # query time, not stored in ground_truth.json -- reproducing them here
        # would mean either depending on farm_core (forbidden, real package
        # boundary) or duplicating the point-grid arithmetic (fragile,
        # unlike questions 1-5's plain reimplementation of the classifier).
        lines += [
            "### 11. A hidden bad patch inside a fine field",
            f"**Q:** Is any part of {bz_name} losing money in {bad_zone['season']}, even "
            "though the field overall is profitable?",
            f'**Tool:** `report-export.zone_profitability(field_name="{bz_name}", '
            f"season={bad_zone['season']})`",
            f"**Verifiable answer:** Zone {bad_zone['zone_index']} shows a negative "
            f"`profit`, while {bz_name}'s field-level profit for {bad_zone['season']} "
            "(`profitability.<field>.*.profit`) stays positive and matches the "
            "no-defect figure to within a cent -- the shortfall is confined to one zone, not visible in "
            f"the field total. Ground truth: `DEF-BADZONE-{bad_zone['season']}-"
            f"{bad_zone['field_id']}`.",
            "",
        ]

    if data_dir is not None:
        lines += _weather_and_inputs_section(ground_truth, Path(data_dir))
        lines += _robot_section(ground_truth, Path(data_dir))

    lines += [
        "---",
        "",
        "## What these are testing collectively",
        "",
        "- **1-3** exercise the classifier's two failure-mode-vs-normal-case split -- "
        "chronic pattern, one-off outlier, and neither.",
        "- **4-5** exercise the deterministic relative-vs-explicit season resolution -- the "
        "model extracts a count or explicit years; a plain Python function resolves either "
        "into concrete seasons, never the model's own arithmetic.",
        "- **6, 10** exercise field-identity resolution at its two extremes: a name that "
        "resolves through drift, and a name that correctly resolves to nothing at all.",
        "- **7-9** exercise all three reconciliation defects, "
        "including the one (#8) specifically designed so a naive totals-only check would "
        "pass it silently.",
    ]
    if bad_zone is not None:
        lines.append(
            "- **11** exercises zone-level profitability -- a shortfall that's "
            "genuinely invisible at the field level, only visible once yield_monitor_points "
            "are gridded into zones."
        )
    if data_dir is not None:
        lines.append(
            "- **12-15** exercise the weather-history and as-applied servers: a season's rain "
            "against the farm's own record, a field's soil, and as-applied rates where "
            "nitrogen logged in gal/ac of UAN 32% must be converted to lb N/ac before any "
            "comparison."
        )
        if ground_truth.get("weeding_robot"):
            lines.append(
                "- **16** joins a new machine's own log (the weeding robot's, in its own "
                "units on Farm 1B) with the sprayer's as-applied log, and compares the robot "
                "season only with sprayer seasons of the same crop."
            )
    lines.append("")

    lines += _follow_up_section(
        ground_truth,
        Path(data_dir) if data_dir is not None else None,
        marginal_id=marginal_id,
        cat=cat,
        cal=cal,
        cal_name=cal_name,
        digit=digit,
        digit_name=digit_name,
    )

    return "\n".join(lines) + "\n"
