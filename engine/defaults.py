"""Default configurations, industrial reference targets (YS/T 285-2022), and presets."""

from copy import deepcopy

# Reference specification targets for aluminum electrolysis prebaked anodes
# Modeled around YS/T 285-2022 Grade-1 / typical modern high-amperage smelter targets
YS_T_285_SPECS = {
    "babd_g_cm3": {
        "name": "焙烧体积密度 (BABD)",
        "unit": "g/cm³",
        "target": 1.56,
        "min": 1.54,
        "warn_min": 1.55,
        "direction": "higher",
        "standard": "≥ 1.54 (优选 ≥ 1.56)",
    },
    "real_density_g_cm3": {
        "name": "真密度 (RD)",
        "unit": "g/cm³",
        "target": 2.06,
        "min": 2.02,
        "warn_min": 2.04,
        "direction": "higher",
        "standard": "≥ 2.02 (优选 ≥ 2.05)",
    },
    "total_porosity_pct": {
        "name": "总气孔率",
        "unit": "%",
        "target": 24.0,
        "max": 26.5,
        "warn_max": 25.0,
        "direction": "lower",
        "standard": "≤ 26.5% (优选 ≤ 24.5%)",
    },
    "resistivity_uohm_m": {
        "name": "比电阻 (电阻率)",
        "unit": "μΩ·m",
        "target": 54.0,
        "max": 60.0,
        "warn_max": 56.5,
        "direction": "lower",
        "standard": "≤ 60 (优选 ≤ 55)",
    },
    "compressive_strength_mpa": {
        "name": "抗压强度",
        "unit": "MPa",
        "target": 42.0,
        "min": 35.0,
        "warn_min": 38.0,
        "direction": "higher",
        "standard": "≥ 35 (优选 ≥ 40)",
    },
    "air_reactivity_residue_pct": {
        "name": "空气反应性残余率",
        "unit": "%",
        "target": 82.0,
        "min": 75.0,
        "warn_min": 79.0,
        "direction": "higher",
        "standard": "≥ 75% (优选 ≥ 80%)",
    },
    "co2_reactivity_residue_pct": {
        "name": "CO₂反应性残余率",
        "unit": "%",
        "target": 88.0,
        "min": 83.0,
        "warn_min": 86.0,
        "direction": "higher",
        "standard": "≥ 83% (优选 ≥ 87%)",
    },
    "thermal_conductivity_w_mk": {
        "name": "导热系数",
        "unit": "W/(m·K)",
        "target": 4.2,
        "min": 3.4,
        "warn_min": 3.8,
        "direction": "higher",
        "standard": "≥ 3.4 (优选 ≥ 4.0)",
    },
    "crack_risk_index": {
        "name": "裂纹风险指数",
        "unit": "分 (0-100)",
        "target": 20.0,
        "max": 45.0,
        "warn_max": 30.0,
        "direction": "lower",
        "standard": "≤ 30 低风险 / > 45 高风险",
    },
}


DEFAULT_CONFIG = {
    "meta": {
        "scenario_name": "标准罐式炉稳产方案",
        "annual_capacity_kt": 300.0,
    },
    "materials": {
        "coke_feed_mode": "green_coke",  # "green_coke" | "purchased_cpc"
        "coke_a_ratio_pct": 80.0,
        "coke_a": {
            "name": "低硫优质石油焦 A",
            "price_rmb_t": 3150.0,
            "purchased_cpc_price_rmb_t": 4150.0,
            "moisture_pct": 8.0,
            "vm_pct": 10.5,
            "sulfur_pct": 1.45,
            "ash_pct": 0.35,
            "v_ppm": 110.0,
            "ni_ppm": 95.0,
            "fe_ppm": 180.0,
            "si_ppm": 140.0,
            "na_ppm": 60.0,
            "ca_ppm": 85.0,
            "cpc_real_density_base": 2.065,
            "grindability_factor": 1.00,
            "purchased_cpc_real_density": 2.065,
            "purchased_cpc_powder_resistivity_uohm_m": 495.0,
            "purchased_cpc_residual_vm_pct": 0.35,
            "purchased_cpc_lc_angstrom": 29.5,
            "purchased_cpc_grain_strength_pct": 84.0,
        },
        "coke_b": {
            "name": "高硫经济石油焦 B",
            "price_rmb_t": 2350.0,
            "purchased_cpc_price_rmb_t": 3200.0,
            "moisture_pct": 9.0,
            "vm_pct": 11.5,
            "sulfur_pct": 3.40,
            "ash_pct": 0.55,
            "v_ppm": 280.0,
            "ni_ppm": 190.0,
            "fe_ppm": 290.0,
            "si_ppm": 190.0,
            "na_ppm": 110.0,
            "ca_ppm": 165.0,
            "cpc_real_density_base": 2.045,
            "grindability_factor": 1.08,
            "purchased_cpc_real_density": 2.045,
            "purchased_cpc_powder_resistivity_uohm_m": 535.0,
            "purchased_cpc_residual_vm_pct": 0.45,
            "purchased_cpc_lc_angstrom": 26.8,
            "purchased_cpc_grain_strength_pct": 79.0,
        },
        "butts": {
            "ratio_pct": 20.0,
            "price_rmb_t": 2650.0,
            "sulfur_pct": 1.85,
            "ash_pct": 0.85,
            "v_ppm": 140.0,
            "ni_ppm": 110.0,
            "fe_ppm": 240.0,
            "si_ppm": 170.0,
            "na_ppm": 650.0,
            "ca_ppm": 240.0,
            "real_density": 2.075,
        },
        "pitch": {
            "ratio_pct": 14.5,  # % of total green paste mass
            "price_rmb_t": 4750.0,
            "softening_point_c": 112.0,
            "coking_value_pct": 58.0,
            "qi_pct": 7.5,
            "ti_pct": 29.0,
            "sulfur_pct": 0.65,
            "density_g_cm3": 1.31,
        },
        "packing_coke_price_rmb_t": 2200.0,
    },
    "formulation": {
        "coarse_4_12_pct": 24.0,
        "medium_1_4_pct": 26.0,
        "fine_0075_1_pct": 22.0,
        "dust_lt_0075_pct": 28.0,
        "andreasen_q": 0.27,
    },
    "process": {
        "calcination": {
            "furnace_type": "shaft_calciner",  # "shaft_calciner" | "rotary_kiln"
            "upper_flue_temp_c": 1120.0,
            "temp_c": 1300.0,
            "discharge_rate_kg_h": 95.0,
            "residence_min": 45.0,
            "flue_draft_pa": 115.0,
            "excess_air_ratio": 1.18,
            "secondary_air_preheat_c": 320.0,
            "discharge_temp_c": 165.0,
            "burn_off_loss_pct": 2.8,
        },
        "crushing_conveying": {
            "circulating_load_pct": 135.0,
            "screening_efficiency_pct": 88.0,
            "butts_cleaning_eff_pct": 86.0,
            "conveying_breakage_pct": 1.8,
            "dust_collection_eff_pct": 98.5,
            "baghouse_dust_return_pct": 85.0,
            "conveying_loss_pct": 0.4,
            "power_kwh_t": 10.5,
        },
        "milling": {
            "mill_type": "ball_mill",          # "ball_mill" | "raymond_mill"
            "target_blaine_cm2_g": 4100.0,
            "passing_200mesh_pct": 82.0,
            "ball_charge_ratio_pct": 34.0,
            "classifier_air_ratio": 1.00,
            "mechanical_loss_pct": 0.6,
            "base_power_kwh_t": 24.0,
        },
        "kneading": {
            "kneader_type": "continuous_kneader",  # "continuous_kneader" | "batch_sigma"
            "agg_preheat_temp_c": 156.0,
            "pitch_feed_temp_c": 178.0,
            "temp_c": 168.0,
            "time_min": 36.0,
            "vent_suction_kpa": 1.5,
            "power_kwh_t": 15.0,
        },
        "forming": {
            "temp_c": 146.0,
            "vacuum_kpa": 10.5,
            "vacuum_hold_s": 12.0,
            "vibration_time_s": 42.0,
            "vib_freq_hz": 46.0,
            "vibration_intensity": 1.00,
            "top_weight_kpa": 24.0,
            "water_spray_temp_c": 28.0,
            "reject_rate_pct": 2.0,
        },
        "baking": {
            "fire_advance_hours": 32.0,
            "preheat_chambers": 3,
            "firing_chambers": 3,
            "cooling_chambers": 4,
            "max_temp_c": 1150.0,
            "heating_rate_250_550_c_h": 11.0,
            "heating_rate_550_max_c_h": 12.5,
            "soaking_hours": 32.0,
            "flue_draft_pa": 145.0,
            "flue_air_leakage_pct": 14.0,
            "packing_coke_type": "petcoke_breeze",  # "petcoke_breeze" | "metcoke_breeze"
            "packing_coke_loss_kg_t": 14.0,
            "unloading_temp_c": 195.0,
            "anode_thickness_m": 0.62,
            "reject_rate_pct": 1.2,
        },
    },
    "economics": {
        "electricity_price_rmb_kwh": 0.58,
        "natural_gas_price_rmb_nm3": 3.15,
        "steam_credit_rmb_t_steam": 140.0,
        "water_aux_rmb_t": 18.0,
        "labor_maintenance_rmb_t": 225.0,
        "depreciation_overhead_rmb_t": 260.0,
        "env_base_rmb_t": 55.0,
        "desulfurization_rmb_per_pct_s_t": 38.0,
        "reject_scrap_value_rmb_t": 1800.0,
        "smelter_electricity_rmb_kwh": 0.45,
        "smelter_base_voltage_drop_mv": 320.0,
    },
    "constraints": {
        "min_babd_g_cm3": 1.54,
        "max_resistivity_uohm_m": 58.0,
        "min_compressive_mpa": 38.0,
        "min_air_reactivity_pct": 78.0,
        "min_co2_reactivity_pct": 85.0,
        "max_crack_risk": 35.0,
    },
}


def _make_preset(name, overrides):
    cfg = deepcopy(DEFAULT_CONFIG)
    cfg["meta"]["scenario_name"] = name

    def deep_merge(dst, src):
        for k, v in src.items():
            if isinstance(v, dict) and isinstance(dst.get(k), dict):
                deep_merge(dst[k], v)
            else:
                dst[k] = v

    deep_merge(cfg, overrides)
    return cfg


PRESETS = {
    "standard": {
        "id": "standard",
        "label": "标准罐式炉稳产方案",
        "description": "罐式炉 1300°C 煅烧，80% 低硫焦 A + 20% 焦 B，20% 残极，85% 收尘回配，1150°C 焙烧",
        "config": _make_preset("标准罐式炉稳产方案", {}),
    },
    "high_sulfur_cost": {
        "id": "high_sulfur_cost",
        "label": "高硫焦混配降本方案",
        "description": "提高经济高硫焦 B 至 55% 并回配 22% 残极、100% 收尘粉回配，权衡脱硫与反应性",
        "config": _make_preset(
            "高硫焦混配降本方案",
            {
                "materials": {
                    "coke_a_ratio_pct": 45.0,
                    "butts": {"ratio_pct": 22.0},
                    "pitch": {"ratio_pct": 14.4},
                },
                "process": {
                    "crushing_conveying": {"baghouse_dust_return_pct": 100.0},
                    "baking": {
                        "max_temp_c": 1140.0,
                        "heating_rate_250_550_c_h": 12.2,
                    },
                },
            },
        ),
    },
    "premium_low_net": {
        "id": "premium_low_net",
        "label": "高密低阻精品方案",
        "description": "95% 低硫焦 + 残极精洁清理(94%) + 高真空(8 kPa) + 1180°C 慢升温深焙烧",
        "config": _make_preset(
            "高密低阻精品方案",
            {
                "materials": {
                    "coke_a_ratio_pct": 95.0,
                    "butts": {"ratio_pct": 18.0},
                    "pitch": {"ratio_pct": 14.7, "coking_value_pct": 59.5},
                },
                "formulation": {
                    "coarse_4_12_pct": 25.0,
                    "medium_1_4_pct": 25.5,
                    "fine_0075_1_pct": 21.5,
                    "dust_lt_0075_pct": 28.0,
                },
                "process": {
                    "calcination": {"temp_c": 1320.0, "discharge_rate_kg_h": 85.0},
                    "crushing_conveying": {"butts_cleaning_eff_pct": 94.0},
                    "forming": {"vacuum_kpa": 8.0, "vibration_time_s": 46.0, "vibration_intensity": 1.05},
                    "baking": {"max_temp_c": 1180.0, "heating_rate_250_550_c_h": 9.5, "soaking_hours": 36.0},
                },
            },
        ),
    },
}
