from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional


def _check_range(name: str, val: float, lo: float, hi: float) -> None:
    if not (lo <= val <= hi):
        raise ValueError(f"{name}={val} out of valid range [{lo}, {hi}]")


@dataclass
class UpstreamPasteStateInput:
    T_forming_inlet_C: float = 149.9
    SP_effective_C: float = 110.70
    residual_moisture_wt_pct: float = 0.038
    tau_yield_form_kPa: float = 9.95
    eta_paste_form_kPa_s: float = 0.36
    plasticity_index_pct: float = 76.1
    post_knead_packing_Phi: float = 0.7982
    post_knead_minus_75um_pct: float = 20.42
    V_pore_absorbed_L: float = 2.9016
    false_free_pitch_L: float = 0.08
    V_pitch_lubricating_L: float = 10.356
    baking_bond_anchor_index_pct: float = 90.1
    actual_new_pitch_paste_wt_pct: float = 14.50
    remelted_old_pitch_kg_per_100kg: float = 0.3045
    rho_pitch_solid_g_cm3: float = 1.30
    packing_fraction_Phi_04: float = 0.7966
    V_void_demand_L: float = 7.99
    rho_true_avg_g_cm3: float = 2.065

    def __post_init__(self) -> None:
        _check_range("T_forming_inlet_C", self.T_forming_inlet_C, 105.0, 195.0)
        _check_range("SP_effective_C", self.SP_effective_C, 85.0, 140.0)
        _check_range("residual_moisture_wt_pct", self.residual_moisture_wt_pct, 0.0, 3.0)
        _check_range("tau_yield_form_kPa", self.tau_yield_form_kPa, 1.0, 80.0)
        _check_range("eta_paste_form_kPa_s", self.eta_paste_form_kPa_s, 0.03, 25.0)
        _check_range("plasticity_index_pct", self.plasticity_index_pct, 5.0, 99.0)
        _check_range("post_knead_packing_Phi", self.post_knead_packing_Phi, 0.65, 0.88)
        _check_range("post_knead_minus_75um_pct", self.post_knead_minus_75um_pct, 8.0, 42.0)
        _check_range("actual_new_pitch_paste_wt_pct", self.actual_new_pitch_paste_wt_pct, 10.0, 20.0)

    @classmethod
    def from_upstream_outputs(
        cls,
        knead_out: Optional[Any] = None,
        prop_out: Optional[Any] = None,
        **overrides: Any,
    ) -> "UpstreamPasteStateInput":
        params: dict = {}
        if knead_out is not None:
            params.update({
                "T_forming_inlet_C": float(getattr(knead_out, "T_forming_inlet_C")),
                "SP_effective_C": float(getattr(knead_out, "SP_effective_C")),
                "residual_moisture_wt_pct": float(getattr(knead_out, "residual_moisture_wt_pct")),
                "tau_yield_form_kPa": float(getattr(knead_out, "tau_yield_form_kPa")),
                "eta_paste_form_kPa_s": float(getattr(knead_out, "eta_paste_form_kPa_s")),
                "plasticity_index_pct": float(getattr(knead_out, "plasticity_index_pct")),
                "post_knead_packing_Phi": float(getattr(knead_out, "post_knead_packing_Phi")),
                "post_knead_minus_75um_pct": float(getattr(knead_out, "post_knead_minus_75um_pct")),
                "V_pore_absorbed_L": float(getattr(knead_out, "V_pore_absorbed_L")),
                "false_free_pitch_L": float(getattr(knead_out, "false_free_pitch_L")),
                "V_pitch_lubricating_L": float(getattr(knead_out, "V_pitch_lubricating_L")),
                "baking_bond_anchor_index_pct": float(getattr(knead_out, "baking_bond_anchor_index_pct")),
            })
        if prop_out is not None:
            params.update({
                "remelted_old_pitch_kg_per_100kg": float(getattr(prop_out, "remelted_old_pitch_kg_per_100kg")),
                "packing_fraction_Phi_04": float(getattr(prop_out, "packing_fraction_Phi")),
                "V_void_demand_L": float(getattr(prop_out, "V_void_fill_L")),
            })
        params.update(overrides)
        return cls(**params)


@dataclass
class MoldGeometryInput:
    length_mm: float = 1550.0
    width_mm: float = 660.0
    target_height_mm: float = 610.0
    n_stub_holes: int = 3
    stub_diameter_mm: float = 175.0
    stub_depth_mm: float = 115.0
    T_mold_wall_C: float = 135.0

    def __post_init__(self) -> None:
        _check_range("length_mm", self.length_mm, 800.0, 2200.0)
        _check_range("width_mm", self.width_mm, 450.0, 1000.0)
        _check_range("target_height_mm", self.target_height_mm, 400.0, 800.0)
        if not (2 <= self.n_stub_holes <= 4):
            raise ValueError("n_stub_holes must be in [2, 4]")
        _check_range("stub_diameter_mm", self.stub_diameter_mm, 120.0, 230.0)
        _check_range("stub_depth_mm", self.stub_depth_mm, 70.0, 160.0)
        _check_range("T_mold_wall_C", self.T_mold_wall_C, 60.0, 175.0)


@dataclass
class VibroCompactorAndCoolingInput:
    vacuum_enabled: bool = True
    target_vacuum_abs_kPa: float = 20.0
    vacuum_seal_leak_fraction: float = 0.03
    pre_evacuation_s: float = 8.0
    f_vib_Hz: float = 25.0
    amplitude_nominal_mm: float = 3.4
    air_spring_health: float = 1.0
    P_hammer_static_kPa: float = 58.0
    t_pre_vib_s: float = 0.0
    P_pre_vib_kPa: float = 12.0
    t_main_vib_s: float = 52.0
    t_transfer_to_water_s: float = 45.0
    T_cooling_water_C: float = 32.0
    t_water_cool_min: float = 55.0

    def __post_init__(self) -> None:
        _check_range("target_vacuum_abs_kPa", self.target_vacuum_abs_kPa, 5.0, 101.325)
        _check_range("vacuum_seal_leak_fraction", self.vacuum_seal_leak_fraction, 0.0, 1.0)
        _check_range("pre_evacuation_s", self.pre_evacuation_s, 0.0, 30.0)
        _check_range("f_vib_Hz", self.f_vib_Hz, 12.0, 45.0)
        _check_range("amplitude_nominal_mm", self.amplitude_nominal_mm, 0.8, 7.0)
        _check_range("air_spring_health", self.air_spring_health, 0.35, 1.05)
        _check_range("P_hammer_static_kPa", self.P_hammer_static_kPa, 15.0, 160.0)
        _check_range("t_pre_vib_s", self.t_pre_vib_s, 0.0, 40.0)
        _check_range("t_main_vib_s", self.t_main_vib_s, 15.0, 150.0)


@dataclass
class GreenAnodeFormingOutput:
    vacuum_enabled: bool
    effective_cavity_pressure_kPa: float
    peak_vibration_g: float
    min_vibro_liquefaction_pct: float
    green_bulk_density_avg_g_cm3: float
    density_bottom_g_cm3: float
    density_saddle_min_g_cm3: float
    saddle_height_ratio_z_H: float
    density_top_g_cm3: float
    vertical_density_gradient_g_cm3: float
    vertical_density_profile_11: List[float]
    green_total_porosity_pct: float
    green_block_net_mass_kg: float
    max_trapped_pocket_pressure_kPa: float
    height_springback_pct: float
    lamination_stress_ratio: float
    stub_hole_crack_index: float
    pitch_bleeding_index: float
    hot_demold_slump_mm: float
    T_shell_after_cool_C: float
    T_core_after_cool_C: float
    T_bulk_avg_after_cool_C: float
    risk_flags: List[str] = field(default_factory=list)
    green_interparticle_porosity_pct: float = 0.0
    green_intraparticle_porosity_pct: float = 0.0
