"""Orchestrator for simulation, What-if scenario comparison, and constrained optimization."""

from copy import deepcopy
import math
import numpy as np
from scipy.optimize import minimize, minimize_scalar

from .defaults import DEFAULT_CONFIG
from .materials import compute_materials
from .formulation import compute_formulation
from .process import run_process_stages
from .quality import compute_quality
from .cost import compute_cost


def merge_config(overrides=None):
    """Safely deep-merge user overrides onto DEFAULT_CONFIG."""
    cfg = deepcopy(DEFAULT_CONFIG)
    if not overrides or not isinstance(overrides, dict):
        return cfg

    def _merge(dst, src):
        for k, v in src.items():
            if k in dst and isinstance(dst[k], dict) and isinstance(v, dict):
                _merge(dst[k], v)
            elif k in dst:
                dst[k] = v

    _merge(cfg, overrides)
    return cfg


def _sanitize(obj):
    """Replace any accidental NaN/Inf floats before JSON serialization."""
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    if isinstance(obj, (float, np.floating)):
        val = float(obj)
        return 0.0 if (math.isnan(val) or math.isinf(val)) else val
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    return obj


def run_simulation(config_input=None):
    """Execute full-chain prebaked anode simulation and cost accounting."""
    cfg = merge_config(config_input)
    materials_info = compute_materials(cfg)
    formulation_info = compute_formulation(cfg, materials_info)
    process_info = run_process_stages(cfg, materials_info, formulation_info)
    quality_info = compute_quality(cfg, materials_info, formulation_info, process_info)
    cost_info = compute_cost(cfg, materials_info, process_info, quality_info)

    result = {
        "config": cfg,
        "materials": materials_info,
        "formulation": formulation_info,
        "process": process_info,
        "quality": quality_info,
        "cost": cost_info,
    }
    return _sanitize(result)


def compare_scenarios(current_result, baseline_result):
    """Compute deltas between current simulation and a saved baseline."""
    if not baseline_result:
        return None

    cur_cost = current_result["cost"]
    base_cost = baseline_result["cost"]
    cur_m = current_result["quality"]["metrics"]
    base_m = baseline_result["quality"]["metrics"]

    cost_delta = round(cur_cost["total_cost_rmb_t"] - base_cost["total_cost_rmb_t"], 2)
    annual_kt = cur_cost["annual_capacity_kt"]
    annual_delta_wan = round(cost_delta * annual_kt * 0.1, 1)

    smelter_delta = round(
        cur_cost["smelter_impact"]["comprehensive_cost_rmb_t_al"]
        - base_cost["smelter_impact"]["comprehensive_cost_rmb_t_al"],
        1,
    )

    kpis = [
        {"key": "total_cost_rmb_t", "label": "吨阳极完全成本", "unit": "元/t", "baseline": base_cost["total_cost_rmb_t"], "current": cur_cost["total_cost_rmb_t"], "delta": cost_delta, "better_direction": "lower"},
        {"key": "babd_g_cm3", "label": "焙烧体积密度 (BABD)", "unit": "g/cm³", "baseline": base_m["babd_g_cm3"], "current": cur_m["babd_g_cm3"], "delta": round(cur_m["babd_g_cm3"] - base_m["babd_g_cm3"], 4), "better_direction": "higher"},
        {"key": "resistivity_uohm_m", "label": "比电阻", "unit": "μΩ·m", "baseline": base_m["resistivity_uohm_m"], "current": cur_m["resistivity_uohm_m"], "delta": round(cur_m["resistivity_uohm_m"] - base_m["resistivity_uohm_m"], 2), "better_direction": "lower"},
        {"key": "air_reactivity_residue_pct", "label": "空气反应性残余率", "unit": "%", "baseline": base_m["air_reactivity_residue_pct"], "current": cur_m["air_reactivity_residue_pct"], "delta": round(cur_m["air_reactivity_residue_pct"] - base_m["air_reactivity_residue_pct"], 2), "better_direction": "higher"},
        {"key": "co2_reactivity_residue_pct", "label": "CO₂反应性残余率", "unit": "%", "baseline": base_m["co2_reactivity_residue_pct"], "current": cur_m["co2_reactivity_residue_pct"], "delta": round(cur_m["co2_reactivity_residue_pct"] - base_m["co2_reactivity_residue_pct"], 2), "better_direction": "higher"},
        {"key": "crack_risk_index", "label": "裂纹风险指数", "unit": "分", "baseline": base_m["crack_risk_index"], "current": cur_m["crack_risk_index"], "delta": round(cur_m["crack_risk_index"] - base_m["crack_risk_index"], 1), "better_direction": "lower"},
        {"key": "estimated_net_carbon_kg_t_al", "label": "估算吨铝净耗", "unit": "kg/t-Al", "baseline": base_m["estimated_net_carbon_kg_t_al"], "current": cur_m["estimated_net_carbon_kg_t_al"], "delta": round(cur_m["estimated_net_carbon_kg_t_al"] - base_m["estimated_net_carbon_kg_t_al"], 1), "better_direction": "lower"},
        {"key": "smelter_cost_rmb_t_al", "label": "电解综合阳极成本", "unit": "元/t-Al", "baseline": base_cost["smelter_impact"]["comprehensive_cost_rmb_t_al"], "current": cur_cost["smelter_impact"]["comprehensive_cost_rmb_t_al"], "delta": smelter_delta, "better_direction": "lower"},
    ]

    return {
        "baseline_name": baseline_result["config"]["meta"].get("scenario_name", "基线方案"),
        "current_name": current_result["config"]["meta"].get("scenario_name", "当前方案"),
        "cost_delta_rmb_t": cost_delta,
        "annual_cost_delta_wan_rmb": annual_delta_wan,
        "smelter_cost_delta_rmb_t_al": smelter_delta,
        "kpis": kpis,
    }


def optimize_formulation(config_input=None, mode="min_cost"):
    """Run constrained optimization for optimal pitch ratio or minimum compliant cost."""
    base_cfg = merge_config(config_input)
    base_res = run_simulation(base_cfg)

    if mode == "pitch":
        def pitch_obj(p_pct):
            cand = deepcopy(base_cfg)
            cand["materials"]["pitch"]["ratio_pct"] = float(p_pct)
            res = run_simulation(cand)
            m = res["quality"]["metrics"]
            p_delta = abs(res["formulation"]["pitch_delta_pct"])
            # Maximize BABD and compressive strength, minimize resistivity, crack risk, and pitch mismatch
            score = (
                -120.0 * m["babd_g_cm3"]
                + 0.65 * m["resistivity_uohm_m"]
                - 0.85 * m["compressive_strength_mpa"]
                + 0.45 * m["crack_risk_index"]
                + 4.5 * p_delta
            )
            return score

        opt = minimize_scalar(pitch_obj, bounds=(11.5, 18.0), method="bounded")
        best_cfg = deepcopy(base_cfg)
        best_cfg["materials"]["pitch"]["ratio_pct"] = round(float(opt.x), 2)
        best_res = run_simulation(best_cfg)
        comp = compare_scenarios(best_res, base_res)
        return _sanitize({
            "mode": "pitch",
            "feasible": best_res["quality"]["summary"]["fail_count"] == 0,
            "summary": f"最佳沥青配比推荐为 {best_cfg['materials']['pitch']['ratio_pct']:.2f}%（级配理论需用 {best_res['formulation']['optimal_pitch_pct']:.2f}%），裂纹风险 {best_res['quality']['metrics']['crack_risk_index']}。",
            "optimized_config": best_cfg,
            "result": best_res,
            "comparison": comp,
        })

    # mode == "min_cost": optimize raw blend, aggregate PSD, pitch, and baking max temp
    cons = base_cfg["constraints"]

    def unpack_to_cfg(x, do_round=False):
        coke_a, butts, coarse, medium, fine, pitch_pct, bake_t = x
        dust = 100.0 - (coarse + medium + fine)
        cand = deepcopy(base_cfg)
        if do_round:
            cand["materials"]["coke_a_ratio_pct"] = round(float(coke_a), 2)
            cand["materials"]["butts"]["ratio_pct"] = round(float(butts), 2)
            cand["formulation"]["coarse_4_12_pct"] = round(float(coarse), 2)
            cand["formulation"]["medium_1_4_pct"] = round(float(medium), 2)
            cand["formulation"]["fine_0075_1_pct"] = round(float(fine), 2)
            cand["formulation"]["dust_lt_0075_pct"] = round(100.0 - round(float(coarse), 2) - round(float(medium), 2) - round(float(fine), 2), 2)
            cand["materials"]["pitch"]["ratio_pct"] = round(float(pitch_pct), 2)
            cand["process"]["baking"]["max_temp_c"] = round(float(bake_t), 1)
        else:
            cand["materials"]["coke_a_ratio_pct"] = float(coke_a)
            cand["materials"]["butts"]["ratio_pct"] = float(butts)
            cand["formulation"]["coarse_4_12_pct"] = float(coarse)
            cand["formulation"]["medium_1_4_pct"] = float(medium)
            cand["formulation"]["fine_0075_1_pct"] = float(fine)
            cand["formulation"]["dust_lt_0075_pct"] = float(dust)
            cand["materials"]["pitch"]["ratio_pct"] = float(pitch_pct)
            cand["process"]["baking"]["max_temp_c"] = float(bake_t)
        return cand

    def eval_candidate(x, do_round=False):
        cand = unpack_to_cfg(x, do_round=do_round)
        res = run_simulation(cand)
        m = res["quality"]["metrics"]
        c = res["cost"]["total_cost_rmb_t"]
        dust = 100.0 - (x[2] + x[3] + x[4])

        # Compute constraint violations (>= 0 means violated)
        viols = [
            max(0.0, float(cons["min_babd_g_cm3"]) - m["babd_g_cm3"]) * 100.0,
            max(0.0, m["resistivity_uohm_m"] - float(cons["max_resistivity_uohm_m"])),
            max(0.0, float(cons["min_compressive_mpa"]) - m["compressive_strength_mpa"]),
            max(0.0, float(cons["min_air_reactivity_pct"]) - m["air_reactivity_residue_pct"]),
            max(0.0, float(cons["min_co2_reactivity_pct"]) - m["co2_reactivity_residue_pct"]),
            max(0.0, m["crack_risk_index"] - float(cons["max_crack_risk"])),
            max(0.0, 20.0 - dust),
            max(0.0, dust - 35.0),
        ]
        return c, sum(v ** 2 for v in viols), max(viols), cand, res

    bounds = [
        (20.0, 100.0),   # coke_a_ratio_pct
        (10.0, 28.0),    # butts_ratio_pct
        (18.0, 32.0),    # coarse_4_12_pct
        (20.0, 32.0),    # medium_1_4_pct
        (16.0, 28.0),    # fine_0075_1_pct
        (12.8, 16.8),    # pitch_ratio_pct
        (1100.0, 1210.0) # baking_max_temp_c
    ]

    # Constraints for SLSQP (g(x) >= 0)
    def slsqp_constraints(x):
        _, _, _, _, res = eval_candidate(x)
        m = res["quality"]["metrics"]
        dust = 100.0 - (x[2] + x[3] + x[4])
        return np.array([
            m["babd_g_cm3"] - float(cons["min_babd_g_cm3"]),
            float(cons["max_resistivity_uohm_m"]) - m["resistivity_uohm_m"],
            m["compressive_strength_mpa"] - float(cons["min_compressive_mpa"]),
            m["air_reactivity_residue_pct"] - float(cons["min_air_reactivity_pct"]),
            m["co2_reactivity_residue_pct"] - float(cons["min_co2_reactivity_pct"]),
            float(cons["max_crack_risk"]) - m["crack_risk_index"],
            dust - 20.0,
            35.0 - dust,
        ])

    def slsqp_obj(x):
        c, sq_viol, _, _, _ = eval_candidate(x)
        return c / 1000.0 + 50.0 * sq_viol

    x0_cur = np.array([
        base_cfg["materials"]["coke_a_ratio_pct"],
        base_cfg["materials"]["butts"]["ratio_pct"],
        base_cfg["formulation"]["coarse_4_12_pct"],
        base_cfg["formulation"]["medium_1_4_pct"],
        base_cfg["formulation"]["fine_0075_1_pct"],
        base_cfg["materials"]["pitch"]["ratio_pct"],
        base_cfg["process"]["baking"]["max_temp_c"],
    ], dtype=float)
    # Clamp x0 inside bounds
    for i, (lo, hi) in enumerate(bounds):
        x0_cur[i] = max(lo, min(hi, x0_cur[i]))

    x0_std = np.array([80.0, 20.0, 24.0, 26.0, 22.0, 14.5, 1150.0], dtype=float)
    x0_eco = np.array([40.0, 24.0, 24.0, 26.0, 22.0, 14.3, 1120.0], dtype=float)
    starts = [x0_cur, x0_std, x0_eco]

    best_feasible = None
    best_infeasible = None

    for start in starts:
        sol = minimize(
            slsqp_obj,
            start,
            method="SLSQP",
            bounds=bounds,
            constraints={"type": "ineq", "fun": slsqp_constraints},
            options={"maxiter": 80, "ftol": 1e-4, "eps": 1e-3},
        )
        c, sq_viol, max_viol, cand, res = eval_candidate(sol.x, do_round=True)
        if max_viol <= 0.15:
            if best_feasible is None or c < best_feasible[0]:
                best_feasible = (c, cand, res)
        else:
            if best_infeasible is None or sq_viol < best_infeasible[1]:
                best_infeasible = (c, sq_viol, cand, res)

    if best_feasible is not None:
        _, best_cfg, best_res = best_feasible
        feasible = True
        msg = (
            f"在满足全部质量底线约束下找到最低成本方案：吨阳极成本 {best_res['cost']['total_cost_rmb_t']:.2f} 元/t"
            f"（焦A {best_cfg['materials']['coke_a_ratio_pct']:.1f}%，残极 {best_cfg['materials']['butts']['ratio_pct']:.1f}%，"
            f"沥青 {best_cfg['materials']['pitch']['ratio_pct']:.2f}%，焙烧 {best_cfg['process']['baking']['max_temp_c']:.0f} °C）。"
        )
    else:
        _, _, best_cfg, best_res = best_infeasible
        feasible = False
        msg = "当前原料指标下无法同时满足全部质量底线约束，已返回约束偏离最小的折中方案。"

    comp = compare_scenarios(best_res, base_res)
    return _sanitize({
        "mode": "min_cost",
        "feasible": feasible,
        "summary": msg,
        "optimized_config": best_cfg,
        "result": best_res,
        "comparison": comp,
    })
