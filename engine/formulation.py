"""Dry aggregate granulometry, Andreasen packing model, and binder pitch demand."""

import math
import numpy as np


SIEVE_SIZES_MM = [0.045, 0.075, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 12.0]


def _frac_passing_within_bracket(d, d_low, d_high):
    """Log-uniform cumulative passing fraction within [d_low, d_high]."""
    if d <= d_low:
        return 0.0
    if d >= d_high:
        return 1.0
    return (math.log(d) - math.log(d_low)) / (math.log(d_high) - math.log(d_low))


def compute_formulation(config, materials_info):
    """Evaluate particle size distribution, Andreasen deviation, and optimal pitch ratio."""
    form = config["formulation"]
    raw_coarse = max(0.0, float(form.get("coarse_4_12_pct", 24.0)))
    raw_medium = max(0.0, float(form.get("medium_1_4_pct", 26.0)))
    raw_fine = max(0.0, float(form.get("fine_0075_1_pct", 22.0)))
    raw_dust = max(0.0, float(form.get("dust_lt_0075_pct", 28.0)))

    raw_sum = raw_coarse + raw_medium + raw_fine + raw_dust
    if raw_sum <= 1e-6:
        coarse, medium, fine, dust = 24.0, 26.0, 22.0, 28.0
        raw_sum = 100.0
    else:
        scale = 100.0 / raw_sum
        coarse = raw_coarse * scale
        medium = raw_medium * scale
        fine = raw_fine * scale
        dust = raw_dust * scale

    q = max(0.18, min(0.45, float(form.get("andreasen_q", 0.27))))
    d_max = 12.0

    # Construct actual cumulative passing curve at SIEVE_SIZES_MM
    actual_passing = []
    ideal_passing = []
    for d in SIEVE_SIZES_MM:
        if d <= 0.045:
            p_dust = 0.62
        elif d <= 0.075:
            p_dust = 0.62 + 0.38 * ((d - 0.045) / (0.075 - 0.045))
        else:
            p_dust = 1.0

        p_fine = _frac_passing_within_bracket(d, 0.075, 1.0)
        p_med = _frac_passing_within_bracket(d, 1.0, 4.0)
        p_coarse = _frac_passing_within_bracket(d, 4.0, 12.0)

        cum_actual = dust * p_dust + fine * p_fine + medium * p_med + coarse * p_coarse
        cum_ideal = 100.0 * ((d / d_max) ** q)
        actual_passing.append(round(cum_actual, 2))
        ideal_passing.append(round(cum_ideal, 2))

    diffs = np.array(actual_passing) - np.array(ideal_passing)
    psd_rmse_pct = float(np.sqrt(np.mean(diffs ** 2)))

    # Relative specific surface area index (normalized ~1.0 at standard 28% dust, 22% fine)
    # Dust (<0.075 mm) dominates surface area by ~10x over fine and ~40x over medium
    surface_area_index = (
        0.025 * coarse
        + 0.095 * medium
        + 0.450 * fine
        + 3.120 * dust
    ) / 100.0  # ~ 1.004 at standard recipe

    # Packing efficiency score (0..100), peaks when psd_rmse is low and dust/coarse are balanced
    packing_score = max(35.0, min(99.0, 96.0 - 1.65 * psd_rmse_pct))

    # Optimal binder pitch demand (% of total green paste mass)
    # Driven by:
    # 1) Surface area (more dust -> more pitch needed to wet particles)
    # 2) Packing void deviation (higher RMSE -> more inter-particle voids to fill)
    # 3) Butts ratio (recycled butts are pre-impregnated & denser, slightly reducing pitch need)
    # 4) Pitch QI (higher QI solids act partially as filler, needing slightly higher total pitch)
    # 5) Pitch softening point (higher SP means higher melt viscosity, slightly higher binder demand)
    pitch_props = materials_info["pitch"]
    butts_share = materials_info["dry_aggregate"]["butts_share"]

    p_opt = (
        14.35
        + 2.45 * (surface_area_index - 1.00)
        + 0.045 * max(0.0, psd_rmse_pct - 2.5)
        - 1.60 * (butts_share - 0.20)
        + 0.055 * (pitch_props["qi_pct"] - 7.5)
        + 0.020 * (pitch_props["softening_point_c"] - 112.0)
    )
    p_opt = max(11.5, min(18.5, p_opt))

    p_actual = pitch_props["ratio_pct"]
    pitch_delta = p_actual - p_opt

    # Relative pitch film thickness index (~1.00 at optimal)
    film_thickness_index = (p_actual / max(p_opt, 1.0)) * (1.0 / max(0.65, surface_area_index))

    return {
        "raw_sum_pct": round(raw_sum, 2),
        "normalized": {
            "coarse_4_12_pct": round(coarse, 2),
            "medium_1_4_pct": round(medium, 2),
            "fine_0075_1_pct": round(fine, 2),
            "dust_lt_0075_pct": round(dust, 2),
        },
        "andreasen_q": q,
        "sieve_sizes_mm": SIEVE_SIZES_MM,
        "actual_passing_pct": actual_passing,
        "ideal_passing_pct": ideal_passing,
        "psd_rmse_pct": round(psd_rmse_pct, 2),
        "packing_score": round(packing_score, 1),
        "surface_area_index": round(surface_area_index, 3),
        "optimal_pitch_pct": round(p_opt, 2),
        "actual_pitch_pct": round(p_actual, 2),
        "pitch_delta_pct": round(pitch_delta, 2),
        "film_thickness_index": round(film_thickness_index, 3),
    }
