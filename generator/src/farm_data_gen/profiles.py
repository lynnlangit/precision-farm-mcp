"""Farm profiles: which farm the generator builds.

- farm1 (default): the farm behind Farm 1A (clean records, --clean) and
  Farm 1B (messy records) in the web app. Eastern North Dakota, corn and
  soybeans, 12 fields, 2016-2025.
- johnson: Farm 2 in the web app, Johnson Farm. A different farm in the
  Mouse River (Souris) country near Minot: spring wheat, canola and
  soybeans, 8 bigger fields, 2018-2025, a 2021 drought, a wet salty
  field (Pothole Half) and a salty strip on Burlington Flats. Its records
  are clean, it has no weeding robot and no split, merge or rename.

Johnson Farm's field ids (jf_01...) differ from Farm 1's (root_01...), and
every random draw is keyed by field id, so none of its numbers repeat
Farm 1's.
"""

from __future__ import annotations

from .config import SimConfig

JOHNSON_ROSTER: tuple[tuple[str, str, str], ...] = (
    ("jf_01", "Souris Bottom", "normal"),
    ("jf_02", "Coteau Hill", "normal"),
    ("jf_03", "Wolf Creek 160", "normal"),
    ("jf_04", "Burlington Flats", "normal"),  # salty strip: DEF-BADZONE-style weak zone
    ("jf_05", "Tree Claim", "normal"),
    ("jf_06", "Pothole Half", "marginal"),  # wet, salty ground: loses money most years
    ("jf_07", "Schoolhouse Half", "normal"),
    ("jf_08", "Section 9 North", "normal"),
)

JOHNSON = dict(
    farm_key="johnson",
    farm_name="Johnson Farm",
    roster=JOHNSON_ROSTER,
    num_fields=len(JOHNSON_ROSTER),
    start_season=2018,
    num_seasons=8,
    field_acres_range=(140.0, 240.0),
    fixed_acres=(("jf_03", 158.6), ("jf_06", 312.4), ("jf_07", 318.9)),
    crop_rotation=("wheat", "canola", "soybean"),
    soybean_yield_bu_ac_range=(28.0, 42.0),
    wheat_cost_ac_range=(180.0, 240.0),
    canola_cost_ac_range=(220.0, 290.0),
    soybean_cost_ac_range=(170.0, 230.0),
    cash_rent_ac_range=(55.0, 85.0),
    base_lat=48.27,
    base_lon=-101.05,
    precip_scale=0.95,
    grid_spacing_m=1650.0,
    weathershortfall_season_index=3,  # 2021, the drought year
    # A harsher drought than Farm 1's, so 2021 is every field's worst year.
    weathershortfall_drought_factor=0.25,
    min_yield_multiplier=0.35,
    badzone_field_id="jf_04",
    badzone_season_index=6,  # 2024, inside the as-applied window (2022-2025)
    has_robot=False,
    has_mgmtshortfall=False,
    clean_records=True,
)

PROFILES: dict[str, dict] = {"farm1": {}, "johnson": JOHNSON}


def config_for(profile: str, **overrides: object) -> SimConfig:
    """The SimConfig for a farm profile, with any further overrides."""
    return SimConfig(**{**PROFILES[profile], **overrides})
