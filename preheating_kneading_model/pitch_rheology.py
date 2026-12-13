from __future__ import annotations

import math
from typing import List, Tuple
from .schemas import CoalTarPitchInput


def clip_val(v: float, lo: float, hi: float) -> float:
    return min(max(float(v), lo), hi)


def compute_beta_resin(pitch: CoalTarPitchInput) -> float:
    """Beta-resin fraction (TI - QI, wt%), driving binder wetting & coking strength."""
    return max(0.0, pitch.TI_wt_pct - pitch.QI_wt_pct)


def solve_three_point_vft(pitch: CoalTarPitchInput) -> Tuple[float, float, float]:
    """Solve 3-parameter Vogel-Fulcher-Tammann ln(mu) = lnA + B / (T - T0) from:
    (T_sp, equiviscous_sp_Pa_s), (T_visc_1, visc_1), and (T_visc_2, visc_2).
    """
    t0_sp = pitch.softening_point_C
    t1 = max(pitch.T_visc_1_C, t0_sp + 12.0)
    t2 = max(pitch.T_visc_2_C, t1 + 5.0)
    y0 = math.log(max(pitch.equiviscous_sp_Pa_s, 50.0))
    y1 = math.log(max(pitch.visc_1_mPa_s, 1.0) / 1000.0)
    y2 = math.log(max(pitch.visc_2_mPa_s, 1.0) / 1000.0)

    dy01 = max(y0 - y1, 0.25)
    dy12 = max(y1 - y2, 0.05)
    ratio = (dy01 * (t2 - t1)) / (dy12 * (t1 - t0_sp))
    if ratio > 1.05:
        t_vogel_raw = (ratio * t0_sp - t2) / (ratio - 1.0)
    else:
        t_vogel_raw = t0_sp - 52.0
    T0_base = clip_val(t_vogel_raw, t0_sp - 95.0, t0_sp - 18.0)

    x1 = 1.0 / max(t1 - T0_base, 12.0)
    x2 = 1.0 / max(t2 - T0_base, 12.0)
    B = clip_val((y1 - y2) / max(x1 - x2, 1e-6), 220.0, 2200.0)
    lnA = y1 - B * x1
    return lnA, B, T0_base


def get_vft_parameters_and_status(sp_eff_C: float, pitch: CoalTarPitchInput) -> Tuple[float, float, float, bool, str]:
    """Return (lnA, B_K, T0_eff_C, is_estimated, status_label)."""
    d_sp = sp_eff_C - pitch.softening_point_C
    if pitch.viscosity_mode == "lab_two_point":
        lnA, B, T0_base = solve_three_point_vft(pitch)
        return lnA, B, T0_base + d_sp, False, "标定（软化点等黏点+双温实测三点VFT）"
    T0_eff = sp_eff_C - 52.0
    B = 780.0
    qi_fac = 1.0 + 0.025 * max(pitch.QI_wt_pct - 8.5, 0.0)
    lnA = math.log(5.2e-4 * qi_fac)
    return lnA, B, T0_eff, True, "估算（仅软化点单点经验式）"


def pitch_viscosity_vft(T_C: float, sp_eff_C: float, qi_pct: float) -> float:
    """Single-point estimated Vogel-Fulcher-Tammann pitch dynamic viscosity (Pa.s)."""
    dt_eff = max(T_C - (sp_eff_C - 52.0), 18.0)
    return 5.2e-4 * math.exp(780.0 / dt_eff) * (1.0 + 0.025 * max(qi_pct - 8.5, 0.0))


def pitch_viscosity_model(T_C: float, sp_eff_C: float, pitch: CoalTarPitchInput) -> float:
    """Return pitch dynamic viscosity (Pa.s) using either 1-point SP estimate or 3-point VFT calibration."""
    if pitch.viscosity_mode == "lab_two_point":
        lnA, B, T0_eff, _, _ = get_vft_parameters_and_status(sp_eff_C, pitch)
        dt_eff = max(T_C - T0_eff, 12.0)
        return math.exp(lnA + B / dt_eff)
    return pitch_viscosity_vft(T_C, sp_eff_C, pitch.QI_wt_pct)


def compute_pitch_viscosity_curve(sp_eff_C: float, pitch: CoalTarPitchInput) -> Tuple[List[float], List[float]]:
    temps = [140.0, 150.0, 160.0, 170.0, 180.0, 190.0, 200.0, 210.0]
    viscs = [round(pitch_viscosity_model(t, sp_eff_C, pitch) * 1000.0, 1) for t in temps]
    return temps, viscs


def compute_pitch_wetting_and_qi_blocking(pitch: CoalTarPitchInput) -> tuple:
    beta_resin = compute_beta_resin(pitch)
    phi_wet = clip_val(0.55 + 0.022 * beta_resin, 0.35, 1.08)
    zeta_qi = 1.0 / (
        1.0
        + 0.035 * (max(pitch.QI_wt_pct - 10.5, 0.0) ** 1.3)
        + 0.085 * (max(pitch.mesophase_QI_wt_pct - 2.0, 0.0) ** 1.4)
    )
    return phi_wet, zeta_qi
