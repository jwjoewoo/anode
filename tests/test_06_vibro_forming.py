"""Golden benchmark tests for Stage 06: vibro_forming_model."""

import unittest

from preheating_kneading_model import simulate_preheating_kneading
from proportioning_packing_model import simulate_proportioning
from vibro_forming_model import (
    UpstreamPasteStateInput,
    VibroCompactorAndCoolingInput,
    simulate_vibro_forming,
)


class TestVibroFormingGolden(unittest.TestCase):
    def test_case1_vacuum_standard_baseline(self):
        out = simulate_vibro_forming()
        self.assertTrue(out.vacuum_enabled)
        self.assertAlmostEqual(out.effective_cavity_pressure_kPa, 22.44, delta=0.1)
        self.assertAlmostEqual(out.peak_vibration_g, 8.55, delta=0.05)
        self.assertAlmostEqual(out.min_vibro_liquefaction_pct, 87.5, delta=1.5)
        self.assertAlmostEqual(out.green_bulk_density_avg_g_cm3, 1.6028, delta=0.004)
        self.assertAlmostEqual(out.density_bottom_g_cm3, 1.6051, delta=0.004)
        self.assertAlmostEqual(out.density_saddle_min_g_cm3, 1.6013, delta=0.004)
        self.assertAlmostEqual(out.saddle_height_ratio_z_H, 0.7, delta=0.11)
        self.assertAlmostEqual(out.density_top_g_cm3, 1.6040, delta=0.004)
        self.assertAlmostEqual(out.vertical_density_gradient_g_cm3, 0.0038, delta=0.0015)
        self.assertAlmostEqual(out.green_total_porosity_pct, 15.64, delta=0.3)
        self.assertAlmostEqual(out.green_block_net_mass_kg, 986.9, delta=3.0)
        self.assertAlmostEqual(out.max_trapped_pocket_pressure_kPa, 52.5, delta=2.0)
        self.assertAlmostEqual(out.height_springback_pct, 0.02, delta=0.02)
        self.assertAlmostEqual(out.lamination_stress_ratio, 0.055, delta=0.015)
        self.assertAlmostEqual(out.T_bulk_avg_after_cool_C, 75.8, delta=1.0)
        self.assertEqual(out.risk_flags, [])

    def test_case2_atmospheric_two_stage_previb_standard(self):
        vc = VibroCompactorAndCoolingInput(
            vacuum_enabled=False,
            t_pre_vib_s=16.0,
            P_pre_vib_kPa=12.0,
            t_main_vib_s=64.0,
        )
        out = simulate_vibro_forming(vc=vc)
        self.assertFalse(out.vacuum_enabled)
        self.assertAlmostEqual(out.effective_cavity_pressure_kPa, 101.33, delta=0.05)
        self.assertAlmostEqual(out.green_bulk_density_avg_g_cm3, 1.5926, delta=0.004)
        self.assertAlmostEqual(out.vertical_density_gradient_g_cm3, 0.0085, delta=0.002)
        self.assertAlmostEqual(out.green_total_porosity_pct, 16.18, delta=0.3)
        self.assertAlmostEqual(out.max_trapped_pocket_pressure_kPa, 122.5, delta=4.0)
        self.assertAlmostEqual(out.height_springback_pct, 0.49, delta=0.08)
        self.assertAlmostEqual(out.lamination_stress_ratio, 0.330, delta=0.04)
        self.assertEqual(out.risk_flags, [])

    def test_case3_atmospheric_missing_previb_lamination_crash(self):
        paste = UpstreamPasteStateInput(
            residual_moisture_wt_pct=0.28,
            post_knead_minus_75um_pct=24.5,
        )
        vc = VibroCompactorAndCoolingInput(
            vacuum_enabled=False,
            t_pre_vib_s=0.0,
            t_main_vib_s=48.0,
        )
        out = simulate_vibro_forming(paste=paste, vc=vc)
        self.assertAlmostEqual(out.max_trapped_pocket_pressure_kPa, 340.0, delta=5.0)
        self.assertAlmostEqual(out.height_springback_pct, 3.91, delta=0.3)
        self.assertAlmostEqual(out.lamination_stress_ratio, 3.241, delta=0.25)
        self.assertAlmostEqual(out.green_bulk_density_avg_g_cm3, 1.4648, delta=0.015)
        self.assertAlmostEqual(out.density_saddle_min_g_cm3, 1.4418, delta=0.018)
        self.assertAlmostEqual(out.vertical_density_gradient_g_cm3, 0.1410, delta=0.025)
        for flag in (
            "NO_VACUUM_MISSING_PREVIB_DEGASSING",
            "HORIZONTAL_LAMINATION_CRACK_DEFECT",
            "EXCESSIVE_VERTICAL_DENSITY_GRADIENT",
            "STUB_HOLE_COLLAR_SHEAR_CRACK_RISK",
        ):
            self.assertIn(flag, out.risk_flags)

    def test_case4_seal_leak_false_vacuum_trap(self):
        paste = UpstreamPasteStateInput(residual_moisture_wt_pct=0.18)
        vc = VibroCompactorAndCoolingInput(
            vacuum_enabled=True,
            vacuum_seal_leak_fraction=0.75,
            t_pre_vib_s=0.0,
            t_main_vib_s=45.0,
        )
        out = simulate_vibro_forming(paste=paste, vc=vc)
        self.assertAlmostEqual(out.effective_cavity_pressure_kPa, 80.99, delta=0.5)
        self.assertAlmostEqual(out.lamination_stress_ratio, 1.088, delta=0.08)
        self.assertAlmostEqual(out.density_saddle_min_g_cm3, 1.4726, delta=0.015)
        for flag in (
            "VACUUM_HOOD_SEAL_LEAK_DEGRADATION",
            "HORIZONTAL_LAMINATION_CRACK_DEFECT",
            "EXCESSIVE_VERTICAL_DENSITY_GRADIENT",
        ):
            self.assertIn(flag, out.risk_flags)

    def test_case5_cold_stiff_paste_incomplete_liquefaction(self):
        paste = UpstreamPasteStateInput(
            T_forming_inlet_C=128.5,
            tau_yield_form_kPa=24.86,
            eta_paste_form_kPa_s=3.33,
            plasticity_index_pct=48.1,
            baking_bond_anchor_index_pct=64.9,
        )
        vc = VibroCompactorAndCoolingInput(vacuum_enabled=True, air_spring_health=0.78)
        out = simulate_vibro_forming(paste=paste, vc=vc)
        self.assertAlmostEqual(out.peak_vibration_g, 6.67, delta=0.08)
        self.assertAlmostEqual(out.min_vibro_liquefaction_pct, 15.3, delta=2.0)
        self.assertAlmostEqual(out.green_bulk_density_avg_g_cm3, 1.4756, delta=0.015)
        self.assertAlmostEqual(out.stub_hole_crack_index, 1.150, delta=0.08)
        for flag in (
            "INCOMPLETE_VIBRO_LIQUEFACTION_CORE",
            "EXCESSIVE_VERTICAL_DENSITY_GRADIENT",
            "STUB_HOLE_COLLAR_SHEAR_CRACK_RISK",
        ):
            self.assertIn(flag, out.risk_flags)

    def test_case6_hot_soft_paste_bleeding_slump_and_cascade(self):
        paste = UpstreamPasteStateInput(
            T_forming_inlet_C=166.0,
            tau_yield_form_kPa=4.80,
            eta_paste_form_kPa_s=0.14,
            plasticity_index_pct=88.5,
            false_free_pitch_L=1.20,
            V_pitch_lubricating_L=11.6,
        )
        vc = VibroCompactorAndCoolingInput(t_water_cool_min=20.0)
        out = simulate_vibro_forming(paste=paste, vc=vc)
        self.assertAlmostEqual(out.pitch_bleeding_index, 2.765, delta=0.15)
        self.assertAlmostEqual(out.hot_demold_slump_mm, 4.22, delta=0.25)
        self.assertAlmostEqual(out.T_bulk_avg_after_cool_C, 106.6, delta=1.5)
        for flag in (
            "VIBRO_PITCH_BLEEDING_SEGREGATION",
            "HOT_DEMOLD_CREEP_SLUMP_DEFORMATION",
            "INSUFFICIENT_WATER_COOLING_STACK_CREEP",
        ):
            self.assertIn(flag, out.risk_flags)

        # Cascade test from Stage 04 + Stage 05
        p_out = simulate_proportioning()
        k_out = simulate_preheating_kneading()
        up_casc = UpstreamPasteStateInput.from_upstream_outputs(k_out, p_out)
        out_casc = simulate_vibro_forming(paste=up_casc)
        self.assertAlmostEqual(out_casc.green_bulk_density_avg_g_cm3, 1.6028, delta=0.005)


if __name__ == "__main__":
    unittest.main()
