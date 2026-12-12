from __future__ import annotations

import math
from typing import Dict

from .furnace_pde import clip_val
from .schemas import RingFurnaceOperatingInput, UpstreamGreenAnodeFullState


def compute_baking_mechanics_and_quality(
    up: UpstreamGreenAnodeFullState,
    op: RingFurnaceOperatingInput,
    pde: Dict[str, object],
) -> Dict[str, float]:
    ebt = float(pde["EBT_C"])
    f_p = up.total_pitch_wt_pct / 100.0
    cv0 = up.coking_value_lab_pct / 100.0

    d_cv_sec = 0.0045 * (10.5 - float(pde["eff_devol_ramp"])) + 0.012 * clip_val(
        (float(pde["max_tar_P"]) - 120.0) / 80.0, 0.0, 1.5
    )
    cv_eff = clip_val(cv0 + d_cv_sec, 0.45, 0.72)

    cover_def = float(pde["cover_deficit"])
    air_burn_frac = (
        0.0022
        + 0.00035 * max(0.0, op.air_leakage_pct - 12.0) * (2.2 if op.pit_layer_position == "top" else 0.7)
        + (0.010 * cover_def if op.pit_layer_position == "top" else 0.0)
    )
    pitch_vol_loss_frac = f_p * (1.0 - cv_eff)
    under_calc_vm_loss = 0.004 * (up.under_calcined_coke_pct / 100.0)
    dry_mass_loss_frac = pitch_vol_loss_frac + air_burn_frac + under_calc_vm_loss

    I_steam = max(0.0, (float(pde["max_steam_P"]) - 150.0) / 110.0)
    I_tar = max(0.0, (float(pde["max_tar_P"]) - 165.0) / 90.0) + max(0.0, (float(pde["max_dT_devol"]) - 68.0) / 55.0)
    I_shrink = (
        0.95 * up.shrink_conflict_idx
        + 0.016 * up.under_calcined_coke_pct
        + 0.65 * max(0.0, up.lamination_stress_ratio - 0.35)
        + 0.35 * max(0.0, up.quench_shock_idx - 0.85)
    )
    I_unload = max(0.0, (float(pde["T_unload_core"]) - 220.0) / 120.0)
    crack_idx = I_steam + I_tar + I_shrink + I_unload

    dv_coke = 0.0235 * clip_val((ebt - 940.0) / 210.0, 0.25, 1.18) + 0.0055 * (up.under_calcined_coke_pct / 25.0)
    dv_bloat = (
        0.0075 * max(0.0, up.pitch_excess_wt_pct)
        + 0.011 * max(0.0, (float(pde["max_tar_P"]) - 160.0) / 80.0)
        + 0.008 * min(crack_idx, 2.0)
    )
    vol_shrink = clip_val(dv_coke - dv_bloat, -0.035, 0.042)

    babd = up.gabd_dry_g_cm3 * (1.0 - dry_mass_loss_frac) / (1.0 - vol_shrink)

    Lc_binder = 1.45 + 1.18 / (1.0 + math.exp(-(ebt - 1085.0) / 50.0))
    rd_binder = 1.85 + 0.17 / (1.0 + math.exp(-(ebt - 1075.0) / 50.0))
    w_binder = (f_p * cv_eff) / (1.0 - dry_mass_loss_frac)
    baked_rd = (1.0 - w_binder) * max(up.rho_true_agg_g_cm3, 2.01 + 0.045 * clip_val((ebt - 1050.0) / 180.0, 0.0, 1.0)) + w_binder * rd_binder
    baked_por_pct = 100.0 * max(0.05, 1.0 - babd / baked_rd)

    perm_nPm = clip_val(
        0.95 * ((baked_por_pct / 24.5) ** 3.2) * (1.0 + 0.95 * crack_idx + 0.06 * up.white_spot_pct),
        0.35,
        15.0,
    )

    res_uohm = clip_val(
        53.2
        * ((1.545 / babd) ** 2.4)
        * (1.0 + 0.24 * max(0.0, (1145.0 - ebt) / 100.0) - 0.06 * max(0.0, (ebt - 1145.0) / 100.0))
        * ((90.0 / max(up.bond_anchor_pct, 30.0)) ** 0.32)
        * (1.0 + 0.22 * crack_idx),
        41.0,
        125.0,
    )

    comp_MPa = clip_val(
        44.5
        * ((babd / 1.545) ** 3.4)
        * ((up.bond_anchor_pct / 90.0) ** 0.55)
        * (1.0 - 0.22 * min(crack_idx, 2.2))
        * (0.80 + 0.20 * clip_val((ebt - 980.0) / 165.0, 0.0, 1.15)),
        14.0,
        65.0,
    )
    flex_MPa = 0.235 * comp_MPa * (1.0 - 0.10 * min(crack_idx, 1.8))

    dLc_gap = max(0.0, up.Lc_agg_nm - Lc_binder)
    na_eff = 0.45 * up.Na_blend_ppm + 0.55 * up.Na_matrix_ppm + 0.35 * up.skin_salt_ppm
    co2_loss = clip_val(
        6.2
        * (1.0 + 0.0028 * max(0.0, na_eff - 130.0) + 0.0010 * max(0.0, up.Ca_blend_ppm - 130.0))
        * (1.0 + 0.75 * max(0.0, dLc_gap - 0.25))
        * ((baked_por_pct / 24.5) ** 1.25),
        2.5,
        34.0,
    )
    co2_dust = clip_val(
        co2_loss * (0.18 + 0.45 * max(0.0, dLc_gap - 0.22) + 0.0007 * max(0.0, up.Na_matrix_ppm - 150.0)),
        0.4,
        16.0,
    )
    co2_res = 100.0 - co2_loss - co2_dust

    air_loss = clip_val(
        9.5
        * (1.0 + 0.0030 * max(0.0, up.V_blend_ppm - 180.0) + 0.0015 * max(0.0, up.Ni_blend_ppm - 110.0) + 0.0008 * max(0.0, up.Fe_blend_ppm - 320.0))
        * (1.0 + 0.90 * max(0.0, (1140.0 - ebt) / 100.0))
        * ((baked_por_pct / 24.5) ** 1.35),
        3.5,
        42.0,
    )
    air_dust = clip_val(air_loss * (0.14 + 0.32 * max(0.0, dLc_gap - 0.25)), 0.3, 12.0)
    air_res = 100.0 - air_loss - air_dust

    return {
        "cv_eff": cv_eff,
        "pitch_vol_loss_frac": pitch_vol_loss_frac,
        "dry_mass_loss_frac": dry_mass_loss_frac,
        "vol_shrink": vol_shrink,
        "babd": babd,
        "baked_rd": baked_rd,
        "baked_por_pct": baked_por_pct,
        "perm_nPm": perm_nPm,
        "res_uohm": res_uohm,
        "comp_MPa": comp_MPa,
        "flex_MPa": flex_MPa,
        "co2_res": co2_res,
        "co2_dust": co2_dust,
        "air_res": air_res,
        "air_dust": air_dust,
        "crack_idx": crack_idx,
    }
