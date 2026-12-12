"""Hybrid physics + industrial semi-empirical quality prediction and diagnostics."""

from .defaults import YS_T_285_SPECS
from .materials import compute_baked_chemistry


def _clamp(val, lo, hi):
    return max(lo, min(hi, float(val)))


def _evaluate_spec(metric_key, value):
    spec = YS_T_285_SPECS[metric_key]
    if spec["direction"] == "higher":
        if value >= spec["warn_min"]:
            status = "pass"
        elif value >= spec["min"]:
            status = "warn"
        else:
            status = "fail"
    else:
        if value <= spec["warn_max"]:
            status = "pass"
        elif value <= spec["max"]:
            status = "warn"
        else:
            status = "fail"
    return status


def compute_quality(config, materials_info, formulation_info, process_info):
    """Predict baked anode physical, electrical, mechanical, and reactivity properties."""
    phys = process_info["physical_states"]
    pitch = materials_info["pitch"]
    dry_agg = materials_info["dry_aggregate"]

    gabd = phys["gabd_g_cm3"]
    dm = phys["baking_weight_loss_frac"]
    dv = phys["baking_vol_shrinkage_frac"]
    cv_eff = phys["effective_coking_value"]
    baking_temp = phys["baking_max_temp_c"]
    crack_risk = phys["crack_risk_index"]
    kneading_score = phys["kneading_score"]
    packing_score = formulation_info["packing_score"]
    pitch_delta = formulation_info["pitch_delta_pct"]

    # 1. Exact physical identity: Baked Anode Bulk Density (BABD)
    babd = gabd * (1.0 - dm) / (1.0 - dv)

    # 2. Real density (RD): mass-weighted blend of CPC, butts, and binder coke
    p_ratio = pitch["ratio"]
    dry_share = 1.0 - p_ratio
    pitch_coke_share = p_ratio * cv_eff
    total_baked = dry_share + pitch_coke_share

    cpc_rd = phys["cpc_real_density_g_cm3"]
    butts_rd = float(config["materials"]["butts"]["real_density"])
    agg_rd = dry_agg["cpc_share"] * cpc_rd + dry_agg["butts_share"] * butts_rd
    # Binder pitch coke graphitizes/orders slightly with higher baking temperature
    pitch_coke_rd = _clamp(1.945 + 0.00075 * (baking_temp - 1150.0), 1.85, 2.04)
    real_density = (dry_share * agg_rd + pitch_coke_share * pitch_coke_rd) / total_baked

    # 3. Exact physical identity: Total porosity (%)
    total_porosity_pct = max(5.0, (1.0 - babd / real_density) * 100.0)

    # 4. Specific electrical resistivity (uOhm*m)
    # Improves with higher BABD, higher baking temperature, higher RD, and good binder bridging
    # Degrades with crack risk / microcracks and severe pitch deficit
    resistivity = _clamp(
        54.0
        - 175.0 * (babd - 1.565)
        - 0.055 * (baking_temp - 1150.0)
        - 42.0 * (real_density - 2.055)
        + 0.14 * max(0.0, crack_risk - 20.0)
        + 1.35 * max(0.0, -pitch_delta - 0.3)
        + 0.45 * max(0.0, pitch_delta - 0.8),
        38.0,
        85.0,
    )

    # 5. Compressive strength (MPa)
    compressive_mpa = _clamp(
        42.0
        + 185.0 * (babd - 1.565)
        + 0.14 * (packing_score - 90.0)
        + 0.10 * (kneading_score - 90.0)
        + 0.025 * (baking_temp - 1150.0)
        - 0.22 * max(0.0, crack_risk - 18.0)
        - 3.2 * (pitch_delta ** 2),
        22.0,
        62.0,
    )

    # 6. Baked chemistry for catalytic reactivity modeling
    baked_chem = compute_baked_chemistry(dry_agg, pitch, cv_eff)
    na = baked_chem["na_ppm"]
    ca = baked_chem["ca_ppm"]
    v = baked_chem["v_ppm"]
    ni = baked_chem["ni_ppm"]
    s_pct = baked_chem["sulfur_pct"]

    # 7. Air reactivity residue (%) — higher is better
    # Sensitive to V, Ni, Na, Ca catalysis, porosity, and baking degree
    air_cat_penalty = 0.015 * max(0.0, v - 140.0) + 0.014 * max(0.0, ni - 110.0) + 0.008 * max(0.0, na - 160.0)
    # Note: moderate sulfur slightly passivates or interacts, while extreme high sulfur indicates poorer coke texture
    air_reactivity = _clamp(
        82.2
        - air_cat_penalty
        - 0.55 * (total_porosity_pct - 24.0)
        + 0.045 * (baking_temp - 1150.0)
        - 0.06 * max(0.0, crack_risk - 25.0),
        58.0,
        94.0,
    )

    # 8. CO2 reactivity residue (%) — higher is better
    # Strongly catalyzed by alkali/alkaline earth metals (Na, Ca from butts and coke) and porosity
    co2_cat_penalty = 0.017 * max(0.0, na - 160.0) + 0.012 * max(0.0, ca - 110.0) + 0.005 * max(0.0, v - 150.0)
    co2_reactivity = _clamp(
        88.2
        - co2_cat_penalty
        - 0.45 * (total_porosity_pct - 24.0)
        + 0.040 * (baking_temp - 1150.0)
        - 0.05 * max(0.0, crack_risk - 25.0),
        65.0,
        96.0,
    )

    # 9. Thermal conductivity W/(m*K)
    thermal_cond = _clamp(
        4.15 + 6.5 * (babd - 1.565) + 0.0045 * (baking_temp - 1150.0) - 0.012 * max(0.0, crack_risk - 22.0),
        2.5,
        5.8,
    )

    # 10. Estimated net carbon consumption in aluminum electrolysis (kg-C / t-Al)
    # Theoretical stoichiometric Hall-Heroult consumption is ~334 kg-C/t-Al (at ~94% CE).
    # Excess consumption comes from air burn, CO2 Boudouard reaction, and carbon dusting.
    excess_air = 0.72 * max(0.0, 92.0 - air_reactivity)
    excess_co2 = 0.85 * max(0.0, 95.0 - co2_reactivity)
    excess_dusting = 0.45 * max(0.0, crack_risk - 15.0) + 1.2 * max(0.0, 42.0 - compressive_mpa)
    # Note: moderate S (~1.5-2.0%) can reduce CO2 dusting slightly, while >2.8% adds SO2/oxidative issues
    net_carbon_kg_t_al = _clamp(355.0 + excess_air + excess_co2 + excess_dusting, 375.0, 485.0)

    metrics = {
        "gabd_g_cm3": round(gabd, 4),
        "babd_g_cm3": round(babd, 4),
        "real_density_g_cm3": round(real_density, 4),
        "total_porosity_pct": round(total_porosity_pct, 2),
        "resistivity_uohm_m": round(resistivity, 2),
        "compressive_strength_mpa": round(compressive_mpa, 2),
        "air_reactivity_residue_pct": round(air_reactivity, 2),
        "co2_reactivity_residue_pct": round(co2_reactivity, 2),
        "thermal_conductivity_w_mk": round(thermal_cond, 2),
        "crack_risk_index": round(crack_risk, 1),
        "estimated_net_carbon_kg_t_al": round(net_carbon_kg_t_al, 1),
    }

    spec_results = []
    pass_count = 0
    warn_count = 0
    fail_count = 0
    for key, spec in YS_T_285_SPECS.items():
        val = metrics[key]
        status = _evaluate_spec(key, val)
        if status == "pass":
            pass_count += 1
        elif status == "warn":
            warn_count += 1
        else:
            fail_count += 1
        spec_results.append({
            "key": key,
            "name": spec["name"],
            "unit": spec["unit"],
            "value": val,
            "target": spec["target"],
            "standard": spec["standard"],
            "status": status,
        })

    # Overall quality grade
    if fail_count == 0 and warn_count <= 1:
        overall_grade = "优质达标 (一级品)"
        overall_status = "pass"
    elif fail_count == 0:
        overall_grade = "基本达标 (临界关注)"
        overall_status = "warn"
    else:
        overall_grade = f"存在 {fail_count} 项不达标风险"
        overall_status = "fail"

    # Generate engineering diagnostics
    diagnostics = []
    if pitch_delta > 0.4:
        diagnostics.append({
            "level": "warn",
            "title": "沥青配比偏高",
            "detail": f"当前沥青 {pitch['ratio_pct']:.2f}% 高于级配推荐值 {formulation_info['optimal_pitch_pct']:.2f}%（+{pitch_delta:.2f}%），易导致生坯挤压胀裂、焙烧挥发分逸出剧烈及体积密度下降。",
        })
    elif pitch_delta < -0.4:
        diagnostics.append({
            "level": "warn",
            "title": "沥青配比偏低",
            "detail": f"当前沥青低于级配需用量 {abs(pitch_delta):.2f}%，颗粒包覆润湿不足，易造成抗压强度下降、比电阻升高及边角掉渣。",
        })

    if phys["heating_rate_c_h"] > 13.5:
        diagnostics.append({
            "level": "fail" if crack_risk > 45 else "warn",
            "title": "250–550 °C 升温速率偏快",
            "detail": f"挥发分集中逸出区间升温达 {phys['heating_rate_c_h']:.1f} °C/h，阳极块心-表最大温差达 {process_info['baking_profile']['max_core_surface_delta_c']} °C，显著抬高热应力裂纹风险。",
        })

    if na > 230.0:
        diagnostics.append({
            "level": "warn",
            "title": "钠 (Na) 含量偏高抑制 CO₂ 抗氧化性",
            "detail": f"熟块含 Na 约 {na:.0f} ppm（主要由残极 {dry_agg['butts_share']*100:.0f}% 带入），强催化 Boudouard 反应，使 CO₂ 残余率降至 {co2_reactivity:.1f}%。",
        })

    if v + ni > 350.0:
        diagnostics.append({
            "level": "warn",
            "title": "钒/镍 (V+Ni) 微量元素偏高",
            "detail": f"熟块 V+Ni 合计 {v + ni:.0f} ppm，催化阳极上部空气氧化，空气反应性残余率为 {air_reactivity:.1f}%，推高吨铝净耗。",
        })

    if s_pct > 2.6:
        diagnostics.append({
            "level": "warn",
            "title": "阳极含硫量偏高",
            "detail": f"熟阳极含硫约 {s_pct:.2f}%，将推高煅烧/焙烧烟气脱硫负荷及电解车间 SO₂ 排放压力。",
        })

    if formulation_info["psd_rmse_pct"] > 5.0:
        diagnostics.append({
            "level": "warn",
            "title": "骨料粒度级配偏离 Andreasen 理想曲线",
            "detail": f"级配均方根偏差达 {formulation_info['psd_rmse_pct']:.2f}%，影响振实堆积密度与骨料骨架接触。",
        })

    if not diagnostics:
        diagnostics.append({
            "level": "pass",
            "title": "全流程参数匹配良好",
            "detail": "级配堆积、沥青润湿膜厚、成型密实度及焙烧热工制度协同良好，各项核心理化指标均处于优质区间。",
        })

    # Normalized 0..100 radar scores for UI visualization
    radar = [
        {"label": "体积密度", "score": round(_clamp((babd - 1.48) / (1.60 - 1.48) * 100.0, 15, 100), 1)},
        {"label": "导电性(低阻)", "score": round(_clamp((68.0 - resistivity) / (68.0 - 48.0) * 100.0, 15, 100), 1)},
        {"label": "抗压强度", "score": round(_clamp((compressive_mpa - 28.0) / (48.0 - 28.0) * 100.0, 15, 100), 1)},
        {"label": "抗空气氧化", "score": round(_clamp((air_reactivity - 68.0) / (88.0 - 68.0) * 100.0, 15, 100), 1)},
        {"label": "抗CO₂反应", "score": round(_clamp((co2_reactivity - 76.0) / (93.0 - 76.0) * 100.0, 15, 100), 1)},
        {"label": "抗裂纹稳定性", "score": round(_clamp(100.0 - crack_risk * 1.35, 15, 100), 1)},
    ]

    return {
        "model_note": "半经验物理-工业关联模型（可直接导入车间实测台账进行参数校准）",
        "metrics": metrics,
        "baked_chemistry": baked_chem,
        "spec_evaluation": spec_results,
        "summary": {
            "pass_count": pass_count,
            "warn_count": warn_count,
            "fail_count": fail_count,
            "overall_grade": overall_grade,
            "overall_status": overall_status,
        },
        "radar": radar,
        "diagnostics": diagnostics,
    }
