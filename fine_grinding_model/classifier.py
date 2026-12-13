from __future__ import annotations

from typing import Tuple
import numpy as np

from .breakage import clip_val


def compute_tromp_curve(
    mill_type: str,
    d: np.ndarray,
    Q_air_s: float,
    T_air_C: float,
    N_sep_rpm: float,
    M_tot_in: float,
    moisture_wt_pct: float,
) -> Tuple[np.ndarray, float]:
    """Return coarse-return probability vector c_i and cut size d50_sep (um)."""
    rho_air = 101325.0 / (287.05 * (T_air_C + 273.15))
    mu_load = M_tot_in / max(rho_air * Q_air_s, 0.1)

    K_sep = 23500.0 if mill_type == "ball_mill" else 14800.0
    d50_sep = clip_val(
        K_sep * (Q_air_s ** 0.55) / (N_sep_rpm ** 1.02) * ((1.0 + 0.14 * mu_load) ** (-0.20)),
        20.0,
        450.0,
    )

    kappa0 = 2.10 if mill_type == "ball_mill" else 3.05
    kappa_sep = kappa0 / (1.0 + 0.08 * max(mu_load - 1.2, 0.0))
    w_m = moisture_wt_pct / 100.0
    if mill_type == "ball_mill":
        alpha_bp = clip_val(0.05 + 0.065 * mu_load + 4.0 * max(w_m - 0.003, 0.0), 0.04, 0.52)
        alpha_hook = clip_val(0.04 + 0.085 * mu_load, 0.03, 0.42)
    else:
        # Dynamic rotor-cage classifier provides cleaner dispersion and sharper top-size cut
        alpha_bp = clip_val(0.035 + 0.048 * mu_load + 3.2 * max(w_m - 0.003, 0.0), 0.03, 0.44)
        alpha_hook = clip_val(0.03 + 0.065 * mu_load, 0.025, 0.36)

    E_clean = 1.0 - np.exp(-0.69315 * ((d / d50_sep) ** kappa_sep))
    alpha_fish = np.minimum(0.75, alpha_bp + alpha_hook * np.exp(-d / 9.0))
    c = np.minimum(0.992, alpha_fish + (1.0 - alpha_fish) * E_clean)
    return c, d50_sep
