from __future__ import annotations

import math
from typing import Dict
import numpy as np

from .grid_40bin import build_sieve_cut_psd, passing_fraction_40
from .schemas import RecipeWeightsInput, ScrapPropertiesInput, VirginAggregatesAndFinesInput


def assemble_cold_and_hot_skeleton(
    weights_norm: Dict[str, float],
    agg: VirginAggregatesAndFinesInput,
    scrap: ScrapPropertiesInput,
    p_mill_40: np.ndarray,
    p_bh_40: np.ndarray,
) -> Dict[str, object]:
    def _norm(v) -> np.ndarray:
        arr = np.maximum(np.asarray(v, dtype=float), 0.0)
        return arr / max(float(np.sum(arr)), 1e-12)

    # Screen-product PSDs (from crushing_screening_model) override legacy sieve-cut assumptions
    if agg.screen_psd_coarse_40 is not None:
        p_coarse = _norm(agg.screen_psd_coarse_40)
    else:
        p_coarse = build_sieve_cut_psd(
            agg.coarse_d_high_mm, agg.coarse_d_low_mm, agg.coarse_oversize_pct, agg.coarse_undersize_pct, 0.4
        )
    if agg.screen_psd_medium_40 is not None:
        p_med = _norm(agg.screen_psd_medium_40)
    else:
        p_med = build_sieve_cut_psd(
            agg.medium_d_high_mm, agg.medium_d_low_mm, agg.medium_oversize_pct, agg.medium_undersize_pct, 0.8
        )
    if agg.screen_psd_fine_40 is not None:
        p_fine = _norm(agg.screen_psd_fine_40)
    else:
        p_fine = build_sieve_cut_psd(
            agg.fine_d_high_mm, agg.fine_d_low_mm, agg.fine_oversize_pct, 0.0, agg.fine_lt75um_pct
        )

    p_bs_c = build_sieve_cut_psd(scrap.bs_coarse_hi_mm, scrap.bs_coarse_lo_mm, 3.0, 5.0, 0.5)
    p_bs_f = build_sieve_cut_psd(scrap.bs_fine_hi_mm, scrap.bs_fine_lo_mm, 4.0, 6.0, 1.5)
    p_bs = scrap.bs_coarse_share * p_bs_c + (1.0 - scrap.bs_coarse_share) * p_bs_f
    p_bs /= np.sum(p_bs)

    p_gs_cold = build_sieve_cut_psd(scrap.gs_d_high_mm, scrap.gs_d_low_mm, 4.0, 8.0, 2.0)

    Wc = weights_norm["coarse"]
    Wm = weights_norm["medium"]
    Wf = weights_norm["fine"]
    Wmf = weights_norm["mill"]
    Wbh = weights_norm["bh"]
    Wgs = weights_norm["gs"]
    Wbs = weights_norm["bs"]

    # Green scrap dual-state split
    w_p_gs = scrap.gs_pitch_content_wt_pct / 100.0
    m_pitch_old = Wgs * w_p_gs
    m_pitch_remelt = scrap.gs_pitch_remelt_efficiency * m_pitch_old
    m_gs_skel = Wgs - m_pitch_remelt

    agg_sum = max(Wc + Wm + Wf + Wbs, 1e-6)
    p_agg_ref = (Wc * p_coarse + Wm * p_med + Wf * p_fine + Wbs * p_bs) / agg_sum
    p_gs_disint = (1.0 - scrap.gs_internal_fines_frac) * p_agg_ref + scrap.gs_internal_fines_frac * p_mill_40
    beta_disint = scrap.gs_hot_disintegration_frac
    p_gs_hot = (1.0 - beta_disint) * p_gs_cold + beta_disint * p_gs_disint
    p_gs_hot /= np.sum(p_gs_hot)

    m_cold = (
        Wc * p_coarse + Wm * p_med + Wf * p_fine
        + Wmf * p_mill_40 + Wbh * p_bh_40
        + Wgs * p_gs_cold + Wbs * p_bs
    )
    w_cold_40 = m_cold / np.sum(m_cold)

    m_coke_hot = (
        Wc * p_coarse + Wm * p_med + Wf * p_fine
        + Wmf * p_mill_40 + Wbh * p_bh_40
        + m_gs_skel * p_gs_hot
    )
    m_bs_hot = Wbs * p_bs
    m_tot_hot = m_coke_hot + m_bs_hot
    m_skel_hot = float(np.sum(m_tot_hot))
    w_hot_40 = m_tot_hot / m_skel_hot

    p4000 = passing_fraction_40(w_hot_40, 4000.0)
    p75 = passing_fraction_40(w_hot_40, 75.0)
    andreasen_q = math.log(max(p4000, 1e-3) / max(p75, 1e-3)) / math.log(4000.0 / 75.0)

    return {
        "p_coarse": p_coarse,
        "p_med": p_med,
        "p_fine": p_fine,
        "p_bs": p_bs,
        "p_gs_hot": p_gs_hot,
        "w_cold_40": w_cold_40,
        "w_hot_40": w_hot_40,
        "m_coke_hot": m_coke_hot,
        "m_bs_hot": m_bs_hot,
        "m_tot_hot": m_tot_hot,
        "m_skel_hot": m_skel_hot,
        "m_gs_skel": m_gs_skel,
        "m_pitch_remelt": m_pitch_remelt,
        "andreasen_q": andreasen_q,
    }
