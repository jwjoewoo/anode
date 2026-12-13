from __future__ import annotations

import math
from typing import List, Tuple
import numpy as np

from .schemas import FurnaceGeometryInput, GreenCokeInput, OperatingInput

SIGMA_SB = 5.67037e-8


def clip_val(v: float, lo: float, hi: float) -> float:
    return min(max(float(v), lo), hi)


def compute_oti(coke: GreenCokeInput) -> float:
    if coke.OTI_index is not None:
        return float(coke.OTI_index)
    return clip_val(0.75 - 0.004 * (coke.HGI - 50.0) - 0.03 * coke.S_db_wt_pct, 0.20, 0.95)


def reconstruct_flue_profile(
    coke: GreenCokeInput, op: OperatingInput, geom: FurnaceGeometryInput
) -> Tuple[np.ndarray, float]:
    """Reconstruct N_flues flue temperatures (K) and flue convective HTC."""
    if geom.flow_mode == "co_current":
        dP = max(op.P_neg_bot_Pa - op.P_neg_top_Pa, 5.0)
    else:
        dP = max(op.P_neg_top_Pa - op.P_neg_bot_Pa, 5.0)

    gamma_p = math.sqrt(dP / 120.0)
    h_conv_flue = 18.0 * ((dP / 120.0) ** 0.4)

    n_flues = geom.N_flues
    vm = coke.VM_db_wt_pct
    tf_c: List[float] = []

    if geom.flow_mode == "co_current":
        m_dis_ref = 68.0 * (geom.L_pot * geom.H_heat) / (1.55 * 4.96)
        pull_ratio = op.M_dis_kg_h / max(m_dis_ref, 20.0)
        for j in range(1, n_flues + 1):
            if j == 1:
                t_c = op.T_flue_2_C - clip_val(
                    85.0 + 18.0 * gamma_p - 2.5 * (vm - 10.5) + 12.0 * (pull_ratio - 1.0),
                    40.0,
                    150.0,
                )
            else:
                sj = (j - 2) / max(n_flues - 2, 1)
                if op.T_flue_2_C >= op.T_flue_8_C:
                    # Chinese co-current shaft calciner: Layer 2 is peak combustion zone (~1320 C),
                    # volatiles sustain a high-T plateau through layers 2-5 (modulated by M_dis & VM),
                    # then flue gas cools toward exhaust at Layer 8 (~1000 C).
                    p_exp = clip_val(
                        3.10 + 0.30 * (gamma_p - 1.0) + 0.04 * (vm - 10.5) + 0.25 * (pull_ratio - 1.0),
                        1.8,
                        3.8,
                    )
                    frac_cool = sj ** p_exp
                    plateau_boost = (
                        clip_val(18.0 + 3.0 * (vm - 10.5) + 8.0 * (pull_ratio - 1.0), 0.0, 40.0)
                        * sj
                        * ((1.0 - sj) ** 1.3)
                        * 4.5
                    )
                    t_c = op.T_flue_2_C - (op.T_flue_2_C - op.T_flue_8_C) * frac_cool + plateau_boost
                else:
                    B = clip_val(26.0 + 6.5 * (vm - 10.0) - 22.0 * (gamma_p - 1.0), -15.0, 60.0)
                    t_c = (
                        op.T_flue_2_C
                        + (op.T_flue_8_C - op.T_flue_2_C) * (sj ** (0.85 + 0.25 * gamma_p))
                        + 2.6 * B * sj * ((1.0 - sj) ** 1.4)
                    )
            tf_c.append(t_c)
    else:
        B = clip_val(24.0 + 5.0 * (vm - 10.0), 0.0, 50.0)
        for j in range(1, n_flues + 1):
            sj = (j - 2) / max(n_flues - 2, 1)
            sj_star = clip_val(sj, 0.0, 1.0)
            t_c = (
                op.T_flue_2_C
                + (op.T_flue_8_C - op.T_flue_2_C) * clip_val(sj, -0.18, 1.0)
                + B * (math.sin(math.pi * sj_star) ** 1.3)
            )
            tf_c.append(t_c)

    if op.T_flue_overrides:
        for layer_idx, t_val in op.T_flue_overrides.items():
            if 1 <= layer_idx <= n_flues:
                tf_c[layer_idx - 1] = float(t_val)

    return np.array(tf_c, dtype=float) + 273.15, h_conv_flue


def coke_cp_vec(T_K: np.ndarray) -> np.ndarray:
    TC = np.clip(T_K - 273.15, 0.0, 1600.0)
    return 820.0 + 1.38 * TC - 3.5e-4 * (TC * TC)


def effective_bed_params(coke: GreenCokeInput) -> Tuple[float, float]:
    f_fine = coke.fines_lt_1mm_pct / 100.0
    dp_eff = (coke.d_p_mean_mm * 1e-3) / (1.0 + 4.5 * f_fine)
    eps_bed = clip_val(0.42 - 0.14 * f_fine, 0.32, 0.46)
    return dp_eff, eps_bed


def bed_k_eff_vec(T_K: np.ndarray, Lc: np.ndarray, dp_eff: float, eps_bed: float) -> np.ndarray:
    TC = np.clip(T_K - 273.15, 0.0, 1600.0)
    xi_cryst = np.clip((Lc - 1.22) / 1.65, 0.0, 1.2)
    kp = 0.28 + 0.32 * (TC / 1000.0) + 1.55 * (xi_cryst ** 1.15)
    kg = 0.026 + 6.5e-5 * np.clip(T_K - 300.0, 0.0, 1500.0)
    ratio = kp / kg
    k_cond = kg * (((1.0 - eps_bed) * ratio) / (1.0 + 0.24 * ratio) + eps_bed)
    k_rad = 4.0 * 0.62 * SIGMA_SB * dp_eff * (T_K ** 3)
    return k_cond + k_rad


def rho_true_vec(
    w3: np.ndarray,
    Lc: np.ndarray,
    w4: np.ndarray,
    w3_0: float,
    w4_0: float,
    rho_true_green: float,
    oti: float,
) -> np.ndarray:
    xi_h = 1.0 - np.clip(w3 / max(w3_0, 1e-8), 0.0, 1.0)
    xi_s = 1.0 - np.clip(w4 / max(w4_0, 1e-8), 0.0, 1.0)
    return (
        rho_true_green
        + 0.31 * (xi_h ** 0.85)
        + (0.43 + 0.06 * oti) * (1.0 - np.exp(-1.12 * np.maximum(Lc - 1.22, 0.0)))
        - 0.012 * xi_s
    )
