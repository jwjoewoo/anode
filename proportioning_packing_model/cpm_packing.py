from __future__ import annotations

import numpy as np
from .grid_40bin import D_REP_40, N_BINS_40


def _precompute_cpm_interactions():
    d = D_REP_40
    # Wall effect b_ij for j < i (d_j > d_i)
    b_mat = np.zeros((N_BINS_40, N_BINS_40), dtype=float)
    # Loosening effect a_ij for j > i (d_j < d_i)
    a_mat = np.zeros((N_BINS_40, N_BINS_40), dtype=float)
    for i in range(N_BINS_40):
        for j in range(N_BINS_40):
            if j < i:
                b_mat[i, j] = 1.0 - ((1.0 - d[i] / d[j]) ** 1.50)
            elif j > i:
                a_mat[i, j] = np.sqrt(1.0 - ((1.0 - d[j] / d[i]) ** 1.02))
    return b_mat, a_mat


_B_MAT_40, _A_MAT_40 = _precompute_cpm_interactions()


def solve_cpm_packing(y_vol: np.ndarray, sphericity_vec: np.ndarray, K_cpm: float = 9.0) -> float:
    """Solve De Larrard 40-bin Compressible Packing Model implicit equation for Phi_pack."""
    d = D_REP_40
    beta = np.clip(
        0.56 + 0.18 * (sphericity_vec - 0.65) - 0.11 / (1.0 + ((d / 12.0) ** 1.3)),
        0.36,
        0.74,
    )

    active = y_vol > 1e-10
    if not np.any(active):
        return 0.75

    # Vectorized gamma_i computation
    # Wall term matrix W_ij = 1 - beta[i] + b_ij * beta[i] * (1 - 1/beta[j]) for j < i
    wall_term = (1.0 - beta[:, None]) + _B_MAT_40 * (beta[:, None] * (1.0 - 1.0 / beta[None, :]))
    wall_mask = np.tril(np.ones((N_BINS_40, N_BINS_40), dtype=bool), k=-1)
    wall_sum = np.sum(np.where(wall_mask, wall_term * y_vol[None, :], 0.0), axis=1)

    # Loosening term matrix L_ij = 1 - a_ij * beta[i] / beta[j] for j > i
    loos_term = 1.0 - _A_MAT_40 * (beta[:, None] / beta[None, :])
    loos_mask = np.triu(np.ones((N_BINS_40, N_BINS_40), dtype=bool), k=1)
    loos_sum = np.sum(np.where(loos_mask, loos_term * y_vol[None, :], 0.0), axis=1)

    denom = np.maximum(1e-6, 1.0 - wall_sum - loos_sum)
    gamma = beta / denom

    y_act = y_vol[active]
    b_act = beta[active]
    g_act = gamma[active]
    g_min = float(np.min(g_act))

    lo = 0.10
    hi = 0.9999 * g_min
    for _ in range(36):
        mid = 0.5 * (lo + hi)
        val = float(np.sum((y_act / b_act) / ((1.0 / mid) - (1.0 / g_act))))
        if val < K_cpm:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)
