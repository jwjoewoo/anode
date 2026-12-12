from __future__ import annotations

import math
from typing import Optional, Tuple
import numpy as np


N_BINS_40 = 40
N_COARSE = 12
N_FINE = 28


def build_40bin_grid() -> Tuple[np.ndarray, np.ndarray]:
    """Build 40-bin dual-segment log grid (0..11: 20000->2000 um; 12..39: 2000->0.8 um)."""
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
        e_top = float(edges[i])
        e_bot = float(edges[i + 1])
        if e_top <= d_target:
            total += float(w[i])
        elif e_bot < d_target < e_top:
            total += float(w[i]) * (math.log(d_target / e_bot) / math.log(e_top / e_bot))
    return 100.0 * total


def _log_overlap(e_top: float, e_bot: float, a_hi: float, a_lo: float) -> float:
    hi = min(e_top, a_hi)
    lo = max(e_bot, a_lo)
    if hi <= lo or a_hi <= a_lo:
        return 0.0
    return math.log(hi / lo) / math.log(a_hi / a_lo)


def build_sieve_cut_psd(
    d_hi_mm: float,
    d_lo_mm: float,
    p_over: float,
    p_under: float,
    p_dust75: float,
    edges: np.ndarray = EDGES_40,
) -> np.ndarray:
    d_lo = max(1000.0 * d_lo_mm, 0.8)
    d_hi = max(1000.0 * d_hi_mm, d_lo + 20.0)
    f_over = min(max(p_over / 100.0, 0.0), 0.40)
    f_under = min(max(p_under / 100.0, 0.0), 0.55)
    f_dust = min(max(p_dust75 / 100.0, 0.0), 0.25)
    f_main = max(0.05, 1.0 - f_over - f_under - f_dust)

    d_over_hi = min(float(edges[0]), 1.45 * d_hi)
    d_under_lo = max(75.0, 0.35 * d_lo) if d_lo > 80.0 else max(15.0, 0.35 * d_lo)

    w = np.zeros(N_BINS_40, dtype=float)
    for i in range(N_BINS_40):
        et = float(edges[i])
        eb = float(edges[i + 1])
        w[i] = (
            f_main * _log_overlap(et, eb, d_hi, d_lo)
            + f_over * _log_overlap(et, eb, d_over_hi, d_hi)
            + f_under * _log_overlap(et, eb, d_lo, d_under_lo)
            + f_dust * _log_overlap(et, eb, 75.0, 2.0)
        )
    s = float(np.sum(w))
    return w / max(s, 1e-12)


def embed_28_into_40(w_28: np.ndarray) -> np.ndarray:
    out = np.zeros(N_BINS_40, dtype=float)
    arr = np.maximum(np.asarray(w_28, dtype=float), 0.0)
    arr /= max(float(np.sum(arr)), 1e-12)
    out[N_COARSE:] = arr
    return out


def default_mill_psd_28(n_rr: float = 0.902, edges: np.ndarray = EDGES_40) -> np.ndarray:
    e_fine = edges[N_COARSE:]
    d_star = 75.0 / ((-math.log(0.35)) ** (1.0 / n_rr))
    denom = 1.0 - math.exp(-((float(e_fine[0]) / d_star) ** n_rr))
    F_e = (1.0 - np.exp(-((e_fine / d_star) ** n_rr))) / max(denom, 1e-12)
    w = np.empty(N_FINE, dtype=float)
    w[:-1] = F_e[:-2] - F_e[1:-1]
    w[-1] = F_e[-2]
    w = np.maximum(w, 0.0)
    return w / np.sum(w)


def default_baghouse_psd_28(d50: float = 8.63, sigma_g: float = 2.15, edges: np.ndarray = EDGES_40) -> np.ndarray:
    e_fine = edges[N_COARSE:]
    denom_sqrt2 = math.sqrt(2.0) * math.log(sigma_g)
    F_e = np.array(
        [0.5 * (1.0 + math.erf(math.log(max(float(x), 1e-6) / d50) / denom_sqrt2)) for x in e_fine],
        dtype=float,
    )
    f0 = max(float(F_e[0]), 1e-12)
    w = np.empty(N_FINE, dtype=float)
    w[:-1] = (F_e[:-2] - F_e[1:-1]) / f0
    w[-1] = F_e[-2] / f0
    w = np.maximum(w, 0.0)
    return w / np.sum(w)
