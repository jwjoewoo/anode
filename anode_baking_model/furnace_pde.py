from __future__ import annotations

import math
from typing import Dict, List

from .schemas import RingFurnaceOperatingInput, UpstreamGreenAnodeFullState

R_GAS = 8.31446
SIGMA_SB = 5.67037e-8


def clip_val(v: float, lo: float, hi: float) -> float:
    return min(max(float(v), lo), hi)


def solve_ring_furnace_pde(
    up: UpstreamGreenAnodeFullState, op: RingFurnaceOperatingInput
) -> Dict[str, object]:
    t_pre_tot = op.n_preheat_sections * op.fire_cycle_h
    t_heat_tot = op.n_heating_sections * op.fire_cycle_h
    t_cool_tot = op.n_cooling_sections * op.fire_cycle_h
    t_total_h = t_pre_tot + t_heat_tot + t_cool_tot

    cover_deficit = max(0.0, (200.0 - op.top_cover_thickness_mm) / 100.0)
    leak_chill = max(0.0, (op.air_leakage_pct - 12.0) / 10.0)
    if op.pit_layer_position == "top":
        dT_pos = -(28.0 + 45.0 * cover_deficit + 22.0 * leak_chill)
    elif op.pit_layer_position == "bottom":
        dT_pos = -8.0
    else:
        dT_pos = 0.0

    t_250 = max(12.0, 0.30 * t_pre_tot)
    dt_devol = 300.0 / max(op.ramp_250_550_C_h, 3.0)
    t_550 = min(t_pre_tot + 0.30 * t_heat_tot, t_250 + dt_devol)
    t_soak_end = t_pre_tot + t_heat_tot
    t_soak_start = max(t_550 + 14.0, t_soak_end - op.soaking_flue_h)
    T_peak_eff = op.T_flue_target_C + dT_pos

    exp = math.exp

    def flue_temp_C(th: float) -> float:
        if th <= t_250:
            return 35.0 + (270.0 - 35.0) * (th / t_250)
        if th <= t_550:
            return 270.0 + (620.0 - 270.0) * ((th - t_250) / max(t_550 - t_250, 1.0))
        if th <= t_soak_start:
            return 620.0 + (T_peak_eff - 620.0) * ((th - t_550) / max(t_soak_start - t_550, 1.0))
        if th <= t_soak_end:
            return T_peak_eff
        frac_c = (th - t_soak_end) / max(t_cool_tot, 1.0)
        return max(35.0, 35.0 + (T_peak_eff - 35.0) * exp(-3.85 * frac_c))

    L_half = 0.5 * (up.anode_thickness_mm / 1000.0)
    Nx = 15
    dx = L_half / Nx
    inv_dx2 = 1.0 / (dx * dx)
    Nt = 280
    dt = (t_total_h * 3600.0) / Nt
    inv_dt = 1.0 / dt
    dt_hours = dt / 3600.0

    T = [30.0] * Nx
    T_max_seen = [30.0] * Nx
    w_w = [up.moisture_in_wt_pct / 100.0] * Nx
    f_p = up.total_pitch_wt_pct / 100.0
    cv0 = up.coking_value_lab_pct / 100.0
    w_tar = [f_p * (1.0 - cv0) * 0.82] * Nx
    w_h2 = [f_p * (1.0 - cv0) * 0.18] * Nx

    d_wall = op.wall_thickness_mm / 1000.0
    d_pack = (op.packing_thickness_mm + 0.55 * op.wall_age_bowing_mm) / 1000.0
    wall_res = d_wall / 1.65
    rho_s = up.gabd_dry_g_cm3 * 1000.0

    max_dT_devol = 0.0
    max_cool_dT_rigid = 0.0
    T_at_max_cool_dT = 200.0
    max_steam_P = 101.3
    max_tar_P = 101.3
    tar_rate_w_sum = 0.0
    tar_rel_sum = 0.0
    soak_1080_h = 0.0

    perm_base = ((up.green_porosity_pct / 15.64) ** 2.0) / max(0.55, up.glaze_seal_idx ** 0.85)
    fines_factor = 1.0 - 0.012 * clip_val(op.packing_fines_degradation_pct - 5.0, 0.0, 40.0)
    len_scale_sq = (L_half / 0.305) ** 2
    steam_coeff = 4.2e8 * len_scale_sq / max(perm_base, 0.15)
    tar_coeff = 2.8e7 * len_scale_sq / max(perm_base, 0.15)

    Q_sink = [0.0] * Nx
    cp_arr = [0.0] * Nx
    dp_arr = [0.0] * Nx
    T_new = [0.0] * Nx

    curve_hours: List[float] = []
    curve_flue: List[float] = []
    curve_surf: List[float] = []
    curve_core: List[float] = []

    for step in range(Nt):
        th = (step + 0.5) * (t_total_h / Nt)
        Tf_C = flue_temp_C(th)
        Tf_K = Tf_C + 273.15
        Ts_K = T[-1] + 273.15

        r_steam_max = 0.0
        r_tar_sum = 0.0
        T_sum = 0.0

        for i in range(Nx):
            Ti = T[i]
            T_sum += Ti
            inv_RT = 1.0 / (R_GAS * (Ti + 273.15))
            dww = w_w[i] * (1.0 - exp(-65.0 * exp(-43000.0 * inv_RT) * dt)) if Ti > 75.0 else 0.0
            dwt = w_tar[i] * (1.0 - exp(-1.8e5 * exp(-96000.0 * inv_RT) * dt)) if Ti > 200.0 else 0.0
            dwh = w_h2[i] * (1.0 - exp(-3.2e4 * exp(-138000.0 * inv_RT) * dt)) if Ti > 480.0 else 0.0

            w_w[i] -= dww
            w_tar[i] -= dwt
            w_h2[i] -= dwh

            Q_sink[i] = rho_s * inv_dt * (2.26e6 * dww + 3.8e5 * dwt + 1.8e5 * dwh)
            rs = dww * inv_dt
            if rs > r_steam_max:
                r_steam_max = rs
            r_tar_sum += dwt * inv_dt

        r_tar_mean = r_tar_sum / Nx
        T_mid = clip_val(T_sum / Nx, 20.0, 1200.0)
        cp_s = 900.0 + 1.08 * T_mid - 2.6e-4 * (T_mid * T_mid)
        k_anode = 3.10 + 2.50 * clip_val((T_mid - 300.0) / 800.0, 0.0, 1.15)
        k_pack = (0.85 + 1.95 * ((Tf_K / 1000.0) ** 2.6)) * fines_factor
        h_flue = 26.0 + 0.78 * SIGMA_SB * (Tf_K * Tf_K + Ts_K * Ts_K) * (Tf_K + Ts_K)
        R_ext = (1.0 / h_flue) + wall_res + (d_pack / max(k_pack, 0.35)) + (0.5 * dx / k_anode)

        gamma = rho_s * cp_s * inv_dt
        c_cond = k_anode * inv_dx2
        inv_R_dx = 1.0 / (R_ext * dx)

        b0 = gamma + c_cond
        cp_arr[0] = -c_cond / b0
        dp_arr[0] = (gamma * T[0] - Q_sink[0]) / b0
        b_mid = gamma + 2.0 * c_cond
        for i in range(1, Nx - 1):
            den = b_mid + c_cond * cp_arr[i - 1]
            cp_arr[i] = -c_cond / den
            dp_arr[i] = (gamma * T[i] - Q_sink[i] + c_cond * dp_arr[i - 1]) / den
        b_last = gamma + c_cond + inv_R_dx
        den_last = b_last + c_cond * cp_arr[Nx - 2]
        dp_arr[-1] = (gamma * T[-1] - Q_sink[-1] + inv_R_dx * Tf_C + c_cond * dp_arr[Nx - 2]) / den_last

        T_new[-1] = dp_arr[-1]
        for i in range(Nx - 2, -1, -1):
            T_new[i] = dp_arr[i] - cp_arr[i] * T_new[i + 1]

        T_new_sum = 0.0
        for i in range(Nx):
            T_new_sum += T_new[i]
            if T_new[i] > T_max_seen[i]:
                T_max_seen[i] = T_new[i]
            T[i] = T_new[i]

        local_rate = ((T_new_sum - T_sum) / Nx) / dt_hours
        if r_tar_mean > 1e-9:
            tar_rate_w_sum += (r_tar_mean * dt) * max(0.0, local_rate)
            tar_rel_sum += r_tar_mean * dt

        if 250.0 <= T[0] <= 550.0:
            dT_dev = T[-1] - T[0]
            if dT_dev > max_dT_devol:
                max_dT_devol = dT_dev
        # Rigid baked carbon cooling stage: track core-to-surface tensile gradient only after coking peak
        if th > t_soak_end:
            dT_cool = max(0.0, T[0] - T[-1])
            if dT_cool > max_cool_dT_rigid:
                max_cool_dT_rigid = dT_cool
                T_at_max_cool_dT = 0.5 * (T[0] + T[-1])
        if T[0] >= 1080.0 and th <= t_soak_end + 8.0:
            soak_1080_h += dt_hours

        p_steam = 101.3 + steam_coeff * r_steam_max
        p_tar = 101.3 + tar_coeff * r_tar_mean
        if p_steam > max_steam_P:
            max_steam_P = p_steam
        if p_tar > max_tar_P:
            max_tar_P = p_tar

        if step % 6 == 0 or step == Nt - 1:
            curve_hours.append(round(th, 1))
            curve_flue.append(round(Tf_C, 1))
            curve_surf.append(round(T[-1], 1))
            curve_core.append(round(T[0], 1))

    T_core_peak = T_max_seen[0]
    T_surf_peak = T_max_seen[-1]
    T_unload_core = T[0]
    ebt_c = 0.62 * T_core_peak + 0.38 * T_surf_peak + 8.0 * math.log(1.0 + soak_1080_h / 12.0)

    eff_devol_ramp = (tar_rate_w_sum / tar_rel_sum) if tar_rel_sum > 1e-8 else op.ramp_250_550_C_h

    return {
        "t_total_h": t_total_h,
        "cover_deficit": cover_deficit,
        "T_core_peak": T_core_peak,
        "T_surf_peak": T_surf_peak,
        "T_unload_core": T_unload_core,
        "EBT_C": ebt_c,
        "max_dT_devol": max_dT_devol,
        "max_cool_dT_rigid": max_cool_dT_rigid,
        "T_at_max_cool_dT": T_at_max_cool_dT,
        "max_steam_P": max_steam_P,
        "max_tar_P": max_tar_P,
        "eff_devol_ramp": eff_devol_ramp,
        "curve_hours": curve_hours,
        "curve_flue": curve_flue,
        "curve_surf": curve_surf,
        "curve_core": curve_core,
    }
