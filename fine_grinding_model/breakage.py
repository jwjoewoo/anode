from __future__ import annotations

import math
from typing import Dict
import numpy as np

from .schemas import BallMillConfig, CalcinedCokeFeedInput, VerticalRollerMillConfig


def clip_val(v: float, lo: float, hi: float) -> float:
    return min(max(float(v), lo), hi)


def build_breakage_matrix(
    e: np.ndarray, d: np.ndarray, mill_type: str, beta_p: float
) -> np.ndarray:
    """Construct vectorized strictly lower-triangular M x M breakage matrix b_ij (cols sum to 1)."""
    M = len(d)
    if mill_type == "ball_mill":
        g_imp = 0.86 - 0.08 * beta_p
        w_att = clip_val(0.32 + 0.10 * beta_p, 0.12, 0.58)
        g_att = 0.58
    else:
        # Multi-pass particle-bed compression + inter-particle shear attrition on VRM table
        g_imp = 1.01 - 0.08 * beta_p
        w_att = clip_val(0.28 + 0.08 * beta_p, 0.12, 0.50)
        g_att = 0.58

    # Ratio matrices r_top[i, j] = e[i] / d[j], r_bot[i, j] = e[i+1] / d[j]
    r_top = np.clip(e[:-1, None] / d[None, :], 0.0, 1.0)
    r_bot = np.clip(e[1:, None] / d[None, :], 0.0, 1.0)

    def bcum(r: np.ndarray) -> np.ndarray:
        return (1.0 - w_att) * (r ** g_imp) + w_att * (r ** g_att)

    b_raw = np.maximum(0.0, bcum(r_top) - bcum(r_bot))
    # Sump bin i = M - 1 absorbs all mass <= e[M - 1]
    b_raw[M - 1, :] = np.maximum(0.0, bcum(r_top[M - 1, :]))

    # Enforce strictly lower triangular (i > j)
    mask = np.tril(np.ones((M, M), dtype=bool), k=-1)
    b = np.where(mask, b_raw, 0.0)
    col_sums = np.sum(b, axis=0)
    col_sums[:-1] = np.maximum(col_sums[:-1], 1e-12)
    b[:, :-1] /= col_sums[:-1][None, :]
    b[:, -1] = 0.0
    return b


def compute_mill_mechanics(
    mill_type: str,
    feed: CalcinedCokeFeedInput,
    ball_cfg: BallMillConfig,
    vrm_cfg: VerticalRollerMillConfig,
    M_tot_in: float,
    f75_in: float,
    Q_air_s: float,
    d: np.ndarray,
) -> Dict[str, object]:
    eps_in = feed.porosity_particle_pct / 100.0
    hgi_eff = (
        float(feed.HGI_calcined)
        if feed.HGI_calcined is not None
        else (50.0 + 45.0 * max(eps_in - 0.19, 0.0))
    )
    K_mat = (hgi_eff / 50.0) ** 0.85
    w_m = feed.moisture_feed_wt_pct / 100.0
    f_moist = 1.0 / (1.0 + 18.0 * (max(w_m - 0.002, 0.0) ** 1.3))

    M = len(d)
    S_base = np.zeros(M, dtype=float)

    if mill_type == "ball_mill":
        D = ball_cfg.D_mill_m
        L = ball_cfg.L_mill_m
        V_mill = 0.25 * math.pi * D * D * L
        phi_c = ball_cfg.phi_crit_pct / 100.0
        J_b = ball_cfg.J_ball_pct / 100.0

        P_shaft = 42.5 * J_b * (1.0 - 0.937 * J_b) * phi_c * (D ** 2.5) * L
        d_ball_eff = ball_cfg.d_ball_max_mm * math.exp(-0.00018 * ball_cfg.ball_wear_age_h)
        v_sweep = Q_air_s / (0.25 * math.pi * D * D * (1.0 - J_b))
        M_holdup = clip_val(
            490.0 * (V_mill / 20.36) * ((M_tot_in / 4.5) ** 0.42) * ((1.52 / max(v_sweep, 0.35)) ** 0.55),
            120.0,
            2200.0,
        )
        dP_mill = 420.0 * (v_sweep ** 1.7) + 1.65 * M_holdup / (V_mill / 20.36)
        U_fill = M_holdup / (540.0 * (V_mill / 20.36) * (J_b / 0.28))
        eta_cush = 1.0 / (1.0 + 0.22 * (max(U_fill - 1.45, 0.0) ** 1.3) * (1.0 + 0.6 * f75_in))
        delta_wear = 0.45 * (1.0 - d_ball_eff / ball_cfg.d_ball_max_mm) + 0.25 * max(U_fill - 0.95, 0.0)

        d_opt = 1150.0 * ((d_ball_eff / 50.0) ** 1.5)
        Pi_E = (P_shaft / 258.0) / (M_holdup / 500.0)
        d_sub = d[:-1]
        S_base[:-1] = (
            0.0063
            * Pi_E
            * K_mat
            * f_moist
            * eta_cush
            * (((d_sub / 200.0) ** 0.85) / (1.0 + (d_sub / d_opt) ** 2.4) + 0.05)
            / (1.0 + (28.0 / d_sub) ** 1.7)
        )
        n_tanks = 3
        I_vib = 0.0
        eta_eff = eta_cush
        h_bed = 30.0
    else:
        D_t = vrm_cfg.D_table_m
        N_t = vrm_cfg.N_table_rpm
        P_h = vrm_cfg.P_hyd_MPa
        h_dam = vrm_cfg.h_dam_mm
        v_noz = vrm_cfg.v_nozzle_ring_m_s

        h_bed = clip_val(0.55 * h_dam * ((M_tot_in / 5.5) ** 0.30) * ((7.5 / P_h) ** 0.22), 8.0, 95.0)
        I_vib = max(0.0, (18.0 - h_bed) / 12.0) + max(
            0.0,
            0.30 * (f75_in - 0.38) * (P_h / 7.5) * (0.003 / max(w_m + 0.002, 0.001)),
        )
        eta_bed = 1.0 / (1.0 + 0.55 * (I_vib ** 1.5))
        P_shaft = 142.0 * ((D_t / 1.70) ** 2.2) * ((P_h / 7.5) ** 0.82) * (N_t / 38.0)
        M_holdup = clip_val(95.0 * ((D_t / 1.70) ** 2) * (h_bed / 30.0), 25.0, 450.0)
        dP_mill = 1550.0 * ((v_noz / 38.0) ** 1.8) + 320.0 * (M_tot_in / 5.5)

        Pi_E = (P_shaft / 142.0) / (M_holdup / 95.0)
        d_sub = d[:-1]
        S_base[:-1] = (
            0.031
            * Pi_E
            * K_mat
            * f_moist
            * eta_bed
            * ((d_sub / 180.0) ** 1.15)
            / (1.0 + (26.0 / d_sub) ** 1.8)
        )
        delta_wear = 0.0
        n_tanks = 6
        U_fill = 1.0
        eta_eff = eta_bed

    return {
        "S_base": S_base,
        "P_shaft": P_shaft,
        "M_holdup": M_holdup,
        "dP_mill": dP_mill,
        "U_fill": U_fill,
        "I_vib": I_vib,
        "delta_wear": delta_wear,
        "n_tanks": n_tanks,
        "tau_pass": M_holdup / max(M_tot_in, 1e-6),
        "hgi_eff": hgi_eff,
        "eta_eff": eta_eff,
        "h_bed": h_bed,
    }
