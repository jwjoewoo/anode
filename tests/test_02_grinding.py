"""Golden benchmark tests for Stage 02: fine_grinding_model."""

import unittest

from fine_grinding_model import (
    BallMillConfig,
    CalcinedCokeFeedInput,
    CircuitOperatingInput,
    simulate_grinding,
)
from shaft_calciner_model import simulate_calciner


class TestFineGrindingGolden(unittest.TestCase):
    def test_case1_ball_mill_standard_65pct(self):
        op = CircuitOperatingInput(
            mill_type="ball_mill",
            M_feed_t_h=6.5,
            Q_air_m3_h=18000.0,
            target_minus_75um_pct=65.0,
            auto_tune_separator_rpm=True,
        )
        out = simulate_grinding(op=op)
        self.assertAlmostEqual(out.minus_75um_pct, 65.00, delta=0.05)
        self.assertAlmostEqual(out.N_sep_rpm_used, 312.7, delta=5.0)
        self.assertAlmostEqual(out.d50_sep_um, 159.4, delta=3.0)
        self.assertAlmostEqual(out.minus_45um_pct, 48.00, delta=1.0)
        self.assertAlmostEqual(out.minus_10um_pct, 16.89, delta=0.6)
        self.assertAlmostEqual(out.D10_um, 4.76, delta=0.3)
        self.assertAlmostEqual(out.D50_um, 48.02, delta=1.2)
        self.assertAlmostEqual(out.D90_um, 157.1, delta=4.0)
        self.assertAlmostEqual(out.rosin_rammler_n, 0.902, delta=0.02)
        self.assertAlmostEqual(out.blaine_ssa_cm2_g, 4159.0, delta=80.0)
        self.assertAlmostEqual(out.sphericity, 0.778, delta=0.01)
        self.assertAlmostEqual(out.dust_packing_voidage, 0.374, delta=0.01)
        self.assertAlmostEqual(out.circulating_load_pct, 102.2, delta=4.0)
        self.assertAlmostEqual(out.specific_energy_kWh_t, 43.55, delta=1.0)
        self.assertAlmostEqual(out.delta_Fe_wear_ppm, 34.1, delta=1.5)
        self.assertAlmostEqual(out.dP_mill_Pa, 1607.0, delta=40.0)

    def test_case2_vrm_standard_same_65pct_contrast(self):
        op = CircuitOperatingInput(
            mill_type="vertical_roller_mill",
            M_feed_t_h=6.5,
            Q_air_m3_h=28000.0,
            target_minus_75um_pct=65.0,
            auto_tune_separator_rpm=True,
        )
        out = simulate_grinding(op=op)
        self.assertAlmostEqual(out.minus_75um_pct, 65.00, delta=0.05)
        self.assertAlmostEqual(out.N_sep_rpm_used, 435.3, delta=6.0)
        self.assertAlmostEqual(out.d50_sep_um, 91.2, delta=2.5)
        self.assertAlmostEqual(out.minus_10um_pct, 6.55, delta=0.4)
        self.assertAlmostEqual(out.D10_um, 14.54, delta=0.6)
        self.assertAlmostEqual(out.rosin_rammler_n, 1.573, delta=0.03)
        self.assertAlmostEqual(out.blaine_ssa_cm2_g, 2354.0, delta=60.0)
        self.assertAlmostEqual(out.sphericity, 0.660, delta=0.01)
        self.assertAlmostEqual(out.dust_packing_voidage, 0.453, delta=0.01)
        self.assertAlmostEqual(out.specific_energy_kWh_t, 27.68, delta=0.8)
        self.assertAlmostEqual(out.delta_Fe_wear_ppm, 3.1, delta=0.3)
        self.assertIn("NARROW_ANGULAR_PASTE_STIFFNESS", out.risk_flags)

    def test_case3_worn_balls_and_low_sweep_air_drift(self):
        op = CircuitOperatingInput(
            mill_type="ball_mill",
            M_feed_t_h=5.2,
            Q_air_m3_h=10500.0,
            target_minus_75um_pct=65.0,
            auto_tune_separator_rpm=True,
        )
        ball_cfg = BallMillConfig(ball_wear_age_h=1500.0)
        out = simulate_grinding(op=op, ball_cfg=ball_cfg)
        self.assertAlmostEqual(out.minus_75um_pct, 65.00, delta=0.05)
        self.assertAlmostEqual(out.rosin_rammler_n, 0.845, delta=0.02)
        self.assertAlmostEqual(out.minus_10um_pct, 17.95, delta=0.6)
        self.assertAlmostEqual(out.blaine_ssa_cm2_g, 4377.0, delta=80.0)
        self.assertAlmostEqual(out.specific_energy_kWh_t, 52.34, delta=1.2)
        self.assertAlmostEqual(out.delta_Fe_wear_ppm, 42.6, delta=1.5)

    def test_case4_selective_comminution_segregation_and_cascade(self):
        feed = CalcinedCokeFeedInput(
            under_calcined_pct=25.0,
            over_puffed_pct=20.0,
            porosity_particle_pct=27.0,
        )
        op = CircuitOperatingInput(
            mill_type="ball_mill",
            M_feed_t_h=6.5,
            Q_air_m3_h=18000.0,
            target_minus_75um_pct=65.0,
            auto_tune_separator_rpm=True,
        )
        out = simulate_grinding(feed=feed, op=op)
        self.assertLess(out.mass_balance_error, 1e-12)
        self.assertAlmostEqual(out.puffed_in_ultrafines_lt10um_pct, 27.2, delta=1.0)
        self.assertAlmostEqual(out.under_calcined_in_coarse_gt75um_pct, 30.5, delta=1.2)
        self.assertIn("SELECTIVE_MATRIX_CONTAMINATION", out.risk_flags)

        # Verify cascade adapter from Stage 01
        calc_out = simulate_calciner()
        feed_casc = CalcinedCokeFeedInput.from_calciner_output(calc_out)
        out_casc = simulate_grinding(feed=feed_casc)
        self.assertLess(out_casc.mass_balance_error, 1e-12)


if __name__ == "__main__":
    unittest.main()
