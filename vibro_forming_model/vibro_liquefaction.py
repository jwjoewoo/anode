from __future__ import annotations

import math
from typing import Dict
import numpy as np

from .schemas import MoldGeometryInput, UpstreamPasteStateInput, VibroCompactorAndCoolingInput

P_AMB_KPA = 101.325


def clip_val(v: float, lo: float, hi: float) -> float:
    return min(max(float(v), lo), hi)


def compute_cavity_pressure(vc: VibroCompactorAndCoolingInput) -> float:
    if vc.vacuum_enabled:
        return vc.target_vacuum_abs_kPa + vc.vacuum_seal_leak_fraction * (P_AMB_KPA - vc.target_vacuum_abs_kPa)
    return P_AMB_KPA


def solve_vibro_liquefaction(
    paste: UpstreamPasteStateInput,
    mold: MoldGeometryInput,
    vc: VibroCompactorAndCoolingInput,
    P_cavity: float,
) -> Dict[str, object]:
    u = np.linspace(0.0, 1.0, 11)
    L, W, H = mold.length_mm, mold.width_mm, mold.target_height_mm
    D_eq = (2.0 * L * W) / (L + W)

    A_eff_m = 1e-3 * vc.amplitude_nominal_mm * vc.air_spring_health
    omega = 2.0 * math.pi * vc.f_vib_Hz
    Gamma_0 = (A_eff_m * omega * omega) / 9.80665

    alpha_damp = (
        0.34
        + 0.15 * math.log(1.0 + paste.eta_paste_form_kPa_s / 0.35)
        + 0.18 * (P_cavity / P_AMB_KPA)
    ) * (H / 610.0)
    Gamma_u = Gamma_0 * np.exp(-alpha_damp * u)

    mu_wall = clip_val(
        0.34
        + 0.009 * max(paste.T_forming_inlet_C - mold.T_mold_wall_C - 10.0, 0.0)
        - 0.012 * max(paste.V_pitch_lubricating_L - 10.0, 0.0),
        0.18,
        0.65,
    )
    lambda_wall = (4.0 * mu_wall * 0.44 * H) / D_eq
    P_down = (
        vc.P_hammer_static_kPa
        * np.exp(-lambda_wall * (1.0 - u))
        * (1.0 + 0.48 * np.exp(-4.2 * (1.0 - u)))
    )
    P_comp_eff = P_down + 4.4 * Gamma_u * np.sqrt(np.maximum(P_down, 1.0) / 58.0)

    tau_osc = 2.65 * Gamma_u * ((vc.f_vib_Hz / 25.0) ** -0.25) * (1.0 + 0.006 * P_down)
    r_tau = tau_osc / max(paste.tau_yield_form_kPa, 1.5)
    Theta_liq = (r_tau ** 2.6) / (1.0 + (r_tau ** 2.6))

    tau_comp = (7.2 * ((paste.eta_paste_form_kPa_s / 0.36) ** 0.38)) / (
        np.maximum(Theta_liq, 0.12) * ((np.maximum(P_comp_eff, 10.0) / 75.0) ** 0.45)
    )
    chi_kin = 1.0 - np.exp(-(vc.t_main_vib_s + 0.25 * vc.t_pre_vib_s) / tau_comp)

    Phi_tap = 0.722 * (0.94 + 0.06 * np.clip(Gamma_u / 6.0, 0.4, 1.1))
    Phi_lim = np.clip(
        paste.post_knead_packing_Phi + 0.007 * np.log(np.maximum(P_comp_eff, 20.0) / 68.0),
        0.73,
        0.865,
    )
    Phi_comp = Phi_tap + np.maximum(0.0, Phi_lim - Phi_tap) * (Theta_liq ** 0.65) * chi_kin

    return {
        "u": u,
        "Gamma_0": Gamma_0,
        "P_comp_eff": P_comp_eff,
        "Theta_liq": Theta_liq,
        "Phi_comp": Phi_comp,
    }
