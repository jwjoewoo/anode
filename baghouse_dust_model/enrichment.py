from __future__ import annotations

import math
from typing import Dict
import numpy as np

from .psd_kernels import quantile_diameter
from .schemas import BaghouseStreamsInput, UpstreamFinesBaseInput


def clip_val(v: float, lo: float, hi: float) -> float:
    return min(max(float(v), lo), hi)


def blaine_ssa(w: np.ndarray, d: np.ndarray, psi: float, rho_true: float) -> float:
    return float(np.sum(w * (6.0e4 / (psi * rho_true * np.maximum(d, 1.2)))) * 1.28)


def compute_dust_properties_and_enrichment(
    base: UpstreamFinesBaseInput,
    streams: BaghouseStreamsInput,
    e: np.ndarray,
    d: np.ndarray,
    psd_info: Dict[str, object],
) -> Dict[str, float]:
    w_dust: np.ndarray = psd_info["w_dust"]
    w_a: np.ndarray = psd_info["w_a"]
    w_b: np.ndarray = psd_info["w_b"]
    s_a = float(psd_info["s_a"])
    s_b = float(psd_info["s_b"])
    s_c = float(psd_info["s_c"])

    d50 = quantile_diameter(w_dust, e, 0.50)
    d50_a = quantile_diameter(w_a, e, 0.50)
    d50_b = quantile_diameter(w_b, e, 0.50)

    f_puff = base.over_puffed_pct / 100.0
    wm = base.moisture_dust_wt_pct

    psi_dust = clip_val(0.54 + 0.0035 * d50 - 0.03 * f_puff, 0.50, 0.68)
    ssa_dust = blaine_ssa(w_dust, d, psi_dust, base.rho_true_g_cm3)

    hr = clip_val(1.22 + 4.2 / (d50 + 3.5) + 0.08 * (wm / 0.5), 1.20, 1.85)
    eps_tapped = clip_val(0.56 + 0.14 * (0.65 - psi_dust) + 0.95 / (d50 + 6.0), 0.48, 0.74)
    rho_tapped = (1.0 - eps_tapped) * base.rho_true_g_cm3
    rho_loose = rho_tapped / hr
    tau_agg_crit = 1.85 * ((ssa_dust / 10000.0) ** 1.4) * (1.0 + 0.65 * wm)

    e_ash_a = 1.35 + 1.15 * math.exp(-d50_a / 18.0)
    e_ash_b = 1.35 + 1.15 * math.exp(-d50_b / 18.0)
    e_org = 1.0 + 0.35 * f_puff * math.exp(-d50 / 20.0)

    ash_dust = s_a * (base.Ash_coke_wt_pct * e_ash_a) + s_b * (base.Ash_coke_wt_pct * e_ash_b) + s_c * streams.Ash_butt_dust_wt_pct
    na_dust = s_a * (1.18 * base.Na_coke_ppm) + s_b * (1.25 * base.Na_coke_ppm) + s_c * streams.Na_butt_dust_ppm
    fe_dust = s_a * base.Fe_mill_dust_ppm * (0.6 + 0.4 * e_ash_a) + s_b * (base.Fe_coke_base_ppm * e_ash_b) + s_c * streams.Fe_butt_dust_ppm
    v_dust = (s_a + s_b) * (base.V_coke_ppm * e_org) + 0.95 * s_c * base.V_coke_ppm
    s_dust = (s_a + s_b) * (base.S_coke_wt_pct * e_org) + 0.92 * s_c * base.S_coke_wt_pct

    return {
        "d50": d50,
        "psi_dust": psi_dust,
        "ssa_dust": ssa_dust,
        "hr": hr,
        "rho_tapped": rho_tapped,
        "rho_loose": rho_loose,
        "tau_agg_crit": tau_agg_crit,
        "ash_dust": ash_dust,
        "na_dust": na_dust,
        "fe_dust": fe_dust,
        "v_dust": v_dust,
        "s_dust": s_dust,
    }
