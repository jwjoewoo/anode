from __future__ import annotations

import math
from typing import Tuple
import numpy as np

N_BINS_40 = 40
N_COARSE = 12
N_FINE = 28


def build_40bin_grid() -> Tuple[np.ndarray, np.ndarray]:
    r_c = (2000.0 / 20000.0) ** (1.0 / N_COARSE)
    e_coarse = 20000.0 * (r_c ** np.arange(N_COARSE, dtype=float))
    r_f = (0.8 / 2000.0) ** (1.0 / N_FINE)
    e_fine = 2000.0 * (r_f ** np.arange(N_FINE + 1, dtype=float))
    edges = np.concatenate([e_coarse, e_fine])
    d_rep = np.sqrt(edges[:-1] * edges[1:])
    return edges, d_rep


EDGES_40, D_REP_40 = build_40bin_grid()


def passing_fraction_40(w: np.ndarray, d_target: float, edges: np.ndarray = EDGES_40) -> float:
    if d_target >= float(edges[0]):
        return 100.0
    if d_target <= float(edges[-1]):
        return 0.0
    total = 0.0
    for i in range(len(w)):
        et = float(edges[i])
        eb = float(edges[i + 1])
        if et <= d_target:
            total += float(w[i])
        elif eb < d_target < et:
            total += float(w[i]) * (math.log(d_target / eb) / math.log(et / eb))
    return 100.0 * total


def _log_overlap(e_top: float, e_bot: float, a_hi: float, a_lo: float) -> float:
    hi = min(e_top, a_hi)
    lo = max(e_bot, a_lo)
    if hi <= lo or a_hi <= a_lo:
        return 0.0
    return math.log(hi / lo) / math.log(a_hi / a_lo)


def _sieve_cut(d_hi_mm: float, d_lo_mm: float, p_over: float, p_under: float, p_dust: float) -> np.ndarray:
    d_lo = max(1000.0 * d_lo_mm, 0.8)
    d_hi = max(1000.0 * d_hi_mm, d_lo + 20.0)
    f_over = min(max(p_over / 100.0, 0.0), 0.40)
    f_under = min(max(p_under / 100.0, 0.0), 0.55)
    f_dust = min(max(p_dust / 100.0, 0.0), 0.25)
    f_main = max(0.05, 1.0 - f_over - f_under - f_dust)
    d_over_hi = min(float(EDGES_40[0]), 1.45 * d_hi)
    d_under_lo = max(75.0, 0.35 * d_lo) if d_lo > 80.0 else max(15.0, 0.35 * d_lo)
    w = np.zeros(N_BINS_40, dtype=float)
    for i in range(N_BINS_40):
        et, eb = float(EDGES_40[i]), float(EDGES_40[i + 1])
        w[i] = (
            f_main * _log_overlap(et, eb, d_hi, d_lo)
            + f_over * _log_overlap(et, eb, d_over_hi, d_hi)
            + f_under * _log_overlap(et, eb, d_lo, d_under_lo)
            + f_dust * _log_overlap(et, eb, 75.0, 2.0)
        )
    return w / max(float(np.sum(w)), 1e-12)


def build_default_stage04_hot_psd() -> np.ndarray:
    """Self-contained replica of Stage 04 Case 1 default hot_psd_40."""
    p_c = _sieve_cut(8.0, 5.0, 3.0, 6.0, 0.4)
    p_m = _sieve_cut(5.0, 2.0, 4.0, 7.0, 0.8)
    p_f = _sieve_cut(2.0, 0.075, 4.0, 0.0, 6.0)
    p_bs = 0.60 * _sieve_cut(8.0, 4.0, 3.0, 5.0, 0.5) + 0.40 * _sieve_cut(4.0, 1.0, 4.0, 6.0, 1.5)
    p_bs /= np.sum(p_bs)
    p_gs_cold = _sieve_cut(5.0, 0.5, 4.0, 8.0, 2.0)

    e_fine = EDGES_40[N_COARSE:]
    d_star = 75.0 / ((-math.log(0.35)) ** (1.0 / 0.902))
    denom = 1.0 - math.exp(-((float(e_fine[0]) / d_star) ** 0.902))
    F_e = (1.0 - np.exp(-((e_fine / d_star) ** 0.902))) / max(denom, 1e-12)
    w_mill_28 = np.maximum(np.concatenate([F_e[:-2] - F_e[1:-1], [F_e[-2]]]), 0.0)
    w_mill_28 /= np.sum(w_mill_28)
    p_mill = np.zeros(N_BINS_40, dtype=float)
    p_mill[N_COARSE:] = w_mill_28

    denom_sq = math.sqrt(2.0) * math.log(2.15)
    F_bh = np.array([0.5 * (1.0 + math.erf(math.log(max(float(x), 1e-6) / 8.63) / denom_sq)) for x in e_fine])
    w_bh_28 = np.maximum(np.concatenate([(F_bh[:-2] - F_bh[1:-1]) / F_bh[0], [F_bh[-2] / F_bh[0]]]), 0.0)
    w_bh_28 /= np.sum(w_bh_28)
    p_bh = np.zeros(N_BINS_40, dtype=float)
    p_bh[N_COARSE:] = w_bh_28

    p_agg_ref = (24.0 * p_c + 16.0 * p_m + 10.0 * p_f + 20.0 * p_bs) / 70.0
    p_gs_disint = 0.72 * p_agg_ref + 0.28 * p_mill
    p_gs_hot = 0.18 * p_gs_cold + 0.82 * p_gs_disint
    p_gs_hot /= np.sum(p_gs_hot)

    m_gs_skel = 3.0 * (1.0 - 0.70 * 0.145)
    m_tot = 24.0 * p_c + 16.0 * p_m + 10.0 * p_f + 23.5 * p_mill + 3.5 * p_bh + m_gs_skel * p_gs_hot + 20.0 * p_bs
    return m_tot / np.sum(m_tot)


def _precompute_cpm():
    d = D_REP_40
    b_mat = np.zeros((N_BINS_40, N_BINS_40), dtype=float)
    a_mat = np.zeros((N_BINS_40, N_BINS_40), dtype=float)
    for i in range(N_BINS_40):
        for j in range(N_BINS_40):
            if j < i:
                b_mat[i, j] = 1.0 - ((1.0 - d[i] / d[j]) ** 1.50)
            elif j > i:
                a_mat[i, j] = np.sqrt(1.0 - ((1.0 - d[j] / d[i]) ** 1.02))
    return b_mat, a_mat


_B_MAT_40, _A_MAT_40 = _precompute_cpm()
_REF_SPHERICITY_40 = np.array(
    [0.72 if i < 12 else (0.76 if i < 26 else 0.70) for i in range(N_BINS_40)], dtype=float
)


def solve_cpm_packing_40(y_vol: np.ndarray, K_cpm: float = 9.0) -> float:
    d = D_REP_40
    beta = np.clip(
        0.56 + 0.18 * (_REF_SPHERICITY_40 - 0.65) - 0.11 / (1.0 + ((d / 12.0) ** 1.3)),
        0.36,
        0.74,
    )
    active = y_vol > 1e-10
    if not np.any(active):
        return 0.75
    wall_mask = np.tril(np.ones((N_BINS_40, N_BINS_40), dtype=bool), k=-1)
    loos_mask = np.triu(np.ones((N_BINS_40, N_BINS_40), dtype=bool), k=1)
    wall_term = (1.0 - beta[:, None]) + _B_MAT_40 * (beta[:, None] * (1.0 - 1.0 / beta[None, :]))
    loos_term = 1.0 - _A_MAT_40 * (beta[:, None] / beta[None, :])
    wall_sum = np.sum(np.where(wall_mask, wall_term * y_vol[None, :], 0.0), axis=1)
    loos_sum = np.sum(np.where(loos_mask, loos_term * y_vol[None, :], 0.0), axis=1)
    gamma = beta / np.maximum(1e-6, 1.0 - wall_sum - loos_sum)
    y_act, b_act, g_act = y_vol[active], beta[active], gamma[active]
    lo, hi = 0.10, 0.9999 * float(np.min(g_act))
    for _ in range(36):
        mid = 0.5 * (lo + hi)
        if float(np.sum((y_act / b_act) / ((1.0 / mid) - (1.0 / g_act)))) < K_cpm:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)
