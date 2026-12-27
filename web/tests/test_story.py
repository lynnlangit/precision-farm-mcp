"""The season story (farm_web.story): one field's seasons in one picture,
with notes written by fixed rules that never name a cause."""

from __future__ import annotations

from farm_web.story import story_available, story_html, story_link_html, story_notes


def _season(season, crop, profit, bu, rain, n=None, logged=None, robot=None):
    return {
        "season": season, "crop": crop, "profit": profit * 100, "profit_per_acre": profit,
        "lost_money": profit < 0, "yield_bu_ac": bu, "rain_in": rain,
        "nitrogen_lb_n_ac": n, "nitrogen_logged": season >= 2022 if logged is None else logged,
        "robot": robot,
    }


EAST_80 = [
    _season(2016, "soybean", 88.25, 54.4, 21.2),
    _season(2017, "corn", 189.57, 178.0, 21.3),
    _season(2018, "soybean", -149.88, 24.2, 6.8),
    _season(2019, "corn", -141.43, 137.6, 12.1),
    _season(2020, "soybean", -390.91, 5.0, 16.9),
    _season(2021, "corn", 294.59, 180.5, 17.4),
    _season(2022, "soybean", 118.42, 40.5, 16.8, 0.1),
    _season(2023, "corn", 48.12, 156.7, 18.7, 160.5),
    _season(2024, "soybean", 46.54, 39.8, 14.9, 3.5),
    _season(2025, "corn", 282.62, 176.3, 24.9, 171.4),
]


def _map(seasons, name="East 80", has_robot=False):
    return {"season": 2025, "fields": [], "selected": {
        "name": name, "season": 2025, "seasons": seasons, "acres": 171.5,
        "nitrogen_logs_start": 2022, "has_robot": has_robot, "yield": None}}


CAUSE_WORDS = ("because", "due to", "caused", "drought", "led to", "so ")


def test_notes_pick_worst_driest_and_best_without_a_cause():
    notes = story_notes(EAST_80)
    assert [n["kind"] for n in notes] == ["worst", "driest", "best"]
    worst, driest, best = notes
    assert worst["title"] == "2020: worst year, \u2212$391/ac"
    assert worst["text"] == "5 bu/ac of soybeans with normal rain. Records don\u2019t say why."
    assert driest["title"] == "2018: driest season"
    assert driest["text"] == "6.8 in of rain on the farm, and a loss of $150/ac."
    assert best["title"] == "Best years: 2021 and 2025" and best["seasons"] == [2021, 2025]
    assert best["text"] == "Both corn: $295 and $283/ac."
    for n in notes:
        assert not any(w in (n["title"] + " " + n["text"]).lower() for w in CAUSE_WORDS)


def test_driest_note_is_dropped_when_it_is_also_the_worst_year():
    seasons = [_season(2016, "corn", 100, 180, 20), _season(2017, "corn", -50, 120, 8),
               _season(2018, "corn", 150, 190, 18)]
    notes = story_notes(seasons)
    assert [n["kind"] for n in notes] == ["worst", "best"]
    assert "less rain than usual (8 in)" in notes[0]["text"]


def test_every_season_making_money_says_so():
    seasons = [_season(2016, "corn", 100, 180, 20), _season(2017, "corn", 40, 150, 19)]
    notes = story_notes(seasons)
    assert notes[0]["title"] == "Made money every season"
    assert notes[0]["text"] == "Lowest: 2017, $40/ac."


def test_robot_season_gets_a_note_and_a_row():
    robot = {"robot": "Prairie Hoe", "passes": 3, "herbicide_qt_ac": 0.55}
    seasons = [_season(2024, "corn", 231.86, 148.6, 14.9, 159.4),
               _season(2025, "corn", 166.66, 161.5, 24.9, 167.4, robot=robot)]
    notes = story_notes(seasons)
    assert notes[-1]["title"] == "2025: weeding robot"
    assert notes[-1]["text"] == "Prairie Hoe, 3 passes, 0.55 qt/ac of herbicide on the whole field."
    html = story_html(_map(seasons, "West 120", has_robot=True))
    assert "Weeding robot" in html and "0.55 qt/ac" in html
    assert "Weeding robot" not in story_html(_map(EAST_80))


def test_page_has_heading_rows_notes_highlight_and_back():
    html = story_html(_map(EAST_80), highlight=2020, farm_name="Farm 1A", key="7")
    assert 'data-key="7"' in html
    assert "East 80: 10 seasons in one picture" in html
    assert "Farm 1A · 172 acres · corn and soybeans in rotation, 2016 to 2025" in html
    for row in ("Crop", "Profit per acre", "Yield", "Rain", "Nitrogen"):
        assert f">{row}</text>" in html
    assert "not logged before 2022" in html
    assert html.count("pf-story-hl") == 1 and "your answer" in html
    assert html.count('class="pf-story-note ') == 3
    assert "Back to the answer" in html
    # no highlight when the answer isn't about one season
    assert "your answer" not in story_html(_map(EAST_80))


def test_link_and_page_only_for_a_field_with_seasons():
    assert story_link_html(_map(EAST_80)) == (
        '<button type="button" class="pf-story-link" title="Every season of this field '
        'in one picture: profit, yield, rain and nitrogen">'
        "&#128202; See East 80\u2019s season story</button>"
    )
    assert story_link_html(None) == "" and story_html(None) == ""
    assert not story_available(_map(EAST_80[:1]))
    assert story_link_html({"season": 2025, "fields": [], "selected": None}) == ""


def test_names_are_escaped():
    html = story_html(_map(EAST_80, name="<b>East</b> 80"))
    assert "<b>East</b>" not in html and "&lt;b&gt;East&lt;/b&gt; 80" in html


def test_farm_2_rotation_reads_in_plain_words():
    from farm_web.story import _crop_summary

    crops = ["wheat", "canola", "soybean", "wheat", "canola", "soybean"]
    assert _crop_summary([{"crop": c} for c in crops]) == (
        "spring wheat, canola and soybeans in rotation"
    )
