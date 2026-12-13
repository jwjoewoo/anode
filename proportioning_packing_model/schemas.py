from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional


def _check_range(name: str, val: float, lo: float, hi: float) -> None:
    if not (lo <= val <= hi):
        raise ValueError(f"{name}={val} out of valid range [{lo}, {hi}]")


@dataclass
class RecipeWeightsInput:
    wt_coarse_coke_pct: float = 24.0
    wt_medium_coke_pct: float = 16.0
    wt_fine_coke_pct: float = 10.0
    wt_mill_fines_pct: float = 23.5
    wt_baghouse_dust_pct: float = 3.5
    wt_green_scrap_pct: float = 3.0
    wt_baked_scrap_pct: float = 20.0

    def __post_init__(self) -> None:
        _check_range("wt_coarse_coke_pct", self.wt_coarse_coke_pct, 0.0, 60.0)
        _check_range("wt_medium_coke_pct", self.wt_medium_coke_pct, 0.0, 50.0)
        _check_range("wt_fine_coke_pct", self.wt_fine_coke_pct, 0.0, 45.0)
        _check_range("wt_mill_fines_pct", self.wt_mill_fines_pct, 5.0, 50.0)
        _check_range("wt_baghouse_dust_pct", self.wt_baghouse_dust_pct, 0.0, 25.0)
        _check_range("wt_green_scrap_pct", self.wt_green_scrap_pct, 0.0, 30.0)
        _check_range("wt_baked_scrap_pct", self.wt_baked_scrap_pct, 0.0, 45.0)

    def with_baghouse_state(self, baghouse_out: Any, baghouse_state: str = "nominal") -> "RecipeWeightsInput":
        if baghouse_out is None:
            return self
        if baghouse_state == "flushing_spike":
            r_bh = float(baghouse_out.blend_flushing_spike.r_recipe_pct)
        elif baghouse_state == "arching_trough":
            r_bh = float(baghouse_out.blend_arching_trough.r_recipe_pct)
        else:
            r_bh = float(baghouse_out.blend_nominal.r_recipe_pct)
        total_fines = self.wt_mill_fines_pct + self.wt_baghouse_dust_pct
        new_bh = min(total_fines, max(0.0, r_bh))
        new_mill = max(5.0, total_fines - new_bh)
        return RecipeWeightsInput(
            wt_coarse_coke_pct=self.wt_coarse_coke_pct,
            wt_medium_coke_pct=self.wt_medium_coke_pct,
            wt_fine_coke_pct=self.wt_fine_coke_pct,
            wt_mill_fines_pct=new_mill,
            wt_baghouse_dust_pct=new_bh,
            wt_green_scrap_pct=self.wt_green_scrap_pct,
            wt_baked_scrap_pct=self.wt_baked_scrap_pct,
        )


@dataclass
class VirginAggregatesAndFinesInput:
    rho_true_coke_g_cm3: float = 2.062
    porosity_coke_pct: float = 19.4
    under_calcined_coke_pct: float = 0.0
    sphericity_coke_agg: float = 0.72
    Ash_coke_wt_pct: float = 0.39
    S_coke_wt_pct: float = 2.07
    Na_coke_ppm: float = 135.0
    Ca_coke_ppm: float = 168.0
    V_coke_ppm: float = 312.0
    Ni_coke_ppm: float = 178.0
    Fe_coke_ppm: float = 340.0
    coarse_d_high_mm: float = 8.0
    coarse_d_low_mm: float = 5.0
    coarse_oversize_pct: float = 3.0
    coarse_undersize_pct: float = 6.0
    medium_d_high_mm: float = 5.0
    medium_d_low_mm: float = 2.0
    medium_oversize_pct: float = 4.0
    medium_undersize_pct: float = 7.0
    fine_d_high_mm: float = 2.0
    fine_d_low_mm: float = 0.075
    fine_oversize_pct: float = 4.0
    fine_lt75um_pct: float = 6.0
    mill_psd_28: Optional[List[float]] = None
    mill_rr_n: float = 0.902
    mill_sphericity: float = 0.778
    Fe_mill_ppm: float = 374.1
    bh_psd_28: Optional[List[float]] = None
    bh_D50_um: float = 8.63
    bh_sphericity: float = 0.570
    Ash_bh_wt_pct: float = 0.801
    Na_bh_ppm: float = 162.3
    Fe_bh_ppm: float = 577.2
    screen_psd_coarse_40: Optional[List[float]] = None
    screen_psd_medium_40: Optional[List[float]] = None
    screen_psd_fine_40: Optional[List[float]] = None
    mill_blaine_ssa_cm2_g: Optional[float] = None
    bh_blaine_ssa_cm2_g: Optional[float] = None
    Si_coke_ppm: float = 247.0
    rho_vbd_coke_g_cm3: Optional[float] = None

    @classmethod
    def from_upstream_outputs(
        cls,
        calc_out: Optional[Any] = None,
        grind_out: Optional[Any] = None,
        baghouse_out: Optional[Any] = None,
        baghouse_state: str = "nominal",
        **overrides: Any,
    ) -> "VirginAggregatesAndFinesInput":
        params: dict = {}
        if calc_out is not None:
            params.update({
                "rho_true_coke_g_cm3": float(getattr(calc_out, "rho_true_mean_g_cm3")),
                "porosity_coke_pct": float(getattr(calc_out, "porosity_particle_pct")),
                "under_calcined_coke_pct": float(getattr(calc_out, "under_calcined_pct")),
                "Ash_coke_wt_pct": float(getattr(calc_out, "Ash_out_wt_pct")),
                "S_coke_wt_pct": float(getattr(calc_out, "S_out_wt_pct")),
                "Na_coke_ppm": float(getattr(calc_out, "Na_out_ppm")),
                "Ca_coke_ppm": float(getattr(calc_out, "Ca_out_ppm")),
                "V_coke_ppm": float(getattr(calc_out, "V_out_ppm")),
                "Ni_coke_ppm": float(getattr(calc_out, "Ni_out_ppm")),
                "Fe_coke_ppm": float(getattr(calc_out, "Fe_out_ppm")),
                "Si_coke_ppm": float(getattr(calc_out, "Si_out_ppm", 247.0)),
                "rho_vbd_coke_g_cm3": float(getattr(calc_out, "rho_vbd_g_cm3")) if getattr(calc_out, "rho_vbd_g_cm3", None) is not None else None,
            })
        if grind_out is not None:
            params.update({
                "mill_psd_28": list(getattr(grind_out, "psd_mass_frac")),
                "mill_rr_n": float(getattr(grind_out, "rosin_rammler_n")),
                "mill_sphericity": float(getattr(grind_out, "sphericity")),
                "Fe_mill_ppm": float(getattr(grind_out, "Fe_out_total_ppm")),
                "mill_blaine_ssa_cm2_g": float(getattr(grind_out, "blaine_ssa_cm2_g")),
            })
        if baghouse_out is not None:
            params.update({
                "bh_psd_28": list(getattr(baghouse_out, "dust_psd_mass_frac")),
                "bh_D50_um": float(getattr(baghouse_out, "D50_um")),
                "bh_sphericity": float(getattr(baghouse_out, "sphericity_dust")),
                "Ash_bh_wt_pct": float(getattr(baghouse_out, "Ash_dust_wt_pct")),
                "Na_bh_ppm": float(getattr(baghouse_out, "Na_dust_ppm")),
                "Fe_bh_ppm": float(getattr(baghouse_out, "Fe_dust_ppm")),
                "bh_blaine_ssa_cm2_g": float(getattr(baghouse_out, "blaine_ssa_dust_cm2_g")),
            })
        params.update(overrides)
        return cls(**params)


@dataclass
class ScrapPropertiesInput:
    gs_d_high_mm: float = 5.0
    gs_d_low_mm: float = 0.5
    gs_pitch_content_wt_pct: float = 14.5
    gs_pitch_remelt_efficiency: float = 0.70
    gs_hot_disintegration_frac: float = 0.82
    gs_internal_fines_frac: float = 0.28
    gs_pitch_aging_dT_C: float = 8.0
    gs_extra_ash_wt_pct: float = 0.10
    spent_butt_ratio: float = 0.92
    rho_true_bs_g_cm3: float = 2.075
    rho_app_bs_g_cm3: float = 1.58
    open_infil_porosity_bs_pct: float = 4.2
    sphericity_bs: float = 0.74
    bs_coarse_share: float = 0.60
    bs_coarse_hi_mm: float = 8.0
    bs_coarse_lo_mm: float = 4.0
    bs_fine_hi_mm: float = 4.0
    bs_fine_lo_mm: float = 1.0
    Na_butt_ppm: float = 750.0
    Ash_butt_wt_pct: float = 0.95
    Fe_butt_ppm: float = 520.0
    Ca_butt_ppm: float = 310.0
    S_bs_wt_pct: float = 1.95
    V_bs_ppm: float = 295.0
    Ni_bs_ppm: float = 170.0
    F_butt_ppm: float = 1200.0
    Si_butt_ppm: float = 320.0


@dataclass
class PasteTargetInput:
    K_cpm: float = 9.0
    rho_pitch_g_cm3: float = 1.30
    setpoint_new_pitch_paste_wt_pct: float = 14.5


@dataclass
class ProportioningOutput:
    packing_fraction_Phi: float
    inter_particle_void_pct: float
    rho_dry_packed_g_cm3: float
    andreasen_q: float
    cold_minus_75um_pct: float
    hot_minus_75um_pct: float
    total_external_area_m2_per_100kg: float
    grid_d_rep_um: List[float]
    cold_psd_40: List[float]
    hot_psd_40: List[float]
    V_pore_infil_L: float
    V_void_fill_L: float
    V_surface_film_L: float
    remelted_old_pitch_kg_per_100kg: float
    optimal_new_pitch_paste_wt_pct: float
    pitch_excess_wt_pct: float
    predicted_green_density_g_cm3: float
    binder_softening_point_shift_C: float
    Ash_blend_wt_pct: float
    S_blend_wt_pct: float
    Na_blend_ppm: float
    Ca_blend_ppm: float
    V_blend_ppm: float
    Ni_blend_ppm: float
    Fe_blend_ppm: float
    baking_shrinkage_conflict_index: float
    risk_flags: List[str] = field(default_factory=list)
    F_blend_ppm: float = 0.0
    total_blaine_area_m2_per_100kg: float = 0.0
    Si_blend_ppm: float = 247.0
