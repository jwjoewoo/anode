from __future__ import annotations

from typing import List, Optional

from .schemas import GreenCoolingOutput, GreenCoolingProcessInput, UpstreamGreenBlockInput
from .thermal_pde import clip_val, solve_two_phase_cooling_pde
from .water_imbibition import compute_water_imbibition_and_drying


def simulate_green_cooling(
    block: Optional[UpstreamGreenBlockInput] = None,
    proc: Optional[GreenCoolingProcessInput] = None,
) -> GreenCoolingOutput:
    block = block or UpstreamGreenBlockInput()
    proc = proc or GreenCoolingProcessInput()

    th = solve_two_phase_cooling_pde(block, proc)
    imb = compute_water_imbibition_and_drying(block, proc, th)

    pah_loss = th["pah_loss_g_t"]
    dSP_skin_ox = clip_val(0.022 * pah_loss, 0.0, 12.0)
    total_slump = block.hot_demold_slump_mm + th["slump_cool_mm"] + th["slump_stack_mm"]

    # Post-cooling vs pre-cooling GABD measurement:
    # Cold dry volume contracts slightly from T_demold (~150 C) to yard ambient (~25-35 C);
    # when measured post-cooling, absorbed residual water mass is automatically deducted.
    gabd_pre = block.gabd_measured_pre_cool_g_cm3
    dT_cold = max(0.0, block.T_demold_C - proc.T_yard_ambient_C)
    vol_contract_frac = clip_val(3.0 * 11.5e-6 * dT_cold, 0.0, 0.012)
    gabd_post_dry = gabd_pre / (1.0 - vol_contract_frac)
    w_res_frac = imb["w_into_baking_pct"] / 100.0
    gabd_post_wet_app = gabd_post_dry * (1.0 + w_res_frac)
    if proc.gabd_measurement_point == "post_cooling":
        water_deducted_kg = max(0.0, imb["wet_mass_kg"] - block.green_block_dry_mass_kg)
        gabd_eff_dry = gabd_post_dry
    else:
        water_deducted_kg = 0.0
        gabd_eff_dry = gabd_pre

    risk_flags: List[str] = []
    if imb["w_uptake_raw_pct"] > 1.5:
        risk_flags.append("UNDERPITCHED_OPEN_PORE_WATER_SPONGE")
    if imb["w_into_baking_pct"] > 0.35:
        risk_flags.append("HIGH_MOISTURE_CARRYOVER_TO_BAKING")
    if th["shock_idx"] >= 0.90:
        risk_flags.append("QUENCH_THERMAL_SHOCK_SKIN_CRAZE")
    if imb["glaze_seal_idx"] > 3.5:
        risk_flags.append("OVERPITCHED_GLAZE_DEGASSING_SEAL")
    if th["slump_stack_mm"] > 1.5 or total_slump > 3.5:
        risk_flags.append("YARD_REHEAT_STACK_CREEP_DEFORMATION")
    if pah_loss > 200.0:
        risk_flags.append("AIR_COOL_PAH_FUME_AND_SKIN_OXIDATION")
    if imb["skin_salt_ppm"] > 25.0:
        risk_flags.append("COOLING_WATER_SALT_SKIN_CONTAMINATION")

    return GreenCoolingOutput(
        cooling_mode=proc.cooling_mode,
        gabd_measured_pre_cool_g_cm3=round(block.gabd_measured_pre_cool_g_cm3, 4),
        wet_block_transport_mass_kg=round(imb["wet_mass_kg"], 2),
        open_connected_porosity_pct=round(imb["eps_open_pct"], 2),
        raw_water_uptake_wt_pct=round(imb["w_uptake_raw_pct"], 3),
        raw_water_uptake_kg_per_block=round(imb["uptake_kg"], 2),
        self_drying_efficiency_pct=round(imb["eta_self_dry_pct"], 1),
        moisture_into_baking_wt_pct=round(imb["w_into_baking_pct"], 3),
        T_core_exit_C=round(th["T_core_exit"], 1),
        T_shell_exit_C=round(th["T_shell_exit"], 1),
        T_bulk_exit_C=round(th["T_bulk_exit"], 1),
        T_surface_rebound_max_C=round(th["T_rebound_max"], 1),
        quench_thermal_shock_index=round(th["shock_idx"], 3),
        surface_glaze_seal_index=round(imb["glaze_seal_idx"], 2),
        skin_salt_enrichment_ppm=round(imb["skin_salt_ppm"], 1),
        pah_fume_emission_g_t=round(pah_loss, 1),
        skin_oxidative_aging_dSP_C=round(dSP_skin_ox, 2),
        cooling_slump_mm=round(th["slump_cool_mm"], 2),
        stack_creep_slump_mm=round(th["slump_stack_mm"], 2),
        total_dimensional_slump_mm=round(total_slump, 2),
        risk_flags=risk_flags,
        max_quench_stress_MPa=round(float(th["max_stress_MPa"]), 3),
        glassy_tensile_strength_MPa=round(float(th["sigma_t_MPa"]), 3),
        gabd_measurement_point_used=proc.gabd_measurement_point,
        gabd_wet_apparent_post_cool_g_cm3=round(gabd_post_wet_app, 4),
        gabd_dry_post_cool_g_cm3=round(gabd_post_dry, 4),
        water_deducted_for_gabd_kg=round(water_deducted_kg, 2),
        gabd_effective_dry_g_cm3=round(gabd_eff_dry, 4),
    )
