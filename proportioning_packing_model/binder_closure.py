from __future__ import annotations

from typing import List, Optional
import numpy as np

from .cpm_packing import solve_cpm_packing
from .grid_40bin import (
    D_REP_40,
    N_BINS_40,
    default_baghouse_psd_28,
    default_mill_psd_28,
    embed_28_into_40,
    passing_fraction_40,
)
from .schemas import (
    PasteTargetInput,
    ProportioningOutput,
    RecipeWeightsInput,
    ScrapPropertiesInput,
    VirginAggregatesAndFinesInput,
)
from .scrap_models import assemble_cold_and_hot_skeleton


def simulate_proportioning(
    recipe: Optional[RecipeWeightsInput] = None,
    agg: Optional[VirginAggregatesAndFinesInput] = None,
    scrap: Optional[ScrapPropertiesInput] = None,
    paste: Optional[PasteTargetInput] = None,
) -> ProportioningOutput:
    recipe = recipe or RecipeWeightsInput()
    agg = agg or VirginAggregatesAndFinesInput()
    scrap = scrap or ScrapPropertiesInput()
    paste = paste or PasteTargetInput()

    raw_sum = (
        recipe.wt_coarse_coke_pct
        + recipe.wt_medium_coke_pct
        + recipe.wt_fine_coke_pct
        + recipe.wt_mill_fines_pct
        + recipe.wt_baghouse_dust_pct
        + recipe.wt_green_scrap_pct
        + recipe.wt_baked_scrap_pct
    )
    if raw_sum <= 1e-6:
        raise ValueError("Recipe weights sum must be > 0")
    scale = 100.0 / raw_sum
    weights_norm = {
        "coarse": recipe.wt_coarse_coke_pct * scale,
        "medium": recipe.wt_medium_coke_pct * scale,
        "fine": recipe.wt_fine_coke_pct * scale,
        "mill": recipe.wt_mill_fines_pct * scale,
        "bh": recipe.wt_baghouse_dust_pct * scale,
        "gs": recipe.wt_green_scrap_pct * scale,
        "bs": recipe.wt_baked_scrap_pct * scale,
    }

    p_mill_28 = (
        np.asarray(agg.mill_psd_28, dtype=float)
        if agg.mill_psd_28 is not None
        else default_mill_psd_28(agg.mill_rr_n)
    )
    p_bh_28 = (
        np.asarray(agg.bh_psd_28, dtype=float)
        if agg.bh_psd_28 is not None
        else default_baghouse_psd_28(agg.bh_D50_um, 2.15)
    )
    p_mill_40 = embed_28_into_40(p_mill_28)
    p_bh_40 = embed_28_into_40(p_bh_28)

    skel = assemble_cold_and_hot_skeleton(weights_norm, agg, scrap, p_mill_40, p_bh_40)

    d = D_REP_40
    zeta_pore = d / (d + 65.0)
    eps_coke = agg.porosity_coke_pct / 100.0
    eps_bs_tot = 1.0 - (scrap.rho_app_bs_g_cm3 / scrap.rho_true_bs_g_cm3)

    rho_app_coke = (1.0 - eps_coke * zeta_pore) * agg.rho_true_coke_g_cm3
    rho_app_bs = (1.0 - eps_bs_tot * zeta_pore) * scrap.rho_true_bs_g_cm3

    m_coke_hot: np.ndarray = skel["m_coke_hot"]
    m_bs_hot: np.ndarray = skel["m_bs_hot"]
    m_tot_hot: np.ndarray = skel["m_tot_hot"]
    m_skel_hot = float(skel["m_skel_hot"])
    m_gs_skel = float(skel["m_gs_skel"])
    m_pitch_remelt = float(skel["m_pitch_remelt"])

    V_env_coke = m_coke_hot / rho_app_coke
    V_env_bs = m_bs_hot / rho_app_bs
    V_env = V_env_coke + V_env_bs
    V_env_tot = float(np.sum(V_env))
    y_vol = V_env / V_env_tot

    Wc, Wm, Wf = weights_norm["coarse"], weights_norm["medium"], weights_norm["fine"]
    Wmf, Wbh, Wbs = weights_norm["mill"], weights_norm["bh"], weights_norm["bs"]

    # Calcined coke vibrated bulk density (VBD) reflects particle packing shape factor around nominal 0.53 * rho_app
    vbd_nom = 0.53 * (1.0 - eps_coke) * agg.rho_true_coke_g_cm3
    if agg.rho_vbd_coke_g_cm3 is not None and vbd_nom > 1e-6:
        psi_agg_eff = min(max(agg.sphericity_coke_agg + 0.35 * (agg.rho_vbd_coke_g_cm3 / vbd_nom - 1.0), 0.60), 0.82)
    else:
        psi_agg_eff = agg.sphericity_coke_agg

    psi_num = (
        (Wc * skel["p_coarse"] + Wm * skel["p_med"] + Wf * skel["p_fine"]) * psi_agg_eff
        + (Wmf * p_mill_40 + m_gs_skel * skel["p_gs_hot"]) * agg.mill_sphericity
        + Wbh * p_bh_40 * agg.bh_sphericity
        + m_bs_hot * scrap.sphericity_bs
    )
    psi_vec = np.where(m_tot_hot > 1e-12, psi_num / np.maximum(m_tot_hot, 1e-12), psi_agg_eff)

    phi_pack = solve_cpm_packing(y_vol, psi_vec, paste.K_cpm)
    inter_void_pct = 100.0 * (1.0 - phi_pack)
    V_bulk_pack = V_env_tot / phi_pack
    V_inter_void = V_bulk_pack - V_env_tot
    rho_dry_packed = m_skel_hot / V_bulk_pack

    # 3D Binder Demand Closure
    d_infil_fac = d / (d + 120.0)
    eta_infil_coke = 0.43 * eps_coke * zeta_pore * d_infil_fac
    eta_infil_bs = (scrap.open_infil_porosity_bs_pct / 100.0) * d_infil_fac
    V_pore_infil = float(np.sum(V_env_coke * eta_infil_coke + V_env_bs * eta_infil_bs))
    V_void_fill = 0.54 * V_inter_void

    active_m = m_tot_hot > 1e-12
    rho_true_i = np.ones(N_BINS_40, dtype=float) * agg.rho_true_coke_g_cm3
    rho_true_i[active_m] = (
        m_coke_hot[active_m] * agg.rho_true_coke_g_cm3 + m_bs_hot[active_m] * scrap.rho_true_bs_g_cm3
    ) / m_tot_hot[active_m]

    # Separate pure geometric external area (m2 / 100 kg) from Blaine air-permeability area;
    # surface binder film demand V_film is tied strictly to Blaine area.
    ssa_geom_i = 6.0e4 / (psi_vec * rho_true_i * np.maximum(d, 1.2))
    A_ext_tot = float(np.sum(m_tot_hot[active_m] * 0.1 * ssa_geom_i[active_m]))

    k_rough_coke = 1.28 + 0.15 * max(0.0, eps_coke - 0.194)
    m_mill_stream = Wmf * p_mill_40
    m_bh_stream = Wbh * p_bh_40
    m_other_stream = np.maximum(0.0, m_tot_hot - m_mill_stream - m_bh_stream)
    A_blaine_other = float(np.sum(m_other_stream[active_m] * 0.1 * ssa_geom_i[active_m] * k_rough_coke))
    if agg.mill_blaine_ssa_cm2_g is not None:
        A_blaine_mill = Wmf * 0.1 * float(agg.mill_blaine_ssa_cm2_g)
    else:
        A_blaine_mill = float(np.sum(m_mill_stream[active_m] * 0.1 * ssa_geom_i[active_m] * k_rough_coke))
    if agg.bh_blaine_ssa_cm2_g is not None:
        A_blaine_bh = Wbh * 0.1 * float(agg.bh_blaine_ssa_cm2_g)
    else:
        A_blaine_bh = float(np.sum(m_bh_stream[active_m] * 0.1 * ssa_geom_i[active_m] * k_rough_coke))
    A_blaine_tot = A_blaine_other + A_blaine_mill + A_blaine_bh
    V_film = 1.72e-4 * A_blaine_tot

    m_pitch_act_opt = paste.rho_pitch_g_cm3 * (V_pore_infil + V_void_fill + V_film)
    m_pitch_new_opt = max(0.0, m_pitch_act_opt - m_pitch_remelt)
    opt_pitch_pct = (m_pitch_new_opt / (100.0 + m_pitch_new_opt)) * 100.0
    pitch_excess = paste.setpoint_new_pitch_paste_wt_pct - opt_pitch_pct

    # Green density prediction at setpoint
    w_set = paste.setpoint_new_pitch_paste_wt_pct
    m_new_set = 100.0 * w_set / (100.0 - w_set)
    V_pitch_act_set = (m_pitch_remelt + m_new_set) / paste.rho_pitch_g_cm3
    V_pitch_inter = max(0.0, V_pitch_act_set - V_pore_infil)

    dV_spring = (
        1.35 * max(0.0, (V_void_fill + V_film) - V_pitch_inter)
        + 1.15 * max(0.0, V_pitch_inter - (V_void_fill + V_film + 0.80))
    )
    V_green = max(V_bulk_pack + dV_spring, V_env_tot + V_pitch_inter + 0.042 * V_bulk_pack)
    rho_green_pred = (100.0 + m_new_set) / V_green

    dT_sp_binder = (
        (m_pitch_remelt / (m_pitch_remelt + m_new_set)) * scrap.gs_pitch_aging_dT_C
        if (m_pitch_remelt + m_new_set) > 1e-8
        else 0.0
    )

    # Elemental chemistry blend across m_skel_hot
    r_butt = scrap.spent_butt_ratio
    na_bs = r_butt * scrap.Na_butt_ppm + (1.0 - r_butt) * agg.Na_coke_ppm
    ash_bs = r_butt * scrap.Ash_butt_wt_pct + (1.0 - r_butt) * agg.Ash_coke_wt_pct
    fe_bs = r_butt * scrap.Fe_butt_ppm + (1.0 - r_butt) * agg.Fe_coke_ppm
    ca_bs = r_butt * scrap.Ca_butt_ppm + (1.0 - r_butt) * agg.Ca_coke_ppm
    si_bs = r_butt * scrap.Si_butt_ppm + (1.0 - r_butt) * agg.Si_coke_ppm
    f_bs = r_butt * scrap.F_butt_ppm

    m_virg = Wc + Wm + Wf
    na_gs = 0.8 * agg.Na_coke_ppm + 0.2 * na_bs
    ash_gs = agg.Ash_coke_wt_pct + scrap.gs_extra_ash_wt_pct

    def wavg(v_virg: float, v_mill: float, v_bh: float, v_gs: float, v_bs: float) -> float:
        return (
            m_virg * v_virg + Wmf * v_mill + Wbh * v_bh + m_gs_skel * v_gs + Wbs * v_bs
        ) / m_skel_hot

    ash_blend = wavg(agg.Ash_coke_wt_pct, agg.Ash_coke_wt_pct, agg.Ash_bh_wt_pct, ash_gs, ash_bs)
    s_blend = wavg(agg.S_coke_wt_pct, agg.S_coke_wt_pct, agg.S_coke_wt_pct, agg.S_coke_wt_pct, scrap.S_bs_wt_pct)
    na_blend = wavg(agg.Na_coke_ppm, agg.Na_coke_ppm, agg.Na_bh_ppm, na_gs, na_bs)
    ca_blend = wavg(agg.Ca_coke_ppm, agg.Ca_coke_ppm, agg.Ca_coke_ppm, agg.Ca_coke_ppm, ca_bs)
    v_blend = wavg(agg.V_coke_ppm, agg.V_coke_ppm, agg.V_coke_ppm, agg.V_coke_ppm, scrap.V_bs_ppm)
    ni_blend = wavg(agg.Ni_coke_ppm, agg.Ni_coke_ppm, agg.Ni_coke_ppm, agg.Ni_coke_ppm, scrap.Ni_bs_ppm)
    fe_blend = wavg(agg.Fe_coke_ppm, agg.Fe_mill_ppm, agg.Fe_bh_ppm, agg.Fe_mill_ppm, fe_bs)
    si_blend = wavg(agg.Si_coke_ppm, agg.Si_coke_ppm, agg.Si_coke_ppm, agg.Si_coke_ppm, si_bs)
    f_blend = wavg(0.0, 0.0, 0.0, 0.0, f_bs)

    shrink_conflict = (Wbs / 100.0) * ((m_virg + Wmf) / 100.0) * (agg.under_calcined_coke_pct / 10.0)

    cold_p75 = passing_fraction_40(skel["w_cold_40"], 75.0)
    hot_p75 = passing_fraction_40(skel["w_hot_40"], 75.0)
    andreasen_q = float(skel["andreasen_q"])

    risk_flags: List[str] = []
    if pitch_excess < -0.35:
        risk_flags.append("SEVERE_UNDER_PITCHING_DRY_PASTE")
    if pitch_excess > 0.35:
        risk_flags.append("OVER_PITCHED_DEFORMATION_RISK")
    if hot_p75 - cold_p75 > 1.0:
        risk_flags.append("GREEN_SCRAP_HOT_FINES_SHIFT")
    if phi_pack < 0.780 or andreasen_q < 0.22 or andreasen_q > 0.33:
        risk_flags.append("POOR_SKELETON_PACKING_VOIDAGE")
    if na_blend > 320.0:
        risk_flags.append("ANODE_SODIUM_REACTIVITY_RISK")
    if shrink_conflict > 0.35:
        risk_flags.append("RIGID_BUTT_SHRINKAGE_CRACK_RISK")

    return ProportioningOutput(
        packing_fraction_Phi=round(phi_pack, 4),
        inter_particle_void_pct=round(inter_void_pct, 2),
        rho_dry_packed_g_cm3=round(rho_dry_packed, 4),
        andreasen_q=round(andreasen_q, 3),
        cold_minus_75um_pct=round(cold_p75, 2),
        hot_minus_75um_pct=round(hot_p75, 2),
        total_external_area_m2_per_100kg=round(A_ext_tot, 1),
        grid_d_rep_um=[round(float(x), 4) for x in d],
        cold_psd_40=[float(x) for x in skel["w_cold_40"]],
        hot_psd_40=[float(x) for x in skel["w_hot_40"]],
        V_pore_infil_L=round(V_pore_infil, 3),
        V_void_fill_L=round(V_void_fill, 3),
        V_surface_film_L=round(V_film, 3),
        remelted_old_pitch_kg_per_100kg=round(m_pitch_remelt, 4),
        optimal_new_pitch_paste_wt_pct=round(opt_pitch_pct, 2),
        pitch_excess_wt_pct=round(pitch_excess, 2),
        predicted_green_density_g_cm3=round(rho_green_pred, 4),
        binder_softening_point_shift_C=round(dT_sp_binder, 2),
        Ash_blend_wt_pct=round(ash_blend, 4),
        S_blend_wt_pct=round(s_blend, 3),
        Na_blend_ppm=round(na_blend, 1),
        Ca_blend_ppm=round(ca_blend, 1),
        V_blend_ppm=round(v_blend, 1),
        Ni_blend_ppm=round(ni_blend, 1),
        Fe_blend_ppm=round(fe_blend, 1),
        baking_shrinkage_conflict_index=round(shrink_conflict, 3),
        risk_flags=risk_flags,
        F_blend_ppm=round(f_blend, 1),
        total_blaine_area_m2_per_100kg=round(A_blaine_tot, 1),
        Si_blend_ppm=round(si_blend, 1),
    )
