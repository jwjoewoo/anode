from __future__ import annotations

import math
from typing import Dict
import numpy as np

from .grid_fallback import D_REP_40, N_COARSE
from .schemas import PreheaterInput


def solve_preheater_thermal_lag(
    w_hot_in: np.ndarray, pre: PreheaterInput
) -> Dict[str, float]:
    f_coarse = float(np.sum(w_hot_in[:N_COARSE]))
    if f_coarse > 0.01:
        d_coarse_mm = float(np.sum(w_hot_in[:N_COARSE] * D_REP_40[:N_COARSE])) / (1000.0 * f_coarse)
    else:
        d_coarse_mm = 6.0

    tau_th = 3.8 * ((d_coarse_mm / 6.2) ** 1.5) * (1.0 + 0.85 * pre.moisture_dry_mix_wt_pct)
    chi_th = 1.0 - math.exp(-pre.tau_preheat_min / max(tau_th, 0.2))

    dt_fine = (pre.T_preheat_meas_C - pre.T_dry_in_C) / (0.72 + 0.28 * chi_th)
    T_fine_pre = pre.T_dry_in_C + dt_fine
    T_coarse_core = pre.T_dry_in_C + chi_th * dt_fine
    T_dry_true = (1.0 - f_coarse) * T_fine_pre + f_coarse * T_coarse_core
    dT_core_lag = T_fine_pre - T_coarse_core

    return {
        "T_fine_pre": T_fine_pre,
        "T_coarse_core": T_coarse_core,
        "T_dry_true": T_dry_true,
        "dT_core_lag": dT_core_lag,
    }
