from __future__ import annotations

import math
from typing import List, Optional

from .furnace_pde import clip_val, solve_ring_furnace_pde
from .mechanics_quality import compute_baking_mechanics_and_quality
from .schemas import BakedAnodeOutput, RingFurnaceOperatingInput, UpstreamGreenAnodeFullState


def simulate_anode_baking(
    up: Optional[UpstreamGreenAnodeFullState] = None,
    op: Optional[RingFurnaceOperatingInput] = None,
) -> BakedAnodeOutput:
    up = up or UpstreamGreenAnodeFullState()
    op = op or RingFurnaceOperatingInput()

    pde = solve_ring_furnace_pde(up, op)
    mq = compute_baking_mechanics_and_quality(up, op, pde)

    vol_released_kg_t = 1000.0 * mq["pitch_vol_loss_frac"] / (1.0 - mq["dry_mass_loss_frac"])
    eta_capture = clip_val(1.0 - math.exp(-op.flue_draft_Pa / 45.0), 0.30, 0.985)
    eta_burn = eta_capture * clip_val((op.T_flue_target_C - 650.0) / 480.0, 0.35, 0.95)
    unburned_tar_kg_t = vol_released_kg_t * (1.0 - eta_burn)

    Q_solids_MJ = 2.55 * (op.T_flue_target_C - 30.0) * 0.86
    Q_surf_MJ = 1.45 * float(pde["t_total_h"]) * (1.0 + 0.12 * float(pde["cover_deficit"]))
    Q_leak_MJ = 28.0 * op.air_leakage_pct * (op.T_flue_target_C / 1200.0)
    Q_moist_MJ = 38.0 * up.moisture_in_wt_pct
    Q_tar_credit_MJ = vol_released_kg_t * eta_burn * 35.8 * 0.64
    Q_net_MJ = max(1100.0, Q_solids_MJ + Q_surf_MJ + Q_leak_MJ + Q_moist_MJ - Q_tar_credit_MJ)
    gas_Nm3_t = Q_net_MJ / 35.5

    packing_loss_kg_t = (
        9.5
        + 0.38 * op.air_leakage_pct
        + (7.5 * float(pde["cover_deficit"]) if op.pit_layer_position == "top" else 0.0)
    )

    net_C = (
        334.0
        + 42.0
        + 1.50 * mq["co2_dust"]
        + 0.65 * (100.0 - mq["co2_res"])
        + 0.50 * (100.0 - mq["air_res"])
        + 8.0 * min(mq["crack_idx"], 2.0)
    )

    risk_flags: List[str] = []
    if float(pde["max_steam_P"]) > 180.0:
        risk_flags.append("PREHEAT_STEAM_EXPLOSION_SPALLING")
    if float(pde["max_tar_P"]) > 185.0 or mq["vol_shrink"] < 0.0:
        risk_flags.append("DEVOLATILIZATION_TAR_BURST_BLOATING")
    if mq["crack_idx"] >= 1.0:
        risk_flags.append("MACROSCOPIC_BAKING_CRACK_DEFECT")
    if float(pde["EBT_C"]) < 1100.0 and mq["dry_mass_loss_frac"] > 0.072:
        risk_flags.append("TOP_LAYER_UNDERBAKING_AND_AIR_BURN")
    if unburned_tar_kg_t > 12.0:
        risk_flags.append("LOW_DRAFT_TAR_FOULING_AND_FUEL_PENALTY")
    if mq["co2_dust"] > 3.0 or net_C > 410.0:
        risk_flags.append("SELECTIVE_MATRIX_DUSTING_HIGH_NET_CARBON")
    if mq["cte_1e6"] > 4.45 or mq["thermal_shock_R_W_m"] < 330.0:
        risk_flags.append("HIGH_CTE_THERMAL_SHOCK_CRACK_RISK")

    return BakedAnodeOutput(
        EBT_C=round(float(pde["EBT_C"]), 1),
        T_core_peak_C=round(float(pde["T_core_peak"]), 1),
        T_surface_peak_C=round(float(pde["T_surf_peak"]), 1),
        T_unload_core_C=round(float(pde["T_unload_core"]), 1),
        max_dT_devol_C=round(float(pde["max_dT_devol"]), 1),
        max_steam_pressure_kPa=round(float(pde["max_steam_P"]), 1),
        max_tar_pressure_kPa=round(float(pde["max_tar_P"]), 1),
        effective_coking_value_pct=round(mq["cv_eff"] * 100.0, 2),
        dry_mass_loss_pct=round(mq["dry_mass_loss_frac"] * 100.0, 2),
        vol_shrinkage_pct=round(mq["vol_shrink"] * 100.0, 2),
        babd_g_cm3=round(mq["babd"], 4),
        baked_real_density_g_cm3=round(mq["baked_rd"], 4),
        baked_total_porosity_pct=round(mq["baked_por_pct"], 2),
        air_permeability_nPm=round(mq["perm_nPm"], 2),
        electrical_resistivity_uOhm_m=round(mq["res_uohm"], 1),
        compressive_strength_MPa=round(mq["comp_MPa"], 1),
        flexural_strength_MPa=round(mq["flex_MPa"], 2),
        co2_reactivity_residue_pct=round(mq["co2_res"], 1),
        co2_dusting_pct=round(mq["co2_dust"], 2),
        air_reactivity_residue_pct=round(mq["air_res"], 1),
        air_dusting_pct=round(mq["air_dust"], 2),
        baking_crack_damage_index=round(mq["crack_idx"], 3),
        natural_gas_Nm3_per_t=round(gas_Nm3_t, 1),
        unburned_tar_slip_kg_per_t=round(unburned_tar_kg_t, 2),
        packing_coke_loss_kg_per_t=round(packing_loss_kg_t, 1),
        net_carbon_kg_t_Al=round(net_C, 1),
        total_cycle_hours=round(float(pde["t_total_h"]), 1),
        curve_hours=pde["curve_hours"],
        curve_flue_temp_C=pde["curve_flue"],
        curve_surface_temp_C=pde["curve_surf"],
        curve_core_temp_C=pde["curve_core"],
        risk_flags=risk_flags,
        loss_pitch_pyrolysis_pct=round(mq["pitch_vol_loss_frac"] * 100.0, 3),
        loss_moisture_evap_pct=round(mq["moist_evap_frac"] * 100.0, 3),
        loss_coke_residual_vm_pct=round(mq["coke_vm_release_frac"] * 100.0, 3),
        loss_oxidation_burnoff_pct=round(mq["air_burn_frac"] * 100.0, 3),
        total_wet_mass_loss_pct=round(mq["total_wet_mass_loss_frac"] * 100.0, 3),
        rho_solid_matrix_uOhm_m=round(mq["rho_s_matrix"], 2),
        rho_binder_coke_uOhm_m=round(mq["rho_s_bind"], 2),
        Lc_binder_coke_nm=round(mq["Lc_binder"], 3),
        max_baking_thermal_stress_MPa=round(mq["max_th_stress_MPa"], 3),
        cte_20_300C_1e6_K=round(mq["cte_1e6"], 3),
        thermal_conductivity_W_mK=round(mq["k_th_W_mK"], 3),
        elastic_modulus_GPa=round(mq["E_GPa"], 2),
        thermal_shock_R_W_m=round(mq["thermal_shock_R_W_m"], 1),
        baked_Lc_nm=round(mq["baked_Lc_nm"], 3),
    )
