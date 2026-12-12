from __future__ import annotations

import math
from typing import Dict

from .schemas import GreenCoolingProcessInput, UpstreamGreenBlockInput
from .thermal_pde import clip_val


def compute_water_imbibition_and_drying(
    block: UpstreamGreenBlockInput,
    proc: GreenCoolingProcessInput,
    th: Dict[str, float],
) -> Dict[str, float]:
    eps_tot = block.green_total_porosity_pct / 100.0
    f_glaze = math.exp(-0.45 * max(block.pitch_bleeding_index - 0.75, 0.0))
    f_conn = clip_val(
        (0.24 * f_glaze) / (0.24 + 0.76 * math.exp(1.65 * block.pitch_excess_wt_pct)),
        0.025,
        0.86,
    )
    eps_crack = (
        0.018 * (max(block.lamination_stress_ratio - 0.45, 0.0) ** 1.2)
        + 0.004 * max(block.stub_hole_crack_index - 0.70, 0.0)
    )
    eps_open = clip_val(eps_tot * f_conn + eps_crack, 0.003, eps_tot)
    glaze_seal_idx = clip_val(1.0 / max(4.0 * f_conn, 0.15), 0.5, 6.5)

    gabd = block.gabd_measured_pre_cool_g_cm3
    w0 = block.residual_moisture_demold_wt_pct

    if proc.cooling_mode == "water_immersion":
        dP_suction = (
            101.325 * (1.0 - (th["T_bulk_exit"] + 273.15) / (th["T_entry"] + 273.15))
            + 16.0 * clip_val(w0 / 0.10, 0.0, 1.5)
            + 9.81 * proc.immersion_depth_head_m
        )
        P_cap = clip_val(12.5 + 6.5 * block.pitch_excess_wt_pct, 1.5, 24.0)
        dP_drive = max(0.0, dP_suction - P_cap)
        S_fill = 0.88 * (
            1.0
            - math.exp(
                -0.018
                * dP_drive
                * math.sqrt(proc.t_immersion_min / 55.0)
                * (0.65 + 0.35 * eps_open / 0.035)
            )
        )
        w_uptake_raw = 100.0 * (eps_open * S_fill) / gabd

        crack_share = eps_crack / max(eps_open, 1e-6)
        eta_kin = clip_val(
            (1.0 - 0.50 * crack_share) * (1.0 - math.exp(-th["dry_pot_kpa_h"] / 28.0)),
            0.05,
            0.86,
        )
        T_mob = max(proc.T_yard_ambient_C + 12.0, 45.0)
        w_evap_cap = 100.0 * (0.38 * th["cp"] * max(0.0, th["T_bulk_exit"] - T_mob)) / 2.26e6
        w_evap = min(w_uptake_raw * eta_kin, w_evap_cap)
        eta_self_dry = (w_evap / w_uptake_raw) if w_uptake_raw > 1e-6 else 0.86
        w_into_baking = 0.45 * w0 + (w_uptake_raw - w_evap)
        skin_salt = (w_uptake_raw / 100.0) * proc.water_Na_Ca_hardness_ppm * 5.0
    else:
        w_uptake_raw = 0.0
        eta_self_dry = 1.0
        w_into_baking = w0 * math.exp(-th["dry_pot_kpa_h"] / 15.0)
        skin_salt = 0.0

    uptake_kg = block.green_block_dry_mass_kg * (w_uptake_raw / 100.0)
    wet_mass_kg = block.green_block_dry_mass_kg * (1.0 + w_into_baking / 100.0)

    return {
        "eps_open_pct": eps_open * 100.0,
        "glaze_seal_idx": glaze_seal_idx,
        "w_uptake_raw_pct": w_uptake_raw,
        "uptake_kg": uptake_kg,
        "eta_self_dry_pct": eta_self_dry * 100.0,
        "w_into_baking_pct": w_into_baking,
        "wet_mass_kg": wet_mass_kg,
        "skin_salt_ppm": skin_salt,
    }
