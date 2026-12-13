from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Literal, Optional


def _check_range(name: str, val: float, lo: float, hi: float) -> None:
    if not (lo <= val <= hi):
        raise ValueError(f"{name}={val} out of valid range [{lo}, {hi}]")


@dataclass
class UpstreamRecipeStateInput:
    hot_psd_40: Optional[List[float]] = None
    packing_fraction_Phi: float = 0.7966
    V_pore_infil_L: float = 2.98
    V_void_fill_L: float = 7.99
    V_surface_film_L: float = 2.25
    remelted_old_pitch_kg_per_100kg: float = 0.3045
    binder_softening_point_shift_C: float = 0.14
    total_external_area_m2_per_100kg: float = 10197.7
    porosity_coke_pct: float = 19.4
    wt_mill_fines_pct: float = 23.5
    wt_baghouse_dust_pct: float = 3.5
    agglomerate_yield_stress_kPa: float = 3.73

    def __post_init__(self) -> None:
        _check_range("packing_fraction_Phi", self.packing_fraction_Phi, 0.65, 0.88)
        _check_range("V_pore_infil_L", self.V_pore_infil_L, 0.5, 10.0)
        _check_range("V_void_fill_L", self.V_void_fill_L, 3.0, 18.0)
        _check_range("V_surface_film_L", self.V_surface_film_L, 0.5, 8.0)
        _check_range("remelted_old_pitch_kg_per_100kg", self.remelted_old_pitch_kg_per_100kg, 0.0, 6.0)
        _check_range("binder_softening_point_shift_C", self.binder_softening_point_shift_C, 0.0, 6.0)
        _check_range("porosity_coke_pct", self.porosity_coke_pct, 8.0, 45.0)
        _check_range("agglomerate_yield_stress_kPa", self.agglomerate_yield_stress_kPa, 0.3, 20.0)
        if self.hot_psd_40 is not None and len(self.hot_psd_40) != 40:
            raise ValueError("hot_psd_40 must have length 40")

    @classmethod
    def from_upstream_outputs(
        cls,
        prop_out: Optional[Any] = None,
        baghouse_out: Optional[Any] = None,
        **overrides: Any,
    ) -> "UpstreamRecipeStateInput":
        params: dict = {}
        if prop_out is not None:
            params.update({
                "hot_psd_40": list(getattr(prop_out, "hot_psd_40")),
                "packing_fraction_Phi": float(getattr(prop_out, "packing_fraction_Phi")),
                "V_pore_infil_L": float(getattr(prop_out, "V_pore_infil_L")),
                "V_void_fill_L": float(getattr(prop_out, "V_void_fill_L")),
                "V_surface_film_L": float(getattr(prop_out, "V_surface_film_L")),
                "remelted_old_pitch_kg_per_100kg": float(getattr(prop_out, "remelted_old_pitch_kg_per_100kg")),
                "binder_softening_point_shift_C": float(getattr(prop_out, "binder_softening_point_shift_C")),
                "total_external_area_m2_per_100kg": float(getattr(prop_out, "total_external_area_m2_per_100kg")),
            })
        if baghouse_out is not None:
            params["agglomerate_yield_stress_kPa"] = float(getattr(baghouse_out, "agglomerate_yield_stress_kPa"))
        params.update(overrides)
        return cls(**params)


@dataclass
class CoalTarPitchInput:
    softening_point_C: float = 110.0
    QI_wt_pct: float = 8.5
    mesophase_QI_wt_pct: float = 1.5
    TI_wt_pct: float = 29.5
    coking_value_wt_pct: float = 57.0
    T_pitch_spray_C: float = 185.0
    actual_new_pitch_paste_wt_pct: float = 14.5
    rho_pitch_solid_g_cm3: float = 1.30
    viscosity_mode: Literal["vft_from_sp", "lab_two_point"] = "vft_from_sp"
    T_visc_1_C: float = 160.0
    visc_1_mPa_s: float = 1089.0
    T_visc_2_C: float = 180.0
    visc_2_mPa_s: float = 311.0
    equiviscous_sp_Pa_s: float = 1000.0
    # Pitch impurities (typical modified coal-tar pitch defaults; replace with lab analysis)
    Ash_wt_pct: float = 0.20
    S_wt_pct: float = 0.50
    Na_ppm: float = 40.0
    Ca_ppm: float = 30.0
    Fe_ppm: float = 150.0
    V_ppm: float = 0.0
    Ni_ppm: float = 0.0
    Si_ppm: float = 35.0
    coking_value_method: Literal["GB_T_8727_Conradson", "ISO_6998_Alcan", "GB_T_268_Crucible"] = "GB_T_8727_Conradson"

    def __post_init__(self) -> None:
        _check_range("softening_point_C", self.softening_point_C, 85.0, 135.0)
        _check_range("QI_wt_pct", self.QI_wt_pct, 1.0, 22.0)
        _check_range("mesophase_QI_wt_pct", self.mesophase_QI_wt_pct, 0.0, self.QI_wt_pct)
        _check_range("TI_wt_pct", self.TI_wt_pct, 15.0, 45.0)
        if self.TI_wt_pct < self.QI_wt_pct:
            raise ValueError(f"TI_wt_pct={self.TI_wt_pct} must be >= QI_wt_pct={self.QI_wt_pct}")
        _check_range("coking_value_wt_pct", self.coking_value_wt_pct, 45.0, 68.0)
        _check_range("T_pitch_spray_C", self.T_pitch_spray_C, 145.0, 230.0)
        _check_range("actual_new_pitch_paste_wt_pct", self.actual_new_pitch_paste_wt_pct, 10.0, 20.0)
        _check_range("rho_pitch_solid_g_cm3", self.rho_pitch_solid_g_cm3, 1.22, 1.36)
        if self.viscosity_mode not in ("vft_from_sp", "lab_two_point"):
            raise ValueError(f"Unsupported viscosity_mode: {self.viscosity_mode}")
        if self.T_visc_2_C <= self.T_visc_1_C + 5.0:
            raise ValueError("T_visc_2_C must be > T_visc_1_C + 5.0")
        if not (self.visc_1_mPa_s > self.visc_2_mPa_s > 5.0):
            raise ValueError("Must satisfy visc_1_mPa_s > visc_2_mPa_s > 5.0")
        _check_range("equiviscous_sp_Pa_s", self.equiviscous_sp_Pa_s, 100.0, 10000.0)
        if self.coking_value_method not in ("GB_T_8727_Conradson", "ISO_6998_Alcan", "GB_T_268_Crucible"):
            raise ValueError(f"Unsupported coking_value_method: {self.coking_value_method}")


@dataclass
class PreheaterInput:
    T_preheat_meas_C: float = 162.0
    T_dry_in_C: float = 25.0
    tau_preheat_min: float = 12.0
    moisture_dry_mix_wt_pct: float = 0.15

    def __post_init__(self) -> None:
        _check_range("T_preheat_meas_C", self.T_preheat_meas_C, 90.0, 210.0)
        _check_range("T_dry_in_C", self.T_dry_in_C, -15.0, 75.0)
        _check_range("tau_preheat_min", self.tau_preheat_min, 1.0, 40.0)
        _check_range("moisture_dry_mix_wt_pct", self.moisture_dry_mix_wt_pct, 0.0, 3.0)


@dataclass
class KneaderAndCoolerInput:
    kneader_type: Literal["batch_sigma_kneader", "twin_shaft_continuous", "intensive_mixer"] = "twin_shaft_continuous"
    tau_knead_min: Optional[float] = None
    T_jacket_C: Optional[float] = None
    N_shaft_rpm: float = 34.0
    fill_degree: float = 0.65
    v_rotor_tip_m_s: float = 14.0
    batch_charge_kg: float = 2500.0
    t_dry_mix_min: float = 8.0
    t_wet_knead_min: float = 35.0
    N_blade_fast_rpm: float = 24.0
    cooling_mode: Literal["water_spray_cooler", "natural_conveyor"] = "water_spray_cooler"
    water_spray_L_per_t_paste: float = 9.5
    exhaust_suction_kPa: float = 0.80
    natural_conveyor_drop_C: float = 14.0

    def __post_init__(self) -> None:
        if self.kneader_type not in ("batch_sigma_kneader", "twin_shaft_continuous", "intensive_mixer"):
            raise ValueError(f"Unsupported kneader_type: {self.kneader_type}")
        if self.cooling_mode not in ("water_spray_cooler", "natural_conveyor"):
            raise ValueError(f"Unsupported cooling_mode: {self.cooling_mode}")
        if self.tau_knead_min is not None:
            _check_range("tau_knead_min", self.tau_knead_min, 1.0, 90.0)
        if self.T_jacket_C is not None:
            _check_range("T_jacket_C", self.T_jacket_C, 130.0, 230.0)
        _check_range("N_shaft_rpm", self.N_shaft_rpm, 10.0, 75.0)
        _check_range("fill_degree", self.fill_degree, 0.30, 0.95)
        _check_range("v_rotor_tip_m_s", self.v_rotor_tip_m_s, 5.0, 28.0)
        _check_range("batch_charge_kg", self.batch_charge_kg, 500.0, 8000.0)
        _check_range("t_dry_mix_min", self.t_dry_mix_min, 0.0, 30.0)
        _check_range("t_wet_knead_min", self.t_wet_knead_min, 10.0, 80.0)
        _check_range("N_blade_fast_rpm", self.N_blade_fast_rpm, 10.0, 50.0)


@dataclass
class KneadedPasteOutput:
    T_fine_pre_C: float
    T_coarse_core_C: float
    dT_core_lag_C: float
    T_knead_hot_C: float
    T_throat_C: float
    SP_effective_C: float
    eta_throat_Pa_s: float
    pore_infiltration_efficiency_pct: float
    V_pore_absorbed_L: float
    false_free_pitch_L: float
    V_pitch_lubricating_L: float
    specific_mixing_energy_kWh_t: float
    effective_shear_stress_kPa: float
    fines_dispersion_index_pct: float
    white_spot_defect_pct: float
    coarse_crushed_mass_pct: float
    pre_knead_minus_75um_pct: float
    post_knead_minus_75um_pct: float
    post_knead_external_area_m2: float
    post_knead_packing_Phi: float
    post_knead_psd_40: List[float]
    T_forming_inlet_C: float
    residual_moisture_wt_pct: float
    tau_yield_form_kPa: float
    eta_paste_form_kPa_s: float
    plasticity_index_pct: float
    baking_bond_anchor_index_pct: float
    risk_flags: List[str] = field(default_factory=list)
    kneader_type_used: str = "twin_shaft_continuous"
    beta_resin_wt_pct: float = 21.0
    pitch_visc_160C_mPa_s: float = 1089.0
    pitch_visc_180C_mPa_s: float = 311.0
    pitch_visc_200C_mPa_s: float = 126.0
    pitch_visc_curve_T_C: List[float] = field(default_factory=list)
    pitch_visc_curve_mPa_s: List[float] = field(default_factory=list)
    batch_cycle_time_min: float = 0.0
    kneader_throughput_t_h: float = 0.0
    dry_mix_lag_after_C: float = 0.0
    viscosity_is_estimated: bool = True
    viscosity_model_label: str = "估算（仅软化点单点经验式）"
    vft_T0_C: float = 58.0
    vft_B_K: float = 780.0
