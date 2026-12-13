from __future__ import annotations

from dataclasses import astuple, dataclass, field
from typing import Any, Dict, List, Literal, Optional

from anode_baking_model import (
    BakedAnodeOutput,
    RingFurnaceOperatingInput,
    UpstreamGreenAnodeFullState,
    simulate_anode_baking,
)
from baghouse_dust_model import (
    BaghouseDustOutput,
    BaghouseStreamsInput,
    DosingAndBlendingInput,
    UpstreamFinesBaseInput,
    simulate_baghouse_dust,
)
from crushing_screening_model import ScreeningInput, ScreeningOutput, simulate_screening
from fine_grinding_model import (
    BallMillConfig,
    CalcinedCokeFeedInput,
    CircuitOperatingInput,
    FineGrindingOutput,
    GrindingSolverConfig,
    VerticalRollerMillConfig,
    simulate_grinding,
)
from green_cooling_model import (
    GreenCoolingOutput,
    GreenCoolingProcessInput,
    UpstreamGreenBlockInput,
    simulate_green_cooling,
)
from preheating_kneading_model import (
    CoalTarPitchInput,
    KneadedPasteOutput,
    KneaderAndCoolerInput,
    PreheaterInput,
    UpstreamRecipeStateInput,
    simulate_preheating_kneading,
)
from proportioning_packing_model import (
    PasteTargetInput,
    ProportioningOutput,
    RecipeWeightsInput,
    ScrapPropertiesInput,
    VirginAggregatesAndFinesInput,
    simulate_proportioning,
)
from shaft_calciner_model import (
    CalcinedCokeOutput,
    FurnaceGeometryInput,
    GreenCokeInput,
    OperatingInput,
    SolverConfig,
    simulate_calciner,
)
from vibro_forming_model import (
    GreenAnodeFormingOutput,
    MoldGeometryInput,
    UpstreamPasteStateInput,
    VibroCompactorAndCoolingInput,
    simulate_vibro_forming,
)
from .provenance import compute_output_confidence_intervals


@dataclass
class PurchasedCPCInput:
    """Direct calcined petroleum coke specifications when Stage 01 calcination is bypassed."""

    rho_true_mean_g_cm3: float = 2.062
    porosity_particle_pct: float = 19.4
    under_calcined_pct: float = 0.0
    over_puffed_pct: float = 0.0
    Lc_mean_nm: float = 2.66
    resistivity_powder_uOhm_m: float = 506.0
    VM_out_wt_pct: float = 0.35
    S_out_wt_pct: float = 2.07
    Ash_out_wt_pct: float = 0.39
    V_out_ppm: float = 312.0
    Ni_out_ppm: float = 178.0
    Na_out_ppm: float = 135.0
    Ca_out_ppm: float = 168.0
    Fe_out_ppm: float = 340.0
    Si_out_ppm: float = 247.0
    rho_vbd_g_cm3: Optional[float] = None
    shot_coke_pct: float = 0.0
    coke_cte_1e6_K: Optional[float] = None

    def to_calcined_output(self) -> CalcinedCokeOutput:
        rho_app = (1.0 - self.porosity_particle_pct / 100.0) * self.rho_true_mean_g_cm3
        shot_frac = min(max(self.shot_coke_pct / 100.0, 0.0), 0.60)
        vbd = (
            float(self.rho_vbd_g_cm3)
            if self.rho_vbd_g_cm3 is not None
            else round(0.53 * rho_app * (1.0 + 0.04 * shot_frac), 4)
        )
        cte_coke = (
            float(self.coke_cte_1e6_K)
            if self.coke_cte_1e6_K is not None
            else round(3.75 + 1.80 * shot_frac, 3)
        )
        flags: List[str] = []
        if self.shot_coke_pct >= 15.0:
            flags.append("HIGH_SHOT_COKE_CTE_RISK")
        return CalcinedCokeOutput(
            rho_true_mean_g_cm3=self.rho_true_mean_g_cm3,
            rho_true_core_g_cm3=self.rho_true_mean_g_cm3,
            rho_true_wall_g_cm3=self.rho_true_mean_g_cm3,
            rho_true_std_g_cm3=0.004,
            under_calcined_pct=self.under_calcined_pct,
            over_puffed_pct=self.over_puffed_pct,
            porosity_particle_pct=self.porosity_particle_pct,
            rho_apparent_g_cm3=round(rho_app, 4),
            rho_vbd_g_cm3=round(vbd, 4),
            binder_demand_delta_pct=round(18.0 * (self.porosity_particle_pct / 100.0 - 0.195), 3),
            Lc_mean_nm=self.Lc_mean_nm,
            Lc_core_nm=self.Lc_mean_nm,
            d002_nm=round(0.3354 + 0.0135 / (max(self.Lc_mean_nm, 0.5) ** 0.85), 5),
            moisture_out_wt_pct=0.05,
            VM_out_wt_pct=self.VM_out_wt_pct,
            H_residual_wt_pct=round(0.08, 4),
            resistivity_powder_uOhm_m=self.resistivity_powder_uOhm_m,
            S_out_wt_pct=self.S_out_wt_pct,
            desulfurization_pct=0.0,
            Ash_out_wt_pct=self.Ash_out_wt_pct,
            V_out_ppm=self.V_out_ppm,
            Ni_out_ppm=self.Ni_out_ppm,
            Na_out_ppm=self.Na_out_ppm,
            Ca_out_ppm=self.Ca_out_ppm,
            Fe_out_ppm=self.Fe_out_ppm,
            Si_out_ppm=self.Si_out_ppm,
            yield_wet_pct=100.0,
            yield_dry_pct=100.0,
            reactivity_CO2_loss_pct=6.0,
            reactivity_air_loss_pct=8.0,
            T_heat_exit_wall_C=0.0,
            T_heat_exit_core_C=0.0,
            T_discharge_mean_C=30.0,
            Q_cw_per_pot_kW=0.0,
            T_cw_out_pred_C=None,
            t_soak_1200_core_h=0.0,
            R_fouling_used=0.0,
            flue_temps_C=[],
            radial_profiles={},
            risk_flags=flags,
            shot_coke_pct=round(self.shot_coke_pct, 2),
            coke_cte_1e6_K=round(cte_coke, 3),
        )


@dataclass
class FullChainConfig:
    coke_source_mode: Literal["green_coke_calcination", "purchased_cpc"] = "green_coke_calcination"
    green_coke: GreenCokeInput = field(default_factory=GreenCokeInput)
    calciner_op: OperatingInput = field(default_factory=OperatingInput)
    calciner_geom: FurnaceGeometryInput = field(default_factory=FurnaceGeometryInput)
    calciner_solver: SolverConfig = field(default_factory=SolverConfig)
    purchased_cpc: PurchasedCPCInput = field(default_factory=PurchasedCPCInput)

    screening: ScreeningInput = field(default_factory=ScreeningInput)

    grinding_op: CircuitOperatingInput = field(
        default_factory=lambda: CircuitOperatingInput(
            mill_type="vertical_roller_mill",
            Q_air_m3_h=28000.0,
            target_minus_75um_pct=65.0,
            auto_tune_separator_rpm=True,
        )
    )
    ball_mill: BallMillConfig = field(default_factory=BallMillConfig)
    vrm: VerticalRollerMillConfig = field(default_factory=VerticalRollerMillConfig)
    grinding_solver: GrindingSolverConfig = field(default_factory=GrindingSolverConfig)
    grinding_bond_wi_kWh_t: Optional[float] = None

    baghouse_streams: BaghouseStreamsInput = field(default_factory=BaghouseStreamsInput)
    baghouse_dosing: DosingAndBlendingInput = field(default_factory=DosingAndBlendingInput)

    recipe_weights: RecipeWeightsInput = field(default_factory=RecipeWeightsInput)
    # Baked scrap = (1 - beta) baked-anode rejects + beta spent butts; platform default beta = 0
    scrap_props: ScrapPropertiesInput = field(default_factory=lambda: ScrapPropertiesInput(spent_butt_ratio=0.0))
    paste_target: PasteTargetInput = field(default_factory=PasteTargetInput)
    pitch: CoalTarPitchInput = field(default_factory=CoalTarPitchInput)

    preheater: PreheaterInput = field(default_factory=PreheaterInput)
    kneader_cooler: KneaderAndCoolerInput = field(
        default_factory=lambda: KneaderAndCoolerInput(kneader_type="batch_sigma_kneader", T_jacket_C=176.0)
    )
    mold_geom: MoldGeometryInput = field(default_factory=MoldGeometryInput)
    vibro_op: VibroCompactorAndCoolingInput = field(default_factory=VibroCompactorAndCoolingInput)
    green_cooling: GreenCoolingProcessInput = field(default_factory=GreenCoolingProcessInput)
    baking_op: RingFurnaceOperatingInput = field(default_factory=RingFurnaceOperatingInput)

    baghouse_instant_pct: Optional[float] = None
    baghouse_state_mode: Literal["nominal", "arching_trough", "flushing_spike"] = "nominal"
    # Fraction of butt-borne fluorine retained in the baked anode (1.0 = upper bound, no baking emission)
    F_baking_retention_frac: float = 1.0


@dataclass
class FullChainResult:
    coke_source_mode: str
    stage01_calciner: CalcinedCokeOutput
    stage02_grinding: FineGrindingOutput
    stage03_baghouse: BaghouseDustOutput
    stage04_proportioning: ProportioningOutput
    stage05_kneading: KneadedPasteOutput
    stage06_forming: GreenAnodeFormingOutput
    stage07_cooling: GreenCoolingOutput
    stage08_baking: BakedAnodeOutput
    stage_risk_flags: Dict[str, List[str]]
    all_risk_flags: List[str]
    kpis: Dict[str, float]
    stage00_screening: Optional[ScreeningOutput] = None
    screening_supply: Dict[str, float] = field(default_factory=dict)
    baked_chemistry: Dict[str, float] = field(default_factory=dict)
    output_confidence: Dict[str, Dict[str, Any]] = field(default_factory=dict)


def _clip(v: float, lo: float, hi: float) -> float:
    return min(max(float(v), lo), hi)


def _freeze(x: Any) -> Any:
    if isinstance(x, (list, tuple)):
        return tuple(_freeze(v) for v in x)
    if isinstance(x, dict):
        return tuple(sorted((k, _freeze(v)) for k, v in x.items()))
    return x


def compute_screening_supply(scr: ScreeningOutput, recipe: RecipeWeightsInput) -> Dict[str, float]:
    """Supply (screen bins) vs demand (recipe virgin-coke streams); ball-mill feed is drawn from the fine bin c."""
    virgin = (
        recipe.wt_coarse_coke_pct + recipe.wt_medium_coke_pct + recipe.wt_fine_coke_pct + recipe.wt_mill_fines_pct
    )
    virgin = max(virgin, 1e-9)
    prod = scr.product_total_t
    dem_a = prod * recipe.wt_coarse_coke_pct / virgin
    dem_b = prod * recipe.wt_medium_coke_pct / virgin
    dem_c_fine = prod * recipe.wt_fine_coke_pct / virgin
    dem_mill = prod * recipe.wt_mill_fines_pct / virgin
    sup = scr.bin_mass_t
    return {
        "demand_a_t": round(dem_a, 4),
        "demand_b_t": round(dem_b, 4),
        "demand_c_fine_t": round(dem_c_fine, 4),
        "demand_mill_feed_t": round(dem_mill, 4),
        "surplus_a_t": round(sup["a"] - dem_a, 4),
        "surplus_b_t": round(sup["b"] - dem_b, 4),
        "surplus_c_t": round(sup["c"] - (dem_c_fine + dem_mill), 4),
        "mill_draw_from_c_pct": round(100.0 * dem_mill / max(sup["c"], 1e-9), 2),
    }


def compute_baked_anode_chemistry(
    cfg: FullChainConfig, out_04: ProportioningOutput, out_08: BakedAnodeOutput
) -> Dict[str, float]:
    """Element mass balance per 100 kg dry aggregate -> baked anode.

    Non-volatile species (ash, Na, Ca, V, Ni, Fe) are fully retained; pitch S is retained in
    proportion to the effective coking yield; butt F is retained by F_baking_retention_frac.
    """
    m_remelt = out_04.remelted_old_pitch_kg_per_100kg
    m_skel = 100.0 - m_remelt
    w = cfg.pitch.actual_new_pitch_paste_wt_pct
    m_new = 100.0 * w / (100.0 - w)
    m_pitch = m_new + m_remelt
    green_dry = m_skel + m_pitch
    baked = green_dry * (1.0 - out_08.dry_mass_loss_pct / 100.0)
    cv = out_08.effective_coking_value_pct / 100.0
    p = cfg.pitch

    def nonvol(x_skel: float, x_pitch: float) -> float:
        return (m_skel * x_skel + m_pitch * x_pitch) / baked

    return {
        "Ash_wt_pct": round(nonvol(out_04.Ash_blend_wt_pct, p.Ash_wt_pct), 4),
        "S_wt_pct": round((m_skel * out_04.S_blend_wt_pct + m_pitch * p.S_wt_pct * cv) / baked, 4),
        "Na_ppm": round(nonvol(out_04.Na_blend_ppm, p.Na_ppm), 1),
        "Ca_ppm": round(nonvol(out_04.Ca_blend_ppm, p.Ca_ppm), 1),
        "V_ppm": round(nonvol(out_04.V_blend_ppm, p.V_ppm), 1),
        "Ni_ppm": round(nonvol(out_04.Ni_blend_ppm, p.Ni_ppm), 1),
        "Fe_ppm": round(nonvol(out_04.Fe_blend_ppm, p.Fe_ppm), 1),
        "Si_ppm": round(nonvol(out_04.Si_blend_ppm, p.Si_ppm), 1),
        "F_ppm": round(m_skel * out_04.F_blend_ppm * cfg.F_baking_retention_frac / baked, 1),
        "basis_green_dry_kg": round(green_dry, 4),
        "basis_baked_kg": round(baked, 4),
    }


def run_full_chain(
    cfg: Optional[FullChainConfig] = None,
    stage_cache: Optional[Dict[Any, Any]] = None,
) -> FullChainResult:
    cfg = cfg or FullChainConfig()

    # Stage 01: Calcination or Purchased CPC
    if cfg.coke_source_mode == "green_coke_calcination":
        k01 = None
        if stage_cache is not None and cfg.calciner_op.T_flue_overrides is None:
            k01 = ("s01", astuple(cfg.green_coke), astuple(cfg.calciner_op), astuple(cfg.calciner_geom), astuple(cfg.calciner_solver))
        if k01 is not None and k01 in stage_cache:
            out_01 = stage_cache[k01]
        else:
            out_01 = simulate_calciner(cfg.green_coke, cfg.calciner_op, cfg.calciner_geom, cfg.calciner_solver)
            if k01 is not None:
                stage_cache[k01] = out_01
    else:
        out_01 = cfg.purchased_cpc.to_calcined_output()
        k01 = ("s01_cpc", astuple(cfg.purchased_cpc))

    # Stage 01b: Crushing & Screening (pure mass conservation)
    k_scr = ("s01b", _freeze(astuple(cfg.screening))) if stage_cache is not None else None
    if k_scr is not None and k_scr in stage_cache:
        out_scr = stage_cache[k_scr]
    else:
        out_scr = simulate_screening(cfg.screening)
        if k_scr is not None:
            stage_cache[k_scr] = out_scr

    # Stage 02: Fine Grinding (mill feed = fine bin c of the screen)
    k02 = ("s02", k01, k_scr, astuple(cfg.grinding_op), astuple(cfg.ball_mill), astuple(cfg.vrm), astuple(cfg.grinding_solver), cfg.grinding_bond_wi_kWh_t) if (stage_cache is not None and k01 is not None) else None
    if k02 is not None and k02 in stage_cache:
        out_02 = stage_cache[k02]
    else:
        uc = min(max(float(out_01.under_calcined_pct), 0.0), 95.0)
        op_puf = min(max(float(out_01.over_puffed_pct), 0.0), 95.0 - uc)
        feed_02 = CalcinedCokeFeedInput.from_calciner_output(
            out_01,
            under_calcined_pct=uc,
            over_puffed_pct=op_puf,
            feed_d50_um=_clip(out_scr.fine_bin_d50_um, 120.0, 1600.0),
            feed_rr_n=_clip(out_scr.fine_bin_rr_n, 0.5, 2.5),
            feed_fines_lt_75um_pct=_clip(out_scr.fine_bin_minus_75um_pct, 0.5, 80.0),
            bond_work_index_kWh_t=cfg.grinding_bond_wi_kWh_t,
        )
        out_02 = simulate_grinding(feed_02, cfg.grinding_op, cfg.ball_mill, cfg.vrm, cfg.grinding_solver)
        if k02 is not None:
            stage_cache[k02] = out_02

    # Stage 03: Baghouse Dust
    k03 = ("s03", k02, astuple(cfg.baghouse_streams), astuple(cfg.baghouse_dosing)) if (stage_cache is not None and k02 is not None) else None
    if k03 is not None and k03 in stage_cache:
        out_03 = stage_cache[k03]
    else:
        base_03 = UpstreamFinesBaseInput.from_upstream_outputs(out_01, out_02)
        out_03 = simulate_baghouse_dust(base_03, cfg.baghouse_streams, cfg.baghouse_dosing)
        if k03 is not None:
            stage_cache[k03] = out_03

    # Stage 04: 7-Stream Proportioning & 40-bin CPM Packing
    if cfg.baghouse_instant_pct is not None:
        tot_fines = cfg.recipe_weights.wt_mill_fines_pct + cfg.recipe_weights.wt_baghouse_dust_pct
        bh_w = min(tot_fines, max(0.0, float(cfg.baghouse_instant_pct)))
        mill_w = max(5.0, tot_fines - bh_w)
        recipe_04 = RecipeWeightsInput(
            wt_coarse_coke_pct=cfg.recipe_weights.wt_coarse_coke_pct,
            wt_medium_coke_pct=cfg.recipe_weights.wt_medium_coke_pct,
            wt_fine_coke_pct=cfg.recipe_weights.wt_fine_coke_pct,
            wt_mill_fines_pct=mill_w,
            wt_baghouse_dust_pct=bh_w,
            wt_green_scrap_pct=cfg.recipe_weights.wt_green_scrap_pct,
            wt_baked_scrap_pct=cfg.recipe_weights.wt_baked_scrap_pct,
        )
    else:
        recipe_04 = cfg.recipe_weights.with_baghouse_state(out_03, cfg.baghouse_state_mode)

    paste_target_04 = PasteTargetInput(
        K_cpm=cfg.paste_target.K_cpm,
        rho_pitch_g_cm3=cfg.pitch.rho_pitch_solid_g_cm3,
        setpoint_new_pitch_paste_wt_pct=cfg.pitch.actual_new_pitch_paste_wt_pct,
    )
    agg_04 = VirginAggregatesAndFinesInput.from_upstream_outputs(
        out_01,
        out_02,
        out_03,
        cfg.baghouse_state_mode,
        screen_psd_coarse_40=list(out_scr.psd_a_40),
        screen_psd_medium_40=list(out_scr.psd_b_40),
        screen_psd_fine_40=list(out_scr.psd_c_40),
        coarse_d_high_mm=cfg.screening.d1_mm,
        coarse_d_low_mm=cfg.screening.d2_mm,
        medium_d_high_mm=cfg.screening.d2_mm,
        medium_d_low_mm=cfg.screening.d3_mm,
        fine_d_high_mm=cfg.screening.d3_mm,
    )
    out_04 = simulate_proportioning(recipe_04, agg_04, cfg.scrap_props, paste_target_04)
    supply = compute_screening_supply(out_scr, recipe_04)

    # Stage 05: Preheating, Kneading & Paste Cooling
    up_05 = UpstreamRecipeStateInput.from_upstream_outputs(
        out_04,
        out_03,
        porosity_coke_pct=out_01.porosity_particle_pct,
        wt_mill_fines_pct=recipe_04.wt_mill_fines_pct,
        wt_baghouse_dust_pct=recipe_04.wt_baghouse_dust_pct,
    )
    out_05 = simulate_preheating_kneading(up_05, cfg.pitch, cfg.preheater, cfg.kneader_cooler)

    # Stage 06: Vibro-Compaction Forming
    up_06 = UpstreamPasteStateInput.from_upstream_outputs(
        out_05,
        out_04,
        actual_new_pitch_paste_wt_pct=cfg.pitch.actual_new_pitch_paste_wt_pct,
        rho_pitch_solid_g_cm3=cfg.pitch.rho_pitch_solid_g_cm3,
        rho_true_avg_g_cm3=out_01.rho_true_mean_g_cm3,
    )
    out_06 = simulate_vibro_forming(up_06, cfg.mold_geom, cfg.vibro_op)

    # Stage 07: Green Block Cooling & Yard Equalization
    up_07 = UpstreamGreenBlockInput.from_upstream_outputs(
        out_06,
        out_04,
        out_05,
        length_mm=cfg.mold_geom.length_mm,
        width_mm=cfg.mold_geom.width_mm,
        height_mm=cfg.mold_geom.target_height_mm,
    )
    out_07 = simulate_green_cooling(up_07, cfg.green_cooling)

    # Stage 08: Ring Furnace Baking
    # Instantaneous matrix Na interpolated at actual baghouse weight
    f_tot_fines = max(recipe_04.wt_mill_fines_pct + recipe_04.wt_baghouse_dust_pct, 1e-6)
    eta_bh = min(max(recipe_04.wt_baghouse_dust_pct / f_tot_fines, 0.0), 1.0)
    na_matrix_inst = (1.0 - eta_bh) * out_01.Na_out_ppm + eta_bh * out_03.Na_dust_ppm

    up_08 = UpstreamGreenAnodeFullState.from_full_chain(
        calc_out=out_01,
        grind_out=out_02,
        bh_out=out_03,
        prop_out=out_04,
        knead_out=out_05,
        form_out=out_06,
        cool_out=out_07,
        new_pitch_paste_wt_pct=cfg.pitch.actual_new_pitch_paste_wt_pct,
        coking_value_lab_pct=cfg.pitch.coking_value_wt_pct,
        Na_matrix_ppm=na_matrix_inst,
        anode_thickness_mm=min(cfg.mold_geom.width_mm, cfg.mold_geom.target_height_mm),
        anode_length_mm=cfg.mold_geom.length_mm,
        anode_width_mm=max(cfg.mold_geom.width_mm, cfg.mold_geom.target_height_mm),
    )
    out_08 = simulate_anode_baking(up_08, cfg.baking_op)
    chem = compute_baked_anode_chemistry(cfg, out_04, out_08)

    scr_flags = list(out_scr.risk_flags)
    tol = 0.01 * out_scr.product_total_t
    for key, code in (("surplus_a_t", "COARSE"), ("surplus_b_t", "MEDIUM"), ("surplus_c_t", "FINE")):
        if supply[key] < -tol:
            scr_flags.append(f"SCREEN_SUPPLY_DEFICIT_{code}")

    stage_flags = {
        "stage01_calciner": list(out_01.risk_flags),
        "stage01b_screening": scr_flags,
        "stage02_grinding": list(out_02.risk_flags),
        "stage03_baghouse": list(out_03.risk_flags),
        "stage04_proportioning": list(out_04.risk_flags),
        "stage05_kneading": list(out_05.risk_flags),
        "stage06_forming": list(out_06.risk_flags),
        "stage07_cooling": list(out_07.risk_flags),
        "stage08_baking": list(out_08.risk_flags),
    }
    all_flags = [f"{k}:{flag}" for k, flags in stage_flags.items() for flag in flags]

    kpis = {
        "cpc_rho_true_g_cm3": out_01.rho_true_mean_g_cm3,
        "cpc_under_calcined_pct": out_01.under_calcined_pct,
        "grinding_minus_75um_pct": out_02.minus_75um_pct,
        "grinding_blaine_ssa_cm2_g": out_02.blaine_ssa_cm2_g,
        "optimal_new_pitch_wt_pct": out_04.optimal_new_pitch_paste_wt_pct,
        "pitch_excess_wt_pct": out_04.pitch_excess_wt_pct,
        "pore_infiltration_pct": out_05.pore_infiltration_efficiency_pct,
        "gabd_g_cm3": out_07.gabd_effective_dry_g_cm3 if out_07.gabd_effective_dry_g_cm3 > 0 else out_06.green_bulk_density_avg_g_cm3,
        "green_total_porosity_pct": out_06.green_total_porosity_pct,
        "green_interparticle_porosity_pct": out_06.green_interparticle_porosity_pct,
        "lamination_stress_ratio": out_06.lamination_stress_ratio,
        "moisture_into_baking_wt_pct": out_07.moisture_into_baking_wt_pct,
        "babd_g_cm3": out_08.babd_g_cm3,
        "baked_real_density_g_cm3": out_08.baked_real_density_g_cm3,
        "baked_total_porosity_pct": out_08.baked_total_porosity_pct,
        "air_permeability_nPm": out_08.air_permeability_nPm,
        "electrical_resistivity_uOhm_m": out_08.electrical_resistivity_uOhm_m,
        "compressive_strength_MPa": out_08.compressive_strength_MPa,
        "flexural_strength_MPa": out_08.flexural_strength_MPa,
        "co2_reactivity_residue_pct": out_08.co2_reactivity_residue_pct,
        "co2_dusting_pct": out_08.co2_dusting_pct,
        "air_reactivity_residue_pct": out_08.air_reactivity_residue_pct,
        "baking_crack_damage_index": out_08.baking_crack_damage_index,
        "natural_gas_Nm3_per_t": out_08.natural_gas_Nm3_per_t,
        "net_carbon_kg_t_Al": out_08.net_carbon_kg_t_Al,
        "screen_circulating_load_pct": out_scr.circulating_load_pct,
        "screen_eff_coarse_pct": out_scr.screening_efficiency_pct["coarse"],
        "screen_eff_medium_pct": out_scr.screening_efficiency_pct["medium"],
        "screen_eff_fine_pct": out_scr.screening_efficiency_pct["fine"],
        "baked_ash_wt_pct": chem["Ash_wt_pct"],
        "baked_S_wt_pct": chem["S_wt_pct"],
        "baked_Na_ppm": chem["Na_ppm"],
        "baked_Si_ppm": chem["Si_ppm"],
        "baked_F_ppm": chem["F_ppm"],
        "cte_20_300C_1e6_K": out_08.cte_20_300C_1e6_K,
        "thermal_conductivity_W_mK": out_08.thermal_conductivity_W_mK,
        "elastic_modulus_GPa": out_08.elastic_modulus_GPa,
        "thermal_shock_R_W_m": out_08.thermal_shock_R_W_m,
        "baked_Lc_nm": out_08.baked_Lc_nm,
    }

    res_obj = FullChainResult(
        coke_source_mode=cfg.coke_source_mode,
        stage01_calciner=out_01,
        stage02_grinding=out_02,
        stage03_baghouse=out_03,
        stage04_proportioning=out_04,
        stage05_kneading=out_05,
        stage06_forming=out_06,
        stage07_cooling=out_07,
        stage08_baking=out_08,
        stage_risk_flags=stage_flags,
        all_risk_flags=all_flags,
        kpis=kpis,
        stage00_screening=out_scr,
        screening_supply=supply,
        baked_chemistry=chem,
    )
    res_obj.output_confidence = compute_output_confidence_intervals(cfg, res_obj)
    return res_obj
