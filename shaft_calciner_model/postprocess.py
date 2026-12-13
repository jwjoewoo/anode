from __future__ import annotations

from typing import Dict, List
import numpy as np

from .properties import clip_val, compute_oti
from .schemas import CalcinedCokeOutput, FurnaceGeometryInput, GreenCokeInput, OperatingInput


def build_calciner_output(
    coke: GreenCokeInput,
    op: OperatingInput,
    geom: FurnaceGeometryInput,
    flue_temps_K: np.ndarray,
    R_fouling_used: float,
    samples: List[Dict[str, np.ndarray]],
    sample_probs: List[float],
) -> CalcinedCokeOutput:
    """Aggregate single-pot or multi-pot radial streamlines into CalcinedCokeOutput."""
    weights_list = []
    rho_list = []
    Lc_list = []
    eps_list = []
    ww_list = []
    w1_list = []
    w2_list = []
    w3_list = []
    w4_list = []
    T_exit_list = []
    T_heat_exit_list = []

    for s, p in zip(samples, sample_probs):
        g_skel = s["G_skel"]
        w_pot = p * (g_skel / np.sum(g_skel))
        weights_list.append(w_pot)
        rho_list.append(s["rho_true"])
        Lc_list.append(s["Lc"])
        eps_list.append(s["eps_p"])
        ww_list.append(s["ww"])
        w1_list.append(s["w1"])
        w2_list.append(s["w2"])
        w3_list.append(s["w3"])
        w4_list.append(s["w4"])
        T_exit_list.append(s["T_exit_C"])
        T_heat_exit_list.append(s["T_heat_exit_C"])

    W = np.concatenate(weights_list)
    W /= np.sum(W)
    rho_all = np.concatenate(rho_list)
    Lc_all = np.concatenate(Lc_list)
    eps_all = np.concatenate(eps_list)
    ww_all = np.concatenate(ww_list)
    w1_all = np.concatenate(w1_list)
    w2_all = np.concatenate(w2_list)
    w3_all = np.concatenate(w3_list)
    w4_all = np.concatenate(w4_list)
    T_exit_all = np.concatenate(T_exit_list)

    s0 = samples[0]
    skeleton = s0["skeleton"]
    f_skel_db = skeleton["f_skel_db"]
    f_skel_wet = skeleton["f_skel_wet"]
    w4_0 = skeleton["wk0"][3]
    w_S_fix = skeleton["w_S_fix"]

    rho_mean = float(np.sum(W * rho_all))
    rho_core = float(s0["rho_true"][0])
    rho_wall = float(s0["rho_true"][-1])
    rho_std = float(np.sqrt(np.sum(W * ((rho_all - rho_mean) ** 2))))

    under_pct = 100.0 * float(np.sum(W[rho_all < 2.02]))
    xi_s_all = 1.0 - np.clip(w4_all / max(w4_0, 1e-8), 0.0, 1.0)
    over_puffed_pct = 100.0 * float(np.sum(W[xi_s_all > 0.35]))

    eps_mean = float(np.sum(W * eps_all))
    porosity_pct = 100.0 * eps_mean
    rho_apparent = float(np.sum(W * (1.0 - eps_all) * rho_all))
    shot_frac = clip_val(coke.shot_coke_pct / 100.0, 0.0, 0.60)
    rho_vbd = 0.53 * rho_apparent * (1.0 + 0.04 * shot_frac)
    binder_demand_delta = 18.0 * (eps_mean - 0.195)
    oti_used = compute_oti(coke)
    coke_cte = clip_val(3.75 - 0.55 * (oti_used - 0.65) + 1.80 * shot_frac, 2.40, 6.20)

    Lc_mean = float(np.sum(W * Lc_all))
    Lc_core = float(s0["Lc"][0])
    d002 = 0.3354 + 0.0135 / (max(Lc_mean, 0.5) ** 0.85)

    w_w_bar = float(np.sum(W * ww_all))
    w_1_bar = float(np.sum(W * w1_all))
    w_2_bar = float(np.sum(W * w2_all))
    w_3_bar = float(np.sum(W * w3_all))
    w_4_bar = float(np.sum(W * w4_all))

    psi_s = 1.0 + w_4_bar + w_S_fix
    psi_tot = psi_s + w_w_bar + w_1_bar + w_2_bar + w_3_bar

    moisture_out = 100.0 * w_w_bar / psi_tot
    vm_out = 100.0 * (w_1_bar + w_2_bar + w_3_bar) / psi_tot
    h_res = 100.0 * 0.85 * w_3_bar

    resistivity = (
        490.0 * ((2.72 / max(Lc_mean, 0.5)) ** 1.35) * ((2.06 / max(rho_mean, 1.2)) ** 1.8)
        + 320.0 * h_res
    )

    s_out = 100.0 * (w_4_bar + w_S_fix) / psi_s
    s_no_desulf = coke.S_db_wt_pct / f_skel_db
    desulf_pct = max(0.0, 100.0 * (1.0 - s_out / max(s_no_desulf, 1e-8)))

    e_enrich = 1.0 / (f_skel_db * psi_tot)
    ash_out = coke.Ash_db_wt_pct * e_enrich
    v_out = coke.V_ppm * e_enrich
    ni_out = coke.Ni_ppm * e_enrich
    na_out = coke.Na_ppm * e_enrich
    ca_out = coke.Ca_ppm * e_enrich
    fe_out = coke.Fe_ppm * e_enrich
    si_out = coke.Si_ppm * e_enrich

    yield_wet = 100.0 * f_skel_wet * psi_tot
    yield_dry = 100.0 * f_skel_db * psi_tot

    xi_s_bar = 1.0 - w_4_bar / max(w4_0, 1e-8)
    react_co2 = clip_val(
        5.5
        * ((2.72 / max(Lc_mean, 0.5)) ** 1.5)
        * (1.0 + 0.0035 * na_out + 0.0015 * ca_out)
        * (1.0 + 1.8 * max(eps_mean - 0.19, 0.0) + 0.9 * xi_s_bar),
        2.0,
        35.0,
    )
    react_air = clip_val(
        7.0
        * ((2.72 / max(Lc_mean, 0.5)) ** 1.8)
        * (1.0 + 0.0040 * v_out + 0.0018 * ni_out)
        * (1.0 + 2.0 * max(eps_mean - 0.19, 0.0) + 1.1 * xi_s_bar),
        2.5,
        48.0,
    )

    T_heat_exit_wall = float(s0["T_heat_exit_C"][-1])
    T_heat_exit_core = float(s0["T_heat_exit_C"][0])
    T_peak_arr = s0.get("T_peak_C", s0["T_heat_exit_C"])
    T_peak_wall = float(T_peak_arr[-1])
    T_peak_core = float(T_peak_arr[0])
    T_dis_mean = float(np.sum(W * T_exit_all))
    Q_cw_kW = float(sum(p * s["Q_cw_W"] for p, s in zip(sample_probs, samples))) / 1000.0
    t_soak_core_h = float(s0["t_soak_core_h"])

    T_cw_out_pred = None
    if op.Q_cw_m3_h_total is not None and op.T_cw_out_C is None:
        m_dot_cw = op.Q_cw_m3_h_total * 1000.0 / 3600.0
        T_cw_out_pred = op.T_cw_in_C + (Q_cw_kW * 1000.0 * geom.N_pots * geom.jacket_efficiency) / (
            m_dot_cw * 4184.0
        )

    risk_flags: List[str] = []
    if rho_core < 2.02 or t_soak_core_h < 0.5:
        risk_flags.append("CORE_UNDER_CALCINED")
    if rho_mean >= 2.03 and under_pct >= 15.0:
        risk_flags.append("BIMODAL_SHRINKAGE_TRAP")
    if desulf_pct >= 25.0 or rho_vbd < 0.78:
        risk_flags.append("HIGH_S_PUFFING_ALERT")
    if R_fouling_used >= 0.025:
        risk_flags.append("WALL_FOULING_SEVERE")
    if T_dis_mean > 200.0:
        risk_flags.append("HOT_DISCHARGE_OXIDATION")
    if coke.shot_coke_pct >= 15.0:
        risk_flags.append("HIGH_SHOT_COKE_CTE_RISK")

    return CalcinedCokeOutput(
        rho_true_mean_g_cm3=round(rho_mean, 5),
        rho_true_core_g_cm3=round(rho_core, 5),
        rho_true_wall_g_cm3=round(rho_wall, 5),
        rho_true_std_g_cm3=round(rho_std, 5),
        under_calcined_pct=round(under_pct, 2),
        over_puffed_pct=round(over_puffed_pct, 2),
        porosity_particle_pct=round(porosity_pct, 3),
        rho_apparent_g_cm3=round(rho_apparent, 4),
        rho_vbd_g_cm3=round(rho_vbd, 4),
        binder_demand_delta_pct=round(binder_demand_delta, 3),
        Lc_mean_nm=round(Lc_mean, 4),
        Lc_core_nm=round(Lc_core, 4),
        d002_nm=round(d002, 5),
        moisture_out_wt_pct=round(moisture_out, 4),
        VM_out_wt_pct=round(vm_out, 4),
        H_residual_wt_pct=round(h_res, 4),
        resistivity_powder_uOhm_m=round(resistivity, 2),
        S_out_wt_pct=round(s_out, 4),
        desulfurization_pct=round(desulf_pct, 2),
        Ash_out_wt_pct=round(ash_out, 4),
        V_out_ppm=round(v_out, 1),
        Ni_out_ppm=round(ni_out, 1),
        Na_out_ppm=round(na_out, 1),
        Ca_out_ppm=round(ca_out, 1),
        Fe_out_ppm=round(fe_out, 1),
        Si_out_ppm=round(si_out, 1),
        yield_wet_pct=round(yield_wet, 2),
        yield_dry_pct=round(yield_dry, 2),
        reactivity_CO2_loss_pct=round(react_co2, 2),
        reactivity_air_loss_pct=round(react_air, 2),
        T_heat_exit_wall_C=round(T_heat_exit_wall, 2),
        T_heat_exit_core_C=round(T_heat_exit_core, 2),
        T_discharge_mean_C=round(T_dis_mean, 2),
        Q_cw_per_pot_kW=round(Q_cw_kW, 3),
        T_cw_out_pred_C=round(T_cw_out_pred, 2) if T_cw_out_pred is not None else None,
        t_soak_1200_core_h=round(t_soak_core_h, 3),
        R_fouling_used=round(R_fouling_used, 6),
        flue_temps_C=[round(float(t - 273.15), 2) for t in flue_temps_K],
        radial_profiles={
            "x_m": [round(float(v), 5) for v in s0["x_m"]],
            "rho_true_x": [round(float(v), 5) for v in s0["rho_true"]],
            "Lc_x": [round(float(v), 4) for v in s0["Lc"]],
            "porosity_x": [round(float(v * 100.0), 3) for v in s0["eps_p"]],
            "T_heat_exit_x": [round(float(v), 2) for v in s0["T_heat_exit_C"]],
        },
        risk_flags=risk_flags,
        shot_coke_pct=round(coke.shot_coke_pct, 2),
        coke_cte_1e6_K=round(coke_cte, 3),
        T_peak_core_C=round(T_peak_core, 2),
        T_peak_wall_C=round(T_peak_wall, 2),
    )
