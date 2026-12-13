from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import math
from typing import Dict, List, Literal, Optional
import numpy as np

from shaft_calciner_model import SolverConfig

from .chain_runner import FullChainConfig, FullChainResult, run_full_chain
from .distributions import (
    CorrelationPair,
    ParameterUncertainty,
    default_industrial_correlations,
    default_industrial_uncertainties,
    get_by_dotpath,
    sample_lhs_configs,
    set_by_dotpath,
)


@dataclass
class YS285SpecLimit:
    key: str
    name: str
    unit: str
    min_val: Optional[float] = None
    max_val: Optional[float] = None


YS_285_BATCH_SPECS: List[YS285SpecLimit] = [
    YS285SpecLimit("babd_g_cm3", "焙烧体积密度 (BABD)", "g/cm³", min_val=1.53),
    YS285SpecLimit("electrical_resistivity_uOhm_m", "比电阻", "μΩ·m", max_val=60.0),
    YS285SpecLimit("compressive_strength_MPa", "抗压强度", "MPa", min_val=35.0),
    YS285SpecLimit("co2_reactivity_residue_pct", "CO₂反应性残余率", "%", min_val=83.0),
    YS285SpecLimit("air_reactivity_residue_pct", "空气反应性残余率", "%", min_val=75.0),
    YS285SpecLimit("air_permeability_nPm", "透气度", "nPm", max_val=2.2),
    YS285SpecLimit("baking_crack_damage_index", "焙烧裂纹损伤指数", "-", max_val=0.9999),
    YS285SpecLimit("lamination_stress_ratio", "成型层裂应力比", "-", max_val=0.9999),
]


@dataclass
class QCSamplingConfig:
    sample_size_n: int = 12
    max_allowable_defects_c: int = 0
    lab_measurement_std: Dict[str, float] = field(
        default_factory=lambda: {
            "babd_g_cm3": 0.004,
            "electrical_resistivity_uOhm_m": 0.9,
            "compressive_strength_MPa": 1.4,
            "co2_reactivity_residue_pct": 0.7,
            "air_reactivity_residue_pct": 0.9,
            "air_permeability_nPm": 0.08,
        }
    )
    n_inspection_trials: int = 500
    seed: int = 42


@dataclass
class PopulationMetricStats:
    key: str
    name: str
    unit: str
    nominal: float
    mean: float
    std: float
    cv_pct: float
    min: float
    p05: float
    p25: float
    p50: float
    p75: float
    p95: float
    max: float
    jensen_shift: float
    spec_pass_rate_pct: float
    cpk: Optional[float]
    hist_edges: List[float]
    hist_counts: List[int]


@dataclass
class QCSamplingReport:
    sample_size_n: int
    max_allowable_defects_c: int
    sample_means: Dict[str, float]
    sample_stds: Dict[str, float]
    ci95_low: Dict[str, float]
    ci95_high: Dict[str, float]
    representative_lot_accepted: bool
    lot_acceptance_prob_pct: float
    false_pass_risk_pct: float


@dataclass
class BatchSimulationReport:
    mode: str
    n_blocks: int
    nominal_result: FullChainResult
    metric_stats: Dict[str, PopulationMetricStats]
    batch_qualified_yield_pct: float
    defect_breakdown_pct: Dict[str, float]
    variance_drivers: List[Dict[str, object]]
    qc_sampling: Optional[QCSamplingReport]


def _check_spec_array(arr: np.ndarray, spec: YS285SpecLimit) -> np.ndarray:
    ok = np.ones(len(arr), dtype=bool)
    if spec.min_val is not None:
        ok &= arr >= spec.min_val
    if spec.max_val is not None:
        ok &= arr <= spec.max_val
    return ok


def _compute_cpk(mean: float, std: float, spec: YS285SpecLimit) -> Optional[float]:
    if std <= 1e-9:
        return None
    cands = []
    if spec.min_val is not None:
        cands.append((mean - spec.min_val) / (3.0 * std))
    if spec.max_val is not None:
        cands.append((spec.max_val - mean) / (3.0 * std))
    return round(min(cands), 3) if cands else None


def _freeze_separator(cfg: FullChainConfig, nominal_res: FullChainResult, base_feed_t_h: float = 6.5) -> None:
    """Apply intra-batch classifier control mode:
    - Ball mill: large holdup + manual/open-loop separator rpm -> fineness drifts with feed rate & HGI.
    - VRM (立磨): small table holdup + VFD dynamic rotor-cage closed-loop trim -> compensates ~70% of feed drift,
      yielding tighter fineness and density uniformity across the batch.
    """
    nom_rpm = float(nominal_res.stage02_grinding.N_sep_rpm_used)
    cfg.grinding_op.auto_tune_separator_rpm = False
    if cfg.grinding_op.mill_type == "vertical_roller_mill":
        feed_ratio = max(cfg.grinding_op.M_feed_t_h, 0.5) / max(base_feed_t_h, 0.5)
        rpm_trim = nom_rpm * (feed_ratio ** 1.55)
        cfg.grinding_op.N_sep_rpm = min(max(rpm_trim, 100.0), 1400.0)
    else:
        cfg.grinding_op.N_sep_rpm = nom_rpm


def _run_sigma_point(
    base_cfg: FullChainConfig,
    nominal_res: FullChainResult,
    uncertainties: List[ParameterUncertainty],
) -> BatchSimulationReport:
    bh_out = nominal_res.stage03_baghouse
    r_min = bh_out.blend_arching_trough.r_recipe_pct
    r_nom = bh_out.blend_nominal.r_recipe_pct
    r_max = bh_out.blend_flushing_spike.r_recipe_pct

    # Filter active uncertainties
    active_uncs = []
    for u in uncertainties:
        if u.param_path.startswith("green_coke.") and base_cfg.coke_source_mode != "green_coke_calcination":
            continue
        active_uncs.append(u)

    K = max(len(active_uncs), 1)
    h = math.sqrt(max(float(K), 3.0))
    w_0 = 1.0 - (K / (h * h))
    w_i = 1.0 / (2.0 * h * h)

    pts_res: List[FullChainResult] = [nominal_res]
    pts_weights: List[float] = [w_0]
    drivers: List[Dict[str, object]] = []
    stage_cache: Dict[object, object] = {}
    fast_solver = SolverConfig(Nx=17, Nz_heat=120, Nz_cool=50)

    for u in active_uncs:
        pair_res = []
        for sign in (-1.0, 1.0):
            c = deepcopy(base_cfg)
            c.calciner_solver = fast_solver
            if u.param_path == "dynamic_baghouse_flushing":
                c.baghouse_instant_pct = r_min if sign < 0 else r_max
            elif u.param_path == "pit_layer_stratification":
                c.baking_op.pit_layer_position = "top" if sign < 0 else "bottom"
            else:
                cur_val = float(get_by_dotpath(base_cfg, u.param_path))
                cand_val = min(max(cur_val + sign * h * u.std, u.min_val), u.max_val)
                set_by_dotpath(c, u.param_path, cand_val)
            _freeze_separator(c, nominal_res, base_cfg.grinding_op.M_feed_t_h)
            r = run_full_chain(c, stage_cache=stage_cache)
            pts_res.append(r)
            pts_weights.append(w_i)
            pair_res.append(r)

        d_babd = 0.5 * abs(pair_res[1].kpis["babd_g_cm3"] - pair_res[0].kpis["babd_g_cm3"])
        d_res = 0.5 * abs(pair_res[1].kpis["electrical_resistivity_uOhm_m"] - pair_res[0].kpis["electrical_resistivity_uOhm_m"])
        d_net_c = 0.5 * abs(pair_res[1].kpis["net_carbon_kg_t_Al"] - pair_res[0].kpis["net_carbon_kg_t_Al"])
        drivers.append({
            "param_path": u.param_path,
            "label": u.label or u.param_path,
            "delta_babd": round(d_babd, 4),
            "delta_resistivity": round(d_res, 2),
            "delta_net_carbon": round(d_net_c, 2),
            "var_score": d_net_c * d_net_c + (d_res * 0.5) ** 2,
        })

    tot_var = max(sum(d["var_score"] for d in drivers), 1e-12)
    for d in drivers:
        d["variance_share_pct"] = round(100.0 * d["var_score"] / tot_var, 1)
    drivers.sort(key=lambda x: x["variance_share_pct"], reverse=True)

    weights = np.array(pts_weights, dtype=float)
    weights /= np.sum(weights)

    metric_stats: Dict[str, PopulationMetricStats] = {}
    for spec in YS_285_BATCH_SPECS + [YS285SpecLimit("net_carbon_kg_t_Al", "估算吨铝净耗", "kg-C/t-Al", max_val=410.0)]:
        vals = np.array([r.kpis[spec.key] for r in pts_res], dtype=float)
        nom = float(nominal_res.kpis[spec.key])
        mean = float(np.sum(weights * vals))
        std = float(np.sqrt(np.sum(weights * ((vals - mean) ** 2))))
        pass_pct = 100.0 * float(np.sum(weights[_check_spec_array(vals, spec)]))
        metric_stats[spec.key] = PopulationMetricStats(
            key=spec.key,
            name=spec.name,
            unit=spec.unit,
            nominal=round(nom, 4),
            mean=round(mean, 4),
            std=round(std, 4),
            cv_pct=round(100.0 * std / max(abs(mean), 1e-9), 2),
            min=round(float(np.min(vals)), 4),
            p05=round(float(np.min(vals)), 4),
            p25=round(mean - 0.67 * std, 4),
            p50=round(mean, 4),
            p75=round(mean + 0.67 * std, 4),
            p95=round(float(np.max(vals)), 4),
            max=round(float(np.max(vals)), 4),
            jensen_shift=round(mean - nom, 4),
            spec_pass_rate_pct=round(pass_pct, 1),
            cpk=_compute_cpk(mean, std, spec),
            hist_edges=[],
            hist_counts=[],
        )

    return BatchSimulationReport(
        mode="sigma_point",
        n_blocks=len(pts_res),
        nominal_result=nominal_res,
        metric_stats=metric_stats,
        batch_qualified_yield_pct=100.0 if not nominal_res.all_risk_flags else 85.0,
        defect_breakdown_pct={},
        variance_drivers=drivers,
        qc_sampling=None,
    )


def simulate_batch_statistics(
    base_cfg: Optional[FullChainConfig] = None,
    uncertainties: Optional[List[ParameterUncertainty]] = None,
    correlations: Optional[List[CorrelationPair]] = None,
    mode: Literal["sigma_point", "lhs_monte_carlo"] = "lhs_monte_carlo",
    n_blocks: int = 240,
    qc_config: Optional[QCSamplingConfig] = None,
    seed: int = 42,
) -> BatchSimulationReport:
    base_cfg = base_cfg or FullChainConfig()
    uncertainties = uncertainties if uncertainties is not None else default_industrial_uncertainties()
    correlations = correlations if correlations is not None else default_industrial_correlations()
    qc_config = qc_config or QCSamplingConfig()

    nominal_res = run_full_chain(base_cfg)

    if mode == "sigma_point":
        return _run_sigma_point(base_cfg, nominal_res, uncertainties)

    bh_out = nominal_res.stage03_baghouse
    bh_env = (
        bh_out.blend_arching_trough.r_recipe_pct,
        bh_out.blend_nominal.r_recipe_pct,
        bh_out.blend_flushing_spike.r_recipe_pct,
    )
    configs = sample_lhs_configs(base_cfg, uncertainties, correlations, n_blocks, seed=seed, baghouse_envelope=bh_env)
    fast_solver = SolverConfig(Nx=17, Nz_heat=120, Nz_cool=50)
    for c in configs:
        c.calciner_solver = fast_solver
        _freeze_separator(c, nominal_res, base_cfg.grinding_op.M_feed_t_h)
    stage_cache: Dict[object, object] = {}
    results = [run_full_chain(c, stage_cache=stage_cache) for c in configs]

    all_specs = YS_285_BATCH_SPECS + [
        YS285SpecLimit("net_carbon_kg_t_Al", "估算吨铝净耗", "kg-C/t-Al", max_val=410.0),
        YS285SpecLimit("gabd_g_cm3", "生坯体积密度 (GABD)", "g/cm³", min_val=1.57),
    ]

    metric_stats: Dict[str, PopulationMetricStats] = {}
    defect_breakdown: Dict[str, float] = {}
    block_pass_mask = np.ones(n_blocks, dtype=bool)
    spec_map = {s.key: s for s in all_specs}

    for spec in all_specs:
        vals = np.array([r.kpis[spec.key] for r in results], dtype=float)
        nom = float(nominal_res.kpis[spec.key])
        mean = float(np.mean(vals))
        std = float(np.std(vals, ddof=1)) if n_blocks > 1 else 0.0
        ok_arr = _check_spec_array(vals, spec)
        pass_rate = 100.0 * float(np.mean(ok_arr))

        if spec in YS_285_BATCH_SPECS:
            block_pass_mask &= ok_arr
            defect_breakdown[spec.key] = round(100.0 - pass_rate, 2)

        counts, edges = np.histogram(vals, bins=16)
        p05, p25, p50, p75, p95 = np.percentile(vals, [5, 25, 50, 75, 95])

        metric_stats[spec.key] = PopulationMetricStats(
            key=spec.key,
            name=spec.name,
            unit=spec.unit,
            nominal=round(nom, 4),
            mean=round(mean, 4),
            std=round(std, 4),
            cv_pct=round(100.0 * std / max(abs(mean), 1e-9), 2),
            min=round(float(np.min(vals)), 4),
            p05=round(float(p05), 4),
            p25=round(float(p25), 4),
            p50=round(float(p50), 4),
            p75=round(float(p75), 4),
            p95=round(float(p95), 4),
            max=round(float(np.max(vals)), 4),
            jensen_shift=round(mean - nom, 4),
            spec_pass_rate_pct=round(pass_rate, 2),
            cpk=_compute_cpk(mean, std, spec),
            hist_edges=[round(float(e), 4) for e in edges],
            hist_counts=[int(c) for c in counts],
        )

    batch_yield_pct = 100.0 * float(np.mean(block_pass_mask))

    # Virtual QC Core-Drilling Sampling Simulator
    rng = np.random.default_rng(qc_config.seed)
    n_s = min(qc_config.sample_size_n, n_blocks)
    lab_keys = [s.key for s in YS_285_BATCH_SPECS]
    pop_matrix = {k: np.array([r.kpis[k] for r in results], dtype=float) for k in lab_keys}

    # Check lot acceptance across n_inspection_trials random draws of size n_s
    accepted_count = 0
    rep_sample_means: Dict[str, float] = {}
    rep_sample_stds: Dict[str, float] = {}
    ci_lo: Dict[str, float] = {}
    ci_hi: Dict[str, float] = {}
    rep_accepted = True

    for trial in range(qc_config.n_inspection_trials):
        idx = rng.choice(n_blocks, size=n_s, replace=(n_s > n_blocks))
        defective_cores = np.zeros(n_s, dtype=bool)
        for k in lab_keys:
            noise_std = qc_config.lab_measurement_std.get(k, 0.0)
            meas = pop_matrix[k][idx] + (rng.normal(0.0, noise_std, size=n_s) if noise_std > 0 else 0.0)
            ok_meas = _check_spec_array(meas, spec_map[k])
            defective_cores |= ~ok_meas

            if trial == 0:
                m_val = float(np.mean(meas))
                s_val = float(np.std(meas, ddof=1)) if n_s > 1 else 0.0
                se = 1.96 * s_val / math.sqrt(max(n_s, 1))
                rep_sample_means[k] = round(m_val, 4)
                rep_sample_stds[k] = round(s_val, 4)
                ci_lo[k] = round(m_val - se, 4)
                ci_hi[k] = round(m_val + se, 4)

        n_def = int(np.sum(defective_cores))
        trial_ok = n_def <= qc_config.max_allowable_defects_c
        if trial == 0:
            rep_accepted = trial_ok
        if trial_ok:
            accepted_count += 1

    lot_accept_prob = 100.0 * accepted_count / max(qc_config.n_inspection_trials, 1)
    true_defect_rate = 100.0 - batch_yield_pct
    false_pass_risk = lot_accept_prob if true_defect_rate > 5.0 else 0.0

    qc_report = QCSamplingReport(
        sample_size_n=n_s,
        max_allowable_defects_c=qc_config.max_allowable_defects_c,
        sample_means=rep_sample_means,
        sample_stds=rep_sample_stds,
        ci95_low=ci_lo,
        ci95_high=ci_hi,
        representative_lot_accepted=rep_accepted,
        lot_acceptance_prob_pct=round(lot_accept_prob, 2),
        false_pass_risk_pct=round(false_pass_risk, 2),
    )

    return BatchSimulationReport(
        mode="lhs_monte_carlo",
        n_blocks=n_blocks,
        nominal_result=nominal_res,
        metric_stats=metric_stats,
        batch_qualified_yield_pct=round(batch_yield_pct, 2),
        defect_breakdown_pct=defect_breakdown,
        variance_drivers=[],
        qc_sampling=qc_report,
    )
