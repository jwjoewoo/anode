from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import math
from typing import List, Literal, Optional
import numpy as np
from scipy.special import ndtri

from .chain_runner import FullChainConfig


@dataclass
class ParameterUncertainty:
    param_path: str
    dist_type: Literal["normal", "lognormal", "uniform", "triangular"] = "normal"
    mean: float = 0.0
    std: float = 0.0
    min_val: float = -1e9
    max_val: float = 1e9
    label: str = ""


@dataclass
class CorrelationPair:
    path_a: str
    path_b: str
    rho: float


def get_by_dotpath(obj: object, path: str):
    cur = obj
    for part in path.split("."):
        cur = getattr(cur, part)
    return cur


def set_by_dotpath(obj: object, path: str, value: object) -> None:
    parts = path.split(".")
    cur = obj
    for part in parts[:-1]:
        cur = getattr(cur, part)
    setattr(cur, parts[-1], value)


def default_industrial_uncertainties() -> List[ParameterUncertainty]:
    return [
        ParameterUncertainty("green_coke.moisture_wt_pct", "normal", 6.5, 0.9, 2.0, 14.0, "生焦水分波动"),
        ParameterUncertainty("green_coke.S_db_wt_pct", "normal", 2.2, 0.25, 0.8, 5.5, "生焦硫分波动"),
        ParameterUncertainty("green_coke.V_ppm", "normal", 280.0, 45.0, 50.0, 900.0, "生焦钒含量波动"),
        ParameterUncertainty("green_coke.fines_lt_1mm_pct", "normal", 7.0, 2.2, 1.0, 25.0, "生焦粉焦率波动"),
        ParameterUncertainty("grinding_op.M_feed_t_h", "normal", 6.5, 0.40, 3.5, 12.0, "磨机给料量波动"),
        ParameterUncertainty("scrap_props.Na_butt_ppm", "lognormal", 750.0, 180.0, 250.0, 1800.0, "残极表面钠波动"),
        ParameterUncertainty("pitch.softening_point_C", "normal", 110.0, 1.8, 98.0, 125.0, "沥青软化点波动"),
        ParameterUncertainty("pitch.QI_wt_pct", "normal", 8.5, 1.0, 3.0, 16.0, "沥青QI波动"),
        ParameterUncertainty("preheater.tau_preheat_min", "normal", 12.0, 1.6, 3.0, 25.0, "预热停留波动"),
        ParameterUncertainty("dynamic_baghouse_flushing", "uniform", 0.5, 0.2887, 0.0, 1.0, "收尘仓动态冲仓波动"),
        ParameterUncertainty("pit_layer_stratification", "uniform", 0.5, 0.2887, 0.0, 1.0, "焙烧料箱上下层位差异"),
    ]


def default_industrial_correlations() -> List[CorrelationPair]:
    return [
        CorrelationPair("green_coke.S_db_wt_pct", "green_coke.V_ppm", 0.72),
    ]


def _uniform_to_dist(u: np.ndarray, unc: ParameterUncertainty) -> np.ndarray:
    u_c = np.clip(u, 1e-6, 1.0 - 1e-6)
    if unc.dist_type == "uniform":
        val = unc.min_val + u_c * (unc.max_val - unc.min_val)
    elif unc.dist_type == "triangular":
        a, b, c = unc.min_val, unc.max_val, min(max(unc.mean, unc.min_val), unc.max_val)
        fc = (c - a) / max(b - a, 1e-9)
        val = np.where(
            u_c < fc,
            a + np.sqrt(u_c * (b - a) * (c - a)),
            b - np.sqrt((1.0 - u_c) * (b - a) * (b - c)),
        )
    elif unc.dist_type == "lognormal":
        mu_v = max(unc.mean, 1e-6)
        var_rel = (unc.std / mu_v) ** 2
        sigma_ln = math.sqrt(math.log(1.0 + var_rel))
        mu_ln = math.log(mu_v) - 0.5 * sigma_ln * sigma_ln
        val = np.exp(mu_ln + sigma_ln * ndtri(u_c))
    else:
        val = unc.mean + unc.std * ndtri(u_c)
    return np.clip(val, unc.min_val, unc.max_val)


def _norm_cdf(z: np.ndarray) -> np.ndarray:
    return np.array([0.5 * (1.0 + math.erf(float(x) / math.sqrt(2.0))) for x in z], dtype=float)


def sample_lhs_configs(
    base_cfg: FullChainConfig,
    uncertainties: List[ParameterUncertainty],
    correlations: Optional[List[CorrelationPair]],
    n_samples: int,
    seed: int = 42,
    baghouse_envelope: Optional[tuple] = None,
) -> List[FullChainConfig]:
    """Generate correlated Latin Hypercube Sampled FullChainConfig instances."""
    rng = np.random.default_rng(seed)
    K = len(uncertainties)
    if K == 0:
        return [deepcopy(base_cfg) for _ in range(n_samples)]

    # Stratified LHS in [0, 1]
    u_indep = np.empty((n_samples, K), dtype=float)
    for j in range(K):
        perm = rng.permutation(n_samples)
        u_indep[:, j] = (perm + rng.random(n_samples)) / n_samples

    # Apply Gaussian copula correlation if specified
    if correlations:
        idx_map = {u.param_path: idx for idx, u in enumerate(uncertainties)}
        corr_mat = np.eye(K, dtype=float)
        for pair in correlations:
            if pair.path_a in idx_map and pair.path_b in idx_map:
                ia, ib = idx_map[pair.path_a], idx_map[pair.path_b]
                rho = min(max(pair.rho, -0.95), 0.95)
                corr_mat[ia, ib] = rho
                corr_mat[ib, ia] = rho
        eigvals, eigvecs = np.linalg.eigh(corr_mat)
        eigvals = np.maximum(eigvals, 1e-6)
        corr_psd = np.einsum("ij,j,kj->ik", eigvecs, eigvals, eigvecs)
        d_inv = 1.0 / np.sqrt(np.diag(corr_psd))
        corr_psd = corr_psd * d_inv[:, None] * d_inv[None, :]
        L = np.linalg.cholesky(corr_psd)
        z_indep = ndtri(np.clip(u_indep, 1e-6, 1.0 - 1e-6))
        z_corr = np.einsum("ni,ji->nj", z_indep, L)
        u_mat = np.column_stack([_norm_cdf(z_corr[:, j]) for j in range(K)])
    else:
        u_mat = u_indep

    samples_mat = np.column_stack([_uniform_to_dist(u_mat[:, j], uncertainties[j]) for j in range(K)])

    configs: List[FullChainConfig] = []
    for i in range(n_samples):
        c = deepcopy(base_cfg)
        for j, unc in enumerate(uncertainties):
            v = float(samples_mat[i, j])
            if unc.param_path == "dynamic_baghouse_flushing":
                if baghouse_envelope is not None:
                    r_min, r_nom, r_max = baghouse_envelope
                    # Triangular mapping across [r_min, r_nom, r_max]
                    fc = (r_nom - r_min) / max(r_max - r_min, 1e-6)
                    if v < fc:
                        r_inst = r_min + math.sqrt(v * (r_max - r_min) * (r_nom - r_min))
                    else:
                        r_inst = r_max - math.sqrt((1.0 - v) * (r_max - r_min) * (r_max - r_nom))
                    c.baghouse_instant_pct = round(r_inst, 3)
            elif unc.param_path == "pit_layer_stratification":
                if v < 0.25:
                    c.baking_op.pit_layer_position = "top"
                elif v < 0.75:
                    c.baking_op.pit_layer_position = "middle"
                else:
                    c.baking_op.pit_layer_position = "bottom"
            else:
                if unc.param_path.startswith("green_coke.") and c.coke_source_mode != "green_coke_calcination":
                    continue
                set_by_dotpath(c, unc.param_path, v)
        configs.append(c)

    return configs
