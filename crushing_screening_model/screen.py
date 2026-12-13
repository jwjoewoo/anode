from __future__ import annotations

import math
from typing import List, Optional

import numpy as np

from proportioning_packing_model.grid_40bin import EDGES_40, N_BINS_40, passing_fraction_40

from .schemas import ScreeningInput, ScreeningOutput

CLASSES = ("coarse", "medium", "fine")
BINS = ("a", "b", "c")


def _log_overlap(e_top: float, e_bot: float, a_hi: float, a_lo: float) -> float:
    hi = min(e_top, a_hi)
    lo = max(e_bot, a_lo)
    if hi <= lo or a_hi <= a_lo:
        return 0.0
    return math.log(hi / lo) / math.log(a_hi / a_lo)


def _log_uniform_psd(d_hi_um: float, d_lo_um: float) -> np.ndarray:
    w = np.array(
        [_log_overlap(float(EDGES_40[i]), float(EDGES_40[i + 1]), d_hi_um, d_lo_um) for i in range(N_BINS_40)],
        dtype=float,
    )
    return w / max(float(np.sum(w)), 1e-12)


def class_psds(inp: ScreeningInput) -> List[np.ndarray]:
    """Within-class size distributions on the shared 40-bin grid (log-uniform inside each class)."""
    d1, d2, d3 = 1000.0 * inp.d1_mm, 1000.0 * inp.d2_mm, 1000.0 * inp.d3_mm
    phi_coarse = _log_uniform_psd(d1, d2)
    phi_medium = _log_uniform_psd(d2, d3)
    f75 = inp.fine_lt75um_pct / 100.0
    phi_fine = (1.0 - f75) * _log_uniform_psd(d3, 75.0) + f75 * _log_uniform_psd(75.0, 2.0)
    phi_fine /= float(np.sum(phi_fine))
    return [phi_coarse, phi_medium, phi_fine]


def _quantile_um(w: np.ndarray, frac_passing: float) -> float:
    """Diameter (um) at which cumulative passing equals frac_passing (log interpolation in-bin)."""
    cum = 0.0
    for i in range(N_BINS_40 - 1, -1, -1):
        wi = float(w[i])
        if cum + wi >= frac_passing and wi > 0.0:
            e_bot = float(EDGES_40[i + 1])
            e_top = float(EDGES_40[i])
            t = (frac_passing - cum) / wi
            return e_bot * (e_top / e_bot) ** t
        cum += wi
    return float(EDGES_40[0])


def simulate_screening(inp: Optional[ScreeningInput] = None) -> ScreeningOutput:
    inp = inp or ScreeningInput()
    flags: List[str] = []

    shares_raw = [inp.share_a_pct, inp.share_b_pct, inp.share_c_pct]
    s_sum = sum(shares_raw)
    if abs(s_sum - 100.0) > 0.05:
        flags.append("SCREEN_SHARES_NORMALIZED")
    s = [v / s_sum for v in shares_raw]

    P = []
    for row in (inp.P_a, inp.P_b, inp.P_c):
        r_sum = sum(row)
        if abs(r_sum - 100.0) > 0.05:
            flags.append("SCREEN_MATRIX_ROW_NORMALIZED")
        P.append([v / r_sum for v in row])

    # Mass balance (steady state): fresh feed m = products + dust; oversize n circulates
    m = inp.m_fresh_t
    dust = m * inp.dust_loss_pct / 100.0
    product = m - dust
    screen_feed = m + inp.n_oversize_return_t
    bin_mass = {b: product * s[k] for k, b in enumerate(BINS)}

    true_mass = {c: sum(bin_mass[b] * P[k][j] for k, b in enumerate(BINS)) for j, c in enumerate(CLASSES)}
    eff = {}
    for j, c in enumerate(CLASSES):
        eff[c] = 100.0 * (bin_mass[BINS[j]] * P[j][j]) / true_mass[c] if true_mass[c] > 1e-12 else 0.0

    phis = class_psds(inp)
    psds = []
    for k in range(3):
        w = P[k][0] * phis[0] + P[k][1] * phis[1] + P[k][2] * phis[2]
        psds.append(w / float(np.sum(w)))

    w_c = psds[2]
    d25 = _quantile_um(w_c, 0.25)
    d50 = _quantile_um(w_c, 0.50)
    d75 = _quantile_um(w_c, 0.75)
    n_rr = (math.log(-math.log(0.25)) - math.log(-math.log(0.75))) / max(math.log(d75 / max(d25, 1e-6)), 1e-6)

    mb_err = (sum(bin_mass.values()) + dust) - m

    for c in CLASSES:
        if eff[c] < 80.0:
            flags.append(f"LOW_SCREENING_EFFICIENCY_{c.upper()}")
    if inp.n_oversize_return_t / m > 0.40:
        flags.append("HIGH_CRUSHER_CIRCULATING_LOAD")

    return ScreeningOutput(
        screen_feed_t=round(screen_feed, 4),
        circulating_load_pct=round(100.0 * inp.n_oversize_return_t / m, 2),
        product_total_t=round(product, 4),
        dust_to_baghouse_t=round(dust, 4),
        bin_mass_t={b: round(v, 4) for b, v in bin_mass.items()},
        bin_share_pct={b: round(100.0 * s[k], 3) for k, b in enumerate(BINS)},
        bin_composition_pct={b: [round(100.0 * x, 3) for x in P[k]] for k, b in enumerate(BINS)},
        true_class_mass_t={c: round(v, 4) for c, v in true_mass.items()},
        screening_efficiency_pct={c: round(v, 2) for c, v in eff.items()},
        class_bounds_mm={
            "coarse": [inp.d2_mm, inp.d1_mm],
            "medium": [inp.d3_mm, inp.d2_mm],
            "fine": [0.0, inp.d3_mm],
        },
        psd_a_40=[float(x) for x in psds[0]],
        psd_b_40=[float(x) for x in psds[1]],
        psd_c_40=[float(x) for x in psds[2]],
        fine_bin_d50_um=round(d50, 2),
        fine_bin_rr_n=round(n_rr, 4),
        fine_bin_minus_75um_pct=round(100.0 * P[2][2] * inp.fine_lt75um_pct / 100.0, 3),
        mass_balance_error_t=float(mb_err),
        risk_flags=sorted(set(flags), key=flags.index),
    )
