"""Full cost accounting (RMB/t baked anode) and downstream aluminum smelter impact."""


def compute_cost(config, materials_info, process_info, quality_info):
    """Calculate itemized production cost, annual totals, and smelter comprehensive cost."""
    mat = config["materials"]
    econ = config["economics"]
    mb = process_info["mass_balance"]
    eb = process_info["energy_balance"]
    annual_kt = max(10.0, float(config["meta"].get("annual_capacity_kt", 300.0)))

    feed_mode = mb["coke_feed_mode"]
    if feed_mode == "green_coke":
        price_a = float(mat["coke_a"]["price_rmb_t"])
        price_b = float(mat["coke_b"]["price_rmb_t"])
        coke_label_a = "石油焦 A (生焦)"
        coke_label_b = "石油焦 B (生焦)"
    else:
        price_a = float(mat["coke_a"]["purchased_cpc_price_rmb_t"])
        price_b = float(mat["coke_b"]["purchased_cpc_price_rmb_t"])
        coke_label_a = "外购煅后焦 A"
        coke_label_b = "外购煅后焦 B"

    coke_a_cost = mb["coke_a_input_t"] * price_a
    coke_b_cost = mb["coke_b_input_t"] * price_b
    butts_cost = mb["butts_t"] * float(mat["butts"]["price_rmb_t"])
    pitch_cost = mb["fresh_pitch_t"] * float(mat["pitch"]["price_rmb_t"])
    packing_coke_cost = mb["packing_coke_loss_t"] * float(mat["packing_coke_price_rmb_t"])

    raw_material_subtotal = coke_a_cost + coke_b_cost + butts_cost + pitch_cost + packing_coke_cost

    gas_cost = eb["total_gas_nm3"] * float(econ["natural_gas_price_rmb_nm3"])
    elec_cost = eb["total_elec_kwh"] * float(econ["electricity_price_rmb_kwh"])
    water_aux_cost = float(econ["water_aux_rmb_t"])
    energy_subtotal = gas_cost + elec_cost + water_aux_cost

    labor_maint_cost = float(econ["labor_maintenance_rmb_t"])
    depreciation_cost = float(econ["depreciation_overhead_rmb_t"])

    baked_s_pct = quality_info["baked_chemistry"]["sulfur_pct"]
    coke_s_pct = materials_info["coke_blend"]["sulfur_pct"]
    eff_sulfur_load = (0.6 * baked_s_pct + 0.4 * coke_s_pct) if feed_mode == "green_coke" else baked_s_pct
    desulf_cost = eff_sulfur_load * float(econ["desulfurization_rmb_per_pct_s_t"])
    env_base_cost = float(econ["env_base_rmb_t"])
    env_total_cost = env_base_cost + desulf_cost

    scrap_credit = -mb["baked_reject_t"] * float(econ["reject_scrap_value_rmb_t"])
    mfg_env_subtotal = labor_maint_cost + depreciation_cost + env_total_cost + scrap_credit

    total_cost_rmb_t = raw_material_subtotal + energy_subtotal + mfg_env_subtotal
    cash_variable_cost_rmb_t = total_cost_rmb_t - depreciation_cost

    items = [
        {"category": "原料", "name": coke_label_a, "quantity": f"{mb['coke_a_input_t']:.4f} t", "unit_price": f"{price_a:.0f} 元/t", "cost_rmb_t": round(coke_a_cost, 2)},
        {"category": "原料", "name": coke_label_b, "quantity": f"{mb['coke_b_input_t']:.4f} t", "unit_price": f"{price_b:.0f} 元/t", "cost_rmb_t": round(coke_b_cost, 2)},
        {"category": "原料", "name": "残极回配料", "quantity": f"{mb['butts_t']:.4f} t", "unit_price": f"{float(mat['butts']['price_rmb_t']):.0f} 元/t", "cost_rmb_t": round(butts_cost, 2)},
        {"category": "原料", "name": "改质煤沥青", "quantity": f"{mb['fresh_pitch_t']:.4f} t", "unit_price": f"{float(mat['pitch']['price_rmb_t']):.0f} 元/t", "cost_rmb_t": round(pitch_cost, 2)},
        {"category": "原料", "name": "焙烧填充料损耗", "quantity": f"{mb['packing_coke_loss_t']*1000:.1f} kg", "unit_price": f"{float(mat['packing_coke_price_rmb_t']):.0f} 元/t", "cost_rmb_t": round(packing_coke_cost, 2)},
        {"category": "能源", "name": "天然气/燃料消耗", "quantity": f"{eb['total_gas_nm3']:.2f} Nm³", "unit_price": f"{float(econ['natural_gas_price_rmb_nm3']):.2f} 元/Nm³", "cost_rmb_t": round(gas_cost, 2)},
        {"category": "能源", "name": "生产及环保用电", "quantity": f"{eb['total_elec_kwh']:.1f} kWh", "unit_price": f"{float(econ['electricity_price_rmb_kwh']):.2f} 元/kWh", "cost_rmb_t": round(elec_cost, 2)},
        {"category": "能源", "name": "循环水/压空/辅材", "quantity": "1 项", "unit_price": f"{water_aux_cost:.0f} 元/t", "cost_rmb_t": round(water_aux_cost, 2)},
        {"category": "制造", "name": "人工与设备维检", "quantity": "1 项", "unit_price": f"{labor_maint_cost:.0f} 元/t", "cost_rmb_t": round(labor_maint_cost, 2)},
        {"category": "制造", "name": "固定资产折旧与管理", "quantity": "1 项", "unit_price": f"{depreciation_cost:.0f} 元/t", "cost_rmb_t": round(depreciation_cost, 2)},
        {"category": "环保", "name": "沥青烟气/脱硝/除尘运维", "quantity": "1 项", "unit_price": f"{env_base_cost:.0f} 元/t", "cost_rmb_t": round(env_base_cost, 2)},
        {"category": "环保", "name": f"动态脱硫成本 (负荷 {eff_sulfur_load:.2f}% S)", "quantity": f"{eff_sulfur_load:.2f} %S", "unit_price": f"{float(econ['desulfurization_rmb_per_pct_s_t']):.0f} 元/%S·t", "cost_rmb_t": round(desulf_cost, 2)},
        {"category": "冲减", "name": "焙烧废品残极回收冲减", "quantity": f"-{mb['baked_reject_t']:.4f} t", "unit_price": f"{float(econ['reject_scrap_value_rmb_t']):.0f} 元/t", "cost_rmb_t": round(scrap_credit, 2)},
    ]

    for it in items:
        it["share_pct"] = round((it["cost_rmb_t"] / max(total_cost_rmb_t, 1.0)) * 100.0, 2)

    # Downstream aluminum smelter impact (per ton Al)
    net_carbon_kg_t_al = quality_info["metrics"]["estimated_net_carbon_kg_t_al"]
    resistivity = quality_info["metrics"]["resistivity_uohm_m"]
    anode_cost_per_t_al = (net_carbon_kg_t_al / 1000.0) * total_cost_rmb_t
    # Voltage drop delta relative to 54 uOhm*m baseline
    delta_mv = float(econ["smelter_base_voltage_drop_mv"]) * (resistivity / 54.0 - 1.0)
    delta_kwh_t_al = 3.17 * delta_mv
    voltage_penalty_rmb_t_al = delta_kwh_t_al * float(econ["smelter_electricity_rmb_kwh"])
    smelter_total_rmb_t_al = anode_cost_per_t_al + voltage_penalty_rmb_t_al

    # Annual total cost in 万元/年 (10,000 RMB/year): annual_kt * 1000 t * cost_rmb_t / 10000 = annual_kt * 0.1 * cost
    annual_total_cost_wan_rmb = annual_kt * 0.1 * total_cost_rmb_t

    return {
        "total_cost_rmb_t": round(total_cost_rmb_t, 2),
        "cash_variable_cost_rmb_t": round(cash_variable_cost_rmb_t, 2),
        "annual_capacity_kt": annual_kt,
        "annual_total_cost_wan_rmb": round(annual_total_cost_wan_rmb, 1),
        "subtotals": {
            "raw_materials_rmb_t": round(raw_material_subtotal, 2),
            "energy_rmb_t": round(energy_subtotal, 2),
            "manufacturing_rmb_t": round(labor_maint_cost + depreciation_cost + scrap_credit, 2),
            "environmental_rmb_t": round(env_total_cost, 2),
        },
        "items": items,
        "smelter_impact": {
            "estimated_net_carbon_kg_t_al": net_carbon_kg_t_al,
            "anode_cost_per_t_al_rmb": round(anode_cost_per_t_al, 1),
            "delta_voltage_mv": round(delta_mv, 1),
            "delta_kwh_per_t_al": round(delta_kwh_t_al, 1),
            "voltage_penalty_rmb_t_al": round(voltage_penalty_rmb_t_al, 1),
            "comprehensive_cost_rmb_t_al": round(smelter_total_rmb_t_al, 1),
        },
    }
