from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


def _check_range(name: str, val: float, lo: float, hi: float) -> None:
    if not (lo <= val <= hi):
        raise ValueError(f"{name}={val} out of valid range [{lo}, {hi}]")


@dataclass
class ScreeningInput:
    """Closed-circuit crusher + screen for calcined coke.

    Size classes (user-defined boundaries d1 > d2 > d3, mm):
      coarse = d2..d1, medium = d3..d2, fine = < d3 (no lower bound).
      Material > d1 is screen oversize, returned to the crusher (n).

    P_a / P_b / P_c: for each product bin (a = coarse bin, b = medium bin, c = fine bin),
    mass % of particles that truly belong to [coarse, medium, fine] size classes.
    """

    m_fresh_t: float = 100.0
    n_oversize_return_t: float = 15.0
    d1_mm: float = 8.0
    d2_mm: float = 5.0
    d3_mm: float = 2.0
    share_a_pct: float = 33.0
    share_b_pct: float = 22.0
    share_c_pct: float = 45.0
    P_a: List[float] = field(default_factory=lambda: [88.0, 9.0, 3.0])
    P_b: List[float] = field(default_factory=lambda: [0.0, 88.0, 12.0])
    P_c: List[float] = field(default_factory=lambda: [0.0, 0.0, 100.0])
    fine_lt75um_pct: float = 6.0
    dust_loss_pct: float = 0.0

    def __post_init__(self) -> None:
        _check_range("m_fresh_t", self.m_fresh_t, 1e-3, 1e7)
        _check_range("n_oversize_return_t", self.n_oversize_return_t, 0.0, 1e7)
        _check_range("d1_mm", self.d1_mm, 1.0, 20.0)
        if not (self.d1_mm > self.d2_mm > self.d3_mm > 0.2):
            raise ValueError("Size boundaries must satisfy d1 > d2 > d3 > 0.2 mm")
        for nm in ("share_a_pct", "share_b_pct", "share_c_pct"):
            _check_range(nm, getattr(self, nm), 0.0, 100.0)
        if self.share_a_pct + self.share_b_pct + self.share_c_pct <= 1e-6:
            raise ValueError("Screen bin shares must sum to > 0")
        for nm in ("P_a", "P_b", "P_c"):
            row = getattr(self, nm)
            if len(row) != 3:
                raise ValueError(f"{nm} must have 3 entries [coarse, medium, fine]")
            if any(v < 0.0 for v in row) or sum(row) <= 1e-6:
                raise ValueError(f"{nm} entries must be >= 0 and sum to > 0")
        _check_range("fine_lt75um_pct", self.fine_lt75um_pct, 0.0, 60.0)
        _check_range("dust_loss_pct", self.dust_loss_pct, 0.0, 10.0)


@dataclass
class ScreeningOutput:
    screen_feed_t: float
    circulating_load_pct: float
    product_total_t: float
    dust_to_baghouse_t: float
    bin_mass_t: Dict[str, float]
    bin_share_pct: Dict[str, float]
    bin_composition_pct: Dict[str, List[float]]
    true_class_mass_t: Dict[str, float]
    screening_efficiency_pct: Dict[str, float]
    class_bounds_mm: Dict[str, List[float]]
    psd_a_40: List[float]
    psd_b_40: List[float]
    psd_c_40: List[float]
    fine_bin_d50_um: float
    fine_bin_rr_n: float
    fine_bin_minus_75um_pct: float
    mass_balance_error_t: float
    risk_flags: List[str] = field(default_factory=list)
