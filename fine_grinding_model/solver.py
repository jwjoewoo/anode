from __future__ import annotations

from typing import Dict, Optional
import numpy as np

from .breakage import build_breakage_matrix, clip_val, compute_mill_mechanics
from .classifier import compute_tromp_curve
from .grid_and_psd import build_feed_psd, build_log_grid, passing_fraction
from .postprocess import build_grinding_output
from .schemas import (
    BallMillConfig,
    CalcinedCokeFeedInput,
    CircuitOperatingInput,
    FineGrindingOutput,
    GrindingSolverConfig,
    VerticalRollerMillConfig,
)


def _solve_circuit_for_rpm(
    feed: CalcinedCokeFeedInput,
    op: CircuitOperatingInput,
    ball_cfg: BallMillConfig,
    vrm_cfg: VerticalRollerMillConfig,
    solver_cfg: GrindingSolverConfig,
    e: np.ndarray,
    d: np.ndarray,
    f_feed: np.ndarray,
    Q_air_s: float,
    N_sep_rpm: float,
) -> Dict[str, object]:
    M = len(d)
    eye_M = np.eye(M, dtype=float)
    M_feed_s = op.M_feed_t_h * 1000.0 / 3600.0

    eta1 = clip_val(feed.under_calcined_pct / 100.0, 0.0, 0.95)
    eta2 = clip_val(feed.over_puffed_pct / 100.0, 0.0, 0.95 - eta1)
    eta0 = max(0.0, 1.0 - eta1 - eta2)
    etas = (eta0, eta1, eta2)
    mus = (1.00, 0.64, 1.72)
    d_puffs = (0.0, -0.25, 0.85 if op.mill_type == "ball_mill" else 0.75)

    # Prebuild static breakage matrices for VRM (or cache by beta_p for ball mill)
    bij_cache: Dict[float, np.ndarray] = {}
    M_tot_in = 2.2 * M_feed_s
    f75_in = 0.25
    mech = None
    d50_sep = 150.0
    m_prod_all = np.zeros((3, M), dtype=float)

    for _ in range(solver_cfg.max_outer_iters):
        mech = compute_mill_mechanics(
            op.mill_type, feed, ball_cfg, vrm_cfg, M_tot_in, f75_in, Q_air_s, d
        )
        S_base: np.ndarray = mech["S_base"]
        tau_k = float(mech["tau_pass"]) / int(mech["n_tanks"])
        n_tanks = int(mech["n_tanks"])
        d_wear = float(mech["delta_wear"])

        c, d50_sep = compute_tromp_curve(
            op.mill_type, d, Q_air_s, op.T_air_C, N_sep_rpm, M_tot_in, feed.moisture_feed_wt_pct
        )

        m_in_all = np.zeros((3, M), dtype=float)
        m_prod_all.fill(0.0)

        for p in range(3):
            if etas[p] <= 0.0:
                continue
            beta_p = round(d_puffs[p] + d_wear, 5)
            bij = bij_cache.get(beta_p)
            if bij is None:
                bij = build_breakage_matrix(e, d, op.mill_type, beta_p)
                bij_cache[beta_p] = bij
            Sp = mus[p] * S_base

            # Exact lower-triangular multi-CSTR transfer matrix G = (A_1^-1)^N_tanks
            A_1 = np.diag(1.0 + tau_k * Sp) - tau_k * (bij * Sp[None, :])
            G_1 = np.linalg.solve(A_1, eye_M)
            G = G_1
            for _ in range(n_tanks - 1):
                G = np.einsum("ik,kj->ij", G_1, G)

            m_fresh_p = M_feed_s * etas[p] * f_feed
            m_in_p = np.linalg.solve(eye_M - c[:, None] * G, m_fresh_p)
            m_out_p = np.einsum("ij,j->i", G, m_in_p)

            m_in_all[p] = m_in_p
            m_prod_all[p] = (1.0 - c) * m_out_p

        m_in_tot = np.sum(m_in_all, axis=0)
        M_new = float(np.sum(m_in_tot))
        f75_new = passing_fraction(m_in_tot / max(M_new, 1e-12), e, 75.0)
        err = abs(M_new - M_tot_in) / M_feed_s + abs(f75_new - f75_in)
        alpha = solver_cfg.relax_alpha
        M_tot_in = alpha * M_new + (1.0 - alpha) * M_tot_in
        f75_in = alpha * f75_new + (1.0 - alpha) * f75_in
        if err < solver_cfg.outer_tol:
            break

    w_prod = np.sum(m_prod_all, axis=0) / max(M_feed_s, 1e-12)
    p75_pct = 100.0 * passing_fraction(w_prod, e, 75.0)
    return {
        "p75_pct": p75_pct,
        "m_prod_all": m_prod_all,
        "M_feed_s": M_feed_s,
        "M_tot_in": M_tot_in,
        "mech": mech,
        "d50_sep": d50_sep,
        "f_feed": f_feed,
    }


def simulate_grinding(
    feed: Optional[CalcinedCokeFeedInput] = None,
    op: Optional[CircuitOperatingInput] = None,
    ball_cfg: Optional[BallMillConfig] = None,
    vrm_cfg: Optional[VerticalRollerMillConfig] = None,
    solver_cfg: Optional[GrindingSolverConfig] = None,
) -> FineGrindingOutput:
    """Solve closed-circuit 3-population PBM for ball mill or vertical roller mill."""
    feed = feed or CalcinedCokeFeedInput()
    op = op or CircuitOperatingInput()
    ball_cfg = ball_cfg or BallMillConfig()
    vrm_cfg = vrm_cfg or VerticalRollerMillConfig()
    solver_cfg = solver_cfg or GrindingSolverConfig()

    Q_air_m3_h = (
        op.Q_air_m3_h
        if op.Q_air_m3_h is not None
        else (18000.0 if op.mill_type == "ball_mill" else 28000.0)
    )
    Q_air_s = Q_air_m3_h / 3600.0

    e, d = build_log_grid(solver_cfg)
    f_feed = build_feed_psd(feed, e)

    sol = None
    if op.auto_tune_separator_rpm and op.target_minus_75um_pct is not None:
        target = clip_val(op.target_minus_75um_pct, 25.0, 95.0)

        def _f(rpm: float):
            tr = _solve_circuit_for_rpm(feed, op, ball_cfg, vrm_cfg, solver_cfg, e, d, f_feed, Q_air_s, rpm)
            return float(tr["p75_pct"]) - target, tr

        # Ascending scan finds the lowest-rpm bracket reaching the target (p75 can saturate/turn over
        # at very high rpm due to circulating overload), then Illinois regula falsi refines it.
        scan = [100.0, 200.0, 300.0, 400.0, 520.0, 680.0, 900.0, 1150.0, 1400.0]
        a = None
        fa = 0.0
        best = None
        bracket = None
        for r in scan:
            fr, sol_r = _f(r)
            if best is None or fr > best[0]:
                best = (fr, r, sol_r)
            if fr >= 0.0:
                bracket = (a, fa, r, fr, sol_r)
                break
            a, fa = r, fr
        if bracket is None:
            rpm_used, sol = best[1], best[2]
        elif bracket[0] is None:
            rpm_used, sol = bracket[2], bracket[4]
        else:
            a, fa, b, fb, sol_b = bracket
            side = 0
            rpm_used, sol = b, sol_b
            for _ in range(40):
                if abs(fb) < 0.002:
                    break
                c = (fa * b - fb * a) / (fa - fb)
                fc, sol_c = _f(c)
                rpm_used, sol = c, sol_c
                if abs(fc) < 0.002 or (b - a) < 0.02:
                    break
                if fc * fb > 0.0:
                    b, fb = c, fc
                    if side == -1:
                        fa *= 0.5
                    side = -1
                else:
                    a, fa = c, fc
                    if side == 1:
                        fb *= 0.5
                    side = 1
    else:
        rpm_used = op.N_sep_rpm

    if sol is None:
        sol = _solve_circuit_for_rpm(
            feed, op, ball_cfg, vrm_cfg, solver_cfg, e, d, f_feed, Q_air_s, rpm_used
        )
    return build_grinding_output(feed, op, e, d, Q_air_m3_h, rpm_used, sol)
