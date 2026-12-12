"""Golden benchmark tests for Stage 03: baghouse_dust_model."""

import unittest

from baghouse_dust_model import (
    BaghouseStreamsInput,
    DosingAndBlendingInput,
    UpstreamFinesBaseInput,
    simulate_baghouse_dust,
)
from fine_grinding_model import simulate_grinding
from shaft_calciner_model import simulate_calciner


class TestBaghouseDustGolden(unittest.TestCase):
    def test_case1_mechanistic_kernel_rotary_valve_flushing(self):
        out = simulate_baghouse_dust()
        self.assertAlmostEqual(out.D10_um, 1.24, delta=0.08)
        self.assertAlmostEqual(out.D50_um, 8.63, delta=0.3)
        self.assertAlmostEqual(out.D90_um, 31.84, delta=1.2)
        self.assertAlmostEqual(out.minus_75um_pct, 98.37, delta=0.3)
        self.assertAlmostEqual(out.minus_10um_pct, 55.15, delta=1.5)
        self.assertAlmostEqual(out.minus_5um_pct, 33.05, delta=1.2)
        self.assertAlmostEqual(out.sphericity_dust, 0.570, delta=0.01)
        self.assertAlmostEqual(out.blaine_ssa_dust_cm2_g, 14808.0, delta=250.0)
        self.assertAlmostEqual(out.hausner_ratio, 1.606, delta=0.02)
        self.assertAlmostEqual(out.rho_loose_g_cm3, 0.467, delta=0.015)
        self.assertAlmostEqual(out.agglomerate_yield_stress_kPa, 3.73, delta=0.12)
        self.assertAlmostEqual(out.Ash_dust_wt_pct, 0.801, delta=0.02)
        self.assertAlmostEqual(out.Fe_dust_ppm, 577.2, delta=15.0)

        self.assertAlmostEqual(out.blend_nominal.blaine_ssa_cm2_g, 5010.0, delta=90.0)
        self.assertAlmostEqual(out.blend_nominal.pitch_shift_wt_pct, 0.63, delta=0.04)
        self.assertAlmostEqual(out.blend_arching_trough.r_recipe_pct, 1.06, delta=0.06)
        self.assertAlmostEqual(out.blend_flushing_spike.r_recipe_pct, 10.01, delta=0.25)
        self.assertAlmostEqual(out.blend_flushing_spike.blaine_ssa_cm2_g, 7612.0, delta=150.0)
        self.assertAlmostEqual(out.pitch_demand_swing_wt_pct, 2.00, delta=0.10)
        self.assertIn("SEVERE_FLUSHING_PITCH_SHOCK", out.risk_flags)
        self.assertIn("DRY_AGGLOMERATE_WHITE_SPOT_RISK", out.risk_flags)

    def test_case2_loss_in_weight_feeder_stabilization(self):
        dosing = DosingAndBlendingInput(dosing_mode="loss_in_weight_feeder")
        out = simulate_baghouse_dust(dosing=dosing)
        self.assertAlmostEqual(out.blend_arching_trough.r_recipe_pct, 3.08, delta=0.08)
        self.assertAlmostEqual(out.blend_flushing_spike.r_recipe_pct, 3.92, delta=0.08)
        self.assertAlmostEqual(out.pitch_demand_swing_wt_pct, 0.18, delta=0.03)
        self.assertNotIn("SEVERE_FLUSHING_PITCH_SHOCK", out.risk_flags)

    def test_case3_butt_dust_sodium_poisoning(self):
        streams = BaghouseStreamsInput(butt_stream_enabled=True, M_stream_butt_kg_h=45.0)
        out = simulate_baghouse_dust(streams=streams)
        self.assertAlmostEqual(out.Na_dust_ppm, 433.6, delta=12.0)
        self.assertAlmostEqual(out.Ash_dust_wt_pct, 1.058, delta=0.03)
        self.assertAlmostEqual(out.blend_flushing_spike.Na_matrix_ppm, 240.1, delta=8.0)
        self.assertIn("BUTT_SODIUM_MATRIX_POISONING", out.risk_flags)

    def test_case4_pre_separator_coarse_leak_and_direct_dump(self):
        streams = BaghouseStreamsInput(pre_separator_leak_frac=0.14)
        dosing = DosingAndBlendingInput(dosing_mode="direct_pulse_dump")
        out = simulate_baghouse_dust(streams=streams, dosing=dosing)
        self.assertAlmostEqual(out.minus_75um_pct, 79.16, delta=1.5)
        self.assertAlmostEqual(out.D90_um, 167.1, delta=6.0)
        self.assertEqual(out.blend_arching_trough.r_recipe_pct, 0.0)
        self.assertAlmostEqual(out.blend_flushing_spike.r_recipe_pct, 11.90, delta=0.3)
        self.assertIn("PRE_SEPARATOR_COARSE_LEAK", out.risk_flags)
        self.assertIn("SEVERE_FLUSHING_PITCH_SHOCK", out.risk_flags)

    def test_case5_measured_lognormal_mode_and_cascade(self):
        streams = BaghouseStreamsInput(
            psd_mode="lognormal_measured",
            D50_A_um=9.5, D90_A_um=24.0,
            D50_B_um=16.5, D90_B_um=42.0,
        )
        dosing = DosingAndBlendingInput(dosing_mode="loss_in_weight_feeder")
        out = simulate_baghouse_dust(streams=streams, dosing=dosing)
        self.assertAlmostEqual(out.D10_um, 4.23, delta=0.15)
        self.assertAlmostEqual(out.D50_um, 11.28, delta=0.3)
        self.assertAlmostEqual(out.D90_um, 30.58, delta=0.8)
        self.assertAlmostEqual(out.minus_75um_pct, 99.20, delta=0.2)
        self.assertAlmostEqual(out.minus_10um_pct, 43.82, delta=1.2)
        self.assertAlmostEqual(out.blaine_ssa_dust_cm2_g, 7609.0, delta=150.0)
        self.assertAlmostEqual(out.pitch_demand_swing_wt_pct, 0.06, delta=0.02)
        self.assertEqual(out.risk_flags, [])

        # Verify cascade from Stage 01 + Stage 02
        c_out = simulate_calciner()
        g_out = simulate_grinding()
        base_casc = UpstreamFinesBaseInput.from_upstream_outputs(c_out, g_out)
        out_casc = simulate_baghouse_dust(base=base_casc)
        self.assertGreater(out_casc.blaine_ssa_dust_cm2_g, 10000.0)


if __name__ == "__main__":
    unittest.main()
