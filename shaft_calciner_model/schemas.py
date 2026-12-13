from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional


def _check_range(name: str, val: float, lo: float, hi: float) -> None:
    if not (lo <= val <= hi):
        raise ValueError(f"{name}={val} out of valid range [{lo}, {hi}]")


@dataclass
class GreenCokeInput:
    moisture_wt_pct: float = 6.5
    VM_db_wt_pct: float = 10.5
    Ash_db_wt_pct: float = 0.35
    S_db_wt_pct: float = 2.2
    V_ppm: float = 280.0
    Ni_ppm: float = 160.0
    Na_ppm: float = 120.0
    Ca_ppm: float = 150.0
    Fe_ppm: float = 300.0
    Si_ppm: float = 220.0
    d_p_mean_mm: float = 8.5
    fines_lt_1mm_pct: float = 7.0
    rho_true_green: float = 1.38
    porosity_green: float = 0.21
    HGI: float = 65.0
    OTI_index: Optional[float] = None
    shot_coke_pct: float = 0.0

    def __post_init__(self) -> None:
        _check_range("moisture_wt_pct", self.moisture_wt_pct, 0.2, 20.0)
        _check_range("VM_db_wt_pct", self.VM_db_wt_pct, 5.0, 20.0)
        _check_range("Ash_db_wt_pct", self.Ash_db_wt_pct, 0.02, 3.0)
        _check_range("S_db_wt_pct", self.S_db_wt_pct, 0.2, 8.0)
        _check_range("V_ppm", self.V_ppm, 0.0, 3000.0)
        _check_range("Ni_ppm", self.Ni_ppm, 0.0, 1500.0)
        _check_range("Na_ppm", self.Na_ppm, 0.0, 1500.0)
        _check_range("Ca_ppm", self.Ca_ppm, 0.0, 2000.0)
        _check_range("Fe_ppm", self.Fe_ppm, 0.0, 3000.0)
        _check_range("Si_ppm", self.Si_ppm, 0.0, 2500.0)
        _check_range("d_p_mean_mm", self.d_p_mean_mm, 1.5, 30.0)
        _check_range("fines_lt_1mm_pct", self.fines_lt_1mm_pct, 0.0, 50.0)
        _check_range("rho_true_green", self.rho_true_green, 1.30, 1.48)
        _check_range("porosity_green", self.porosity_green, 0.08, 0.38)
        _check_range("HGI", self.HGI, 25.0, 110.0)
        if self.OTI_index is not None:
            _check_range("OTI_index", self.OTI_index, 0.10, 0.98)
        _check_range("shot_coke_pct", self.shot_coke_pct, 0.0, 60.0)


@dataclass
class OperatingInput:
    T_flue_2_C: float = 1310.0
    T_flue_8_C: float = 1100.0
    T_flue_overrides: Optional[Dict[int, float]] = None
    P_neg_top_Pa: float = 35.0
    P_neg_bot_Pa: float = 155.0
    M_dis_kg_h: float = 110.0
    T_feed_C: float = 25.0
    T_cw_in_C: float = 32.0
    T_cw_out_C: Optional[float] = 42.0
    Q_cw_m3_h_total: Optional[float] = None
    auto_calibrate_fouling: bool = False

    def __post_init__(self) -> None:
        _check_range("T_flue_2_C", self.T_flue_2_C, 900.0, 1500.0)
        _check_range("T_flue_8_C", self.T_flue_8_C, 900.0, 1500.0)
        _check_range("M_dis_kg_h", self.M_dis_kg_h, 20.0, 250.0)
        _check_range("T_feed_C", self.T_feed_C, -20.0, 120.0)
        _check_range("T_cw_in_C", self.T_cw_in_C, 5.0, 60.0)
        if self.T_cw_out_C is not None:
            _check_range("T_cw_out_C", self.T_cw_out_C, 5.0, 95.0)
        if self.Q_cw_m3_h_total is not None:
            _check_range("Q_cw_m3_h_total", self.Q_cw_m3_h_total, 5.0, 1000.0)


@dataclass
class FurnaceGeometryInput:
    flow_mode: Literal["co_current", "counter_current"] = "co_current"
    N_flues: int = 8
    N_pots: int = 28
    L_pot: float = 2.10
    W_pot: float = 0.36
    H_heat: float = 5.50
    H_cool: float = 1.80
    cooling_split_factor: float = 2.0
    delta_wall: float = 0.105
    k_wall: float = 1.68
    R_fouling: float = 0.006
    wall_slip_factor: float = 0.15
    jacket_efficiency: float = 0.93
    pot_flow_cv: float = 0.0

    def __post_init__(self) -> None:
        if self.flow_mode not in ("co_current", "counter_current"):
            raise ValueError(f"Unsupported flow_mode: {self.flow_mode}")
        if not (6 <= self.N_flues <= 12):
            raise ValueError(f"N_flues={self.N_flues} must be in [6, 12]")
        _check_range("wall_slip_factor", self.wall_slip_factor, 0.0, 0.6)
        _check_range("jacket_efficiency", self.jacket_efficiency, 0.5001, 1.0)
        _check_range("pot_flow_cv", self.pot_flow_cv, 0.0, 0.25)


@dataclass
class SolverConfig:
    Nx: int = 25
    Nz_heat: int = 240
    Nz_cool: int = 100


@dataclass
class CalcinedCokeOutput:
    rho_true_mean_g_cm3: float
    rho_true_core_g_cm3: float
    rho_true_wall_g_cm3: float
    rho_true_std_g_cm3: float
    under_calcined_pct: float
    over_puffed_pct: float
    porosity_particle_pct: float
    rho_apparent_g_cm3: float
    rho_vbd_g_cm3: float
    binder_demand_delta_pct: float
    Lc_mean_nm: float
    Lc_core_nm: float
    d002_nm: float
    moisture_out_wt_pct: float
    VM_out_wt_pct: float
    H_residual_wt_pct: float
    resistivity_powder_uOhm_m: float
    S_out_wt_pct: float
    desulfurization_pct: float
    Ash_out_wt_pct: float
    V_out_ppm: float
    Ni_out_ppm: float
    Na_out_ppm: float
    Ca_out_ppm: float
    Fe_out_ppm: float
    Si_out_ppm: float
    yield_wet_pct: float
    yield_dry_pct: float
    reactivity_CO2_loss_pct: float
    reactivity_air_loss_pct: float
    T_heat_exit_wall_C: float
    T_heat_exit_core_C: float
    T_discharge_mean_C: float
    Q_cw_per_pot_kW: float
    T_cw_out_pred_C: Optional[float]
    t_soak_1200_core_h: float
    R_fouling_used: float
    flue_temps_C: List[float]
    radial_profiles: Dict[str, List[float]]
    risk_flags: List[str] = field(default_factory=list)
    shot_coke_pct: float = 0.0
    coke_cte_1e6_K: float = 3.75
    T_peak_core_C: float = 1225.0
    T_peak_wall_C: float = 1300.0
