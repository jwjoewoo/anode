from __future__ import annotations

import math
from typing import Dict
import numpy as np

from .schemas import UpstreamPasteStateInput, VibroCompactorAndCoolingInput
from .vibro_liquefaction import P_AMB_KPA, clip_val


def solve_degassing_and_rebound(
    paste: UpstreamPasteStateInput,
    vc: VibroCompactorAndCoolingInput,
    P_cavity: float,
    liq_info: Dict[str, object],
) -> Dict[str, object]:
    w_new = paste.actual_new_pitch_paste_wt_pct
    M_new_pitch = (100.0 * w_new) / (100.0 - w_new)
    M_paste_tot = 100.0 + M_new_pitch
    V_pitch_act_tot = (paste.remelted_old_pitch_kg_per_100kg + M_new_pitch) / paste.rho_pitch_solid_g_cm3
    V_pitch_ext = max(0.2, V_pitch_act_tot - paste.V_pore_absorbed_L)
    V_env_tot = (paste.V_void_demand_L / 0.54) / ((1.0 / paste.packing_fraction_Phi_04) - 1.0)
    V_true_paste_min = (100.0 - paste.remelted_old_pitch_kg_per_100kg) / paste.rho_true_avg_g_cm3 + V_pitch_act_tot

    V_gas_0 = max(5.0, V_env_tot / 0.545 - V_env_tot - V_pitch_ext)

    if vc.vacuum_enabled and P_cavity < 85.0:
        eta_flash_vac = clip_val(
            1.0 - math.exp(-((vc.pre_evacuation_s + 3.0) / 4.5) * ((P_AMB_KPA - P_cavity) / 81.325)),
            0.0,
            0.90,
        )
    else:
        eta_flash_vac = 0.08

    M_h2o_rem = M_paste_tot * (paste.residual_moisture_wt_pct / 100.0) * (1.0 - eta_flash_vac)
    T_K = paste.T_forming_inlet_C + 273.15
    PV_steam_0 = (0.16 * M_h2o_rem / 0.018015) * 8.3145 * T_K

    u: np.ndarray = liq_info["u"]
    Phi_comp: np.ndarray = liq_info["Phi_comp"]
    P_comp_eff: np.ndarray = liq_info["P_comp_eff"]

    K_perm_rel = ((20.4 / max(paste.post_knead_minus_75um_pct, 8.0)) ** 1.85) * clip_val(
        1.25 - 0.035 * max(paste.V_pitch_lubricating_L - 10.0, 0.0), 0.45, 1.35
    )
    S_pre = 1.0 + 0.11 * vc.t_pre_vib_s * math.exp(-vc.P_pre_vib_kPa / 28.0)
    C_seal = 1.0 / (1.0 + 0.012 * max(vc.P_hammer_static_kPa - 35.0, 0.0) * math.exp(-vc.t_pre_vib_s / 8.0))
    r_pinch = 1.16 + 0.24 * math.exp(-vc.t_pre_vib_s / 8.0)
    l_drain = 4.2 * u * (1.0 - 0.86 * u)
    Lambda_darcy = (2.65 * K_perm_rel * S_pre * C_seal * ((vc.t_main_vib_s / 50.0) ** 0.55)) / np.maximum(l_drain, 0.20)
    eta_esc = 1.0 - np.exp(-Lambda_darcy)

    V_skel = V_env_tot / Phi_comp
    V_void_nom = np.maximum(0.80, V_skel - V_env_tot - V_pitch_ext)
    PV_excess_0 = np.maximum(0.0, P_cavity * (V_gas_0 - r_pinch * V_void_nom) + PV_steam_0)
    PV_trapped = P_cavity * (r_pinch * V_void_nom) + PV_excess_0 * (1.0 - eta_esc)

    P_conf = P_cavity + P_comp_eff
    V_gas_comp = np.minimum(V_void_nom + 4.5, PV_trapped / np.maximum(P_conf, 20.0))
    V_comp = np.maximum(V_skel, V_env_tot + V_pitch_ext + V_gas_comp)
    V_void_avail = np.maximum(0.80, V_comp - V_env_tot - V_pitch_ext)
    P_pocket = np.minimum(340.0, PV_trapped / V_void_avail)

    dP_rebound = np.maximum(0.0, P_pocket - P_AMB_KPA)
    dV_clamp = np.where(
        P_pocket < P_AMB_KPA,
        -0.22 * np.clip((P_AMB_KPA - P_pocket) / P_AMB_KPA, 0.0, 0.68),
        0.0,
    )

    G_paste = 48.0 + 3.5 * paste.tau_yield_form_kPa
    dV_skel = (
        V_comp
        * (0.0018 + 0.0032 * max(0.0, 1.0 - paste.V_pitch_lubricating_L / 9.5))
        * ((P_comp_eff / 75.0) ** 0.35)
    )
    dV_gas = np.minimum(
        3.2,
        V_void_avail * np.maximum(0.0, (((P_AMB_KPA + dP_rebound) / (P_AMB_KPA + 0.30 * G_paste)) ** (1.0 / 1.35)) - 1.0)
        + 0.011 * dP_rebound,
    )
    V_green = np.maximum(V_env_tot + V_pitch_ext + 0.50, V_comp + dV_skel + dV_gas + dV_clamp)
    rho_green = M_paste_tot / V_green

    sigma_coh = (
        26.0 + 17.5 * (clip_val(paste.eta_paste_form_kPa_s / 0.45, 0.15, 2.2) ** 0.45)
    ) * clip_val(paste.baking_bond_anchor_index_pct / 90.0, 0.35, 1.08)
    sigma_rebound = 0.56 * dP_rebound + 11.0 * (100.0 * dV_skel / V_comp)
    I_lamination = float(np.max(sigma_rebound / max(sigma_coh, 5.0)))

    height_springback_pct = 100.0 * float(np.mean(np.maximum(0.0, (V_green - V_comp) / V_comp)))

    return {
        "M_paste_tot": M_paste_tot,
        "V_true_paste_min": V_true_paste_min,
        "V_env_tot": V_env_tot,
        "V_pitch_ext": V_pitch_ext,
        "V_green": V_green,
        "rho_green": rho_green,
        "P_pocket": P_pocket,
        "height_springback_pct": height_springback_pct,
        "I_lamination": I_lamination,
    }
