from __future__ import annotations

import math
from typing import Dict, List
import numpy as np

from .breakage import clip_val
from .grid_and_psd import passing_fraction, quantile_diameter
from .schemas import CalcinedCokeFeedInput, CircuitOperatingInput, FineGrindingOutput


def build_grinding_output(
    feed: CalcinedCokeFeedInput,
    op: CircuitOperatingInput,
    e: np.ndarray,
    d: np.ndarray,
    Q_air_m3_h: float,
    N_sep_rpm_used: float,
    sol: Dict[str, object],
) -> FineGrindingOutput:
    m_prod_all: np.ndarray = sol["m_prod_all"]
    M_feed_s = float(sol["M_feed_s"])
    M_tot_in = float(sol["M_tot_in"])

    m_prod_tot = np.sum(m_prod_all, axis=0)
    mass_balance_error = abs(float(np.sum(m_prod_tot)) - M_feed_s) / max(M_feed_s, 1e-12)
    w_prod = m_prod_tot / np.sum(m_prod_tot)

    p75 = 100.0 * passing_fraction(w_prod, e, 75.0)
    p45 = 100.0 * passing_fraction(w_prod, e, 45.0)
    p10 = 100.0 * passing_fraction(w_prod, e, 10.0)

    d10 = quantile_diameter(w_prod, e, 0.10)
    d25 = quantile_diameter(w_prod, e, 0.25)
    d50 = quantile_diameter(w_prod, e, 0.50)
    d75 = quantile_diameter(w_prod, e, 0.75)
    d90 = quantile_diameter(w_prod, e, 0.90)

    n_rr = (math.log(-math.log(0.25)) - math.log(-math.log(0.75))) / max(
        math.log(d75 / max(d25, 1e-6)), 1e-6
    )

    clr = (M_tot_in - M_feed_s) / M_feed_s
    eta2 = clip_val(feed.over_puffed_pct / 100.0, 0.0, 0.95)
    if op.mill_type == "ball_mill":
        psi = clip_val(0.77 + 0.012 * math.log(1.0 + clr) - 0.04 * eta2, 0.62, 0.86)
    else:
        psi = clip_val(0.65 + 0.008 * math.log(1.0 + clr) - 0.05 * eta2, 0.55, 0.74)

    blaine_ssa = float(
        np.sum(w_prod * (6.0e4 / (psi * feed.rho_true_g_cm3 * np.maximum(d, 1.2)))) * 1.28
    )
    eps_pack_dust = clip_val(
        0.375 + 0.075 * (n_rr - 0.92) + 0.24 * (0.78 - psi),
        0.28,
        0.54,
    )
    pitch_shift = 0.55 * ((blaine_ssa - 3850.0) / 1000.0) + 4.5 * (eps_pack_dust - 0.375)

    mech = sol["mech"]
    P_shaft = float(mech["P_shaft"])
    dP_mill = float(mech["dP_mill"])
    M_holdup = float(mech["M_holdup"])
    U_fill = float(mech["U_fill"])
    I_vib = float(mech["I_vib"])

    Q_air_s = Q_air_m3_h / 3600.0
    P_fan = (Q_air_s * (dP_mill + 1600.0)) / (1000.0 * 0.72)
    E_spec = (P_shaft + P_fan) / op.M_feed_t_h

    if op.mill_type == "ball_mill":
        delta_fe = (P_shaft / op.M_feed_t_h) * 0.85 * (1.0 + 1.8 * max(0.75 - U_fill, 0.0))
    else:
        delta_fe = (P_shaft / op.M_feed_t_h) * 0.14 * (1.0 + 0.8 * I_vib)

    mask10 = d <= 10.0
    denom10 = float(np.sum(m_prod_all[:, mask10]))
    puffed_in_lt10 = 100.0 * float(np.sum(m_prod_all[2, mask10])) / denom10 if denom10 > 1e-12 else 0.0

    mask75 = d > 75.0
    denom75 = float(np.sum(m_prod_all[:, mask75]))
    under_in_gt75 = 100.0 * float(np.sum(m_prod_all[1, mask75])) / denom75 if denom75 > 1e-12 else 0.0

    risk_flags: List[str] = []
    if p10 > 18.5 or blaine_ssa > 4500.0:
        risk_flags.append("ULTRAFINE_OVERGRINDING_RISK")
    if n_rr > 1.35 and psi < 0.70:
        risk_flags.append("NARROW_ANGULAR_PASTE_STIFFNESS")
    if op.mill_type == "ball_mill" and U_fill > 1.45:
        risk_flags.append("BALL_MILL_CHOKED_CUSHIONING")
    if op.mill_type == "ball_mill" and (U_fill < 0.70 or delta_fe > 45.0):
        risk_flags.append("BALL_MILL_STARVED_IRON_WEAR")
    if op.mill_type == "vertical_roller_mill" and I_vib > 0.35:
        risk_flags.append("VRM_BED_VIBRATION_RISK")
    if puffed_in_lt10 >= feed.over_puffed_pct + 5.0:
        risk_flags.append("SELECTIVE_MATRIX_CONTAMINATION")

    return FineGrindingOutput(
        minus_75um_pct=round(p75, 2),
        minus_45um_pct=round(p45, 2),
        minus_10um_pct=round(p10, 2),
        D10_um=round(d10, 2),
        D25_um=round(d25, 2),
        D50_um=round(d50, 2),
        D75_um=round(d75, 2),
        D90_um=round(d90, 2),
        rosin_rammler_n=round(n_rr, 3),
        psd_bins_um=[round(float(v), 4) for v in d],
        psd_mass_frac=[float(v) for v in w_prod],
        sphericity=round(psi, 4),
        blaine_ssa_cm2_g=round(blaine_ssa, 1),
        dust_packing_voidage=round(eps_pack_dust, 4),
        matrix_pitch_demand_shift_wt_pct=round(pitch_shift, 3),
        N_sep_rpm_used=round(N_sep_rpm_used, 2),
        d50_sep_um=round(float(sol["d50_sep"]), 2),
        circulating_load_pct=round(100.0 * clr, 2),
        dP_mill_Pa=round(dP_mill, 1),
        mill_holdup_kg=round(M_holdup, 1),
        P_shaft_kW=round(P_shaft, 2),
        specific_energy_kWh_t=round(E_spec, 2),
        delta_Fe_wear_ppm=round(delta_fe, 2),
        Fe_out_total_ppm=round(feed.Fe_feed_ppm + delta_fe, 2),
        puffed_in_ultrafines_lt10um_pct=round(puffed_in_lt10, 2),
        under_calcined_in_coarse_gt75um_pct=round(under_in_gt75, 2),
        mass_balance_error=mass_balance_error,
        risk_flags=risk_flags,
    )
