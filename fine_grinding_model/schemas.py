from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Literal, Optional


def _check_range(name: str, val: float, lo: float, hi: float) -> None:
    if not (lo <= val <= hi):
        raise ValueError(f"{name}={val} out of valid range [{lo}, {hi}]")


@dataclass
class CalcinedCokeFeedInput:
    rho_true_g_cm3: float = 2.062
    porosity_particle_pct: float = 19.4
    under_calcined_pct: float = 0.0
    over_puffed_pct: float = 0.0
    HGI_calcined: Optional[float] = None
    moisture_feed_wt_pct: float = 0.15
    feed_d50_um: float = 680.0
    feed_rr_n: float = 1.18
    feed_fines_lt_75um_pct: Optional[float] = None
    Fe_feed_ppm: float = 340.0
    S_feed_wt_pct: float = 2.07
    Ash_feed_wt_pct: float = 0.39
    V_feed_ppm: float = 312.0
    Ni_feed_ppm: float = 178.0
    Na_feed_ppm: float = 135.0
    Ca_feed_ppm: float = 168.0
    bond_work_index_kWh_t: Optional[float] = None

    def __post_init__(self) -> None:
        _check_range("rho_true_g_cm3", self.rho_true_g_cm3, 1.70, 2.18)
        _check_range("porosity_particle_pct", self.porosity_particle_pct, 6.0, 48.0)
        _check_range("under_calcined_pct", self.under_calcined_pct, 0.0, 95.0)
        _check_range("over_puffed_pct", self.over_puffed_pct, 0.0, 95.0)
        if self.HGI_calcined is not None:
            _check_range("HGI_calcined", self.HGI_calcined, 28.0, 110.0)
        _check_range("moisture_feed_wt_pct", self.moisture_feed_wt_pct, 0.0, 5.0)
        _check_range("feed_d50_um", self.feed_d50_um, 120.0, 1600.0)
        _check_range("feed_rr_n", self.feed_rr_n, 0.5, 2.5)
        if self.feed_fines_lt_75um_pct is not None:
            _check_range("feed_fines_lt_75um_pct", self.feed_fines_lt_75um_pct, 0.5, 80.0)
        _check_range("Fe_feed_ppm", self.Fe_feed_ppm, 0.0, 5000.0)
        _check_range("S_feed_wt_pct", self.S_feed_wt_pct, 0.1, 8.0)
        _check_range("Ash_feed_wt_pct", self.Ash_feed_wt_pct, 0.02, 4.0)
        if self.bond_work_index_kWh_t is not None:
            _check_range("bond_work_index_kWh_t", self.bond_work_index_kWh_t, 8.0, 42.0)

    @classmethod
    def from_calciner_output(cls, calc_out: Any, **overrides: Any) -> "CalcinedCokeFeedInput":
        params = {
            "rho_true_g_cm3": float(getattr(calc_out, "rho_true_mean_g_cm3")),
            "porosity_particle_pct": float(getattr(calc_out, "porosity_particle_pct")),
            "under_calcined_pct": float(getattr(calc_out, "under_calcined_pct")),
            "over_puffed_pct": float(getattr(calc_out, "over_puffed_pct")),
            "S_feed_wt_pct": float(getattr(calc_out, "S_out_wt_pct")),
            "Ash_feed_wt_pct": float(getattr(calc_out, "Ash_out_wt_pct")),
            "Fe_feed_ppm": float(getattr(calc_out, "Fe_out_ppm")),
            "V_feed_ppm": float(getattr(calc_out, "V_out_ppm")),
            "Ni_feed_ppm": float(getattr(calc_out, "Ni_out_ppm")),
            "Na_feed_ppm": float(getattr(calc_out, "Na_out_ppm")),
            "Ca_feed_ppm": float(getattr(calc_out, "Ca_out_ppm")),
        }
        params.update(overrides)
        return cls(**params)


@dataclass
class CircuitOperatingInput:
    mill_type: Literal["ball_mill", "vertical_roller_mill"] = "ball_mill"
    M_feed_t_h: float = 6.5
    Q_air_m3_h: Optional[float] = None
    T_air_C: float = 65.0
    N_sep_rpm: float = 312.7
    target_minus_75um_pct: Optional[float] = None
    auto_tune_separator_rpm: bool = False

    def __post_init__(self) -> None:
        if self.mill_type not in ("ball_mill", "vertical_roller_mill"):
            raise ValueError(f"Unsupported mill_type: {self.mill_type}")
        _check_range("M_feed_t_h", self.M_feed_t_h, 0.5, 60.0)
        _check_range("N_sep_rpm", self.N_sep_rpm, 100.0, 1400.0)
        _check_range("T_air_C", self.T_air_C, 15.0, 200.0)
        if self.Q_air_m3_h is not None:
            _check_range("Q_air_m3_h", self.Q_air_m3_h, 1000.0, 150000.0)


@dataclass
class BallMillConfig:
    D_mill_m: float = 2.40
    L_mill_m: float = 4.50
    phi_crit_pct: float = 74.0
    J_ball_pct: float = 28.0
    d_ball_max_mm: float = 50.0
    ball_wear_age_h: float = 200.0

    def __post_init__(self) -> None:
        _check_range("D_mill_m", self.D_mill_m, 1.2, 4.5)
        _check_range("L_mill_m", self.L_mill_m, 2.0, 12.0)
        _check_range("phi_crit_pct", self.phi_crit_pct, 60.0, 88.0)
        _check_range("J_ball_pct", self.J_ball_pct, 15.0, 40.0)
        _check_range("d_ball_max_mm", self.d_ball_max_mm, 25.0, 90.0)
        _check_range("ball_wear_age_h", self.ball_wear_age_h, 0.0, 4000.0)


@dataclass
class VerticalRollerMillConfig:
    D_table_m: float = 1.70
    N_table_rpm: float = 38.0
    P_hyd_MPa: float = 7.5
    h_dam_mm: float = 55.0
    v_nozzle_ring_m_s: float = 38.0

    def __post_init__(self) -> None:
        _check_range("D_table_m", self.D_table_m, 0.8, 3.8)
        _check_range("N_table_rpm", self.N_table_rpm, 18.0, 75.0)
        _check_range("P_hyd_MPa", self.P_hyd_MPa, 2.5, 16.0)
        _check_range("h_dam_mm", self.h_dam_mm, 15.0, 140.0)
        _check_range("v_nozzle_ring_m_s", self.v_nozzle_ring_m_s, 20.0, 65.0)


@dataclass
class GrindingSolverConfig:
    M_bins: int = 28
    d_max_um: float = 2000.0
    d_min_um: float = 0.8
    max_outer_iters: int = 80
    outer_tol: float = 1e-8
    relax_alpha: float = 0.50


@dataclass
class FineGrindingOutput:
    minus_75um_pct: float
    minus_45um_pct: float
    minus_10um_pct: float
    D10_um: float
    D25_um: float
    D50_um: float
    D75_um: float
    D90_um: float
    rosin_rammler_n: float
    psd_bins_um: List[float]
    psd_mass_frac: List[float]
    sphericity: float
    blaine_ssa_cm2_g: float
    dust_packing_voidage: float
    matrix_pitch_demand_shift_wt_pct: float
    N_sep_rpm_used: float
    d50_sep_um: float
    circulating_load_pct: float
    dP_mill_Pa: float
    mill_holdup_kg: float
    P_shaft_kW: float
    specific_energy_kWh_t: float
    delta_Fe_wear_ppm: float
    Fe_out_total_ppm: float
    puffed_in_ultrafines_lt10um_pct: float
    under_calcined_in_coarse_gt75um_pct: float
    mass_balance_error: float
    risk_flags: List[str] = field(default_factory=list)
    geometric_ssa_cm2_g: float = 0.0
    F80_um: float = 0.0
    P80_um: float = 0.0
    bond_wi_kWh_t: float = 0.0
    bond_wi_source: str = "estimated_from_hgi"
