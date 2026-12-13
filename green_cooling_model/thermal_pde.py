from __future__ import annotations

import math
from typing import Dict, Tuple
import numpy as np

from .schemas import GreenCoolingProcessInput, UpstreamGreenBlockInput


def clip_val(v: float, lo: float, hi: float) -> float:
    return min(max(float(v), lo), hi)


def p_sat_kpa(T_c: float) -> float:
    t = clip_val(T_c, -20.0, 180.0)
    return 0.6108 * math.exp((17.27 * t) / (t + 237.3))


def _march_generalized_radial(
    T_vec: np.ndarray,
    T_amb_C: float,
    h_conv: float,
    total_s: float,
    n_steps: int,
    in_air: bool,
    v_wind: float,
    r_f: np.ndarray,
    dr: float,
    p_geom: float,
    vol_w: np.ndarray,
    area_f: np.ndarray,
    rho: float,
    cp: float,
    k_cond: float,
    T_g: float,
    T_demold: float,
    tau_y0: float,
    pitch_excess: float,
    bleed_idx: float,
    RH_pct: float,
    c_geom: float = 0.714,
    gabd: float = 1.60,
) -> Dict[str, object]:
    Nr = len(T_vec)
    dt = total_s / max(n_steps, 1)
    T_cur = T_vec.copy()
    max_shock = 0.0
    max_stress_MPa = 0.0
    sigma_t_at_max = 3.0
    vol_loss_g_t = 0.0
    creep_int = 0.0
    T_surf_min = float(T_cur[-1])
    T_surf_rebound = float(T_cur[-1])
    dry_pot_kpa_h = 0.0

    vi = (r_f[1:] ** (p_geom + 1.0) - r_f[:-1] ** (p_geom + 1.0)) / (p_geom + 1.0)
    gamma = rho * cp * vi / dt

    a = np.zeros(Nr, dtype=float)
    b = np.zeros(Nr, dtype=float)
    c = np.zeros(Nr, dtype=float)
    cL = np.zeros(Nr, dtype=float)
    cR = np.zeros(Nr, dtype=float)
    cL[1:] = k_cond * area_f[1:Nr] / dr
    cR[:-1] = k_cond * area_f[1:Nr] / dr
    R_bound = (0.5 * dr / k_cond) + (1.0 / max(h_conv, 0.5))
    cR[-1] = area_f[Nr] / R_bound
    a = -cL
    c[:-1] = -cR[:-1]
    b = gamma + cL + cR

    cp_arr = np.empty(Nr, dtype=float)
    cp_arr[0] = c[0] / b[0]
    inv_denom = np.empty(Nr, dtype=float)
    inv_denom[0] = 1.0 / b[0]
    for i in range(1, Nr):
        denom = b[i] - a[i] * cp_arr[i - 1]
        inv_denom[i] = 1.0 / denom
        cp_arr[i] = c[i] * inv_denom[i] if i < Nr - 1 else 0.0

    dp_arr = np.empty(Nr, dtype=float)
    T_new = np.empty(Nr, dtype=float)

    for _ in range(n_steps):
        d = gamma * T_cur
        d[-1] += cR[-1] * T_amb_C

        dp_arr[0] = d[0] * inv_denom[0]
        for i in range(1, Nr):
            dp_arr[i] = (d[i] - a[i] * dp_arr[i - 1]) * inv_denom[i]
        T_new[-1] = dp_arr[-1]
        for i in range(Nr - 2, -1, -1):
            T_new[i] = dp_arr[i] - cp_arr[i] * T_new[i + 1]

        T_cur[:] = T_new
        T_mean = float(np.sum(vol_w * T_cur))
        T_surf = float(T_cur[-1])

        if T_surf < T_surf_min:
            T_surf_min = T_surf
        if T_surf > T_surf_min:
            T_surf_rebound = max(T_surf_rebound, T_surf)

        # Thermo-elastic stress develops strictly below binder glass transition Tg (viscous relaxation above Tg)
        if T_surf < T_g:
            T_ref_glass = min(T_mean, T_g)
            dT_glass = max(0.0, T_ref_glass - T_surf)
            if dT_glass > 0.0:
                nu_g = 0.24
                dens_fac = (max(gabd, 1.20) / 1.60) ** 2.2
                u_surf = clip_val((T_g - T_surf) / max(T_g, 20.0), 0.0, 1.15)
                u_ref = clip_val((T_g - T_ref_glass) / max(T_g, 20.0), 0.0, 1.15)
                E_surf_MPa = (1350.0 + 2750.0 * u_surf) * dens_fac
                E_ref_MPa = (1350.0 + 2750.0 * u_ref) * dens_fac
                E_chord_MPa = 0.5 * (E_surf_MPa + E_ref_MPa)
                T_mid_g = 0.5 * (max(T_surf, 0.0) + max(T_ref_glass, 0.0))
                alpha_g = (21.5 + 3.2 * max(pitch_excess, 0.0)) * 1e-6 * (
                    0.88 + 0.12 * clip_val(T_mid_g / max(T_g, 20.0), 0.0, 1.0)
                )
                sigma_th_MPa = (c_geom / (1.0 - nu_g)) * E_chord_MPa * alpha_g * dT_glass

                flaw_pen = (
                    1.0
                    + 0.14 * max(pitch_excess, 0.0)
                    + 0.10 * max(bleed_idx - 1.0, 0.0)
                    + 0.08 * max(-pitch_excess, 0.0)
                )
                sigma_t_MPa = (
                    (2.35 + 0.42 * u_surf)
                    * ((max(gabd, 1.20) / 1.60) ** 2.0)
                    / flaw_pen
                )
                shock_ratio = sigma_th_MPa / max(sigma_t_MPa, 0.5)
                if shock_ratio > max_shock:
                    max_shock = shock_ratio
                    max_stress_MPa = sigma_th_MPa
                    sigma_t_at_max = sigma_t_MPa

        if in_air and T_surf > 80.0:
            T_K = T_surf + 273.15
            rate_g_t_s = (
                1350.0
                * (1.0 + 0.22 * math.sqrt(max(v_wind, 0.1)))
                * math.exp(-4100.0 / T_K)
                * (((T_surf - 80.0) / 50.0) ** 1.20)
            )
            vol_loss_g_t += rate_g_t_s * dt

        if in_air and T_surf > T_amb_C + 3.0:
            dp_vap = max(0.0, p_sat_kpa(T_surf) - (RH_pct / 100.0) * p_sat_kpa(T_amb_C))
            dry_pot_kpa_h += dp_vap * (dt / 3600.0)

        glass_mask = T_cur < T_g
        f_glass = float(np.sum(vol_w[glass_mask]))
        if f_glass < 0.58:
            soft_mask = ~glass_mask
            if np.any(soft_mask):
                T_soft = float(np.sum(vol_w[soft_mask] * T_cur[soft_mask]) / np.sum(vol_w[soft_mask]))
                tau_eff = tau_y0 * math.exp(0.048 * (T_demold - T_soft)) * (1.0 + 11.0 * (f_glass ** 1.5))
                creep_int += (dt / 3600.0) / (max(tau_eff, 1.5) ** 2.0)

    return {
        "T_final": T_cur,
        "max_shock": max_shock,
        "max_stress_MPa": max_stress_MPa,
        "sigma_t_MPa": sigma_t_at_max,
        "vol_loss_g_t": vol_loss_g_t,
        "creep_int": creep_int,
        "T_surf_rebound": T_surf_rebound,
        "dry_pot_kpa_h": dry_pot_kpa_h,
    }


def solve_two_phase_cooling_pde(
    block: UpstreamGreenBlockInput, proc: GreenCoolingProcessInput
) -> Dict[str, float]:
    L = block.length_mm / 1000.0
    W = block.width_mm / 1000.0
    H = block.height_mm / 1000.0
    A_over_V = 2.0 * (1.0 / L + 1.0 / W + 1.0 / H)
    R_min = 0.5 * min(L, W, H)
    p_geom = max(0.2, R_min * A_over_V - 1.0)
    c_geom = 1.0 / (1.0 + 0.42 * (R_min / max(L, 0.2) + R_min / max(W, 0.2) + R_min / max(H, 0.2)))

    Nr = 21
    dr = R_min / Nr
    r_f = np.arange(Nr + 1, dtype=float) * dr
    vol_w = (r_f[1:] ** (p_geom + 1.0) - r_f[:-1] ** (p_geom + 1.0)) / (R_min ** (p_geom + 1.0))
    area_f = r_f ** p_geom

    gabd = block.gabd_measured_pre_cool_g_cm3
    rho = gabd * 1000.0
    cp = 1260.0
    k_cond = 3.35 * ((gabd / 1.60) ** 1.5)
    T_g = block.SP_effective_C - 30.0

    T0 = np.full(Nr, block.T_demold_C, dtype=float)
    T0[-1] -= 1.5 * (proc.t_pre_cool_conveyor_s / 45.0)
    T_entry = float(np.sum(vol_w * T0))
    pah_conv = 0.18 * proc.t_pre_cool_conveyor_s * max(0.0, (block.T_demold_C - 120.0) / 30.0)

    if proc.cooling_mode == "water_immersion":
        h_w = 240.0 + 380.0 * math.sqrt(max(proc.v_water_flow_m_s, 0.02))
        ph1 = _march_generalized_radial(
            T0, proc.T_water_C, h_w, proc.t_immersion_min * 60.0, 100, False, 0.0,
            r_f, dr, p_geom, vol_w, area_f, rho, cp, k_cond, T_g,
            block.T_demold_C, block.tau_yield_demold_kPa, block.pitch_excess_wt_pct,
            block.pitch_bleeding_index, proc.RH_storage_pct, c_geom, gabd,
        )
        buoy_fac = 1.0 - (1.0 / max(gabd, 1.1))
        sigma_cool = 9.80665 * gabd * H * buoy_fac
    else:
        v_eff = proc.v_air_m_s if proc.air_cooling_type == "forced_fan_tunnel" else 0.35
        h_a = 6.5 + 7.2 * (v_eff ** 0.78)
        ph1 = _march_generalized_radial(
            T0, proc.T_ambient_air_C, h_a, proc.t_air_cool_h * 3600.0, 120, True, v_eff,
            r_f, dr, p_geom, vol_w, area_f, rho, cp, k_cond, T_g,
            block.T_demold_C, block.tau_yield_demold_kPa, block.pitch_excess_wt_pct,
            block.pitch_bleeding_index, proc.RH_storage_pct, c_geom, gabd,
        )
        sigma_cool = 9.80665 * gabd * H

    T_after = ph1["T_final"]
    T_core_exit = float(T_after[0])
    T_shell_exit = float(T_after[-1])
    T_bulk_exit = float(np.sum(vol_w * T_after))
    slump_cool = 28.0 * block.height_mm * (sigma_cool ** 2) * float(ph1["creep_int"]) * 1e-4

    ph2 = _march_generalized_radial(
        T_after, proc.T_yard_ambient_C, 9.5, proc.t_storage_yard_h * 3600.0, 120, True, 0.4,
        r_f, dr, p_geom, vol_w, area_f, rho, cp, k_cond, T_g,
        block.T_demold_C, block.tau_yield_demold_kPa, block.pitch_excess_wt_pct,
        block.pitch_bleeding_index, proc.RH_storage_pct,
    )
    sigma_stack = 9.80665 * gabd * H * ((proc.stack_layers - 1) + 0.5)
    slump_stack = 28.0 * block.height_mm * (sigma_stack ** 2) * float(ph2["creep_int"]) * 1e-4

    return {
        "cp": cp,
        "T_entry": T_entry,
        "T_core_exit": T_core_exit,
        "T_shell_exit": T_shell_exit,
        "T_bulk_exit": T_bulk_exit,
        "T_rebound_max": float(ph2["T_surf_rebound"]),
        "dry_pot_kpa_h": float(ph2["dry_pot_kpa_h"]),
        "shock_idx": max(float(ph1["max_shock"]), float(ph2["max_shock"])),
        "max_stress_MPa": max(float(ph1["max_stress_MPa"]), float(ph2["max_stress_MPa"])),
        "sigma_t_MPa": float(ph1["sigma_t_MPa"]) if float(ph1["max_shock"]) >= float(ph2["max_shock"]) else float(ph2["sigma_t_MPa"]),
        "pah_loss_g_t": pah_conv + float(ph1["vol_loss_g_t"]) + float(ph2["vol_loss_g_t"]),
        "slump_cool_mm": slump_cool,
        "slump_stack_mm": slump_stack,
    }
