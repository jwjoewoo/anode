"""Stage-by-stage mass balance, energy consumption, and thermal profile simulation."""

import math


def _clamp(val, lo, hi):
    return max(lo, min(hi, float(val)))


def _build_baking_profile(max_temp_c, heating_rate, soaking_hours):
    """Build flue, anode surface, and anode core time-temperature arrays for charting."""
    t_ambient = 45.0
    # Zone 1: Ambient -> 250 C gentle preheat (~14 C/h)
    rate1 = 15.0
    dt1 = (250.0 - t_ambient) / rate1

    # Zone 2: Critical devolatilization 250 -> 550 C at user heating rate
    rate2 = max(4.0, heating_rate)
    dt2 = (550.0 - 250.0) / rate2

    # Zone 3: 550 -> max_temp_c (~12 C/h)
    rate3 = 12.0
    dt3 = max(5.0, (max_temp_c - 550.0) / rate3)

    # Zone 4: Soaking plateau
    dt4 = max(8.0, soaking_hours)

    # Zone 5: Cooling down to ~220 C unloader temperature (~12 C/h)
    dt5 = (max_temp_c - 220.0) / 11.5

    total_hours = dt1 + dt2 + dt3 + dt4 + dt5
    n_pts = 48
    points = []

    # Thermal lag depends on heating rate (higher rate -> larger core-surface delta T)
    for i in range(n_pts + 1):
        h = total_hours * (i / n_pts)
        if h <= dt1:
            t_flue = t_ambient + rate1 * h
            lag_surf = 18.0
            lag_core = 42.0
        elif h <= dt1 + dt2:
            t_flue = 250.0 + rate2 * (h - dt1)
            lag_surf = 22.0 + 1.2 * rate2
            lag_core = lag_surf + 28.0 + 3.6 * rate2
        elif h <= dt1 + dt2 + dt3:
            t_flue = 550.0 + rate3 * (h - dt1 - dt2)
            lag_surf = 25.0
            lag_core = 65.0
        elif h <= dt1 + dt2 + dt3 + dt4:
            # Soaking reduces core-to-surface lag exponentially
            frac = (h - (dt1 + dt2 + dt3)) / dt4
            t_flue = max_temp_c
            lag_surf = 18.0 * math.exp(-2.2 * frac)
            lag_core = 55.0 * math.exp(-2.1 * frac) + 8.0
        else:
            t_flue = max_temp_c - 11.5 * (h - (dt1 + dt2 + dt3 + dt4))
            lag_surf = -14.0
            lag_core = -38.0

        t_surf = max(t_ambient, t_flue - lag_surf)
        t_core = max(t_ambient, t_flue - lag_core)
        points.append({
            "hour": round(h, 1),
            "flue_temp_c": round(t_flue, 1),
            "surface_temp_c": round(t_surf, 1),
            "core_temp_c": round(t_core, 1),
        })

    max_delta_t_250_550 = round(28.0 + 3.6 * rate2, 1)
    return {
        "total_cycle_hours": round(total_hours, 1),
        "devol_zone_hours": round(dt2, 1),
        "max_core_surface_delta_c": max_delta_t_250_550,
        "points": points,
    }


def run_process_stages(config, materials_info, formulation_info):
    """Compute backward mass balance from 1.000 t qualified baked anode and stage metrics."""
    proc = config["process"]
    annual_kt = max(10.0, float(config["meta"].get("annual_capacity_kt", 300.0)))

    coke_blend = materials_info["coke_blend"]
    pitch_props = materials_info["pitch"]
    pitch_ratio = pitch_props["ratio"]
    pitch_delta = formulation_info["pitch_delta_pct"]
    packing_score = formulation_info["packing_score"]
    dust_pct = formulation_info["normalized"]["dust_lt_0075_pct"]

    # --- Stage 5 params (Baking) needed first for backward mass balance ---
    bak = proc["baking"]
    baking_max_temp = _clamp(bak.get("max_temp_c", 1150.0), 1020.0, 1260.0)
    heating_rate = _clamp(bak.get("heating_rate_250_550_c_h", 11.5), 5.0, 24.0)
    soaking_hours = _clamp(bak.get("soaking_hours", 32.0), 10.0, 60.0)
    flue_draft = _clamp(bak.get("flue_draft_pa", 140.0), 60.0, 250.0)
    packing_coke_kg_t = _clamp(bak.get("packing_coke_loss_kg_t", 14.0), 4.0, 35.0)
    baked_reject_rate = _clamp(bak.get("reject_rate_pct", 1.2) / 100.0, 0.0, 0.15)

    base_cv = pitch_props["coking_value_pct"] / 100.0
    cv_eff = _clamp(
        base_cv
        + 0.0022 * (12.0 - heating_rate)
        + 0.00010 * (baking_max_temp - 1150.0)
        + 0.0005 * (soaking_hours - 32.0),
        0.40,
        0.74,
    )
    baking_weight_loss_frac = pitch_ratio * (1.0 - cv_eff)

    # --- Stage 4 params (Forming) ---
    frm = proc["forming"]
    forming_temp = _clamp(frm.get("temp_c", 146.0), 115.0, 185.0)
    vacuum_kpa = _clamp(frm.get("vacuum_kpa", 12.0), 2.0, 60.0)
    vib_time = _clamp(frm.get("vibration_time_s", 42.0), 15.0, 90.0)
    vib_intensity = _clamp(frm.get("vibration_intensity", 1.0), 0.75, 1.25)
    green_reject_rate = _clamp(frm.get("reject_rate_pct", 2.0) / 100.0, 0.0, 0.15)

    # --- Stage 3 params (Kneading) ---
    knd = proc["kneading"]
    kneading_temp = _clamp(knd.get("temp_c", 166.0), 130.0, 205.0)
    kneading_time = _clamp(knd.get("time_min", 38.0), 15.0, 80.0)
    kneading_power_base = _clamp(knd.get("power_kwh_t", 14.0), 5.0, 35.0)

    # --- Stage 2 params (Milling) ---
    mil = proc["milling"]
    milling_loss_rate = _clamp(mil.get("mechanical_loss_pct", 1.0) / 100.0, 0.0, 0.05)
    milling_power_base = _clamp(mil.get("base_power_kwh_t", 24.0), 8.0, 60.0)

    # --- Stage 1 params (Calcination) ---
    clc = proc["calcination"]
    furnace_type = clc.get("furnace_type", "rotary_kiln")
    calc_temp = _clamp(clc.get("temp_c", 1290.0), 1150.0, 1400.0)
    calc_res_min = _clamp(clc.get("residence_min", 45.0), 20.0, 90.0)
    burn_off_base_pct = _clamp(clc.get("burn_off_loss_pct", 4.2), 1.0, 10.0)

    # ==========================================================
    # Backward Mass Balance (per 1.000 t qualified baked anode)
    # ==========================================================
    qualified_baked_t = 1.000
    total_baked_out_t = qualified_baked_t / (1.0 - baked_reject_rate)
    baked_reject_t = total_baked_out_t - qualified_baked_t

    green_to_baking_t = total_baked_out_t / (1.0 - baking_weight_loss_frac)
    baking_volatiles_loss_t = green_to_baking_t - total_baked_out_t

    gross_formed_t = green_to_baking_t / (1.0 - green_reject_rate)
    green_recycle_t = gross_formed_t - green_to_baking_t

    # Green rejects recycle back into kneading/forming, so net fresh paste matches green_to_baking_t
    net_fresh_paste_t = green_to_baking_t
    fresh_pitch_t = net_fresh_paste_t * pitch_ratio
    fresh_dry_agg_t = net_fresh_paste_t * (1.0 - pitch_ratio)

    dry_agg_feed_t = fresh_dry_agg_t / (1.0 - milling_loss_rate)
    milling_dust_loss_t = dry_agg_feed_t - fresh_dry_agg_t

    butts_share = materials_info["dry_aggregate"]["butts_share"]
    butts_t = dry_agg_feed_t * butts_share
    cpc_needed_t = dry_agg_feed_t * (1.0 - butts_share)

    feed_mode = coke_blend["feed_mode"]
    if feed_mode == "green_coke":
        m_frac = _clamp(coke_blend["moisture_pct"] / 100.0, 0.0, 0.25)
        vm_frac = _clamp(coke_blend["vm_pct"] / 100.0, 0.0, 0.25)
        eff_burn_off_pct = burn_off_base_pct * (0.70 if furnace_type == "shaft_calciner" else 1.0)
        burn_frac = _clamp(eff_burn_off_pct / 100.0, 0.005, 0.15)
        calc_yield = (1.0 - m_frac) * (1.0 - vm_frac) * (1.0 - burn_frac)
        green_coke_t = cpc_needed_t / max(0.5, calc_yield)
        calc_loss_t = green_coke_t - cpc_needed_t
        cpc_purchased_t = 0.0

        # CPC Real Density increases with calcination temp and residence time
        cpc_rd = _clamp(
            coke_blend["cpc_real_density_base"]
            + 0.00052 * (calc_temp - 1290.0)
            + 0.00022 * (calc_res_min - 45.0),
            1.98,
            2.13,
        )
        # Calcination energy per t qualified baked anode
        if furnace_type == "shaft_calciner":
            calc_gas_nm3 = cpc_needed_t * max(4.0, 9.5 + 0.045 * (calc_temp - 1290.0))
            calc_elec_kwh = green_coke_t * 18.0
        else:
            calc_gas_nm3 = cpc_needed_t * max(8.0, 19.5 + 0.075 * (calc_temp - 1290.0) - 0.6 * (coke_blend["vm_pct"] - 10.5))
            calc_elec_kwh = green_coke_t * 23.0
    else:
        calc_yield = 1.0
        green_coke_t = 0.0
        calc_loss_t = 0.0
        cpc_purchased_t = cpc_needed_t
        cpc_rd = _clamp(coke_blend["cpc_real_density_base"], 1.98, 2.13)
        calc_gas_nm3 = 0.0
        calc_elec_kwh = 0.0

    coke_a_share = coke_blend["coke_a_share"]
    coke_b_share = coke_blend["coke_b_share"]
    coke_a_in_t = (green_coke_t if feed_mode == "green_coke" else cpc_purchased_t) * coke_a_share
    coke_b_in_t = (green_coke_t if feed_mode == "green_coke" else cpc_purchased_t) * coke_b_share

    # ==========================================================
    # Stage Physics, Scores, and Energy Consumption
    # ==========================================================
    # Stage 2: Milling electricity scales with dust % and grindability
    milling_elec_kwh = dry_agg_feed_t * milling_power_base * (0.55 + 0.45 * (dust_pct / 28.0)) * coke_blend["grindability_factor"]

    # Stage 3: Kneading adequacy
    sp = pitch_props["softening_point_c"]
    dt_knead = kneading_temp - sp  # optimal 50..58 C
    knead_temp_penalty = abs(dt_knead - 54.0) * 0.65
    knead_time_penalty = abs(kneading_time - 38.0) * 0.35
    kneading_score = _clamp(96.0 - knead_temp_penalty - knead_time_penalty, 45.0, 99.0)

    # Thermal oil heating energy for kneading (~30 C -> kneading_temp) converted to Nm3 gas equiv
    thermal_kj = net_fresh_paste_t * 1000.0 * 1.15 * max(40.0, kneading_temp - 30.0)
    kneading_gas_nm3 = (thermal_kj / 35500.0) / 0.80  # 35.5 MJ/Nm3 gas, 80% heater eff
    kneading_elec_kwh = gross_formed_t * kneading_power_base

    # Stage 4: Forming GABD prediction
    dt_form = forming_temp - sp  # optimal 30..38 C
    form_temp_penalty = abs(dt_form - 34.0) * 0.0012
    vacuum_bonus = (12.0 - vacuum_kpa) * 0.0011  # stronger vacuum (lower kPa) increases density
    vib_time_bonus = 0.0009 * (vib_time - 42.0) if vib_time <= 52.0 else 0.009 - 0.0004 * (vib_time - 52.0)
    vib_int_bonus = 0.045 * (vib_intensity - 1.0)
    packing_bonus = 0.0018 * (packing_score - 90.0)
    knead_bonus = 0.0008 * (kneading_score - 90.0)

    # Pitch filling effect on GABD: slight underfill reduces density; excess pitch pushes denser coke grains apart
    if pitch_delta >= 0:
        pitch_gabd_term = -0.011 * pitch_delta - 0.004 * (pitch_delta ** 2)
    else:
        pitch_gabd_term = 0.014 * pitch_delta - 0.006 * (pitch_delta ** 2)

    gabd_g_cm3 = _clamp(
        1.623
        + packing_bonus
        + knead_bonus
        + vacuum_bonus
        + vib_time_bonus
        + vib_int_bonus
        + pitch_gabd_term
        - form_temp_penalty,
        1.48,
        1.69,
    )
    forming_elec_kwh = gross_formed_t * (11.5 * vib_intensity)

    # Stage 5: Baking shrinkage, gas consumption, crack risk
    # Volume shrinkage typically 2.3% - 3.6%; rises with higher max temp and optimal pitch coking
    baking_vol_shrinkage = _clamp(
        0.0275
        + 0.00008 * (baking_max_temp - 1150.0)
        + 0.0012 * pitch_delta
        - 0.0020 * max(0.0, heating_rate - 13.0),
        0.014,
        0.045,
    )

    # Gas consumption in ring furnace (Nm3 per t qualified baked anode)
    volatile_credit_nm3 = max(-4.0, min(6.0, (baking_weight_loss_frac - 0.060) * 320.0))
    baking_gas_nm3 = max(
        48.0,
        (72.5 + 0.095 * (baking_max_temp - 1150.0) + 0.40 * (soaking_hours - 32.0) - volatile_credit_nm3)
        * total_baked_out_t,
    )
    baking_elec_kwh = total_baked_out_t * 34.0 + 9.0  # ID fans + cranes + env treatment fans

    # Crack risk index (0-100)
    rate_risk = max(0.0, heating_rate - 9.5) * 4.2
    pitch_excess_risk = max(0.0, pitch_delta) * 7.5
    pitch_deficit_risk = max(0.0, -pitch_delta - 0.5) * 4.5
    vacuum_risk = max(0.0, vacuum_kpa - 10.0) * 0.65
    soak_risk = max(0.0, 28.0 - soaking_hours) * 0.70
    form_temp_risk = max(0.0, abs(dt_form - 34.0) - 8.0) * 0.65
    crack_risk_index = _clamp(
        10.0 + rate_risk + pitch_excess_risk + pitch_deficit_risk + vacuum_risk + soak_risk + form_temp_risk,
        4.0,
        98.0,
    )

    baking_profile = _build_baking_profile(baking_max_temp, heating_rate, soaking_hours)

    total_elec_kwh = calc_elec_kwh + milling_elec_kwh + kneading_elec_kwh + forming_elec_kwh + baking_elec_kwh
    total_gas_nm3 = calc_gas_nm3 + kneading_gas_nm3 + baking_gas_nm3

    # Build structured stage summaries (for PFD and Mass/Energy Balance table)
    def annualize(val_per_t):
        return round(val_per_t * annual_kt, 3)

    stages = [
        {
            "id": "calcination",
            "name": "石油焦煅烧",
            "tab_target": "process",
            "active": feed_mode == "green_coke",
            "input_t": round(green_coke_t, 4),
            "output_t": round(cpc_needed_t, 4),
            "loss_t": round(calc_loss_t, 4),
            "annual_output_kt": annualize(cpc_needed_t),
            "elec_kwh": round(calc_elec_kwh, 2),
            "gas_nm3": round(calc_gas_nm3, 2),
            "key_param": f"{int(calc_temp)} °C" if feed_mode == "green_coke" else "外购煅后焦(跳过)",
            "status": "normal" if feed_mode == "purchased_cpc" or (1240 <= calc_temp <= 1350) else "warn",
            "yield_pct": round(calc_yield * 100.0, 2),
        },
        {
            "id": "milling",
            "name": "中碎筛分磨粉",
            "tab_target": "formulation",
            "active": True,
            "input_t": round(dry_agg_feed_t, 4),
            "output_t": round(fresh_dry_agg_t, 4),
            "loss_t": round(milling_dust_loss_t, 4),
            "annual_output_kt": annualize(fresh_dry_agg_t),
            "elec_kwh": round(milling_elec_kwh, 2),
            "gas_nm3": 0.0,
            "key_param": f"粉尘 {dust_pct:.1f}%",
            "status": "normal" if packing_score >= 82 else "warn",
        },
        {
            "id": "kneading",
            "name": "配料混捏",
            "tab_target": "process",
            "active": True,
            "input_t": round(net_fresh_paste_t, 4),
            "output_t": round(net_fresh_paste_t, 4),
            "loss_t": 0.0,
            "annual_output_kt": annualize(net_fresh_paste_t),
            "elec_kwh": round(kneading_elec_kwh, 2),
            "gas_nm3": round(kneading_gas_nm3, 2),
            "key_param": f"{int(kneading_temp)} °C / 沥青 {pitch_props['ratio_pct']:.1f}%",
            "status": "normal" if kneading_score >= 85 else "warn",
        },
        {
            "id": "forming",
            "name": "抽真空振动成型",
            "tab_target": "process",
            "active": True,
            "input_t": round(gross_formed_t, 4),
            "output_t": round(green_to_baking_t, 4),
            "loss_t": round(green_recycle_t, 4),
            "loss_note": "生坯废品热返混捏(内部循环)",
            "annual_output_kt": annualize(green_to_baking_t),
            "elec_kwh": round(forming_elec_kwh, 2),
            "gas_nm3": 0.0,
            "key_param": f"GABD {gabd_g_cm3:.3f} | {vacuum_kpa:.0f} kPa",
            "status": "normal" if gabd_g_cm3 >= 1.60 else "warn",
        },
        {
            "id": "baking",
            "name": "环式炉焙烧",
            "tab_target": "process",
            "active": True,
            "input_t": round(green_to_baking_t, 4),
            "output_t": round(qualified_baked_t, 4),
            "loss_t": round(baking_volatiles_loss_t + baked_reject_t, 4),
            "annual_output_kt": annualize(qualified_baked_t),
            "elec_kwh": round(baking_elec_kwh, 2),
            "gas_nm3": round(baking_gas_nm3, 2),
            "key_param": f"{int(baking_max_temp)} °C | {heating_rate:.1f} °C/h",
            "status": "normal" if crack_risk_index <= 30 else ("warn" if crack_risk_index <= 45 else "fail"),
        },
    ]

    return {
        "mass_balance": {
            "coke_feed_mode": feed_mode,
            "green_coke_t": round(green_coke_t, 4),
            "cpc_purchased_t": round(cpc_purchased_t, 4),
            "coke_a_input_t": round(coke_a_in_t, 4),
            "coke_b_input_t": round(coke_b_in_t, 4),
            "cpc_needed_t": round(cpc_needed_t, 4),
            "butts_t": round(butts_t, 4),
            "dry_agg_feed_t": round(dry_agg_feed_t, 4),
            "fresh_dry_agg_t": round(fresh_dry_agg_t, 4),
            "fresh_pitch_t": round(fresh_pitch_t, 4),
            "net_fresh_paste_t": round(net_fresh_paste_t, 4),
            "gross_formed_t": round(gross_formed_t, 4),
            "green_recycle_t": round(green_recycle_t, 4),
            "green_to_baking_t": round(green_to_baking_t, 4),
            "total_baked_out_t": round(total_baked_out_t, 4),
            "baked_reject_t": round(baked_reject_t, 4),
            "qualified_baked_t": qualified_baked_t,
            "packing_coke_loss_t": round(packing_coke_kg_t / 1000.0, 4),
            "calc_loss_t": round(calc_loss_t, 4),
            "milling_dust_loss_t": round(milling_dust_loss_t, 4),
            "baking_volatiles_loss_t": round(baking_volatiles_loss_t, 4),
            "total_raw_input_t": round(
                (green_coke_t if feed_mode == "green_coke" else cpc_purchased_t) + butts_t + fresh_pitch_t, 4
            ),
            "total_losses_t": round(calc_loss_t + milling_dust_loss_t + baking_volatiles_loss_t + baked_reject_t, 4),
        },
        "energy_balance": {
            "total_elec_kwh": round(total_elec_kwh, 2),
            "total_gas_nm3": round(total_gas_nm3, 2),
            "calc_elec_kwh": round(calc_elec_kwh, 2),
            "calc_gas_nm3": round(calc_gas_nm3, 2),
            "milling_elec_kwh": round(milling_elec_kwh, 2),
            "kneading_elec_kwh": round(kneading_elec_kwh, 2),
            "kneading_gas_nm3": round(kneading_gas_nm3, 2),
            "forming_elec_kwh": round(forming_elec_kwh, 2),
            "baking_elec_kwh": round(baking_elec_kwh, 2),
            "baking_gas_nm3": round(baking_gas_nm3, 2),
        },
        "physical_states": {
            "cpc_real_density_g_cm3": round(cpc_rd, 4),
            "kneading_score": round(kneading_score, 1),
            "dt_knead_c": round(dt_knead, 1),
            "dt_form_c": round(dt_form, 1),
            "gabd_g_cm3": round(gabd_g_cm3, 4),
            "effective_coking_value": round(cv_eff, 4),
            "baking_weight_loss_frac": round(baking_weight_loss_frac, 4),
            "baking_vol_shrinkage_frac": round(baking_vol_shrinkage, 4),
            "crack_risk_index": round(crack_risk_index, 1),
            "baking_max_temp_c": baking_max_temp,
            "heating_rate_c_h": heating_rate,
            "soaking_hours": soaking_hours,
            "flue_draft_pa": flue_draft,
        },
        "baking_profile": baking_profile,
        "stages": stages,
    }
