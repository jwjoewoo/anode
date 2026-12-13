from __future__ import annotations

import math
from typing import Dict, List, Optional
import numpy as np

from .postprocess import build_calciner_output
from .properties import (
    SIGMA_SB,
    clip_val,
    compute_oti,
    effective_bed_params,
    reconstruct_flue_profile,
)
from .schemas import CalcinedCokeOutput, FurnaceGeometryInput, GreenCokeInput, OperatingInput, SolverConfig

R_GAS = 8.31446


def _skeleton_split(coke: GreenCokeInput) -> Dict[str, object]:
    w_h2o = coke.moisture_wt_pct / 100.0
    v_db = coke.VM_db_wt_pct / 100.0
    s_db = coke.S_db_wt_pct / 100.0

    wv1 = 0.44 * v_db
    wv2 = 0.45 * v_db
    wv3 = 0.11 * v_db + 0.004
    wv4 = 0.65 * s_db
    ws_fix = 0.27 * s_db

    f_skel_db = 1.0 - (wv1 + wv2 + wv3 + wv4 + ws_fix)
    if f_skel_db <= 0.5:
        raise ValueError(f"Abnormal proximate analysis: f_skel_db={f_skel_db:.4f} <= 0.5")
    f_skel_wet = (1.0 - w_h2o) * f_skel_db

    return {
        "f_skel_db": f_skel_db,
        "f_skel_wet": f_skel_wet,
        "ww0": w_h2o / f_skel_wet,
        "wk0": [(1.0 - w_h2o) * w / f_skel_wet for w in (wv1, wv2, wv3, wv4)],
        "w_S_fix": (1.0 - w_h2o) * ws_fix / f_skel_wet,
    }


def _solve_single_pot(
    coke: GreenCokeInput,
    op: OperatingInput,
    geom: FurnaceGeometryInput,
    solver_cfg: SolverConfig,
    M_dis_kg_h: float,
    R_fouling: float,
    flue_temps_K: np.ndarray,
    h_conv_flue: float,
    skeleton: Dict[str, object],
    oti: float,
    dp_eff: float,
    eps_bed: float,
) -> Dict[str, object]:
    Nx = solver_cfg.Nx
    b_heat = 0.5 * geom.W_pot
    dx_heat = b_heat / Nx
    x_m = [(i + 0.5) * dx_heat for i in range(Nx)]

    phi_tilde = [1.0 - geom.wall_slip_factor * (((xv / b_heat) ** 2) - (1.0 / 3.0)) for xv in x_m]
    phi_mean = sum(phi_tilde) / Nx
    phi = [p / phi_mean for p in phi_tilde]

    wk0 = skeleton["wk0"]
    w3_0 = float(wk0[2])
    w4_0 = float(wk0[3])
    w_S_fix = float(skeleton["w_S_fix"])
    inv_w3_0 = 1.0 / max(w3_0, 1e-8)
    inv_w4_0 = 1.0 / max(w4_0, 1e-8)

    m_dot_dis = M_dis_kg_h / 3600.0
    g_bar = m_dot_dis / (2.0 * geom.L_pot * b_heat * (1.0 + 0.8 * w4_0 + w_S_fix))
    g_skel = [g_bar * p for p in phi]

    T = [op.T_feed_C + 273.15] * Nx
    ww = [float(skeleton["ww0"])] * Nx
    w1 = [float(wk0[0])] * Nx
    w2 = [float(wk0[1])] * Nx
    w3 = [w3_0] * Nx
    w4 = [w4_0] * Nx
    Lc = [1.22] * Nx
    eps_p = [coke.porosity_green] * Nx
    t_soak_1200 = [0.0] * Nx
    T_max_K = [op.T_feed_C + 273.15] * Nx
    tau_eff_1200 = [0.0] * Nx

    Q_cw_pred_W = 0.0
    T_heat_exit_C = None

    flue_list = [float(v) for v in flue_temps_K]
    h_layer = geom.H_heat / geom.N_flues
    E4 = 425000.0 - 2.0 * clip_val(coke.Fe_ppm - 250.0, -150.0, 800.0)
    T_cw_out_est = op.T_cw_out_C if op.T_cw_out_C is not None else (op.T_cw_in_C + 10.0)
    T_cw_ext_K = 273.15 + 0.5 * (op.T_cw_in_C + T_cw_out_est)
    wall_res = geom.delta_wall / geom.k_wall
    rho_green = coke.rho_true_green
    oti_c = 0.43 + 0.06 * oti
    oti_lc = 1.72 + 0.42 * oti
    puff_s_fac = 4.5 * (1.0 + 0.40 * coke.S_db_wt_pct)
    rad_c = 4.0 * 0.62 * SIGMA_SB * dp_eff
    one_minus_eps_bed = 1.0 - eps_bed
    exp = math.exp

    kc = [0.0] * Nx
    kf = [0.0] * Nx
    Q_sink = [0.0] * Nx
    Gscp = [0.0] * Nx
    dt_arr = [0.0] * Nx
    r12 = [0.0] * Nx
    r4 = [0.0] * Nx
    drho_pos = [0.0] * Nx
    rt_new_arr = [0.0] * Nx
    cp_arr = [0.0] * Nx
    dp_arr = [0.0] * Nx
    T_new = [0.0] * Nx

    stages = (
        (0, solver_cfg.Nz_heat, geom.H_heat, b_heat),
        (1, solver_cfg.Nz_cool, geom.H_cool, b_heat / geom.cooling_split_factor),
    )

    for stage, Nz, H_seg, b_eff in stages:
        dz = H_seg / Nz
        dx = b_eff / Nx
        inv_dx2 = 1.0 / (dx * dx)
        inv_dz = 1.0 / dz
        half_dx = 0.5 * dx
        inv_R_dx_base = 1.0 / dx

        for step in range(Nz):
            z_mid = (step + 0.5) * dz

            # Step A: reaction kinetics, Lc growth & bed k_eff
            for i in range(Nx):
                Ti = T[i]
                TC = Ti - 273.15
                if TC < 0.0:
                    TC = 0.0
                elif TC > 1600.0:
                    TC = 1600.0

                Lci = Lc[i]
                xi_cryst = (Lci - 1.22) / 1.65
                if xi_cryst < 0.0:
                    xi_cryst = 0.0
                elif xi_cryst > 1.2:
                    xi_cryst = 1.2
                kp = 0.28 + 0.00032 * TC + 1.55 * (xi_cryst ** 1.15)
                t_g = Ti - 300.0
                if t_g < 0.0:
                    t_g = 0.0
                elif t_g > 1500.0:
                    t_g = 1500.0
                kg = 0.026 + 6.5e-5 * t_g
                rat = kp / kg
                kc[i] = kg * ((one_minus_eps_bed * rat) / (1.0 + 0.24 * rat) + eps_bed) + rad_c * (Ti * Ti * Ti)

                w3i = w3[i]
                w4i = w4[i]
                xi_h = 1.0 - min(max(w3i * inv_w3_0, 0.0), 1.0)
                xi_s = 1.0 - min(max(w4i * inv_w4_0, 0.0), 1.0)
                rt_old = rho_green + 0.31 * (xi_h ** 0.85) + oti_c * (1.0 - exp(-1.12 * max(Lci - 1.22, 0.0))) - 0.012 * xi_s

                rho_p = 1000.0 * (1.0 - eps_p[i]) * rt_old
                rho_b = one_minus_eps_bed * rho_p
                psi = 1.0 + ww[i] + w1[i] + w2[i] + w3i + w4i + w_S_fix
                gs_i = g_skel[i] * psi
                dti = dz * rho_b / gs_i
                dt_arr[i] = dti
                if stage == 0 and Ti >= 1473.15:
                    t_soak_1200[i] += dti
                if Ti > T_max_K[i]:
                    T_max_K[i] = Ti
                if TC > 900.0:
                    w_tau = min(2.5, exp(-(95000.0 / R_GAS) * ((1.0 / Ti) - (1.0 / 1473.15))))
                    tau_eff_1200[i] += w_tau * dti

                inv_RT = 1.0 / (R_GAS * Ti)
                kw = 1.2e2 * exp(-42000.0 * inv_RT)
                k1 = 1.5e4 * exp(-108000.0 * inv_RT)
                k2 = 2.5e6 * exp(-168000.0 * inv_RT)
                rem3 = min(max(w3i * inv_w3_0, 0.0), 1.0)
                E3 = 205000.0 + 78000.0 * ((1.0 - rem3) ** 1.3)
                k3 = 1.6e6 * exp(-E3 * inv_RT)
                k4 = 5.5e9 * exp(-E4 * inv_RT)

                dww = ww[i] * (1.0 - exp(-kw * dti))
                dw1 = w1[i] * (1.0 - exp(-k1 * dti))
                dw2 = w2[i] * (1.0 - exp(-k2 * dti))
                dw3 = w3i * (1.0 - exp(-k3 * dti))
                dw4 = w4i * (1.0 - exp(-k4 * dti))

                ww[i] -= dww
                w1[i] -= dw1
                w2[i] -= dw2
                w3i_new = w3i - dw3
                w4i_new = w4i - dw4
                w3[i] = w3i_new
                w4[i] = w4i_new

                r12[i] = (dw1 + dw2) / dti
                r4[i] = dw4 / dti
                Q_sink[i] = (rho_b / (psi * dti)) * (2.26e6 * dww + 3.8e5 * dw1 + 2.5e5 * dw2 + 1.5e5 * dw3)
                Gscp[i] = gs_i * (820.0 + 1.38 * TC - 3.5e-4 * TC * TC)

                # Fischbach HTT-dominated crystallite growth: peak temperature dominates,
                # thermally-weighted residence time contributes only a logarithmic secondary shift.
                T_peak_C_i = T_max_K[i] - 273.15
                T_htt_eff_C = T_peak_C_i + 15.0 * math.log((0.15 + tau_eff_1200[i] / 1800.0) / 1.15)
                arg = -(T_htt_eff_C - 1169.0) / 105.0
                if arg < -60.0:
                    arg = -60.0
                elif arg > 60.0:
                    arg = 60.0
                Lc_htt = 1.22 + oti_lc / (1.0 + exp(arg))
                if Lc_htt > Lci:
                    Lci = Lc_htt
                    Lc[i] = Lci

                xi_h2 = 1.0 - min(max(w3i_new * inv_w3_0, 0.0), 1.0)
                xi_s2 = 1.0 - min(max(w4i_new * inv_w4_0, 0.0), 1.0)
                rt_new = rho_green + 0.31 * (xi_h2 ** 0.85) + oti_c * (1.0 - exp(-1.12 * max(Lci - 1.22, 0.0))) - 0.012 * xi_s2
                rt_new_arr[i] = rt_new
                drho_pos[i] = rt_new - rt_old if rt_new > rt_old else 0.0

            # Step B: Implicit radial conduction (Thomas tridiagonal)
            for i in range(1, Nx):
                kf[i] = (2.0 * kc[i - 1] * kc[i]) / (kc[i - 1] + kc[i])

            if stage == 0:
                j_idx = min(int(z_mid // h_layer), geom.N_flues - 1)
                T_ext = flue_list[j_idx]
                Tw_est = 0.65 * T_ext + 0.35 * T[-1]
                h_rad = 0.85 * SIGMA_SB * (T_ext * T_ext + Tw_est * Tw_est) * (T_ext + Tw_est)
                R_tot = 1.0 / (h_conv_flue + h_rad) + wall_res + R_fouling + half_dx / kc[-1]
            else:
                T_ext = T_cw_ext_K
                R_tot = 0.012 + half_dx / kc[-1]

            # Forward sweep
            CL0 = 0.0
            CR0 = kf[1] * inv_dx2
            b0 = Gscp[0] * inv_dz + CL0 + CR0
            d0 = Gscp[0] * inv_dz * T[0] - Q_sink[0]
            cp_arr[0] = -CR0 / b0
            dp_arr[0] = d0 / b0

            for i in range(1, Nx):
                CL = kf[i] * inv_dx2
                CR = kf[i + 1] * inv_dx2 if i < Nx - 1 else (inv_R_dx_base / R_tot)
                ai = -CL
                ci = -CR if i < Nx - 1 else 0.0
                gam = Gscp[i] * inv_dz
                bi = gam + CL + CR
                di = gam * T[i] - Q_sink[i] + (CR * T_ext if i == Nx - 1 else 0.0)
                den = bi - ai * cp_arr[i - 1]
                cp_arr[i] = ci / den if i < Nx - 1 else 0.0
                dp_arr[i] = (di - ai * dp_arr[i - 1]) / den

            T_new[-1] = dp_arr[-1]
            for i in range(Nx - 2, -1, -1):
                T_new[i] = dp_arr[i] - cp_arr[i] * T_new[i + 1]

            if stage == 1:
                Q_cw_pred_W += (2.0 * geom.cooling_split_factor * geom.L_pot) * ((T_new[-1] - T_ext) / R_tot) * dz

            # Step C: Particle porosity evolution
            for i in range(Nx):
                dti = dt_arr[i]
                kap = ((T_new[i] - T[i]) / dti) * 60.0
                if kap < 0.0:
                    kap = 0.0
                deb = 0.30 * ((kap * 0.5) ** 0.65) * r12[i] * dti
                des = 0.22 * (1.0 - eps_p[i]) * (drho_pos[i] / rt_new_arr[i])
                dep = puff_s_fac * r4[i] * dti
                ep = eps_p[i] + deb - des + dep
                if ep < 0.08:
                    ep = 0.08
                elif ep > 0.48:
                    ep = 0.48
                eps_p[i] = ep
                if T_new[i] > T_max_K[i]:
                    T_max_K[i] = T_new[i]
                T[i] = T_new[i]

        if stage == 0:
            T_heat_exit_C = np.array(T, dtype=float) - 273.15

    return {
        "x_m": np.array(x_m, dtype=float),
        "G_skel": np.array(g_skel, dtype=float),
        "rho_true": np.array(rt_new_arr, dtype=float),
        "Lc": np.array(Lc, dtype=float),
        "eps_p": np.array(eps_p, dtype=float),
        "ww": np.array(ww, dtype=float),
        "w1": np.array(w1, dtype=float),
        "w2": np.array(w2, dtype=float),
        "w3": np.array(w3, dtype=float),
        "w4": np.array(w4, dtype=float),
        "T_exit_C": np.array(T, dtype=float) - 273.15,
        "T_heat_exit_C": T_heat_exit_C,
        "T_peak_C": np.array(T_max_K, dtype=float) - 273.15,
        "Q_cw_W": Q_cw_pred_W,
        "t_soak_core_h": t_soak_1200[0] / 3600.0,
        "skeleton": skeleton,
    }


def simulate_calciner(
    coke: Optional[GreenCokeInput] = None,
    op: Optional[OperatingInput] = None,
    geom: Optional[FurnaceGeometryInput] = None,
    solver_cfg: Optional[SolverConfig] = None,
) -> CalcinedCokeOutput:
    """Run 2D moving-bed shaft calciner simulation with optional fouling calibration & multi-pot quadrature."""
    coke = coke or GreenCokeInput()
    op = op or OperatingInput()
    geom = geom or FurnaceGeometryInput()
    solver_cfg = solver_cfg or SolverConfig()

    skeleton = _skeleton_split(coke)
    oti = compute_oti(coke)
    dp_eff, eps_bed = effective_bed_params(coke)
    flue_temps_K, h_conv_flue = reconstruct_flue_profile(coke, op, geom)

    R_fouling_used = geom.R_fouling
    if (
        op.auto_calibrate_fouling
        and op.Q_cw_m3_h_total is not None
        and op.T_cw_out_C is not None
        and op.T_cw_out_C > op.T_cw_in_C
    ):
        q_target_W = (
            (op.Q_cw_m3_h_total * 1000.0 / 3600.0) * 4184.0 * (op.T_cw_out_C - op.T_cw_in_C)
        ) / (geom.N_pots * geom.jacket_efficiency)

        def eval_q(rf: float) -> float:
            res = _solve_single_pot(
                coke, op, geom, solver_cfg, op.M_dis_kg_h, rf,
                flue_temps_K, h_conv_flue, skeleton, oti, dp_eff, eps_bed,
            )
            return float(res["Q_cw_W"]) - q_target_W

        f_lo = eval_q(0.0)
        f_hi = eval_q(0.12)
        if f_lo <= 0.0:
            R_fouling_used = 0.0
        elif f_hi >= 0.0:
            R_fouling_used = 0.12
        else:
            lo, hi = 0.0, 0.12
            for _ in range(16):
                mid = 0.5 * (lo + hi)
                if eval_q(mid) > 0.0:
                    lo = mid
                else:
                    hi = mid
            R_fouling_used = 0.5 * (lo + hi)

    if geom.pot_flow_cv > 0.0:
        sq3 = math.sqrt(3.0)
        rates = [
            max(0.3 * op.M_dis_kg_h, op.M_dis_kg_h * (1.0 - sq3 * geom.pot_flow_cv)),
            op.M_dis_kg_h,
            op.M_dis_kg_h * (1.0 + sq3 * geom.pot_flow_cv),
        ]
        probs = [1.0 / 6.0, 2.0 / 3.0, 1.0 / 6.0]
    else:
        rates = [op.M_dis_kg_h]
        probs = [1.0]

    samples = [
        _solve_single_pot(
            coke, op, geom, solver_cfg, m_rate, R_fouling_used,
            flue_temps_K, h_conv_flue, skeleton, oti, dp_eff, eps_bed,
        )
        for m_rate in rates
    ]

    return build_calciner_output(
        coke=coke,
        op=op,
        geom=geom,
        flue_temps_K=flue_temps_K,
        R_fouling_used=R_fouling_used,
        samples=samples,
        sample_probs=probs,
    )
