from __future__ import annotations

import math
from typing import Dict, Tuple
import numpy as np

from .schemas import BaghouseStreamsInput, UpstreamFinesBaseInput

M_BINS = 28
D_MAX_UM = 2000.0
D_MIN_UM = 0.8


def build_shared_28_grid() -> Tuple[np.ndarray, np.ndarray]:
    r = (D_MIN_UM / D_MAX_UM) ** (1.0 / M_BINS)
    e = D_MAX_UM * (r ** np.arange(M_BINS + 1, dtype=float))
    d = np.sqrt(e[:-1] * e[1:])
    return e, d


def passing_fraction(w: np.ndarray, e: np.ndarray, d_target: float) -> float:
    if d_target >= float(e[0]):
        return 1.0
    if d_target <= float(e[-1]):
        return 0.0
    for i in range(M_BINS):
        if e[i] >= d_target >= e[i + 1]:
            theta = (math.log(d_target) - math.log(float(e[i + 1]))) / (
                math.log(float(e[i])) - math.log(float(e[i + 1]))
            )
            if i == M_BINS - 1:
                return theta * float(w[M_BINS - 1])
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


def build_rr_anchored_psd(e: np.ndarray, p75_anchor: float, n_rr: float) -> np.ndarray:
    d_star = 75.0 / ((-math.log(1.0 - p75_anchor)) ** (1.0 / n_rr))
    denom = 1.0 - math.exp(-((float(e[0]) / d_star) ** n_rr))
    F_e = (1.0 - np.exp(-((e / d_star) ** n_rr))) / max(denom, 1e-12)
    w = np.empty(M_BINS, dtype=float)
    w[:-1] = F_e[:-2] - F_e[1:-1]
    w[-1] = F_e[-2]
    w = np.maximum(w, 0.0)
    w /= np.sum(w)
    return w


def build_lognormal_psd(e: np.ndarray, d50: float, d90: float) -> np.ndarray:
    ln_sg = math.log(max(d90 / max(d50, 1e-6), 1.15)) / 1.2815515655
    denom_sqrt2 = math.sqrt(2.0) * ln_sg
    F_e = np.array(
        [0.5 * (1.0 + math.erf(math.log(max(float(x), 1e-6) / d50) / denom_sqrt2)) for x in e],
        dtype=float,
    )
    f0 = max(float(F_e[0]), 1e-12)
    w = np.empty(M_BINS, dtype=float)
    w[:-1] = (F_e[:-2] - F_e[1:-1]) / f0
    w[-1] = F_e[-2] / f0
    w = np.maximum(w, 0.0)
    w /= np.sum(w)
    return w


def generate_dust_psds(
    base: UpstreamFinesBaseInput,
    streams: BaghouseStreamsInput,
    e: np.ndarray,
    d: np.ndarray,
    w_mill: np.ndarray,
) -> Dict[str, object]:
    m_a = max(0.0, float(streams.M_stream_mill_kg_h))
    m_b = max(0.0, float(streams.M_stream_screen_kg_h))
    m_c = max(0.0, float(streams.M_stream_butt_kg_h)) if streams.butt_stream_enabled else 0.0
    m_tot = max(m_a + m_b + m_c, 1e-6)
    s_a, s_b, s_c = m_a / m_tot, m_b / m_tot, m_c / m_tot

    if streams.psd_mode == "mechanistic_kernel":
        a_pre = streams.pre_separator_leak_frac
        a_tear = streams.bag_tear_loss_frac
        eta_bag = (1.0 - a_tear) * (1.0 - 0.008 * np.exp(-d / 1.5))

        d50_cyc = 13.5 * math.sqrt(18.0 / max(streams.v_cyclone_in_m_s, 2.0))
        eta_cyc = 1.0 / (1.0 + ((d50_cyc / d) ** 2.35))
        w_a_raw = w_mill * ((1.0 - a_pre) * (1.0 - eta_cyc) + a_pre) * eta_bag
        w_a = w_a_raw / max(float(np.sum(w_a_raw)), 1e-12)

        w_src = build_rr_anchored_psd(e, 0.35, 0.85)

        def hood_cut(v_hood: float) -> np.ndarray:
            d50_elut = 24.0 * ((max(v_hood, 0.2) / 1.8) ** 0.58)
            pi_hood = 1.0 / (1.0 + ((d / d50_elut) ** 2.6))
            raw = w_src * ((1.0 - a_pre) * pi_hood + a_pre) * eta_bag
            return raw / max(float(np.sum(raw)), 1e-12)

        w_b = hood_cut(streams.v_hood_screen_m_s)
        w_c = hood_cut(streams.v_hood_butt_m_s) if m_c > 0.0 else w_b
    else:
        w_a = build_lognormal_psd(e, streams.D50_A_um, streams.D90_A_um)
        w_b = build_lognormal_psd(e, streams.D50_B_um, streams.D90_B_um)
        w_c = build_lognormal_psd(e, streams.D50_C_um, streams.D90_C_um) if m_c > 0.0 else w_b

    w_dust = s_a * w_a + s_b * w_b + s_c * w_c
    w_dust /= np.sum(w_dust)
    return {
        "s_a": s_a,
        "s_b": s_b,
        "s_c": s_c,
        "m_tot": m_a + m_b + m_c,
        "w_a": w_a,
        "w_b": w_b,
        "w_c": w_c,
        "w_dust": w_dust,
    }
