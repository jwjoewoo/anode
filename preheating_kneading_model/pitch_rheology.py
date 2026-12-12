from __future__ import annotations

import math
from .schemas import CoalTarPitchInput


def clip_val(v: float, lo: float, hi: float) -> float:
    return min(max(float(v), lo), hi)


def pitch_viscosity_vft(T_C: float, sp_eff_C: float, qi_pct: float) -> float:
    """Vogel-Fulcher-Tammann pitch dynamic viscosity (Pa.s)."""
    dt_eff = max(T_C - (sp_eff_C - 52.0), 18.0)
    return 5.2e-4 * math.exp(780.0 / dt_eff) * (1.0 + 0.025 * max(qi_pct - 8.5, 0.0))


def compute_pitch_wetting_and_qi_blocking(pitch: CoalTarPitchInput) -> tuple:
    beta_resin = max(0.0, pitch.TI_wt_pct - pitch.QI_wt_pct)
    phi_wet = clip_val(0.55 + 0.022 * beta_resin, 0.35, 1.08)
    zeta_qi = 1.0 / (
        1.0
        + 0.035 * (max(pitch.QI_wt_pct - 10.5, 0.0) ** 1.3)
        + 0.085 * (max(pitch.mesophase_QI_wt_pct - 2.0, 0.0) ** 1.4)
    )
    return phi_wet, zeta_qi
