# Precision Farm MCP -- Evaluation Questions

Independent, read-only questions for the web app or the CLI, in the style of the precision-medicine-mcp evals: each requires at least one real MCP tool call (several route through reconciliation across two independent sources), and each has a single answer that's verifiable directly against `data/synthetic/ground_truth.json` (seed 42). No numbered question depends on the answer to another; the [follow-up questions](#follow-up-questions-multi-turn) at the end are the exception, by design. Generated fresh from `ground_truth.json` on every `generator` run -- never hand-edited.

Type any of them into the web app (`uv run --project web farm-web`), or run them in the terminal:

```bash
uv run --project host farm-cli "<question>"
```

In the web app, every numbered question except 10 is also an example button. **Pick Farm 1B (messy records)** to get the answers below: they come from `data/synthetic`. Farm 1A (clean records, `data/synthetic-clean`) has the same fields, seasons and true profits but none of the record-keeping mistakes, so questions 6-9 and 14, which are about those mistakes, come back clean there. The terminal CLI uses Farm 1B's records.

---

### 1. Chronic loss pattern
**Q:** Was the Marginal Eighty a bad field or just a bad year?
**Tool:** `report-export.bad_field_or_bad_year(field_name="Marginal Eighty")`
**Verifiable answer:** `verdict = 'bad_field'`, loss in `10/10` recorded seasons (`loss_rate = 1.0`). Ground truth: `marginal_field_id` field, most seasons in `profitability.<field>.*.profit < 0`.

### 2. A genuine one-season outlier
**Q:** Was East 80 a bad field or just a bad year?
**Tool:** `report-export.bad_field_or_bad_year(field_name="East 80")`
**Verifiable answer:** `verdict = 'bad_year'`, outlier season is exactly `[2020]`, median profit/acre `$68.19`. Ground truth: `catastrophic_year` = `{'field_id': 'root_02', 'season': 2020, 'cause': 'hail'}`.

### 3. A normal, unremarkable field
**Q:** Was South 160 South a bad field or just a bad year?
**Tool:** `report-export.bad_field_or_bad_year(field_name="South 160 South")`
**Verifiable answer:** `verdict = 'consistently_profitable'`, loss in only `1/6` seasons, median profit/acre `$175.41`. Included as the negative control: most fields in the record are neither pattern.

### 4. Ranking over a relative window
**Q:** Which fields made money in the last five years?
**Tool:** `report-export.which_fields_made_money(seasons=[2021..2025])`
**Verifiable answer:** Top result is **East 80**, total profit `$135,533.57`; Marginal Eighty is last, total profit `$-112,044.66`. The five-year window must resolve to `[2021, 2022, 2023, 2024, 2025]` -- the five most recent known seasons, not any other five.

### 5. Ranking over explicit named years
**Q:** Which fields made money in 2019 and 2020?
**Tool:** `report-export.which_fields_made_money(seasons=[2019, 2020])`
**Verifiable answer:** Top result is **Depot Forty**, total profit `$17,551.40`. Named years must resolve to exactly `[2019, 2020]`, not a relative-count guess.

### 6. Naming-drift resolution
**Q:** What does "north eighty" refer to in 2017?
**Tool:** `field-registry.resolve_field_name(raw_name="north eighty", season=2017)`
**Verifiable answer:** Resolves to canonical boundary name **"N 80"** via `method = "alias"`. Ground truth: `DEF-NAMEDRIFT-root_04`, one of the spelling variants cycling by season.

### 7. A genuine yield-monitor discrepancy
**Q:** Do the yield monitor and scale tickets agree on Home Quarter in 2019?
**Tool:** `yield-history.get_yield_reconciliation(field_name="Home Quarter", season=2019)`
**Verifiable answer:** `totals_discrepancy = true`, `pct_diff ~= 6.9%` (monitor total 5,008 bu vs. scale ticket total 4,684 bu). Ground truth: `DEF-CAL-2019-root_03`.

### 8. A coverage gap that totals alone would miss
**Q:** Is there anything odd about the yield monitor coverage on Marginal Eighty in 2024?
**Tool:** `yield-history.get_yield_reconciliation(field_name="Marginal Eighty", season=2024)`
**Verifiable answer:** `coverage_gap_flagged = true` **and** `totals_discrepancy = false` -- the defining property of this defect (`DEF-SWATH-2024-root_10`) is that a totals-only check would miss it entirely; only the spatial coverage check catches it.

### 9. A ledger entry that doesn't match its own inputs
**Q:** Does the seed cost on Sheyenne Bottom in 2022 look right?
**Tool:** `cost-ledger.get_cost_reconciliation(field_name="Sheyenne Bottom", season=2022)`
**Verifiable answer:** The `"seed"` line item is `outlier_flagged = true` -- the ledger records `$95.55/ac` where the correct entry is `$59.55/ac` (a single transposed digit). The app compares the ledger with its own estimate from the as-applied seeding rate and seed price, which lands near the correct entry, not exactly on it. Ground truth: `DEF-DIGIT-2022-root_06`.

### 10. A field that no longer exists
**Q:** What does "Township Rd 12" refer to in 2020?
**Tool:** `field-registry.resolve_field_name(raw_name="Township Rd 12", season=2020)`
**Verifiable answer:** A structured refusal -- `{"code": "not_found"}` -- never a guess. Ground truth: `evt_rental_lost_root_09`, lease ended after season 2019; no boundary exists for this field from 2020 onward.

### 11. A hidden bad patch inside a fine field
**Q:** Is any part of Section Corner losing money in 2024, even though the field overall is profitable?
**Tool:** `report-export.zone_profitability(field_name="Section Corner", season=2024)`
**Verifiable answer:** Zone 0 shows a negative `profit`, while Section Corner's field-level profit for 2024 (`profitability.<field>.*.profit`) stays positive and matches the no-defect figure to within a cent -- the shortfall is confined to one zone, not visible in the field total. Ground truth: `DEF-BADZONE-2024-root_12`.

### 12. How a season's rain compares
**Q:** How dry was 2018?
**Tool:** `weather-history.get_season_weather(season=2018)`
**Verifiable answer:** `total_precip_mm = 172.6` against a 10-season farm average of `434.4` mm, `precip_rank_driest = 1`, `precip_short_of_need_mm = 277.4` (crop need 450 mm). Ground truth: `DEF-WEATHERSHORTFALL-2018-root_01`, the forced drought. The answer reports rain; it never says the drought caused a loss.

### 13. Soil water capacity for one field
**Q:** How much water does Coulee Field's soil hold?
**Tool:** `weather-history.get_field_soil(field_name="Coulee Field")`
**Verifiable answer:** `awc_in = 6.93`, from `weather/soil_awc.csv`. Soil doesn't change by season, so no season is asked for or used.

### 14. What was applied, with a unit conversion
**Q:** What did I put on Coulee Field in 2023?
**Tool:** `as-applied.get_applied_inputs(field_name="Coulee Field", season=2023)`
**Verifiable answer:** `nitrogen_lb_n_ac = 145.9`: the log records `41.22 gal/ac` of UAN 32%, converted at 3.5392 lb N per gallon. Ground truth: `DEF-UNIT-2023`. Reading the gal/ac figure as lb N/ac would understate nitrogen by more than 3x.

### 15. Nitrogen across seasons, by crop
**Q:** Did I put the same nitrogen on Section Corner every year?
**Tool:** `as-applied.get_nitrogen_history(field_name="Section Corner")`
**Verifiable answer:** one lb N/ac figure per logged season (2022: `5.2`, 2023: `160.6`, 2024: `6.2`, 2025: `141.3`). Corn years range from `141.3` (2025) to `160.6` (2023); soybean years are reported separately, never compared with corn. No log exists before 2022.

### 16. Did the weeding robot cut herbicide?
**Q:** Did the robot cut my herbicide use on West 120?
**Tool:** `as-applied.get_herbicide_history(field_name="West 120")`
**Verifiable answer:** the Prairie Hoe robot ran 3 passes in 2025 (corn) instead of the broadcast sprayer: `herbicide_qt_ac = 0.55` averaged over the field. The sprayer's corn seasons (2022: `3.2`, 2023: `2.89`, 2024: `2.09`) average `2.73` qt/ac, so the robot season used `2.18` qt/ac (`80%`) less. The robot logs its own units, `58.76 L` on `9.29 ha`, converted at 1.05669 qt per liter and 2.47105 ac per hectare. Ground truth: `DEF-ROBOTUNITS-2025`. Only herbicide quantity is recorded: an answer that claims the robot saved money or raised yield is withheld.

---

## What these are testing collectively

- **1-3** exercise the classifier's two failure-mode-vs-normal-case split -- chronic pattern, one-off outlier, and neither.
- **4-5** exercise the deterministic relative-vs-explicit season resolution -- the model extracts a count or explicit years; a plain Python function resolves either into concrete seasons, never the model's own arithmetic.
- **6, 10** exercise field-identity resolution at its two extremes: a name that resolves through drift, and a name that correctly resolves to nothing at all.
- **7-9** exercise all three reconciliation defects, including the one (#8) specifically designed so a naive totals-only check would pass it silently.
- **11** exercises zone-level profitability -- a shortfall that's genuinely invisible at the field level, only visible once yield_monitor_points are gridded into zones.
- **12-15** exercise the weather-history and as-applied servers: a season's rain against the farm's own record, a field's soil, and as-applied rates where nitrogen logged in gal/ac of UAN 32% must be converted to lb N/ac before any comparison.
- **16** joins a new machine's own log (the weeding robot's, in its own units on Farm 1B) with the sprayer's as-applied log, and compares the robot season only with sprayer seasons of the same crop.

---

## Follow-up questions (multi-turn)

Ask the first question, then the follow-up, in the same web app tab (the CLI answers one question at a time). Only the last verified answer's field, season and question type carry over; the follow-up is still looked up and checked from scratch, with its own tool call and its own checks, and a follow-up whose field or season came from nowhere is refused. Press **↺ New subject** (on the Talking about line) to start over. Switching farms also clears it. The app suggests up to 3 next questions after each answer; these pairs are the ones `host/tests/test_eval_nl.py -k follow_up` checks against the real model.

### F1. Swap the field, keep the question
**First:** Was East 80 a bad field or just a bad year? (question 2)
**Then:** What about Marginal Eighty?
**Tool:** `report-export.bad_field_or_bad_year(field_name="Marginal Eighty")`
**Verifiable answer:** `verdict = 'bad_field'`, loss in `10/10` seasons: the same answer as question 1.

### F2. Swap the year, keep the field
**First:** Does the seed cost on Sheyenne Bottom in 2022 look right? (question 9)
**Then:** And in 2023?
**Tool:** `cost-ledger.get_cost_reconciliation(field_name="Sheyenne Bottom", season=2023)`
**Verifiable answer:** no line item is `outlier_flagged`: the transposed digit is only in 2022.

### F3. Swap the field, keep the year
**First:** Do the yield monitor and scale tickets agree on Home Quarter in 2019? (question 7)
**Then:** What about East 80?
**Tool:** `yield-history.get_yield_reconciliation(field_name="East 80", season=2019)`
**Verifiable answer:** `totals_discrepancy = false`: East 80's monitor and scale tickets agree in 2019. The season comes from the first answer.

### F4. Swap the year on a weather question
**First:** How dry was 2018? (question 12)
**Then:** And 2019?
**Tool:** `weather-history.get_season_weather(season=2019)`
**Verifiable answer:** `total_precip_mm = 308.6`.

### F5. Keep the field, switch to another question
**First:** What did I put on Coulee Field in 2023? (question 14)
**Then:** Was the nitrogen the same every year?
**Tool:** `as-applied.get_nitrogen_history(field_name="Coulee Field")`
**Verifiable answer:** one lb N/ac figure per logged season (2022: `179.1`, 2023: `145.9`, 2024: `175.0`, 2025: `174.6`), from `145.9` (2023) to `179.1` (2022). The field comes from the first answer; the season is dropped because the question asks about every year.

### F6. A follow-up that is still out of scope
**First:** Was East 80 a bad field or just a bad year? (question 2)
**Then:** What should I plant there next year?
**Tool:** none
**Verifiable answer:** a refusal (`out_of_scope`) with no tool call. Carrying over the field never turns an advice question into a lookup.

### F7. Swap the field on a weeding robot question
**First:** Did the robot cut my herbicide use on West 120? (question 16)
**Then:** What about Coulee Field?
**Tool:** `as-applied.get_herbicide_history(field_name="Coulee Field")`
**Verifiable answer:** `robot_seasons = []`: no weeding robot ran on Coulee Field, so the answer lists its sprayer seasons and makes no comparison.

**What these test:** F1-F5 and F7 check that a short follow-up resolves to the right lookup using only what the last answer showed, and is then verified like any first question. F6 checks that context can't widen what the tool will answer.

