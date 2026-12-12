from __future__ import annotations

import math
from typing import Dict
import numpy as np

from .grid_fallback import D_REP_40, N_BINS_40, N_COARSE, passing_fraction_40, solve_cpm_packing_40
from .pitch_rheology import clip_val, compute_pitch_wetting_and_qi_blocking, pitch_viscosity_vft
from .schemas import (
    CoalTarPitchInput,
    KneaderAndCoolerInput,
    PreheaterInput,
    UpstreamRecipeStateInput,
)


def run_kneader_mechanics(
    up: UpstreamRecipeStateInput,
    pitch: CoalTarPitchInput,
    pre: PreheaterInput,
    kc: KneaderAndCoolerInput,
    w_hot_in: np.ndarray,
    pre_info: Dict[str, float],
) -> Dict[str, object]:
    w_new = pitch.actual_new_pitch_paste_wt_pct
    m_new_pitch = (100.0 * w_new) / (100.0 - w_new)
    m_paste_tot = 100.0 + m_new_pitch
    v_pitch_act_tot = (up.remelted_old_pitch_kg_per_100kg + m_new_pitch) / pitch.rho_pitch_solid_g_cm3

    if kc.kneader_type == "twin_shaft_continuous":
        tau_knead = kc.tau_knead_min if kc.tau_knead_min is not None else 7.5
        T_jacket = kc.T_jacket_C if kc.T_jacket_C is not None else 185.0
        gamma_dot = 1.15 * kc.N_shaft_rpm * (0.70 + 0.50 * kc.fill_degree)
        E_mix = 2.15 * ((kc.N_shaft_rpm / 34.0) ** 1.3) * (tau_knead / 7.5) * (kc.fill_degree / 0.65)
        U_jac = 0.18 * (tau_knead / 7.5)
        kappa_eq = 1.00
    else:
        tau_knead = kc.tau_knead_min if kc.tau_knead_min is not None else 3.5
        T_jacket = kc.T_jacket_C if kc.T_jacket_C is not None else 172.0
        gamma_dot = 22.0 * kc.v_rotor_tip_m_s
        E_mix = 5.80 * ((kc.v_rotor_tip_m_s / 14.0) ** 1.75) * (tau_knead / 3.5)
        U_jac = 0.10 * (tau_knead / 3.5)
        kappa_eq = 1.85

    cp_dry = 1.12
    cp_pitch = 1.85
    C_tot = 100.0 * cp_dry + m_new_pitch * cp_pitch
    cp_paste = C_tot / m_paste_tot

    T_mix_init = (100.0 * cp_dry * pre_info["T_dry_true"] + m_new_pitch * cp_pitch * pitch.T_pitch_spray_C) / C_tot
    dT_visc = 3.6 * E_mix / cp_paste
    w_rem_pre = max(0.0, pre.moisture_dry_mix_wt_pct * (1.0 - clip_val(pre.tau_preheat_min / 6.0, 0.20, 0.92)))
    dT_evap = (w_rem_pre / 100.0) * (2260.0 / cp_paste)
    T_pre_jac = T_mix_init + dT_visc - dT_evap
    T_knead_hot = T_pre_jac + U_jac * (T_jacket - T_pre_jac)

    dT_sp_vol = 0.08 * max(T_knead_hot - 170.0, 0.0) * (tau_knead / 5.0)
    sp_eff = pitch.softening_point_C + up.binder_softening_point_shift_C + dT_sp_vol

    T_throat = T_knead_hot - 0.62 * max(T_knead_hot - pre_info["T_coarse_core"], 0.0) * math.exp(-tau_knead / 7.5)
    eta_throat = pitch_viscosity_vft(T_throat, sp_eff, pitch.QI_wt_pct)
    eta_bulk = pitch_viscosity_vft(T_knead_hot, sp_eff, pitch.QI_wt_pct)

    phi_wet, zeta_qi = compute_pitch_wetting_and_qi_blocking(pitch)
    tau_s = 60.0 * tau_knead
    lambda_lw = 0.0155 * kappa_eq * (phi_wet * tau_s) / max(eta_throat, 0.05)
    xi_infil = zeta_qi * (1.0 - math.exp(-math.sqrt(lambda_lw)))

    V_pore_abs = xi_infil * up.V_pore_infil_L
    V_false_free = (1.0 - xi_infil) * up.V_pore_infil_L

    # Secondary aggregate crushing on 40-bin grid
    eps_coke = up.porosity_coke_pct / 100.0
    f_crush = clip_val(0.014 * ((E_mix / 2.2) ** 1.35) * (1.0 + 4.2 * max(eps_coke - 0.20, 0.0)), 0.0, 0.35)
    dw_coarse = np.minimum(0.55 * w_hot_in[:N_COARSE], w_hot_in[:N_COARSE] * f_crush * ((D_REP_40[:N_COARSE] / 5000.0) ** 0.35))
    f_coarse_crushed = float(np.sum(dw_coarse))

    w_post = w_hot_in.copy()
    w_post[:N_COARSE] -= dw_coarse
    q_weights = np.array([1.0 / (k + 2.0) for k in range(17)], dtype=float)
    q_weights /= np.sum(q_weights)
    w_post[15:32] += f_coarse_crushed * q_weights
    w_post /= np.sum(w_post)

    dA_crush = (100.0 * f_coarse_crushed) * 165.0
    A_ext_post = up.total_external_area_m2_per_100kg + dA_crush

    # CPM shift using 40-bin packing solver on post-knead vs pre-knead PSD (Eq. 4-12c)
    phi_pack_post = clip_val(
        up.packing_fraction_Phi + (solve_cpm_packing_40(w_post, 9.0) - solve_cpm_packing_40(w_hot_in, 9.0)),
        0.68,
        0.88,
    )

    # Fines agglomerate dispersion
    f_bh_fines = clip_val(up.wt_baghouse_dust_pct / max(up.wt_mill_fines_pct + up.wt_baghouse_dust_pct, 1.0), 0.0, 0.80)
    tau_shear = 0.055 * eta_bulk * gamma_dot + 1.05 * E_mix
    tau_agg_eff = up.agglomerate_yield_stress_kPa * (0.55 + 1.45 * f_bh_fines)
    I_disp = 1.0 - math.exp(-1.55 * ((tau_shear / max(tau_agg_eff, 0.2)) ** 1.45) * ((tau_knead / 3.0) ** 0.35))
    white_spot_pct = max(0.0, (1.0 - I_disp) * (5.0 + 35.0 * f_bh_fines))

    return {
        "m_paste_tot": m_paste_tot,
        "cp_paste": cp_paste,
        "v_pitch_act_tot": v_pitch_act_tot,
        "T_knead_hot": T_knead_hot,
        "T_throat": T_throat,
        "sp_eff": sp_eff,
        "dT_sp_vol": dT_sp_vol,
        "eta_throat": eta_throat,
        "zeta_qi": zeta_qi,
        "xi_infil": xi_infil,
        "V_pore_abs": V_pore_abs,
        "V_false_free": V_false_free,
        "E_mix": E_mix,
        "tau_shear": tau_shear,
        "I_disp": I_disp,
        "white_spot_pct": white_spot_pct,
        "f_coarse_crushed": f_coarse_crushed,
        "dA_crush": dA_crush,
        "A_ext_post": A_ext_post,
        "phi_pack_post": phi_pack_post,
        "w_post": w_post,
        "pre_p75": passing_fraction_40(w_hot_in, 75.0),
        "post_p75": passing_fraction_40(w_post, 75.0),
    }
