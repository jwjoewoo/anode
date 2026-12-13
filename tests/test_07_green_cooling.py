"""Golden benchmark tests for Stage 07: green_cooling_model.

Re-baselined (v3 P2 #4): quench_thermal_shock_index is now computed from true sub-Tg thermo-elastic
tensile stress C_geom * E_g(T) * alpha_g(T) * dT_glass / ((1 - nu) * sigma_t(T)) strictly below Tg.
"""

import unittest

from green_cooling_model import (
    GreenCoolingProcessInput,
    UpstreamGreenBlockInput,
    simulate_green_cooling,
)
from preheating_kneading_model import simulate_preheating_kneading
from proportioning_packing_model import simulate_proportioning
from vibro_forming_model import simulate_vibro_forming


class TestGreenCoolingGolden(unittest.TestCase):
    def test_case1_standard_water_immersion(self):
        out = simulate_green_cooling()
        self.assertEqual(out.gabd_measured_pre_cool_g_cm3, 1.6028)
        self.assertAlmostEqual(out.open_connected_porosity_pct, 3.48, delta=0.15)
        self.assertAlmostEqual(out.raw_water_uptake_wt_pct, 0.364, delta=0.04)
        self.assertAlmostEqual(out.raw_water_uptake_kg_per_block, 3.59, delta=0.4)
        self.assertAlmostEqual(out.self_drying_efficiency_pct, 86.0, delta=2.0)
        self.assertAlmostEqual(out.moisture_into_baking_wt_pct, 0.068, delta=0.015)
        self.assertAlmostEqual(out.T_surface_rebound_max_C, 69.5, delta=1.5)
        self.assertAlmostEqual(out.quench_thermal_shock_index, 0.575, delta=0.06)
        self.assertAlmostEqual(out.pah_fume_emission_g_t, 8.1, delta=1.5)
        self.assertAlmostEqual(out.total_dimensional_slump_mm, 0.63, delta=0.10)
        self.assertEqual(out.risk_flags, [])

    def test_case2_underpitched_water_sponge_and_enthalpy_cap(self):
        block = UpstreamGreenBlockInput(
            gabd_measured_pre_cool_g_cm3=1.5150,
            green_block_dry_mass_kg=932.8,
            green_total_porosity_pct=20.8,
            pitch_excess_wt_pct=-1.15,
            pitch_bleeding_index=0.25,
        )
        out = simulate_green_cooling(block=block)
        # Strict contract: measured pre-cool GABD does NOT inflate from water uptake
        self.assertEqual(out.gabd_measured_pre_cool_g_cm3, 1.5150)
        self.assertAlmostEqual(out.open_connected_porosity_pct, 14.10, delta=0.4)
        self.assertAlmostEqual(out.raw_water_uptake_wt_pct, 4.222, delta=0.15)
        self.assertAlmostEqual(out.raw_water_uptake_kg_per_block, 39.38, delta=1.2)
        self.assertAlmostEqual(out.self_drying_efficiency_pct, 23.1, delta=2.0)
        self.assertAlmostEqual(out.moisture_into_baking_wt_pct, 3.263, delta=0.15)
        self.assertAlmostEqual(out.skin_salt_enrichment_ppm, 38.0, delta=2.0)
        for flag in (
            "UNDERPITCHED_OPEN_PORE_WATER_SPONGE",
            "HIGH_MOISTURE_CARRYOVER_TO_BAKING",
            "COOLING_WATER_SALT_SKIN_CONTAMINATION",
        ):
            self.assertIn(flag, out.risk_flags)

    def test_case3_overpitched_glaze_seal(self):
        block = UpstreamGreenBlockInput(
            pitch_excess_wt_pct=0.85,
            green_total_porosity_pct=14.5,
            pitch_bleeding_index=2.1,
            tau_yield_demold_kPa=5.2,
        )
        out = simulate_green_cooling(block=block)
        self.assertAlmostEqual(out.open_connected_porosity_pct, 0.57, delta=0.1)
        self.assertAlmostEqual(out.raw_water_uptake_wt_pct, 0.025, delta=0.01)
        self.assertGreater(out.surface_glaze_seal_index, 3.5)
        self.assertIn("OVERPITCHED_GLAZE_DEGASSING_SEAL", out.risk_flags)

    def test_case4_winter_icy_water_overcooling_thermal_shock(self):
        block = UpstreamGreenBlockInput(pitch_excess_wt_pct=-0.45, green_total_porosity_pct=17.5)
        proc = GreenCoolingProcessInput(
            T_water_C=7.0,
            t_immersion_min=115.0,
            T_yard_ambient_C=5.0,
            RH_storage_pct=82.0,
        )
        out = simulate_green_cooling(block=block, proc=proc)
        self.assertAlmostEqual(out.raw_water_uptake_wt_pct, 2.205, delta=0.1)
        self.assertAlmostEqual(out.self_drying_efficiency_pct, 6.4, delta=1.5)
        self.assertAlmostEqual(out.moisture_into_baking_wt_pct, 2.080, delta=0.1)
        self.assertAlmostEqual(out.quench_thermal_shock_index, 1.026, delta=0.06)
        for flag in (
            "UNDERPITCHED_OPEN_PORE_WATER_SPONGE",
            "HIGH_MOISTURE_CARRYOVER_TO_BAKING",
            "QUENCH_THERMAL_SHOCK_SKIN_CRAZE",
        ):
            self.assertIn(flag, out.risk_flags)

    def test_case5_short_water_cool_stack_reheat_creep(self):
        block = UpstreamGreenBlockInput(tau_yield_demold_kPa=5.5)
        proc = GreenCoolingProcessInput(t_immersion_min=15.0, stack_layers=4)
        out = simulate_green_cooling(block=block, proc=proc)
        self.assertAlmostEqual(out.T_surface_rebound_max_C, 92.5, delta=1.5)
        self.assertAlmostEqual(out.total_dimensional_slump_mm, 4.37, delta=0.25)
        self.assertIn("YARD_REHEAT_STACK_CREEP_DEFORMATION", out.risk_flags)

    def test_case6_summer_natural_air_cooling_creep_and_pah(self):
        block = UpstreamGreenBlockInput(tau_yield_demold_kPa=5.2)
        proc = GreenCoolingProcessInput(
            cooling_mode="air_cooling",
            air_cooling_type="natural_yard",
            T_ambient_air_C=33.0,
            T_yard_ambient_C=33.0,
            t_air_cool_h=3.0,
            stack_layers=3,
        )
        out = simulate_green_cooling(block=block, proc=proc)
        self.assertEqual(out.raw_water_uptake_wt_pct, 0.0)
        self.assertEqual(out.moisture_into_baking_wt_pct, 0.0)
        self.assertAlmostEqual(out.pah_fume_emission_g_t, 468.0, delta=20.0)
        self.assertAlmostEqual(out.skin_oxidative_aging_dSP_C, 10.3, delta=0.5)
        self.assertAlmostEqual(out.total_dimensional_slump_mm, 6.89, delta=0.4)
        self.assertIn("YARD_REHEAT_STACK_CREEP_DEFORMATION", out.risk_flags)
        self.assertIn("AIR_COOL_PAH_FUME_AND_SKIN_OXIDATION", out.risk_flags)

    def test_case7_forced_fan_air_tunnel_and_cascade(self):
        proc = GreenCoolingProcessInput(
            cooling_mode="air_cooling",
            air_cooling_type="forced_fan_tunnel",
            T_ambient_air_C=25.0,
            v_air_m_s=4.0,
            t_air_cool_h=6.5,
        )
        out = simulate_green_cooling(proc=proc)
        self.assertEqual(out.raw_water_uptake_wt_pct, 0.0)
        self.assertEqual(out.moisture_into_baking_wt_pct, 0.0)
        self.assertAlmostEqual(out.pah_fume_emission_g_t, 111.0, delta=6.0)
        self.assertAlmostEqual(out.total_dimensional_slump_mm, 1.07, delta=0.15)
        self.assertEqual(out.risk_flags, [])

        # Cascade test 04 + 05 + 06 -> 07
        p_out = simulate_proportioning()
        k_out = simulate_preheating_kneading()
        f_out = simulate_vibro_forming()
        up_casc = UpstreamGreenBlockInput.from_upstream_outputs(f_out, p_out, k_out)
        out_casc = simulate_green_cooling(block=up_casc)
        self.assertEqual(out_casc.gabd_measured_pre_cool_g_cm3, f_out.green_bulk_density_avg_g_cm3)


if __name__ == "__main__":
    unittest.main()
