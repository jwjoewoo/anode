"""Golden benchmark tests for Stage 04: proportioning_packing_model.

Re-baselined (v3 P2 #7): total_external_area_m2_per_100kg now reports pure geometric external area
(without the 1.28 Blaine roughness multiplier), while total_blaine_area_m2_per_100kg carries Blaine area
and drives V_surface_film_L unchanged.
"""

import unittest

from baghouse_dust_model import simulate_baghouse_dust
from fine_grinding_model import simulate_grinding
from proportioning_packing_model import (
    RecipeWeightsInput,
    ScrapPropertiesInput,
    VirginAggregatesAndFinesInput,
    simulate_proportioning,
)
from shaft_calciner_model import simulate_calciner


class TestProportioningGolden(unittest.TestCase):
    def test_case1_standard_7stream_balanced(self):
        out = simulate_proportioning()
        self.assertAlmostEqual(out.packing_fraction_Phi, 0.7966, delta=0.004)
        self.assertAlmostEqual(out.inter_particle_void_pct, 20.34, delta=0.4)
        self.assertAlmostEqual(out.rho_dry_packed_g_cm3, 1.3699, delta=0.010)
        self.assertAlmostEqual(out.andreasen_q, 0.275, delta=0.008)
        self.assertAlmostEqual(out.cold_minus_75um_pct, 19.95, delta=0.3)
        self.assertAlmostEqual(out.hot_minus_75um_pct, 20.39, delta=0.3)
        self.assertAlmostEqual(out.total_external_area_m2_per_100kg, 10197.7, delta=180.0)
        self.assertAlmostEqual(out.total_blaine_area_m2_per_100kg, 13053.1, delta=200.0)
        self.assertAlmostEqual(out.V_pore_infil_L, 2.98, delta=0.08)
        self.assertAlmostEqual(out.V_void_fill_L, 7.99, delta=0.15)
        self.assertAlmostEqual(out.V_surface_film_L, 2.25, delta=0.06)
        self.assertAlmostEqual(out.optimal_new_pitch_paste_wt_pct, 14.44, delta=0.12)
        self.assertAlmostEqual(out.pitch_excess_wt_pct, 0.06, delta=0.12)
        self.assertAlmostEqual(out.predicted_green_density_g_cm3, 1.6071, delta=0.010)
        self.assertAlmostEqual(out.Na_blend_ppm, 252.5, delta=5.0)
        self.assertAlmostEqual(out.Ash_blend_wt_pct, 0.510, delta=0.015)
        self.assertAlmostEqual(out.Fe_blend_ppm, 390.5, delta=6.0)
        self.assertEqual(out.risk_flags, [])

    def test_case2_green_scrap_surge_over_pitching_trap(self):
        recipe = RecipeWeightsInput(
            wt_green_scrap_pct=12.0,
            wt_medium_coke_pct=11.0,
            wt_fine_coke_pct=6.0,
        )
        out = simulate_proportioning(recipe=recipe)
        self.assertAlmostEqual(out.cold_minus_75um_pct, 19.80, delta=0.3)
        self.assertAlmostEqual(out.hot_minus_75um_pct, 21.55, delta=0.3)
        self.assertAlmostEqual(out.optimal_new_pitch_paste_wt_pct, 13.65, delta=0.12)
        self.assertAlmostEqual(out.pitch_excess_wt_pct, 0.85, delta=0.12)
        self.assertAlmostEqual(out.binder_softening_point_shift_C, 0.54, delta=0.05)
        self.assertIn("OVER_PITCHED_DEFORMATION_RISK", out.risk_flags)
        self.assertIn("GREEN_SCRAP_HOT_FINES_SHIFT", out.risk_flags)

    def test_case3_dirty_butt_and_shrinkage_conflict(self):
        recipe = RecipeWeightsInput(
            wt_baked_scrap_pct=30.0,
            wt_coarse_coke_pct=18.0,
            wt_medium_coke_pct=12.0,
        )
        scrap = ScrapPropertiesInput(Na_butt_ppm=1350.0)
        agg = VirginAggregatesAndFinesInput(under_calcined_coke_pct=35.0)
        out = simulate_proportioning(recipe=recipe, agg=agg, scrap=scrap)
        self.assertAlmostEqual(out.V_pore_infil_L, 2.76, delta=0.08)
        self.assertAlmostEqual(out.optimal_new_pitch_paste_wt_pct, 14.17, delta=0.12)
        self.assertAlmostEqual(out.Na_blend_ppm, 478.4, delta=10.0)
        self.assertAlmostEqual(out.baking_shrinkage_conflict_index, 0.667, delta=0.02)
        self.assertIn("ANODE_SODIUM_REACTIVITY_RISK", out.risk_flags)
        self.assertIn("RIGID_BUTT_SHRINKAGE_CRACK_RISK", out.risk_flags)

    def test_case4_gap_grading_and_vrm_packing_loss(self):
        recipe = RecipeWeightsInput(wt_coarse_coke_pct=32.0, wt_fine_coke_pct=2.0)
        agg = VirginAggregatesAndFinesInput(
            coarse_undersize_pct=35.0,
            mill_rr_n=1.573,
            mill_sphericity=0.660,
        )
        out = simulate_proportioning(recipe=recipe, agg=agg)
        self.assertAlmostEqual(out.packing_fraction_Phi, 0.7605, delta=0.005)
        self.assertAlmostEqual(out.rho_dry_packed_g_cm3, 1.3016, delta=0.015)
        self.assertAlmostEqual(out.V_surface_film_L, 1.43, delta=0.08)
        self.assertAlmostEqual(out.V_void_fill_L, 9.90, delta=0.25)
        self.assertAlmostEqual(out.optimal_new_pitch_paste_wt_pct, 15.60, delta=0.15)
        self.assertAlmostEqual(out.predicted_green_density_g_cm3, 1.4962, delta=0.015)
        self.assertIn("POOR_SKELETON_PACKING_VOIDAGE", out.risk_flags)
        self.assertIn("SEVERE_UNDER_PITCHING_DRY_PASTE", out.risk_flags)

    def test_case5_cascaded_puffing_and_baghouse_flushing_spike(self):
        recipe = RecipeWeightsInput(wt_baghouse_dust_pct=10.0, wt_mill_fines_pct=17.0)
        agg = VirginAggregatesAndFinesInput(porosity_coke_pct=32.0)
        out = simulate_proportioning(recipe=recipe, agg=agg)
        self.assertAlmostEqual(out.V_pore_infil_L, 5.21, delta=0.15)
        self.assertAlmostEqual(out.total_external_area_m2_per_100kg, 13391.4, delta=250.0)
        self.assertAlmostEqual(out.total_blaine_area_m2_per_100kg, 17394.1, delta=300.0)
        self.assertAlmostEqual(out.V_surface_film_L, 2.95, delta=0.08)
        self.assertAlmostEqual(out.optimal_new_pitch_paste_wt_pct, 18.12, delta=0.20)
        self.assertAlmostEqual(out.predicted_green_density_g_cm3, 1.3592, delta=0.020)
        self.assertIn("SEVERE_UNDER_PITCHING_DRY_PASTE", out.risk_flags)

        # Verify full upstream cascade 01 + 02 + 03 -> 04
        c_out = simulate_calciner()
        g_out = simulate_grinding()
        b_out = simulate_baghouse_dust()
        r_spike = RecipeWeightsInput().with_baghouse_state(b_out, "flushing_spike")
        agg_casc = VirginAggregatesAndFinesInput.from_upstream_outputs(c_out, g_out, b_out)
        out_casc = simulate_proportioning(recipe=r_spike, agg=agg_casc)
        self.assertGreater(out_casc.optimal_new_pitch_paste_wt_pct, 15.0)


if __name__ == "__main__":
    unittest.main()
