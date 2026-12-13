from __future__ import annotations

from typing import List, Optional
import numpy as np

from .grid_fallback import build_default_stage04_hot_psd
from .kneader_mechanics import run_kneader_mechanics
from .pitch_rheology import (
    clip_val,
    compute_beta_resin,
    compute_pitch_viscosity_curve,
    get_vft_parameters_and_status,
    pitch_viscosity_model,
)
from .preheater_thermal import solve_preheater_thermal_lag
from .schemas import (
    CoalTarPitchInput,
    KneadedPasteOutput,
    KneaderAndCoolerInput,
    PreheaterInput,
    UpstreamRecipeStateInput,
)


def simulate_preheating_kneading(
    up: Optional[UpstreamRecipeStateInput] = None,
    pitch: Optional[CoalTarPitchInput] = None,
    pre: Optional[PreheaterInput] = None,
    kc: Optional[KneaderAndCoolerInput] = None,
) -> KneadedPasteOutput:
    up = up or UpstreamRecipeStateInput()
    pitch = pitch or CoalTarPitchInput()
    pre = pre or PreheaterInput()
    kc = kc or KneaderAndCoolerInput()

    if up.hot_psd_40 is not None:
        w_hot_in = np.maximum(np.asarray(up.hot_psd_40, dtype=float), 0.0)
        w_hot_in /= np.sum(w_hot_in)
    else:
        w_hot_in = build_default_stage04_hot_psd()

    pre_info = solve_preheater_thermal_lag(w_hot_in, pre)
    km = run_kneader_mechanics(up, pitch, pre, kc, w_hot_in, pre_info)

    T_knead_hot = float(km["T_knead_hot"])
    cp_paste = float(km["cp_paste"])
    sp_eff = float(km["sp_eff"])

    if kc.cooling_mode == "water_spray_cooler":
        w_spray = kc.water_spray_L_per_t_paste
        p_suc = kc.exhaust_suction_kPa
        eta_evap = clip_val(
            0.96 - 0.32 * max(0.55 - p_suc, 0.0) - 0.015 * max(w_spray - 12.0, 0.0),
            0.55,
            0.985,
        )
        dT_cool = (2.26 * (w_spray * eta_evap) + 0.31 * w_spray) / cp_paste + 5.5 * ((p_suc / 0.80) ** 0.35)
        T_form_in = max(108.0, T_knead_hot - dT_cool)
        w_moist_res = 0.1 * w_spray * (1.0 - eta_evap)
    else:
        T_form_in = T_knead_hot - kc.natural_conveyor_drop_C
        w_moist_res = 0.01

    # Recover solid envelope volume from Stage 04 void contract
    V_env_tot = (up.V_void_fill_L / 0.54) / ((1.0 / up.packing_fraction_Phi) - 1.0)
    V_pitch_free = max(0.2, float(km["v_pitch_act_tot"]) - float(km["V_pore_abs"]))
    dV_crush_dry = 1.72e-4 * float(km["dA_crush"])
    V_pitch_lub = max(0.1, V_pitch_free - dV_crush_dry)

    phi_solid = V_env_tot / (V_env_tot + V_pitch_lub)
    phi_max_lub = float(km["phi_pack_post"]) + 0.115
    phi_rel = clip_val(phi_solid / phi_max_lub, 0.60, 0.988)

    eta_pitch_form = pitch_viscosity_model(T_form_in, sp_eff, pitch)
    eta_paste_form = (eta_pitch_form * ((1.0 - phi_rel) ** -1.85)) / 1000.0
    tau_yield_form = 0.42 * ((phi_rel / (1.0 - phi_rel)) ** 1.25) * ((eta_pitch_form / 3.0) ** 0.45)
    I_plast = 100.0 / (1.0 + ((tau_yield_form / 23.5) ** 1.35))

    beta_resin = compute_beta_resin(pitch)
    f_beta_bond = clip_val(1.0 + 0.006 * (beta_resin - 21.0), 0.78, 1.12)
    I_bond_anchor = 100.0 * clip_val(
        float(km["xi_infil"]) * float(km["I_disp"]) * (pitch.coking_value_wt_pct / 57.0) * f_beta_bond * (1.0 - 0.8 * float(km["f_coarse_crushed"])),
        0.0,
        1.05,
    )

    _, vft_B, vft_T0, visc_est, visc_label = get_vft_parameters_and_status(sp_eff, pitch)
    curve_T, curve_mPa = compute_pitch_viscosity_curve(sp_eff, pitch)
    visc_160 = pitch_viscosity_model(160.0, sp_eff, pitch) * 1000.0
    visc_180 = pitch_viscosity_model(180.0, sp_eff, pitch) * 1000.0
    visc_200 = pitch_viscosity_model(200.0, sp_eff, pitch) * 1000.0

    risk_flags: List[str] = []
    if pre_info["dT_core_lag"] > 18.0:
        risk_flags.append("PREHEATER_COLD_CORE_THERMAL_LAG")
    if float(km["V_false_free"]) > 0.60:
        risk_flags.append("FALSE_OVERPITCHING_PORE_STARVATION")
    if float(km["zeta_qi"]) < 0.78:
        risk_flags.append("QI_PORE_THROAT_CAKE_BLOCKING")
    if beta_resin < 16.0:
        risk_flags.append("LOW_BETA_RESIN_WEAK_BINDER")
    if kc.kneader_type == "batch_sigma_kneader" and kc.fill_degree > 0.76:
        risk_flags.append("BATCH_KNEADER_OVERFILL_DEAD_ZONE")
    if float(km["I_disp"]) * 100.0 < 82.0 or float(km["white_spot_pct"]) > 2.0:
        risk_flags.append("UNDISPERSED_FINES_WHITE_SPOT_DEFECT")
    if float(km["f_coarse_crushed"]) * 100.0 > 8.0:
        risk_flags.append("OVER_KNEADING_AGGREGATE_CRUSHING_DRYOUT")
    if w_moist_res > 0.15:
        risk_flags.append("RESIDUAL_STEAM_SPRINGBACK_CRACK_RISK")
    if I_plast < 52.0:
        risk_flags.append("STIFF_PASTE_UNDERCOMPACTION_RISK")
    if I_plast > 82.0:
        risk_flags.append("SLUMPING_PASTE_DEFORMATION_RISK")
    if T_knead_hot > 184.0 or float(km["dT_sp_vol"]) > 1.2:
        risk_flags.append("PITCH_THERMAL_AGING_LIGHT_OIL_LOSS")

    return KneadedPasteOutput(
        T_fine_pre_C=round(pre_info["T_fine_pre"], 2),
        T_coarse_core_C=round(pre_info["T_coarse_core"], 2),
        dT_core_lag_C=round(pre_info["dT_core_lag"], 2),
        T_knead_hot_C=round(T_knead_hot, 2),
        T_throat_C=round(float(km["T_throat"]), 2),
        SP_effective_C=round(sp_eff, 2),
        eta_throat_Pa_s=round(float(km["eta_throat"]), 3),
        pore_infiltration_efficiency_pct=round(float(km["xi_infil"]) * 100.0, 2),
        V_pore_absorbed_L=round(float(km["V_pore_abs"]), 4),
        false_free_pitch_L=round(float(km["V_false_free"]), 4),
        V_pitch_lubricating_L=round(V_pitch_lub, 4),
        specific_mixing_energy_kWh_t=round(float(km["E_mix"]), 2),
        effective_shear_stress_kPa=round(float(km["tau_shear"]), 2),
        fines_dispersion_index_pct=round(float(km["I_disp"]) * 100.0, 2),
        white_spot_defect_pct=round(float(km["white_spot_pct"]), 2),
        coarse_crushed_mass_pct=round(float(km["f_coarse_crushed"]) * 100.0, 2),
        pre_knead_minus_75um_pct=round(float(km["pre_p75"]), 2),
        post_knead_minus_75um_pct=round(float(km["post_p75"]), 2),
        post_knead_external_area_m2=round(float(km["A_ext_post"]), 1),
        post_knead_packing_Phi=round(float(km["phi_pack_post"]), 4),
        post_knead_psd_40=[float(x) for x in km["w_post"]],
        T_forming_inlet_C=round(T_form_in, 2),
        residual_moisture_wt_pct=round(w_moist_res, 4),
        tau_yield_form_kPa=round(tau_yield_form, 2),
        eta_paste_form_kPa_s=round(eta_paste_form, 3),
        plasticity_index_pct=round(I_plast, 1),
        baking_bond_anchor_index_pct=round(I_bond_anchor, 1),
        risk_flags=risk_flags,
        kneader_type_used=kc.kneader_type,
        beta_resin_wt_pct=round(beta_resin, 2),
        pitch_visc_160C_mPa_s=round(visc_160, 1),
        pitch_visc_180C_mPa_s=round(visc_180, 1),
        pitch_visc_200C_mPa_s=round(visc_200, 1),
        pitch_visc_curve_T_C=curve_T,
        pitch_visc_curve_mPa_s=curve_mPa,
        batch_cycle_time_min=round(float(km["batch_cycle_time_min"]), 1),
        kneader_throughput_t_h=round(float(km["kneader_throughput_t_h"]), 2),
        dry_mix_lag_after_C=round(float(km["dry_mix_lag_after_C"]), 2),
        viscosity_is_estimated=visc_est,
        viscosity_model_label=visc_label,
        vft_T0_C=round(vft_T0, 2),
        vft_B_K=round(vft_B, 1),
    )
