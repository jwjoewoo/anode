from __future__ import annotations

import math
from typing import List, Optional
import numpy as np

from .enrichment import blaine_ssa, clip_val, compute_dust_properties_and_enrichment
from .psd_kernels import (
    build_rr_anchored_psd,
    build_shared_28_grid,
    generate_dust_psds,
    passing_fraction,
    quantile_diameter,
)
from .schemas import (
    BaghouseDustOutput,
    BaghouseStreamsInput,
    CombinedMatrixState,
    DosingAndBlendingInput,
    UpstreamFinesBaseInput,
)


def _compute_combined_state(
    r_bh: float,
    f_tot: float,
    e: np.ndarray,
    d: np.ndarray,
    w_mill: np.ndarray,
    w_dust: np.ndarray,
    ssa_mill: float,
    ssa_dust: float,
    psi_mill: float,
    psi_dust: float,
    base: UpstreamFinesBaseInput,
    na_dust: float,
    ash_dust: float,
) -> CombinedMatrixState:
    eta_bh = clip_val(r_bh / max(f_tot, 1e-6), 0.0, 1.0)
    w_comb = (1.0 - eta_bh) * w_mill + eta_bh * w_dust
    w_comb /= np.sum(w_comb)

    ssa_comb = (1.0 - eta_bh) * ssa_mill + eta_bh * ssa_dust
    psi_comb = (1.0 - eta_bh) * psi_mill + eta_bh * psi_dust

    d25 = quantile_diameter(w_comb, e, 0.25)
    d75 = quantile_diameter(w_comb, e, 0.75)
    n_rr = (math.log(-math.log(0.25)) - math.log(-math.log(0.75))) / max(
        math.log(d75 / max(d25, 1e-6)), 1e-6
    )
    eps_pack = clip_val(0.375 + 0.075 * (n_rr - 0.92) + 0.24 * (0.78 - psi_comb), 0.28, 0.58)
    pitch_shift = (f_tot / 28.0) * (
        0.55 * ((ssa_comb - 3850.0) / 1000.0) + 4.5 * (eps_pack - 0.375)
    )

    na_mat = (1.0 - eta_bh) * base.Na_coke_ppm + eta_bh * na_dust
    ash_mat = (1.0 - eta_bh) * base.Ash_coke_wt_pct + eta_bh * ash_dust

    return CombinedMatrixState(
        r_recipe_pct=round(r_bh, 3),
        minus_75um_pct=round(100.0 * passing_fraction(w_comb, e, 75.0), 2),
        minus_10um_pct=round(100.0 * passing_fraction(w_comb, e, 10.0), 2),
        blaine_ssa_cm2_g=round(ssa_comb, 1),
        pitch_shift_wt_pct=round(pitch_shift, 3),
        Na_matrix_ppm=round(na_mat, 1),
        Ash_matrix_wt_pct=round(ash_mat, 4),
        combined_psd_mass_frac=[float(v) for v in w_comb],
    )


def simulate_baghouse_dust(
    base: Optional[UpstreamFinesBaseInput] = None,
    streams: Optional[BaghouseStreamsInput] = None,
    dosing: Optional[DosingAndBlendingInput] = None,
) -> BaghouseDustOutput:
    base = base or UpstreamFinesBaseInput()
    streams = streams or BaghouseStreamsInput()
    dosing = dosing or DosingAndBlendingInput()

    e, d = build_shared_28_grid()
    if base.mill_psd_mass_frac is not None:
        w_mill = np.array(base.mill_psd_mass_frac, dtype=float)
        w_mill = np.maximum(w_mill, 0.0)
        w_mill /= np.sum(w_mill)
    else:
        w_mill = build_rr_anchored_psd(e, 0.65, base.mill_rr_n)

    psd_info = generate_dust_psds(base, streams, e, d, w_mill)
    w_dust: np.ndarray = psd_info["w_dust"]

    props = compute_dust_properties_and_enrichment(base, streams, e, d, psd_info)
    ssa_mill = blaine_ssa(w_mill, d, base.mill_sphericity, base.rho_true_g_cm3)

    d10 = quantile_diameter(w_dust, e, 0.10)
    d50 = props["d50"]
    d90 = quantile_diameter(w_dust, e, 0.90)
    p75 = 100.0 * passing_fraction(w_dust, e, 75.0)
    p45 = 100.0 * passing_fraction(w_dust, e, 45.0)
    p10 = 100.0 * passing_fraction(w_dust, e, 10.0)
    p5 = 100.0 * passing_fraction(w_dust, e, 5.0)

    xi_coh = clip_val((props["hr"] - 1.25) / 0.30, 0.20, 1.80)
    f_tot = dosing.recipe_total_fines_wt_pct
    r_nom = dosing.recipe_baghouse_nom_wt_pct

    if dosing.dosing_mode == "loss_in_weight_feeder":
        r_min = r_nom * max(0.82, 1.0 - 0.10 * xi_coh)
        r_max = r_nom * (1.0 + 0.10 * xi_coh)
    elif dosing.dosing_mode == "rotary_valve_silo":
        r_min = r_nom * max(0.05, 0.35 - 0.25 * (xi_coh - 1.0))
        r_max = min(0.65 * f_tot, r_nom * (1.85 + 0.85 * xi_coh))
    else:
        r_min = 0.0
        r_max = min(0.80 * f_tot, r_nom * (2.60 + 1.10 * xi_coh))

    blend_nom = _compute_combined_state(
        r_nom, f_tot, e, d, w_mill, w_dust, ssa_mill, props["ssa_dust"],
        base.mill_sphericity, props["psi_dust"], base, props["na_dust"], props["ash_dust"],
    )
    blend_trough = _compute_combined_state(
        r_min, f_tot, e, d, w_mill, w_dust, ssa_mill, props["ssa_dust"],
        base.mill_sphericity, props["psi_dust"], base, props["na_dust"], props["ash_dust"],
    )
    blend_spike = _compute_combined_state(
        r_max, f_tot, e, d, w_mill, w_dust, ssa_mill, props["ssa_dust"],
        base.mill_sphericity, props["psi_dust"], base, props["na_dust"], props["ash_dust"],
    )

    pitch_swing = blend_spike.pitch_shift_wt_pct - blend_trough.pitch_shift_wt_pct

    risk_flags: List[str] = []
    if pitch_swing > 0.50:
        risk_flags.append("SEVERE_FLUSHING_PITCH_SHOCK")
    if props["na_dust"] > 300.0 or blend_spike.Na_matrix_ppm > base.Na_coke_ppm + 40.0:
        risk_flags.append("BUTT_SODIUM_MATRIX_POISONING")
    if props["tau_agg_crit"] > 3.0:
        risk_flags.append("DRY_AGGLOMERATE_WHITE_SPOT_RISK")
    if p75 < 92.0 or d90 > 75.0:
        risk_flags.append("PRE_SEPARATOR_COARSE_LEAK")
    if streams.bag_tear_loss_frac >= 0.02:
        risk_flags.append("BAG_FILTER_TEAR_LOSS")

    return BaghouseDustOutput(
        D10_um=round(d10, 2),
        D50_um=round(d50, 2),
        D90_um=round(d90, 2),
        minus_75um_pct=round(p75, 2),
        minus_45um_pct=round(p45, 2),
        minus_10um_pct=round(p10, 2),
        minus_5um_pct=round(p5, 2),
        dust_psd_bins_um=[round(float(v), 4) for v in d],
        dust_psd_mass_frac=[float(v) for v in w_dust],
        sphericity_dust=round(props["psi_dust"], 4),
        blaine_ssa_dust_cm2_g=round(props["ssa_dust"], 1),
        hausner_ratio=round(props["hr"], 3),
        rho_loose_g_cm3=round(props["rho_loose"], 4),
        rho_tapped_g_cm3=round(props["rho_tapped"], 4),
        agglomerate_yield_stress_kPa=round(props["tau_agg_crit"], 3),
        Ash_dust_wt_pct=round(props["ash_dust"], 4),
        S_dust_wt_pct=round(props["s_dust"], 4),
        Na_dust_ppm=round(props["na_dust"], 1),
        Fe_dust_ppm=round(props["fe_dust"], 1),
        V_dust_ppm=round(props["v_dust"], 1),
        total_dust_generation_kg_h=round(float(psd_info["m_tot"]), 2),
        blend_nominal=blend_nom,
        blend_arching_trough=blend_trough,
        blend_flushing_spike=blend_spike,
        pitch_demand_swing_wt_pct=round(pitch_swing, 3),
        risk_flags=risk_flags,
    )
