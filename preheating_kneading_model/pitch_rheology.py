from __future__ import annotations

import math
from typing import List, Tuple
from .schemas import CoalTarPitchInput


def clip_val(v: float, lo: float, hi: float) -> float:
    return min(max(float(v), lo), hi)


def compute_beta_resin(pitch: CoalTarPitchInput) -> float:
    """Beta-resin fraction (TI - QI, wt%), driving binder wetting & coking strength."""
    return max(0.0, pitch.TI_wt_pct - pitch.QI_wt_pct)


def pitch_viscosity_vft(T_C: float, sp_eff_C: float, qi_pct: float) -> float:
    """Vogel-Fulcher-Tammann pitch dynamic viscosity (Pa.s)."""
    dt_eff = max(T_C - (sp_eff_C - 52.0), 18.0)
    return 5.2e-4 * math.exp(780.0 / dt_eff) * (1.0 + 0.025 * max(qi_pct - 8.5, 0.0))


def pitch_viscosity_model(T_C: float, sp_eff_C: float, pitch: CoalTarPitchInput) -> float:
    """Return pitch dynamic viscosity (Pa.s) using either VFT correlation or 2-point lab calibration."""
    if pitch.viscosity_mode == "lab_two_point":
        T0_base = pitch.softening_point_C - 52.0
        x1 = 1.0 / max(pitch.T_visc_1_C - T0_base, 18.0)
        x2 = 1.0 / max(pitch.T_visc_2_C - T0_base, 18.0)
        y1 = math.log(max(pitch.visc_1_mPa_s, 1.0) / 1000.0)
        y2 = math.log(max(pitch.visc_2_mPa_s, 1.0) / 1000.0)
        B = clip_val((y1 - y2) / max(x1 - x2, 1e-6), 250.0, 1600.0)
        lnA = y1 - B * x1
        T0_eff = T0_base + (sp_eff_C - pitch.softening_point_C)
        dt_eff = max(T_C - T0_eff, 18.0)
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
