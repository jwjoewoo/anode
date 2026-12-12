from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Literal, Optional


def _check_range(name: str, val: float, lo: float, hi: float) -> None:
    if not (lo <= val <= hi):
        raise ValueError(f"{name}={val} out of valid range [{lo}, {hi}]")


@dataclass
class UpstreamFinesBaseInput:
    rho_true_g_cm3: float = 2.062
    Ash_coke_wt_pct: float = 0.39
    S_coke_wt_pct: float = 2.07
    Na_coke_ppm: float = 135.0
    Ca_coke_ppm: float = 168.0
    V_coke_ppm: float = 312.0
    Ni_coke_ppm: float = 178.0
    Fe_mill_dust_ppm: float = 374.1
    Fe_coke_base_ppm: float = 340.0
    over_puffed_pct: float = 0.0
    moisture_dust_wt_pct: float = 0.25
    mill_psd_mass_frac: Optional[List[float]] = None
    mill_rr_n: float = 0.902
    mill_sphericity: float = 0.778

    def __post_init__(self) -> None:
        _check_range("rho_true_g_cm3", self.rho_true_g_cm3, 1.70, 2.18)
        _check_range("Ash_coke_wt_pct", self.Ash_coke_wt_pct, 0.02, 4.0)
        _check_range("S_coke_wt_pct", self.S_coke_wt_pct, 0.1, 8.0)
        _check_range("moisture_dust_wt_pct", self.moisture_dust_wt_pct, 0.0, 4.0)
        _check_range("mill_rr_n", self.mill_rr_n, 0.5, 2.5)
        _check_range("mill_sphericity", self.mill_sphericity, 0.50, 0.90)
        if self.mill_psd_mass_frac is not None and len(self.mill_psd_mass_frac) != 28:
            raise ValueError("mill_psd_mass_frac must have length 28")

    @classmethod
    def from_upstream_outputs(
        cls,
        calc_out: Optional[Any] = None,
        grind_out: Optional[Any] = None,
        **overrides: Any,
    ) -> "UpstreamFinesBaseInput":
        params: dict = {}
        if calc_out is not None:
            params.update({
                "rho_true_g_cm3": float(getattr(calc_out, "rho_true_mean_g_cm3")),
                "Ash_coke_wt_pct": float(getattr(calc_out, "Ash_out_wt_pct")),
                "S_coke_wt_pct": float(getattr(calc_out, "S_out_wt_pct")),
                "Na_coke_ppm": float(getattr(calc_out, "Na_out_ppm")),
                "Ca_coke_ppm": float(getattr(calc_out, "Ca_out_ppm")),
                "V_coke_ppm": float(getattr(calc_out, "V_out_ppm")),
                "Ni_coke_ppm": float(getattr(calc_out, "Ni_out_ppm")),
                "Fe_coke_base_ppm": float(getattr(calc_out, "Fe_out_ppm")),
                "over_puffed_pct": float(getattr(calc_out, "over_puffed_pct")),
            })
        if grind_out is not None:
            params.update({
                "Fe_mill_dust_ppm": float(getattr(grind_out, "Fe_out_total_ppm")),
                "mill_psd_mass_frac": list(getattr(grind_out, "psd_mass_frac")),
                "mill_rr_n": float(getattr(grind_out, "rosin_rammler_n")),
                "mill_sphericity": float(getattr(grind_out, "sphericity")),
            })
        params.update(overrides)
        return cls(**params)


@dataclass
class BaghouseStreamsInput:
    psd_mode: Literal["mechanistic_kernel", "lognormal_measured"] = "mechanistic_kernel"
    M_stream_mill_kg_h: float = 160.0
    M_stream_screen_kg_h: float = 75.0
    butt_stream_enabled: bool = False
    M_stream_butt_kg_h: float = 35.0
    v_cyclone_in_m_s: float = 18.0
    v_hood_screen_m_s: float = 1.8
    v_hood_butt_m_s: float = 2.0
    pre_separator_leak_frac: float = 0.0
    bag_tear_loss_frac: float = 0.0
    D50_A_um: float = 9.5
    D90_A_um: float = 24.0
    D50_B_um: float = 16.5
    D90_B_um: float = 42.0
    D50_C_um: float = 18.0
    D90_C_um: float = 46.0
    Ash_butt_dust_wt_pct: float = 2.40
    Na_butt_dust_ppm: float = 1850.0
    Fe_butt_dust_ppm: float = 950.0

    def __post_init__(self) -> None:
        if self.psd_mode not in ("mechanistic_kernel", "lognormal_measured"):
            raise ValueError(f"Unsupported psd_mode: {self.psd_mode}")
        _check_range("pre_separator_leak_frac", self.pre_separator_leak_frac, 0.0, 0.4)
        _check_range("bag_tear_loss_frac", self.bag_tear_loss_frac, 0.0, 0.3)


@dataclass
class DosingAndBlendingInput:
    dosing_mode: Literal["loss_in_weight_feeder", "rotary_valve_silo", "direct_pulse_dump"] = "rotary_valve_silo"
    recipe_total_fines_wt_pct: float = 28.0
    recipe_baghouse_nom_wt_pct: float = 3.5

    def __post_init__(self) -> None:
        if self.dosing_mode not in ("loss_in_weight_feeder", "rotary_valve_silo", "direct_pulse_dump"):
            raise ValueError(f"Unsupported dosing_mode: {self.dosing_mode}")
        _check_range("recipe_total_fines_wt_pct", self.recipe_total_fines_wt_pct, 5.0, 50.0)
        _check_range("recipe_baghouse_nom_wt_pct", self.recipe_baghouse_nom_wt_pct, 0.0, 25.0)


@dataclass
class CombinedMatrixState:
    r_recipe_pct: float
    minus_75um_pct: float
    minus_10um_pct: float
    blaine_ssa_cm2_g: float
    pitch_shift_wt_pct: float
    Na_matrix_ppm: float
    Ash_matrix_wt_pct: float
    combined_psd_mass_frac: List[float]


@dataclass
class BaghouseDustOutput:
    D10_um: float
    D50_um: float
    D90_um: float
    minus_75um_pct: float
    minus_45um_pct: float
    minus_10um_pct: float
    minus_5um_pct: float
    dust_psd_bins_um: List[float]
    dust_psd_mass_frac: List[float]
    sphericity_dust: float
    blaine_ssa_dust_cm2_g: float
    hausner_ratio: float
    rho_loose_g_cm3: float
    rho_tapped_g_cm3: float
    agglomerate_yield_stress_kPa: float
    Ash_dust_wt_pct: float
    S_dust_wt_pct: float
    Na_dust_ppm: float
    Fe_dust_ppm: float
    V_dust_ppm: float
    total_dust_generation_kg_h: float
    blend_nominal: CombinedMatrixState
    blend_arching_trough: CombinedMatrixState
    blend_flushing_spike: CombinedMatrixState
    pitch_demand_swing_wt_pct: float
    risk_flags: List[str] = field(default_factory=list)
