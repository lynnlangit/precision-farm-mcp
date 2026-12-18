"""All tunable ranges live here, as named constants — never as magic numbers
scattered through the generator modules. Override any of them via a --config
JSON file (see cli.py); the CLI's --fields/--seasons flags override num_fields
and num_seasons directly.
"""

from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class SimConfig:
    num_fields: int = 12
    start_season: int = 2016
    num_seasons: int = 10

    field_acres_range: tuple[float, float] = (60.0, 220.0)

    # Yield, bu/ac
    corn_yield_bu_ac_range: tuple[float, float] = (150.0, 200.0)
    soybean_yield_bu_ac_range: tuple[float, float] = (40.0, 55.0)

    # Cash price, $/bu (plausible ND 2016-2025 range)
    corn_price_bu_range: tuple[float, float] = (3.20, 5.80)
    soybean_price_bu_range: tuple[float, float] = (8.00, 14.00)

    # Input cost, $/ac (all-in seed+chem+fert+fuel+misc, excludes rent)
    corn_cost_ac_range: tuple[float, float] = (350.0, 450.0)
    soybean_cost_ac_range: tuple[float, float] = (220.0, 320.0)

    # Cash rent, $/ac/season
    cash_rent_ac_range: tuple[float, float] = (150.0, 250.0)

    # Unit prices, by season (feed cost_ledger unit-price tab)
    n_price_per_lb_range: tuple[float, float] = (0.35, 0.65)
    p_price_per_lb_range: tuple[float, float] = (0.40, 0.70)
    k_price_per_lb_range: tuple[float, float] = (0.30, 0.55)
    seed_price_corn_per_unit_range: tuple[float, float] = (110.0, 150.0)  # $/80k-seed unit
    seed_price_soy_per_unit_range: tuple[float, float] = (28.0, 40.0)  # $/140k-seed unit
    chemical_price_per_ac_range: tuple[float, float] = (35.0, 60.0)
    fuel_price_per_gal_range: tuple[float, float] = (2.20, 4.20)

    # As-applied rates
    n_rate_lb_ac_corn_range: tuple[float, float] = (140.0, 180.0)
    n_rate_lb_ac_soybean_range: tuple[float, float] = (0.0, 20.0)

    # Yield monitor
    yield_point_density_per_acre_range: tuple[float, float] = (2.0, 4.0)
    monitor_moisture_pct_corn_range: tuple[float, float] = (14.0, 24.0)
    monitor_moisture_pct_soybean_range: tuple[float, float] = (10.0, 16.0)

    # Defect knobs
    calibration_error_seasons_count: int = 4
    calibration_error_pct_range: tuple[float, float] = (0.03, 0.07)
    no_monitor_seasons_count: int = 2  # oldest N seasons: scale tickets only
    as_applied_seasons_count: int = 4  # newest N seasons only
    split_season_index: int = 4  # season 5 (0-indexed: index 4)
    merge_season_index: int = 6  # season 7
    rename_season_index: int = 5  # season 6
    rental_lost_last_season_index: int = 3  # present seasons 1-4 (indices 0-3)
    missing_swath_season_index: int = 8  # a GPS-dropout season

    # Weeding robot (Prairie Hoe): one corn field, one season, replaces that
    # field's broadcast herbicide pass with camera-guided passes that pull
    # most weeds with a blade and spot-spray the rest. Field and season are
    # fixed (see robot_weeding.py); these are the quantities.
    robot_season_index: int = 9  # the newest season (inside the as-applied window)
    robot_passes: int = 3
    robot_weeds_per_acre_first_pass_range: tuple[float, float] = (250.0, 600.0)
    robot_weed_decline_range: tuple[float, float] = (0.35, 0.6)  # next pass finds this share
    robot_blade_share_range: tuple[float, float] = (0.75, 0.9)  # weeds pulled, not sprayed
    robot_sprayed_fraction_range: tuple[float, float] = (0.03, 0.08)  # acres sprayed per pass
    robot_spray_rate_qt_ac_range: tuple[float, float] = (2.0, 3.0)  # on the sprayed spots

    # Weather / soil / causal-yield stress
    soil_awc_in_range: tuple[float, float] = (4.0, 9.0)  # available water capacity, inches
    crop_water_need_mm: float = 450.0  # season-long precip need, both crops (simplification)
    awc_reference_in: float = 6.5  # AWC at which soil buffering halves the water deficit
    heat_stress_threshold_c: float = 32.0
    heat_stress_k: float = 0.015  # stress added per day above the heat threshold
    stress_yield_k: float = 0.004  # yield-multiplier loss per unit of combined stress
    min_yield_multiplier: float = 0.5  # stress can never take yield below this fraction
    # (stress_yield_k/min_yield_multiplier tuned so ordinary season-to-season
    # weather variance stays a real but modest effect -- gentle enough that it
    # doesn't spuriously trigger the MAD-outlier rule on its own; verified
    # empirically against seed=42, not assumed. DEF-WEATHERSHORTFALL's forced
    # drought is what should read as a genuinely severe, attributable event.)
    weathershortfall_drought_factor: float = 0.35  # DEF-WEATHERSHORTFALL precip scale-down
    mgmtshortfall_multiplier: float = 0.65  # DEF-MGMTSHORTFALL override, applied post-weather
    weathershortfall_season_index: int = 2  # season for the forced drought
    mgmtshortfall_season_index: int = 7  # a different season, normal weather, forced management

    # Zone-level profitability
    badzone_season_index: int = 8  # must fall within the newest as_applied_seasons_count window
    badzone_zone_index: int = 0  # which of the 2x2 grid zones (see core.zone_profitability)
    badzone_weight_factor: float = 0.15  # yield-monitor point weight multiplier inside the zone

    # Boundary CRS mix: season indices (0-based) whose GeoJSON is EPSG:26914
    # (NAD83 / UTM zone 14N) instead of the default EPSG:4326.
    utm_crs_season_indices: tuple[int, ...] = (1, 3, 4, 7)

    # Farm location (approximate eastern North Dakota corn/soybean country)
    base_lat: float = 47.35
    base_lon: float = -97.85
    utm_central_meridian: float = -99.0  # EPSG:26914 zone 14N

    random_seed: int = 42

    # Farm 1A in the grower web app: the same farm with clean record keeping.
    # Turns off every record-keeping defect (misspelled names, a mistyped
    # seed cost, monitor calibration and GPS dropouts, unit and spreadsheet
    # mess, the injected note, the no-monitor seasons) and keeps the farm's
    # real history: weather, the management shortfall, the weak zone, and
    # the rename/split/merge/lost-lease events. Every RNG stream is keyed by
    # name, so all other numbers match the default (messy) farm exactly.
    clean_records: bool = False

    # ---- Farm profile -------------------------------------------------
    # Everything below defaults to Farm 1 (Farm 1A / Farm 1B in the web
    # app). Farm 2, Johnson Farm, is a different farm built from the same
    # machinery: see profiles.py. None / empty means "Farm 1's".
    farm_key: str = "farm1"
    farm_name: str = ""  # shown in the data README; "" = Farm 1A / Farm 1B
    # Fixed roster (field_id, name, role). None = Farm 1's roster in
    # field_identity.py. A custom roster skips the 10-field minimum: it
    # only hosts the roles it lists.
    roster: tuple[tuple[str, str, str], ...] | None = None
    # Acreage pinned for some fields (a "Half" is about a half section),
    # applied after the random draws so no other draw moves.
    fixed_acres: tuple[tuple[str, float], ...] = ()
    # Crops in rotation order. A field's crop in a season is
    # rotation[(season_index + rotation_phase) % len(rotation)].
    crop_rotation: tuple[str, ...] = ("corn", "soybean")
    badzone_field_id: str = "root_12"
    has_robot: bool = True
    has_mgmtshortfall: bool = True
    precip_scale: float = 1.0  # < 1 for a drier place than Farm 1
    grid_spacing_m: float = 1400.0  # distance between field centres on the map

    # Small grains (Farm 2). Yield in bu/ac, price in $/bu, cost in $/ac.
    wheat_yield_bu_ac_range: tuple[float, float] = (42.0, 65.0)
    canola_yield_bu_ac_range: tuple[float, float] = (32.0, 50.0)
    wheat_price_bu_range: tuple[float, float] = (5.00, 9.00)
    canola_price_bu_range: tuple[float, float] = (8.50, 15.00)
    wheat_cost_ac_range: tuple[float, float] = (200.0, 270.0)
    canola_cost_ac_range: tuple[float, float] = (240.0, 320.0)
    n_rate_lb_ac_wheat_range: tuple[float, float] = (90.0, 140.0)
    n_rate_lb_ac_canola_range: tuple[float, float] = (100.0, 140.0)
    seed_price_wheat_per_unit_range: tuple[float, float] = (12.0, 20.0)  # $/bu of seed (850k seeds)
    seed_price_canola_per_unit_range: tuple[float, float] = (10.0, 14.0)  # $/lb of seed (100k seeds)
    monitor_moisture_pct_wheat_range: tuple[float, float] = (11.0, 16.0)
    monitor_moisture_pct_canola_range: tuple[float, float] = (7.0, 12.0)

    def crop_range(self, crop: str, what: str) -> tuple[float, float]:
        """config.<crop>_<what>_range, e.g. crop_range("wheat", "yield")."""
        prefix = {"soybean": "soy" if what == "seed_price" else "soybean"}.get(crop, crop)
        names = {
            "yield": f"{prefix}_yield_bu_ac_range",
            "price": f"{prefix}_price_bu_range",
            "cost": f"{prefix}_cost_ac_range",
            "n_rate": f"n_rate_lb_ac_{crop}_range",
            "seed_price": f"seed_price_{prefix}_per_unit_range",
            "moisture": f"monitor_moisture_pct_{crop}_range",
        }
        return getattr(self, names[what])

    def with_overrides(self, **overrides: object) -> "SimConfig":
        return dataclasses.replace(self, **overrides)

    @property
    def seasons(self) -> list[int]:
        return list(range(self.start_season, self.start_season + self.num_seasons))
