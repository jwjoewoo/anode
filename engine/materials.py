"""Raw material blending, butts electrolyte cleaning, and elemental chemistry."""


def _clamp(val, lo, hi):
    return max(lo, min(hi, float(val)))


def compute_materials(config):
    """Compute blended petroleum coke, butts cleaning effect, dry aggregate chemistry, and pitch."""
    mat = config["materials"]
    coke_a = mat["coke_a"]
    coke_b = mat["coke_b"]
    butts = mat["butts"]
    pitch = mat["pitch"]

    w_a = _clamp(mat.get("coke_a_ratio_pct", 80.0) / 100.0, 0.0, 1.0)
    w_b = 1.0 - w_a

    w_butts = _clamp(butts.get("ratio_pct", 20.0) / 100.0, 0.0, 0.45)
    w_cpc = 1.0 - w_butts

    cc_cfg = config["process"].get("crushing_conveying", {})
    butts_clean_eff = _clamp(cc_cfg.get("butts_cleaning_eff_pct", 86.0), 50.0, 99.0)
    butts_crust_factor = _clamp((100.0 - butts_clean_eff) / 14.0, 0.25, 2.5)

    def blend_coke(field):
        return w_a * float(coke_a[field]) + w_b * float(coke_b[field])

    coke_blend = {
        "coke_a_share": w_a,
        "coke_b_share": w_b,
        "feed_mode": mat.get("coke_feed_mode", "green_coke"),
        "moisture_pct": blend_coke("moisture_pct"),
        "vm_pct": blend_coke("vm_pct"),
        "sulfur_pct": blend_coke("sulfur_pct"),
        "ash_pct": blend_coke("ash_pct"),
        "v_ppm": blend_coke("v_ppm"),
        "ni_ppm": blend_coke("ni_ppm"),
        "fe_ppm": blend_coke("fe_ppm"),
        "si_ppm": blend_coke("si_ppm"),
        "na_ppm": blend_coke("na_ppm"),
        "ca_ppm": blend_coke("ca_ppm"),
        "cpc_real_density_base": blend_coke("cpc_real_density_base"),
        "grindability_factor": blend_coke("grindability_factor"),
        "purchased_cpc_real_density": blend_coke("purchased_cpc_real_density"),
        "purchased_cpc_powder_resistivity_uohm_m": blend_coke("purchased_cpc_powder_resistivity_uohm_m"),
        "purchased_cpc_residual_vm_pct": blend_coke("purchased_cpc_residual_vm_pct"),
        "purchased_cpc_lc_angstrom": blend_coke("purchased_cpc_lc_angstrom"),
        "purchased_cpc_grain_strength_pct": blend_coke("purchased_cpc_grain_strength_pct"),
    }

    eff_butts_na = float(butts["na_ppm"]) * butts_crust_factor
    eff_butts_ca = float(butts["ca_ppm"]) * (0.45 + 0.55 * butts_crust_factor)
    eff_butts_ash = float(butts["ash_pct"]) * (0.60 + 0.40 * butts_crust_factor)

    def blend_dry(field, butts_override=None):
        b_val = float(butts[field]) if butts_override is None else butts_override
        return w_cpc * coke_blend[field] + w_butts * b_val

    dry_aggregate = {
        "cpc_share": w_cpc,
        "butts_share": w_butts,
        "butts_cleaning_eff_pct": butts_clean_eff,
        "sulfur_pct": blend_dry("sulfur_pct"),
        "ash_pct": blend_dry("ash_pct", eff_butts_ash),
        "v_ppm": blend_dry("v_ppm"),
        "ni_ppm": blend_dry("ni_ppm"),
        "fe_ppm": blend_dry("fe_ppm"),
        "si_ppm": blend_dry("si_ppm"),
        "na_ppm": blend_dry("na_ppm", eff_butts_na),
        "ca_ppm": blend_dry("ca_ppm", eff_butts_ca),
    }

    pitch_props = {
        "ratio": _clamp(pitch.get("ratio_pct", 14.5) / 100.0, 0.08, 0.25),
        "ratio_pct": _clamp(pitch.get("ratio_pct", 14.5), 8.0, 25.0),
        "price_rmb_t": float(pitch["price_rmb_t"]),
        "softening_point_c": float(pitch["softening_point_c"]),
        "coking_value_pct": float(pitch["coking_value_pct"]),
        "qi_pct": float(pitch["qi_pct"]),
        "ti_pct": float(pitch["ti_pct"]),
        "beta_resin_pct": max(0.0, float(pitch["ti_pct"]) - float(pitch["qi_pct"])),
        "sulfur_pct": float(pitch["sulfur_pct"]),
        "density_g_cm3": float(pitch["density_g_cm3"]),
    }

    return {
        "coke_blend": coke_blend,
        "dry_aggregate": dry_aggregate,
        "pitch": pitch_props,
    }


def compute_baked_chemistry(dry_agg, pitch_props, effective_coking_value, baghouse_return_pct=85.0):
    """Compute elemental impurity levels in the final baked carbon anode."""
    p_ratio = pitch_props["ratio"]
    dry_share = 1.0 - p_ratio
    pitch_coke_share = p_ratio * effective_coking_value
    total_baked_mass = dry_share + pitch_coke_share

    w_dry_in_baked = dry_share / total_baked_mass
    w_pitch_coke_in_baked = pitch_coke_share / total_baked_mass

    pitch_coke_s_pct = pitch_props["sulfur_pct"] * 0.65 / max(effective_coking_value, 0.25)
    baked_sulfur_pct = w_dry_in_baked * dry_agg["sulfur_pct"] + w_pitch_coke_in_baked * pitch_coke_s_pct

    dust_enrich = 1.0 + 0.03 * ((baghouse_return_pct - 85.0) / 100.0)
    baked_ash_pct = (w_dry_in_baked * dry_agg["ash_pct"] + w_pitch_coke_in_baked * 0.20) * dust_enrich

    return {
        "sulfur_pct": round(baked_sulfur_pct, 3),
        "ash_pct": round(baked_ash_pct, 3),
        "v_ppm": round(w_dry_in_baked * dry_agg["v_ppm"], 1),
        "ni_ppm": round(w_dry_in_baked * dry_agg["ni_ppm"], 1),
        "fe_ppm": round(w_dry_in_baked * dry_agg["fe_ppm"] * dust_enrich, 1),
        "si_ppm": round(w_dry_in_baked * dry_agg["si_ppm"], 1),
        "na_ppm": round(w_dry_in_baked * dry_agg["na_ppm"] * dust_enrich, 1),
        "ca_ppm": round(w_dry_in_baked * dry_agg["ca_ppm"] * dust_enrich, 1),
    }
