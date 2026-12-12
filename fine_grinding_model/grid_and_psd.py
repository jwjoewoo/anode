from __future__ import annotations

import math
from typing import Tuple
import numpy as np

from .schemas import CalcinedCokeFeedInput, GrindingSolverConfig


def build_log_grid(cfg: GrindingSolverConfig) -> Tuple[np.ndarray, np.ndarray]:
    """Return edges (M+1) and geometric center diameters d (M) in um from coarse to fine."""
    M = cfg.M_bins
    r = (cfg.d_min_um / cfg.d_max_um) ** (1.0 / M)
    e = cfg.d_max_um * (r ** np.arange(M + 1, dtype=float))
    d = np.sqrt(e[:-1] * e[1:])
    return e, d


def build_feed_psd(feed: CalcinedCokeFeedInput, e: np.ndarray) -> np.ndarray:
    M = len(e) - 1
    n_feed = feed.feed_rr_n
    if feed.feed_fines_lt_75um_pct is not None and feed.feed_fines_lt_75um_pct > 0.5:
        f75 = min(max(feed.feed_fines_lt_75um_pct / 100.0, 0.01), 0.85)
        d_star = 75.0 / ((-math.log(1.0 - f75)) ** (1.0 / n_feed))
    else:
        d_star = feed.feed_d50_um / (math.log(2.0) ** (1.0 / n_feed))

    denom = 1.0 - math.exp(-((e[0] / d_star) ** n_feed))
    F_e = (1.0 - np.exp(-((e / d_star) ** n_feed))) / max(denom, 1e-12)
    f = np.empty(M, dtype=float)
    f[:-1] = F_e[:-2] - F_e[1:-1]
    f[-1] = F_e[-2]
    f = np.maximum(f, 0.0)
    f /= np.sum(f)
    return f


def passing_fraction(w: np.ndarray, e: np.ndarray, d_target: float) -> float:
    M = len(w)
    if d_target >= float(e[0]):
        return 1.0
    if d_target <= float(e[-1]):
        return 0.0
    for i in range(M):
        if e[i] >= d_target >= e[i + 1]:
            theta = (math.log(d_target) - math.log(float(e[i + 1]))) / (
                math.log(float(e[i])) - math.log(float(e[i + 1]))
            )
            if i == M - 1:
                return theta * float(w[M - 1])
            return float(np.sum(w[i + 1:])) + theta * float(w[i])
    return 0.0


def quantile_diameter(w: np.ndarray, e: np.ndarray, p: float) -> float:
    lo = math.log(float(e[-1]))
    hi = math.log(float(e[0]))
    for _ in range(32):
        mid = 0.5 * (lo + hi)
        if passing_fraction(w, e, math.exp(mid)) < p:
            lo = mid
        else:
            hi = mid
    return math.exp(0.5 * (lo + hi))
