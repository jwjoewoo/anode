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

    # In-situ coking yield = laboratory coking value * tunable in-situ confining factor (default 1.07)
    # plus secondary ramp-rate & confining tar-pressure shift centered around standard operation.
    cv_base = cv0 * op.in_situ_coking_factor
    d_cv_sec = 0.0035 * (9.5 - float(pde["eff_devol_ramp"])) + 0.008 * clip_val(
        (float(pde["max_tar_P"]) - 135.0) / 80.0, 0.0, 1.5
    )
    cv_eff = clip_val(cv_base + d_cv_sec, 0.45, 0.78)

    cover_def = float(pde["cover_deficit"])
    air_burn_frac = (
        0.0022
        + 0.00035 * max(0.0, op.air_leakage_pct - 12.0) * (2.2 if op.pit_layer_position == "top" else 0.7)
        + (0.010 * cover_def if op.pit_layer_position == "top" else 0.0)
    )
    # Four explicit mass-loss terms: (1) pitch pyrolysis, (2) moisture evaporation,
    # (3) aggregate coke residual volatile matter, (4) air oxidation burn-off
    pitch_vol_loss_frac = f_p * (1.0 - cv_eff)
    moist_evap_frac = max(0.0, up.moisture_in_wt_pct / 100.0)
    coke_vm_release_frac = (
        (1.0 - f_p)
        * max(0.0, up.coke_residual_vm_wt_pct / 100.0)
        * clip_val((ebt - 850.0) / 320.0, 0.25, 0.92)
        + 0.004 * (up.under_calcined_coke_pct / 100.0)
    )
    dry_mass_loss_frac = pitch_vol_loss_frac + coke_vm_release_frac + air_burn_frac
    total_wet_mass_loss_frac = (dry_mass_loss_frac + moist_evap_frac) / (1.0 + moist_evap_frac)

    # Rigid baked-carbon thermo-elastic cooling & unloading stress (only in solid carbonized state;
    # green preheating above Tg relaxes viscously before pitch coking lock-in)
    L_m = max(up.anode_length_mm / 1000.0, 0.2)
    W_m = max(up.anode_width_mm / 1000.0, 0.2)
    H_m = max(up.anode_thickness_mm / 1000.0, 0.2)
    R_min = 0.5 * min(L_m, W_m, H_m)
    c_geom_b = 1.0 / (1.0 + 0.42 * (R_min / L_m + R_min / W_m + R_min / H_m))
    nu_b = 0.18

    def _eb_alpha_st(T_C: float, por_est: float = 0.245):
        uT = clip_val(T_C / 1000.0, 0.0, 1.25)
        E_MPa = 20500.0 * ((1.0 - por_est) ** 2.1) * (1.0 + 0.08 * uT)
        alpha_K = (3.75 + 0.85 * uT) * 1e-6
        sigma_t_MPa = 5.6 * ((1.0 - por_est) / 0.755) ** 2.4 * ((up.bond_anchor_pct / 90.0) ** 0.45) * (1.0 + 0.10 * uT)
        return E_MPa, alpha_K, max(sigma_t_MPa, 1.5)

    por_est_0 = clip_val(1.0 - (up.gabd_dry_g_cm3 * (1.0 - dry_mass_loss_frac) / 2.05), 0.12, 0.45)
    T_pit_cool = float(pde.get("T_at_max_cool_dT", 350.0))
    dT_pit_cool = float(pde.get("max_cool_dT_rigid", 0.0))
    E_pc, a_pc, st_pc = _eb_alpha_st(T_pit_cool, por_est_0)
    sigma_pit_cool_MPa = (c_geom_b / (1.0 - nu_b)) * E_pc * a_pc * dT_pit_cool

    T_unl = float(pde["T_unload_core"])
    T_unl_mid = 0.5 * (T_unl + 30.0)
    E_un, a_un, st_un = _eb_alpha_st(T_unl_mid, por_est_0)
    dT_unl_skin = 0.36 * max(0.0, T_unl - 30.0)
    sigma_unload_MPa = (c_geom_b / (1.0 - nu_b)) * E_un * a_un * dT_unl_skin

    max_th_stress_MPa = max(sigma_pit_cool_MPa, sigma_unload_MPa)
    shock_ratio_bake = max(sigma_pit_cool_MPa / st_pc, sigma_unload_MPa / st_un)

    I_steam = max(0.0, (float(pde["max_steam_P"]) - 150.0) / 110.0)
    I_tar = max(0.0, (float(pde["max_tar_P"]) - 165.0) / 90.0) + max(0.0, (float(pde["max_dT_devol"]) - 68.0) / 55.0)
    I_shrink = (
        0.95 * up.shrink_conflict_idx
        + 0.016 * up.under_calcined_coke_pct
        + 0.65 * max(0.0, up.lamination_stress_ratio - 0.35)
        + 0.35 * max(0.0, up.quench_shock_idx - 0.85)
    )
    I_unload = max(0.0, shock_ratio_bake - 0.72)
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
    w_binder = (f_p * cv_eff) / max(1.0 - dry_mass_loss_frac, 0.5)
    rd_agg_baked = max(
        up.rho_true_agg_g_cm3,
        2.01 + 0.045 * clip_val((ebt - 1050.0) / 180.0, 0.0, 1.0),
    )
    baked_rd = (1.0 - w_binder) * rd_agg_baked + w_binder * rd_binder
    baked_por_pct = 100.0 * max(0.05, 1.0 - babd / baked_rd)

    perm_nPm = clip_val(
        0.95 * ((baked_por_pct / 24.5) ** 3.2) * (1.0 + 0.95 * crack_idx + 0.06 * up.white_spot_pct),
        0.35,
        15.0,
    )

    # Two-phase Bruggeman effective-medium electrical resistivity:
    # rho_s mixes aggregate coke solid resistivity and binder coke solid resistivity by volume,
    # multiplied by interfacial bond contact factor, then scaled by (1 - eps)^(-3/2) and crack tortuosity.
    v_agg_s = (1.0 - w_binder) / rd_agg_baked
    v_bind_s = w_binder / rd_binder
    phi_bind_vol = v_bind_s / max(v_agg_s + v_bind_s, 1e-9)

    rho_s_agg = (
        31.8
        * ((2.66 / max(up.Lc_agg_nm, 1.0)) ** 1.15)
        * ((2.062 / max(rd_agg_baked, 1.75)) ** 1.20)
    )
    rho_s_bind = 56.5 * ((2.42 / max(Lc_binder, 1.1)) ** 1.80)
    f_bond_contact = (90.0 / max(up.bond_anchor_pct, 30.0)) ** 0.32
    rho_s_matrix = ((1.0 - phi_bind_vol) * rho_s_agg + phi_bind_vol * rho_s_bind) * f_bond_contact

    eps_baked = clip_val(baked_por_pct / 100.0, 0.05, 0.55)
    res_uohm = clip_val(
        (rho_s_matrix / ((1.0 - eps_baked) ** 1.5)) * (1.0 + 0.22 * crack_idx),
        38.0,
        135.0,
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
    shot_frac = clip_val(up.shot_coke_pct / 100.0, 0.0, 0.60)
    f_shot_bond = 1.0 - 0.14 * shot_frac
    flex_MPa = 0.235 * comp_MPa * (1.0 - 0.10 * min(crack_idx, 1.8)) * f_shot_bond

    # P3 Baked Thermomechanical & Crystallite Properties:
    # 1. CTE (20-300 C, 10^-6 /K): volume mix of aggregate coke CTE & binder coke CTE + shot-coke & pore accommodation
    alpha_agg = (
        float(up.coke_cte_1e6_K)
        if up.coke_cte_1e6_K is not None
        else (3.75 + 1.80 * shot_frac)
    )
    alpha_bind = 4.85 - 0.45 * clip_val((ebt - 1050.0) / 150.0, 0.0, 1.2)
    alpha_solid = (1.0 - phi_bind_vol) * alpha_agg + phi_bind_vol * alpha_bind
    cte_1e6 = clip_val(
        alpha_solid * (1.0 - 0.14 * (eps_baked - 0.245)) + op.cte_offset_1e6_K,
        2.60,
        6.80,
    )

    # 2. Room-temperature Thermal Conductivity (W / (m.K)): inverse proportionality to electrical resistivity
    k_th_W_mK = clip_val(op.thermal_cond_scale * (215.0 / max(res_uohm, 25.0) + 0.35), 1.5, 9.0)

    # 3. Young's Elastic Modulus (GPa): E = E0 * (1 - eps)^n * bond & crack damage factor
    E_GPa = clip_val(
        op.modulus_E0_GPa
        * ((1.0 - eps_baked) ** 2.15)
        * ((up.bond_anchor_pct / 90.0) ** 0.35)
        * (1.0 - 0.16 * min(crack_idx, 2.2)),
        2.5,
        22.0,
    )

    # 4. Hasselman Thermal Shock Resistance parameter R = sigma_t * (1 - nu) * k / (E * alpha)  [W/m]
    nu_baked = 0.18
    sigma_t_baked_MPa = 0.58 * flex_MPa
    thermal_shock_R_W_m = (
        1000.0 * sigma_t_baked_MPa * (1.0 - nu_baked) * k_th_W_mK / max(E_GPa * cte_1e6, 1e-6)
    )

    # 5. Baked anode mass-weighted mean crystallite height Lc (nm)
    Lc_agg_baked = max(up.Lc_agg_nm, 1.22 + 1.95 / (1.0 + math.exp(-(ebt - 1150.0) / 105.0)))
    baked_Lc_nm = (1.0 - w_binder) * Lc_agg_baked + w_binder * Lc_binder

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
        "moist_evap_frac": moist_evap_frac,
        "coke_vm_release_frac": coke_vm_release_frac,
        "air_burn_frac": air_burn_frac,
        "dry_mass_loss_frac": dry_mass_loss_frac,
        "total_wet_mass_loss_frac": total_wet_mass_loss_frac,
        "vol_shrink": vol_shrink,
        "babd": babd,
        "baked_rd": baked_rd,
        "baked_por_pct": baked_por_pct,
        "perm_nPm": perm_nPm,
        "res_uohm": res_uohm,
        "rho_s_matrix": rho_s_matrix,
        "rho_s_bind": rho_s_bind,
        "Lc_binder": Lc_binder,
        "max_th_stress_MPa": max_th_stress_MPa,
        "comp_MPa": comp_MPa,
        "flex_MPa": flex_MPa,
        "co2_res": co2_res,
        "co2_dust": co2_dust,
        "air_res": air_res,
        "air_dust": air_dust,
        "crack_idx": crack_idx,
        "cte_1e6": cte_1e6,
        "k_th_W_mK": k_th_W_mK,
        "E_GPa": E_GPa,
        "thermal_shock_R_W_m": thermal_shock_R_W_m,
        "baked_Lc_nm": baked_Lc_nm,
    }
