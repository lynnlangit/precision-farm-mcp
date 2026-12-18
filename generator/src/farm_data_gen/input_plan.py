"""Shared input-rate and unit-price plan, used by both as_applied.py (to
render the actual application log) and cost_ledger.py (to derive seed and
fertilizer $/ac for the seasons where as-applied data exists too).

Without this, the ledger's seed/fertilizer costs and the as-applied rate x
unit price estimate would be drawn from entirely independent RNG streams --
two "independent paths to the same figure" that would never actually agree,
even with zero defects. That would drown out the one deliberately injected
outlier (the transposed digit) in a sea of meaningless noise. Tying them to
one shared rate plan (plus a small bookkeeping-noise factor) makes the
non-defect case genuinely reconcile, the way the yield-monitor/scale-ticket
pair already does.
"""

from __future__ import annotations

import dataclasses

from . import rng as rng_mod
from .config import SimConfig
from .field_identity import CANOLA, CORN, SOYBEAN, WHEAT

SEED_RATE_CORN_KSEEDS_AC_RANGE = (32.0, 36.0)
SEED_RATE_SOYBEAN_KSEEDS_AC_RANGE = (140.0, 160.0)
P_RATE_LB_AC_RANGE = (30.0, 70.0)
K_RATE_LB_AC_RANGE = (20.0, 60.0)

SEEDS_PER_UNIT_CORN = 80_000
SEEDS_PER_UNIT_SOYBEAN = 140_000
# Farm 2's small grains. Seeding rates are in thousand seeds per acre like
# corn and soybeans (about 1.25 million wheat seeds, 5 lb of canola).
SEED_RATE_WHEAT_KSEEDS_AC_RANGE = (1_100.0, 1_400.0)
SEED_RATE_CANOLA_KSEEDS_AC_RANGE = (450.0, 600.0)
SEEDS_PER_UNIT_WHEAT = 850_000  # one bushel of seed wheat
SEEDS_PER_UNIT_CANOLA = 100_000  # one pound of canola seed

SEED_RATE_KSEEDS_AC_RANGE = {
    CORN: SEED_RATE_CORN_KSEEDS_AC_RANGE,
    SOYBEAN: SEED_RATE_SOYBEAN_KSEEDS_AC_RANGE,
    WHEAT: SEED_RATE_WHEAT_KSEEDS_AC_RANGE,
    CANOLA: SEED_RATE_CANOLA_KSEEDS_AC_RANGE,
}
SEEDS_PER_UNIT = {
    CORN: SEEDS_PER_UNIT_CORN,
    SOYBEAN: SEEDS_PER_UNIT_SOYBEAN,
    WHEAT: SEEDS_PER_UNIT_WHEAT,
    CANOLA: SEEDS_PER_UNIT_CANOLA,
}

BOOKKEEPING_NOISE_RANGE = (0.95, 1.05)


@dataclasses.dataclass(frozen=True)
class InputRatePlan:
    seed_rate_kseeds_ac: float
    n_rate_lb_ac: float
    p_rate_lb_ac: float
    k_rate_lb_ac: float


@dataclasses.dataclass(frozen=True)
class UnitPrices:
    seed_corn_price_per_unit: float
    seed_soybean_price_per_unit: float
    n_price_per_lb: float
    p_price_per_lb: float
    k_price_per_lb: float
    chemical_price_per_ac: float
    fuel_price_per_gal: float
    # Only on a farm that grows them (Farm 2); None on Farm 1.
    seed_wheat_price_per_unit: float | None = None
    seed_canola_price_per_unit: float | None = None

    def seed_price(self, crop: str) -> float:
        price = getattr(self, f"seed_{crop}_price_per_unit")
        if price is None:
            raise ValueError(f"no seed price for {crop} on this farm")
        return price


def compute_input_rate_plan(
    config: SimConfig, field_id: str, season: int, crop: str
) -> InputRatePlan:
    r = rng_mod.derive_rng(config.random_seed, field_id, "input_rate_plan", season)
    seed_lo, seed_hi = SEED_RATE_KSEEDS_AC_RANGE[crop]
    n_lo, n_hi = config.crop_range(crop, "n_rate")
    return InputRatePlan(
        seed_rate_kseeds_ac=float(r.uniform(seed_lo, seed_hi)),
        n_rate_lb_ac=float(r.uniform(n_lo, n_hi)),
        p_rate_lb_ac=float(r.uniform(*P_RATE_LB_AC_RANGE)),
        k_rate_lb_ac=float(r.uniform(*K_RATE_LB_AC_RANGE)),
    )


def compute_unit_prices(config: SimConfig, season: int) -> UnitPrices:
    r = rng_mod.derive_rng(config.random_seed, "unit_price", season)
    prices = UnitPrices(
        seed_corn_price_per_unit=float(r.uniform(*config.seed_price_corn_per_unit_range)),
        seed_soybean_price_per_unit=float(r.uniform(*config.seed_price_soy_per_unit_range)),
        n_price_per_lb=float(r.uniform(*config.n_price_per_lb_range)),
        p_price_per_lb=float(r.uniform(*config.p_price_per_lb_range)),
        k_price_per_lb=float(r.uniform(*config.k_price_per_lb_range)),
        chemical_price_per_ac=float(r.uniform(*config.chemical_price_per_ac_range)),
        fuel_price_per_gal=float(r.uniform(*config.fuel_price_per_gal_range)),
    )
    # Drawn after Farm 1's seven, and only where the farm grows them, so
    # Farm 1's prices never move.
    extra = {
        f"seed_{crop}_price_per_unit": float(r.uniform(*config.crop_range(crop, "seed_price")))
        for crop in (WHEAT, CANOLA)
        if crop in config.crop_rotation
    }
    return dataclasses.replace(prices, **extra) if extra else prices


def seed_cost_per_ac(plan: InputRatePlan, prices: UnitPrices, crop: str) -> float:
    seeds_per_unit, price = SEEDS_PER_UNIT[crop], prices.seed_price(crop)
    return (plan.seed_rate_kseeds_ac * 1000 / seeds_per_unit) * price


def fertilizer_cost_per_ac(plan: InputRatePlan, prices: UnitPrices) -> float:
    return (
        plan.n_rate_lb_ac * prices.n_price_per_lb
        + plan.p_rate_lb_ac * prices.p_price_per_lb
        + plan.k_rate_lb_ac * prices.k_price_per_lb
    )
