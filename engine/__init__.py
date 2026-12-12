"""Prebaked carbon anode production simulation engine (Phase 1 MVP)."""

from .simulator import run_simulation, compare_scenarios, optimize_formulation
from .defaults import DEFAULT_CONFIG, PRESETS, YS_T_285_SPECS

__all__ = [
    "run_simulation",
    "compare_scenarios",
    "optimize_formulation",
    "DEFAULT_CONFIG",
    "PRESETS",
    "YS_T_285_SPECS",
]
