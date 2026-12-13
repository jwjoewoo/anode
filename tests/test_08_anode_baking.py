"""Golden benchmark tests for Stage 08: anode_baking_model.

Re-baselined (v3 P2 #1, #4, #5):
- Effective coking yield uses lab coking value * in_situ_coking_factor (default 1.07), raising carbon
  retention by ~0.4 wt% (+0.006 g/cm3 BABD, slightly less tar volatile release & tar fuel credit).
- Electrical resistivity replaced by two-phase solid volume-mix + Bruggeman (1 - eps)^(-3/2) model.
- Cooling/unloading crack contribution uses rigid-carbon thermo-elastic stress with C_geom & E(T), alpha(T).
"""

import unittest

from anode_baking_model import (
    RingFurnaceOperatingInput,
    UpstreamGreenAnodeFullState,
    simulate_anode_baking,
)


class TestAnodeBakingGolden(unittest.TestCase):
    def test_case1_standard_healthy_1200c(self):
        out = simulate_anode_baking()
        self.assertAlmostEqual(out.T_core_peak_C, 1155.3, delta=4.0)
        self.assertAlmostEqual(out.EBT_C, 1168.7, delta=4.0)
        self.assertAlmostEqual(out.vol_shrinkage_pct, 2.40, delta=0.2)
        self.assertAlmostEqual(out.babd_g_cm3, 1.5443, delta=0.005)
        self.assertAlmostEqual(out.electrical_resistivity_uOhm_m, 55.4, delta=1.5)
        self.assertAlmostEqual(out.compressive_strength_MPa, 43.2, delta=1.5)
        self.assertAlmostEqual(out.air_permeability_nPm, 1.30, delta=0.2)
        self.assertAlmostEqual(out.co2_reactivity_residue_pct, 90.2, delta=1.0)
        self.assertAlmostEqual(out.co2_dusting_pct, 1.56, delta=0.2)
        self.assertAlmostEqual(out.air_reactivity_residue_pct, 82.7, delta=1.0)
        self.assertAlmostEqual(out.baking_crack_damage_index, 0.144, delta=0.06)
        self.assertAlmostEqual(out.natural_gas_Nm3_per_t, 58.1, delta=2.2)
        self.assertAlmostEqual(out.unburned_tar_slip_kg_per_t, 5.55, delta=1.0)
        self.assertAlmostEqual(out.packing_coke_loss_kg_per_t, 14.1, delta=1.0)
        self.assertAlmostEqual(out.net_carbon_kg_t_Al, 394.5, delta=3.0)
        self.assertEqual(out.risk_flags, [])

    def test_case2_fast_ramp_and_glaze_seal_tar_burst(self):
        up = UpstreamGreenAnodeFullState(
            pitch_excess_wt_pct=0.85,
            total_pitch_wt_pct=15.6,
            glaze_seal_idx=4.2,
        )
        op = RingFurnaceOperatingInput(ramp_250_550_C_h=16.5)
        out = simulate_anode_baking(up=up, op=op)
        self.assertLess(out.vol_shrinkage_pct, 0.0)
        self.assertAlmostEqual(out.babd_g_cm3, 1.4905, delta=0.008)
        self.assertAlmostEqual(out.electrical_resistivity_uOhm_m, 76.7, delta=3.0)
        self.assertAlmostEqual(out.baking_crack_damage_index, 1.745, delta=0.15)
        self.assertIn("DEVOLATILIZATION_TAR_BURST_BLOATING", out.risk_flags)
        self.assertIn("MACROSCOPIC_BAKING_CRACK_DEFECT", out.risk_flags)

    def test_case3_wet_sponge_steam_spalling(self):
        up = UpstreamGreenAnodeFullState(
            moisture_in_wt_pct=3.26,
            gabd_dry_g_cm3=1.515,
            green_porosity_pct=20.8,
            bond_anchor_pct=76.0,
        )
        out = simulate_anode_baking(up=up)
        self.assertGreater(out.max_steam_pressure_kPa, 300.0)
        self.assertAlmostEqual(out.babd_g_cm3, 1.4387, delta=0.008)
        self.assertAlmostEqual(out.electrical_resistivity_uOhm_m, 88.5, delta=3.0)
        self.assertAlmostEqual(out.compressive_strength_MPa, 18.3, delta=1.5)
        self.assertAlmostEqual(out.baking_crack_damage_index, 2.002, delta=0.18)
        self.assertIn("PREHEAT_STEAM_EXPLOSION_SPALLING", out.risk_flags)
        self.assertIn("MACROSCOPIC_BAKING_CRACK_DEFECT", out.risk_flags)

    def test_case4_top_layer_thin_cover_high_leakage(self):
        op = RingFurnaceOperatingInput(
            pit_layer_position="top",
            top_cover_thickness_mm=110.0,
            air_leakage_pct=26.0,
            flue_draft_Pa=240.0,
        )
        out = simulate_anode_baking(op=op)
        self.assertAlmostEqual(out.T_core_peak_C, 1062.4, delta=6.0)
        self.assertAlmostEqual(out.co2_dusting_pct, 5.17, delta=0.4)
        self.assertAlmostEqual(out.air_reactivity_residue_pct, 63.9, delta=2.0)
        self.assertAlmostEqual(out.natural_gas_Nm3_per_t, 68.5, delta=2.5)
        self.assertAlmostEqual(out.packing_coke_loss_kg_per_t, 26.1, delta=1.5)
        self.assertIn("TOP_LAYER_UNDERBAKING_AND_AIR_BURN", out.risk_flags)
        self.assertIn("SELECTIVE_MATRIX_DUSTING_HIGH_NET_CARBON", out.risk_flags)

    def test_case5_low_draft_tar_slip_and_underbaked(self):
        op = RingFurnaceOperatingInput(
            T_flue_target_C=1110.0,
            flue_draft_Pa=38.0,
            soaking_flue_h=18.0,
        )
        out = simulate_anode_baking(op=op)
        self.assertAlmostEqual(out.T_core_peak_C, 1046.4, delta=6.0)
        self.assertAlmostEqual(out.unburned_tar_slip_kg_per_t, 27.53, delta=2.0)
        self.assertAlmostEqual(out.natural_gas_Nm3_per_t, 66.0, delta=2.5)
        self.assertAlmostEqual(out.net_carbon_kg_t_Al, 415.5, delta=4.0)
        self.assertIn("LOW_DRAFT_TAR_FOULING_AND_FUEL_PENALTY", out.risk_flags)
        self.assertIn("SELECTIVE_MATRIX_DUSTING_HIGH_NET_CARBON", out.risk_flags)

    def test_case6_cascaded_under_calcined_and_matrix_na(self):
        up = UpstreamGreenAnodeFullState(
            under_calcined_coke_pct=35.0,
            shrink_conflict_idx=0.67,
            Na_blend_ppm=478.0,
            Na_matrix_ppm=360.0,
            V_blend_ppm=520.0,
        )
        out = simulate_anode_baking(up=up)
        self.assertAlmostEqual(out.electrical_resistivity_uOhm_m, 69.2, delta=2.5)
        self.assertAlmostEqual(out.compressive_strength_MPa, 31.4, delta=2.0)
        self.assertAlmostEqual(out.co2_reactivity_residue_pct, 83.9, delta=1.5)
        self.assertAlmostEqual(out.co2_dusting_pct, 3.97, delta=0.4)
        self.assertAlmostEqual(out.baking_crack_damage_index, 1.341, delta=0.12)
        self.assertAlmostEqual(out.net_carbon_kg_t_Al, 415.6, delta=4.0)
        self.assertIn("MACROSCOPIC_BAKING_CRACK_DEFECT", out.risk_flags)
        self.assertIn("SELECTIVE_MATRIX_DUSTING_HIGH_NET_CARBON", out.risk_flags)


if __name__ == "__main__":
    unittest.main()
