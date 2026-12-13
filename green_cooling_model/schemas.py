from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Literal, Optional


def _check_range(name: str, val: float, lo: float, hi: float) -> None:
    if not (lo <= val <= hi):
        raise ValueError(f"{name}={val} out of valid range [{lo}, {hi}]")


@dataclass
class UpstreamGreenBlockInput:
    gabd_measured_pre_cool_g_cm3: float = 1.6028
    green_block_dry_mass_kg: float = 986.9
    green_total_porosity_pct: float = 15.64
    T_demold_C: float = 149.9
    SP_effective_C: float = 110.70
    tau_yield_demold_kPa: float = 9.95
    residual_moisture_demold_wt_pct: float = 0.038
    pitch_excess_wt_pct: float = 0.06
    pitch_bleeding_index: float = 0.67
    lamination_stress_ratio: float = 0.055
    stub_hole_crack_index: float = 0.29
    hot_demold_slump_mm: float = 0.61
    length_mm: float = 1550.0
    width_mm: float = 660.0
    height_mm: float = 610.0

    @classmethod
    def from_upstream_outputs(
        cls,
        form_out: Optional[Any] = None,
        prop_out: Optional[Any] = None,
        knead_out: Optional[Any] = None,
        **overrides: Any,
    ) -> "UpstreamGreenBlockInput":
        params: dict = {}
        if form_out is not None:
            params.update({
                "gabd_measured_pre_cool_g_cm3": float(getattr(form_out, "green_bulk_density_avg_g_cm3")),
                "green_block_dry_mass_kg": float(getattr(form_out, "green_block_net_mass_kg")),
                "green_total_porosity_pct": float(getattr(form_out, "green_total_porosity_pct")),
                "pitch_bleeding_index": float(getattr(form_out, "pitch_bleeding_index")),
                "lamination_stress_ratio": float(getattr(form_out, "lamination_stress_ratio")),
                "stub_hole_crack_index": float(getattr(form_out, "stub_hole_crack_index")),
                "hot_demold_slump_mm": float(getattr(form_out, "hot_demold_slump_mm")),
            })
        if prop_out is not None:
            params["pitch_excess_wt_pct"] = float(getattr(prop_out, "pitch_excess_wt_pct"))
        if knead_out is not None:
            params.update({
                "T_demold_C": float(getattr(knead_out, "T_forming_inlet_C")),
                "SP_effective_C": float(getattr(knead_out, "SP_effective_C")),
                "tau_yield_demold_kPa": float(getattr(knead_out, "tau_yield_form_kPa")),
                "residual_moisture_demold_wt_pct": float(getattr(knead_out, "residual_moisture_wt_pct")),
            })
        params.update(overrides)
        return cls(**params)


@dataclass
class GreenCoolingProcessInput:
    cooling_mode: Literal["water_immersion", "air_cooling"] = "water_immersion"
    t_pre_cool_conveyor_s: float = 45.0
    T_water_C: float = 32.0
    t_immersion_min: float = 55.0
    v_water_flow_m_s: float = 0.25
    immersion_depth_head_m: float = 0.45
    water_Na_Ca_hardness_ppm: float = 180.0
    air_cooling_type: Literal["forced_fan_tunnel", "natural_yard"] = "forced_fan_tunnel"
    T_ambient_air_C: float = 25.0
    v_air_m_s: float = 3.5
    t_air_cool_h: float = 6.0
    T_yard_ambient_C: float = 25.0
    RH_storage_pct: float = 55.0
    t_storage_yard_h: float = 24.0
    stack_layers: int = 3
    gabd_measurement_point: Literal["pre_cooling", "post_cooling"] = "pre_cooling"

    def __post_init__(self) -> None:
        if self.cooling_mode not in ("water_immersion", "air_cooling"):
            raise ValueError(f"Unsupported cooling_mode: {self.cooling_mode}")
        if self.air_cooling_type not in ("forced_fan_tunnel", "natural_yard"):
            raise ValueError(f"Unsupported air_cooling_type: {self.air_cooling_type}")
        _check_range("T_water_C", self.T_water_C, 5.0, 60.0)
        _check_range("t_immersion_min", self.t_immersion_min, 10.0, 180.0)
        _check_range("RH_storage_pct", self.RH_storage_pct, 5.0, 100.0)
        if not (1 <= self.stack_layers <= 5):
            raise ValueError("stack_layers must be in [1, 5]")
        if self.gabd_measurement_point not in ("pre_cooling", "post_cooling"):
            raise ValueError(f"Unsupported gabd_measurement_point: {self.gabd_measurement_point}")


@dataclass
class GreenCoolingOutput:
    cooling_mode: str
    gabd_measured_pre_cool_g_cm3: float
    wet_block_transport_mass_kg: float
    open_connected_porosity_pct: float
    raw_water_uptake_wt_pct: float
    raw_water_uptake_kg_per_block: float
    self_drying_efficiency_pct: float
    moisture_into_baking_wt_pct: float
    T_core_exit_C: float
    T_shell_exit_C: float
    T_bulk_exit_C: float
    T_surface_rebound_max_C: float
    quench_thermal_shock_index: float
    surface_glaze_seal_index: float
    skin_salt_enrichment_ppm: float
    pah_fume_emission_g_t: float
    skin_oxidative_aging_dSP_C: float
    cooling_slump_mm: float
    stack_creep_slump_mm: float
    total_dimensional_slump_mm: float
    risk_flags: List[str] = field(default_factory=list)
    max_quench_stress_MPa: float = 0.0
    glassy_tensile_strength_MPa: float = 0.0
    gabd_measurement_point_used: str = "pre_cooling"
    gabd_wet_apparent_post_cool_g_cm3: float = 0.0
    gabd_dry_post_cool_g_cm3: float = 0.0
    water_deducted_for_gabd_kg: float = 0.0
    gabd_effective_dry_g_cm3: float = 0.0
