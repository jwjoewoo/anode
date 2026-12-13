from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Literal, Optional


def _check_range(name: str, val: float, lo: float, hi: float) -> None:
    if not (lo <= val <= hi):
        raise ValueError(f"{name}={val} out of valid range [{lo}, {hi}]")


@dataclass
class UpstreamGreenAnodeFullState:
    gabd_dry_g_cm3: float = 1.6028
    green_porosity_pct: float = 15.64
    total_pitch_wt_pct: float = 14.72
    pitch_excess_wt_pct: float = 0.06
    coking_value_lab_pct: float = 57.0
    bond_anchor_pct: float = 90.1
    white_spot_pct: float = 0.66
    under_calcined_coke_pct: float = 0.0
    shrink_conflict_idx: float = 0.0
    lamination_stress_ratio: float = 0.055
    quench_shock_idx: float = 0.667
    moisture_in_wt_pct: float = 0.068
    glaze_seal_idx: float = 1.12
    skin_salt_ppm: float = 3.3
    rho_true_agg_g_cm3: float = 2.065
    Lc_agg_nm: float = 2.66
    Na_blend_ppm: float = 252.5
    Na_matrix_ppm: float = 165.0
    Ca_blend_ppm: float = 192.0
    V_blend_ppm: float = 305.0
    Ni_blend_ppm: float = 175.0
    Fe_blend_ppm: float = 390.5
    S_blend_pct: float = 1.98
    Ash_blend_pct: float = 0.51
    anode_thickness_mm: float = 610.0
    anode_length_mm: float = 1550.0
    anode_width_mm: float = 660.0
    coke_residual_vm_wt_pct: float = 0.0
    shot_coke_pct: float = 0.0
    coke_cte_1e6_K: Optional[float] = None

    @classmethod
    def from_full_chain(
        cls,
        calc_out: Optional[Any] = None,
        grind_out: Optional[Any] = None,
        bh_out: Optional[Any] = None,
        prop_out: Optional[Any] = None,
        knead_out: Optional[Any] = None,
        form_out: Optional[Any] = None,
        cool_out: Optional[Any] = None,
        new_pitch_paste_wt_pct: float = 14.50,
        coking_value_lab_pct: float = 57.0,
        **overrides: Any,
    ) -> "UpstreamGreenAnodeFullState":
        params: dict = {"coking_value_lab_pct": float(coking_value_lab_pct)}
        if calc_out is not None:
            params.update({
                "under_calcined_coke_pct": float(getattr(calc_out, "under_calcined_pct")),
                "rho_true_agg_g_cm3": float(getattr(calc_out, "rho_true_mean_g_cm3")),
                "Lc_agg_nm": float(getattr(calc_out, "Lc_mean_nm")),
                "coke_residual_vm_wt_pct": float(getattr(calc_out, "VM_out_wt_pct", 0.0)),
                "shot_coke_pct": float(getattr(calc_out, "shot_coke_pct", 0.0)),
                "coke_cte_1e6_K": float(getattr(calc_out, "coke_cte_1e6_K", 3.75)),
            })
        if bh_out is not None:
            params["Na_matrix_ppm"] = float(getattr(bh_out.blend_nominal, "Na_matrix_ppm"))
        if prop_out is not None:
            remelt = float(getattr(prop_out, "remelted_old_pitch_kg_per_100kg"))
            m_new = (100.0 * new_pitch_paste_wt_pct) / (100.0 - new_pitch_paste_wt_pct)
            tot_pitch_pct = 100.0 * (m_new + remelt) / (100.0 + m_new)
            params.update({
                "total_pitch_wt_pct": tot_pitch_pct,
                "pitch_excess_wt_pct": float(getattr(prop_out, "pitch_excess_wt_pct")),
                "shrink_conflict_idx": float(getattr(prop_out, "baking_shrinkage_conflict_index")),
                "Na_blend_ppm": float(getattr(prop_out, "Na_blend_ppm")),
                "Ca_blend_ppm": float(getattr(prop_out, "Ca_blend_ppm")),
                "V_blend_ppm": float(getattr(prop_out, "V_blend_ppm")),
                "Ni_blend_ppm": float(getattr(prop_out, "Ni_blend_ppm")),
                "Fe_blend_ppm": float(getattr(prop_out, "Fe_blend_ppm")),
                "S_blend_pct": float(getattr(prop_out, "S_blend_wt_pct")),
                "Ash_blend_pct": float(getattr(prop_out, "Ash_blend_wt_pct")),
            })
        if knead_out is not None:
            params.update({
                "bond_anchor_pct": float(getattr(knead_out, "baking_bond_anchor_index_pct")),
                "white_spot_pct": float(getattr(knead_out, "white_spot_defect_pct")),
            })
        if form_out is not None:
            params.update({
                "gabd_dry_g_cm3": float(getattr(form_out, "green_bulk_density_avg_g_cm3")),
                "green_porosity_pct": float(getattr(form_out, "green_total_porosity_pct")),
                "lamination_stress_ratio": float(getattr(form_out, "lamination_stress_ratio")),
            })
        if cool_out is not None:
            eff_gabd = float(getattr(cool_out, "gabd_effective_dry_g_cm3", 0.0))
            if eff_gabd <= 0.5:
                eff_gabd = float(getattr(cool_out, "gabd_measured_pre_cool_g_cm3"))
            params.update({
                "gabd_dry_g_cm3": eff_gabd,
                "quench_shock_idx": float(getattr(cool_out, "quench_thermal_shock_index")),
                "moisture_in_wt_pct": float(getattr(cool_out, "moisture_into_baking_wt_pct")),
                "glaze_seal_idx": float(getattr(cool_out, "surface_glaze_seal_index")),
                "skin_salt_ppm": float(getattr(cool_out, "skin_salt_enrichment_ppm")),
            })
        params.update(overrides)
        return cls(**params)


@dataclass
class RingFurnaceOperatingInput:
    fire_cycle_h: float = 28.0
    n_preheat_sections: int = 3
    n_heating_sections: int = 3
    n_cooling_sections: int = 4
    T_flue_target_C: float = 1200.0
    ramp_250_550_C_h: float = 9.5
    soaking_flue_h: float = 36.0
    flue_draft_Pa: float = 140.0
    air_leakage_pct: float = 12.0
    wall_thickness_mm: float = 112.0
    wall_age_bowing_mm: float = 6.0
    packing_thickness_mm: float = 65.0
    packing_fines_degradation_pct: float = 8.0
    top_cover_thickness_mm: float = 220.0
    pit_layer_position: Literal["top", "middle", "bottom"] = "middle"
    in_situ_coking_factor: float = 1.07
    modulus_E0_GPa: float = 20.5
    thermal_cond_scale: float = 1.0
    cte_offset_1e6_K: float = 0.0

    def __post_init__(self) -> None:
        _check_range("fire_cycle_h", self.fire_cycle_h, 18.0, 48.0)
        _check_range("T_flue_target_C", self.T_flue_target_C, 1020.0, 1320.0)
        _check_range("ramp_250_550_C_h", self.ramp_250_550_C_h, 4.0, 22.0)
        _check_range("flue_draft_Pa", self.flue_draft_Pa, 15.0, 350.0)
        _check_range("air_leakage_pct", self.air_leakage_pct, 3.0, 40.0)
        if self.pit_layer_position not in ("top", "middle", "bottom"):
            raise ValueError(f"Unsupported pit_layer_position: {self.pit_layer_position}")
        _check_range("in_situ_coking_factor", self.in_situ_coking_factor, 0.95, 1.25)
        _check_range("modulus_E0_GPa", self.modulus_E0_GPa, 10.0, 40.0)
        _check_range("thermal_cond_scale", self.thermal_cond_scale, 0.5, 2.0)
        _check_range("cte_offset_1e6_K", self.cte_offset_1e6_K, -1.5, 1.5)


@dataclass
class BakedAnodeOutput:
    EBT_C: float
    T_core_peak_C: float
    T_surface_peak_C: float
    T_unload_core_C: float
    max_dT_devol_C: float
    max_steam_pressure_kPa: float
    max_tar_pressure_kPa: float
    effective_coking_value_pct: float
    dry_mass_loss_pct: float
    vol_shrinkage_pct: float
    babd_g_cm3: float
    baked_real_density_g_cm3: float
    baked_total_porosity_pct: float
    air_permeability_nPm: float
    electrical_resistivity_uOhm_m: float
    compressive_strength_MPa: float
    flexural_strength_MPa: float
    co2_reactivity_residue_pct: float
    co2_dusting_pct: float
    air_reactivity_residue_pct: float
    air_dusting_pct: float
    baking_crack_damage_index: float
    natural_gas_Nm3_per_t: float
    unburned_tar_slip_kg_per_t: float
    packing_coke_loss_kg_per_t: float
    net_carbon_kg_t_Al: float
    total_cycle_hours: float
    curve_hours: List[float]
    curve_flue_temp_C: List[float]
    curve_surface_temp_C: List[float]
    curve_core_temp_C: List[float]
    risk_flags: List[str] = field(default_factory=list)
    loss_pitch_pyrolysis_pct: float = 0.0
    loss_moisture_evap_pct: float = 0.0
    loss_coke_residual_vm_pct: float = 0.0
    loss_oxidation_burnoff_pct: float = 0.0
    total_wet_mass_loss_pct: float = 0.0
    rho_solid_matrix_uOhm_m: float = 0.0
    rho_binder_coke_uOhm_m: float = 0.0
    Lc_binder_coke_nm: float = 0.0
    max_baking_thermal_stress_MPa: float = 0.0
    cte_20_300C_1e6_K: float = 3.85
    thermal_conductivity_W_mK: float = 4.30
    elastic_modulus_GPa: float = 10.9
    thermal_shock_R_W_m: float = 490.0
    baked_Lc_nm: float = 2.63
