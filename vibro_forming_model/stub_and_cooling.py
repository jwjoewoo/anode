from __future__ import annotations

import math
from typing import List, Optional
import numpy as np

from .degassing_rebound import solve_degassing_and_rebound
from .schemas import (
    GreenAnodeFormingOutput,
    MoldGeometryInput,
    UpstreamPasteStateInput,
    VibroCompactorAndCoolingInput,
)
from .vibro_liquefaction import compute_cavity_pressure, solve_vibro_liquefaction


def simulate_vibro_forming(
    paste: Optional[UpstreamPasteStateInput] = None,
    mold: Optional[MoldGeometryInput] = None,
    vc: Optional[VibroCompactorAndCoolingInput] = None,
) -> GreenAnodeFormingOutput:
    paste = paste or UpstreamPasteStateInput()
    mold = mold or MoldGeometryInput()
    vc = vc or VibroCompactorAndCoolingInput()

    P_cavity = compute_cavity_pressure(vc)
    liq = solve_vibro_liquefaction(paste, mold, vc, P_cavity)
    reb = solve_degassing_and_rebound(paste, vc, P_cavity, liq)

    u: np.ndarray = liq["u"]
    V_green: np.ndarray = reb["V_green"]
    rho_green: np.ndarray = reb["rho_green"]
    M_paste_tot = float(reb["M_paste_tot"])
    V_true_paste_min = float(reb["V_true_paste_min"])
    I_lamination = float(reb["I_lamination"])

    V_green_bar = 0.1 * float(np.sum(0.5 * (V_green[:-1] + V_green[1:])))
    rho_green_avg = M_paste_tot / V_green_bar
    # Total porosity uses true solid density; inter-particle porosity uses apparent particle envelope + external binder
    green_porosity_pct = 100.0 * max(0.0, 1.0 - V_true_paste_min / V_green_bar)
    V_apparent_inter = float(reb["V_env_tot"]) + float(reb["V_pitch_ext"])
    green_inter_porosity_pct = 100.0 * max(0.0, 1.0 - V_apparent_inter / V_green_bar)
    green_intra_porosity_pct = max(0.0, green_porosity_pct - green_inter_porosity_pct)

    L, W, H = mold.length_mm, mold.width_mm, mold.target_height_mm
    V_block_net_m3 = (
        L * W * H - mold.n_stub_holes * math.pi * ((0.5 * mold.stub_diameter_mm) ** 2) * mold.stub_depth_mm
    ) * 1e-9
    M_block_kg = 1000.0 * rho_green_avg * V_block_net_m3

    idx_saddle = int(np.argmin(rho_green))
    rho_saddle = float(rho_green[idx_saddle])
    saddle_ratio = float(u[idx_saddle])
    vert_grad = float(np.max(rho_green) - np.min(rho_green))

    drho_stub = 0.007 + 0.145 * (mold.stub_depth_mm / 610.0) * (max(0.0, (76.0 - paste.plasticity_index_pct) / 35.0) ** 1.25)
    I_stub_crack = drho_stub / 0.024 + 0.35 * max(I_lamination - 0.50, 0.0)

    Gamma_0 = float(liq["Gamma_0"])
    I_bleed = (
        ((7.5 / max(paste.tau_yield_form_kPa, 1.8)) ** 1.3)
        * ((Gamma_0 / 8.5) ** 0.8)
        * ((vc.t_main_vib_s / 52.0) ** 0.6)
        * (1.0 + 0.45 * paste.false_free_pitch_L)
    )

    sigma_self = 9.80665 * rho_green_avg * (H / 1000.0)
    dH_slump = 0.0016 * H * ((sigma_self / max(paste.tau_yield_form_kPa, 1.5)) ** 2.1) * ((vc.t_transfer_to_water_s / 45.0) ** 0.7)

    L_half = 0.5 * min(W, H) / 1000.0
    Fo = (1.15e-6 * 60.0 * vc.t_water_cool_min) / (L_half * L_half)
    T_water = vc.T_cooling_water_C
    T_core_out = T_water + (paste.T_forming_inlet_C - T_water) * math.exp(-3.80 * (Fo ** 0.72))
    T_shell_out = T_water + (paste.T_forming_inlet_C - T_water) * math.exp(-14.0 * (Fo ** 0.62))
    T_bulk_out = 0.58 * T_shell_out + 0.42 * T_core_out

    min_liq_pct = 100.0 * float(np.min(liq["Theta_liq"]))
    max_pocket_P = float(np.max(reb["P_pocket"]))
    springback_pct = float(reb["height_springback_pct"])

    risk_flags: List[str] = []
    if vc.vacuum_enabled and P_cavity > 45.0:
        risk_flags.append("VACUUM_HOOD_SEAL_LEAK_DEGRADATION")
    if (not vc.vacuum_enabled) and vc.t_pre_vib_s < 6.0:
        risk_flags.append("NO_VACUUM_MISSING_PREVIB_DEGASSING")
    if I_lamination >= 1.0:
        risk_flags.append("HORIZONTAL_LAMINATION_CRACK_DEFECT")
    elif I_lamination >= 0.70:
        risk_flags.append("LATENT_SPRINGBACK_MICROCRACK_RISK")
    if min_liq_pct < 65.0:
        risk_flags.append("INCOMPLETE_VIBRO_LIQUEFACTION_CORE")
    if vert_grad > 0.028:
        risk_flags.append("EXCESSIVE_VERTICAL_DENSITY_GRADIENT")
    if I_stub_crack > 0.85:
        risk_flags.append("STUB_HOLE_COLLAR_SHEAR_CRACK_RISK")
    if I_bleed > 1.35:
        risk_flags.append("VIBRO_PITCH_BLEEDING_SEGREGATION")
    if dH_slump > 3.5:
        risk_flags.append("HOT_DEMOLD_CREEP_SLUMP_DEFORMATION")
    if T_bulk_out > paste.SP_effective_C - 28.0:
        risk_flags.append("INSUFFICIENT_WATER_COOLING_STACK_CREEP")

    return GreenAnodeFormingOutput(
        vacuum_enabled=vc.vacuum_enabled,
        effective_cavity_pressure_kPa=round(P_cavity, 2),
        peak_vibration_g=round(Gamma_0, 2),
        min_vibro_liquefaction_pct=round(min_liq_pct, 1),
        green_bulk_density_avg_g_cm3=round(rho_green_avg, 4),
        density_bottom_g_cm3=round(float(rho_green[0]), 4),
        density_saddle_min_g_cm3=round(rho_saddle, 4),
        saddle_height_ratio_z_H=round(saddle_ratio, 2),
        density_top_g_cm3=round(float(rho_green[-1]), 4),
        vertical_density_gradient_g_cm3=round(vert_grad, 4),
        vertical_density_profile_11=[round(float(x), 4) for x in rho_green],
        green_total_porosity_pct=round(green_porosity_pct, 2),
        green_block_net_mass_kg=round(M_block_kg, 1),
        max_trapped_pocket_pressure_kPa=round(max_pocket_P, 1),
        height_springback_pct=round(springback_pct, 2),
        lamination_stress_ratio=round(I_lamination, 3),
        stub_hole_crack_index=round(I_stub_crack, 3),
        pitch_bleeding_index=round(I_bleed, 3),
        hot_demold_slump_mm=round(dH_slump, 2),
        T_shell_after_cool_C=round(T_shell_out, 1),
        T_core_after_cool_C=round(T_core_out, 1),
        T_bulk_avg_after_cool_C=round(T_bulk_out, 1),
        risk_flags=risk_flags,
        green_interparticle_porosity_pct=round(green_inter_porosity_pct, 2),
        green_intraparticle_porosity_pct=round(green_intra_porosity_pct, 2),
    )
