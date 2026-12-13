"""Verification suite for v3 Phase P2 mechanistic corrections and industrial VRM parity/uniformity."""

import unittest

from anode_baking_model import (
    RingFurnaceOperatingInput,
    UpstreamGreenAnodeFullState,
    simulate_anode_baking,
)
from baghouse_dust_model import DosingAndBlendingInput
from batch_statistics import FullChainConfig, run_full_chain, simulate_batch_statistics
from fine_grinding_model import CalcinedCokeFeedInput, CircuitOperatingInput, simulate_grinding
from green_cooling_model import GreenCoolingProcessInput, UpstreamGreenBlockInput, simulate_green_cooling
from preheating_kneading_model import CoalTarPitchInput, simulate_preheating_kneading
from preheating_kneading_model.pitch_rheology import pitch_viscosity_model
from shaft_calciner_model import OperatingInput, simulate_calciner
from vibro_forming_model import simulate_vibro_forming


class TestP2MechanisticAndVRM(unittest.TestCase):
    def test_vrm_vs_ball_mill_density_parity_and_better_uniformity(self):
        cfg_vrm = FullChainConfig(
            baghouse_dosing=DosingAndBlendingInput(dosing_mode="loss_in_weight_feeder"),
            grinding_op=CircuitOperatingInput(
                mill_type="vertical_roller_mill",
                Q_air_m3_h=28000.0,
                target_minus_75um_pct=65.0,
                auto_tune_separator_rpm=True,
            ),
        )
        cfg_bm = FullChainConfig(
            baghouse_dosing=DosingAndBlendingInput(dosing_mode="loss_in_weight_feeder"),
            grinding_op=CircuitOperatingInput(
                mill_type="ball_mill",
                Q_air_m3_h=18000.0,
                target_minus_75um_pct=65.0,
                auto_tune_separator_rpm=True,
            ),
        )
        res_vrm = run_full_chain(cfg_vrm)
        res_bm = run_full_chain(cfg_bm)

        # Comparable baked anode bulk density (~1.535-1.555 g/cm3, within 0.006 g/cm3)
        self.assertGreater(res_vrm.kpis["babd_g_cm3"], 1.530)
        self.assertLess(abs(res_vrm.kpis["babd_g_cm3"] - res_bm.kpis["babd_g_cm3"]), 0.006)

        # VRM dynamic cage classifier gives sharper top-size cut (lower D90) and tighter RR uniformity n
        self.assertLess(res_vrm.stage02_grinding.D90_um, res_bm.stage02_grinding.D90_um)
        self.assertGreater(res_vrm.stage02_grinding.rosin_rammler_n, res_bm.stage02_grinding.rosin_rammler_n)

        # VRM retains genuine lower power and 10x lower Fe wear
        self.assertLess(res_vrm.stage02_grinding.specific_energy_kWh_t, 0.72 * res_bm.stage02_grinding.specific_energy_kWh_t)
        self.assertLess(res_vrm.stage02_grinding.delta_Fe_wear_ppm, 0.20 * res_bm.stage02_grinding.delta_Fe_wear_ppm)

        # Batch-to-batch uniformity: VRM online VFD classifier achieves lower BABD std than open-loop ball mill
        rep_vrm = simulate_batch_statistics(base_cfg=cfg_vrm, mode="lhs_monte_carlo", n_blocks=90, seed=42)
        rep_bm = simulate_batch_statistics(base_cfg=cfg_bm, mode="lhs_monte_carlo", n_blocks=90, seed=42)
        self.assertLess(rep_vrm.metric_stats["babd_g_cm3"].std, rep_bm.metric_stats["babd_g_cm3"].std)

    def test_bond_work_index_and_ssa_separation(self):
        op_60 = CircuitOperatingInput(mill_type="vertical_roller_mill", target_minus_75um_pct=60.0, auto_tune_separator_rpm=True)
        op_72 = CircuitOperatingInput(mill_type="vertical_roller_mill", target_minus_75um_pct=72.0, auto_tune_separator_rpm=True)
        out_60 = simulate_grinding(op=op_60)
        out_72 = simulate_grinding(op=op_72)

        # Finer product -> smaller P80 -> strictly higher Bond specific energy
        self.assertLess(out_72.P80_um, out_60.P80_um)
        self.assertGreater(out_72.specific_energy_kWh_t, out_60.specific_energy_kWh_t)
        self.assertEqual(out_60.bond_wi_source, "estimated_from_hgi")
        self.assertLess(out_60.geometric_ssa_cm2_g, out_60.blaine_ssa_cm2_g)

        # Measured Wi override scales energy directly and tags source="measured"
        out_hard = simulate_grinding(feed=CalcinedCokeFeedInput(bond_work_index_kWh_t=28.0), op=op_60)
        self.assertEqual(out_hard.bond_wi_source, "measured")
        self.assertEqual(out_hard.bond_wi_kWh_t, 28.0)
        self.assertGreater(out_hard.specific_energy_kWh_t, out_60.specific_energy_kWh_t)

    def test_calciner_htt_dominates_over_residence_time(self):
        # Compare thermally equilibrated bed at >2x soak time (M_dis 48 -> 30 kg/h, same flue T)
        # against +90 C peak temperature at M_dis=48 kg/h: peak temperature dominates > 4x over residence time.
        base = simulate_calciner(op=OperatingInput(T_flue_2_C=1260.0, T_flue_8_C=1300.0, M_dis_kg_h=48.0))
        longer_tau = simulate_calciner(op=OperatingInput(T_flue_2_C=1260.0, T_flue_8_C=1300.0, M_dis_kg_h=30.0))
        higher_T = simulate_calciner(op=OperatingInput(T_flue_2_C=1350.0, T_flue_8_C=1390.0, M_dis_kg_h=48.0))

        dLc_tau = longer_tau.Lc_mean_nm - base.Lc_mean_nm
        dLc_T = higher_T.Lc_mean_nm - base.Lc_mean_nm
        self.assertGreater(dLc_tau, 0.0)
        self.assertGreater(dLc_T, 4.0 * dLc_tau)

    def test_three_point_pitch_vft_and_estimated_tag(self):
        out_est = simulate_preheating_kneading(pitch=CoalTarPitchInput(viscosity_mode="vft_from_sp"))
        self.assertTrue(out_est.viscosity_is_estimated)
        self.assertIn("估算", out_est.viscosity_model_label)

        pitch_3pt = CoalTarPitchInput(
            softening_point_C=110.0,
            equiviscous_sp_Pa_s=1000.0,
            viscosity_mode="lab_two_point",
            T_visc_1_C=160.0,
            visc_1_mPa_s=1450.0,
            T_visc_2_C=180.0,
            visc_2_mPa_s=420.0,
        )
        # Unaged 3-point curve reproduces all 3 anchor points accurately
        self.assertAlmostEqual(pitch_viscosity_model(110.0, 110.0, pitch_3pt), 1000.0, delta=2.0)
        self.assertAlmostEqual(pitch_viscosity_model(160.0, 110.0, pitch_3pt) * 1000.0, 1450.0, delta=1.0)
        self.assertAlmostEqual(pitch_viscosity_model(180.0, 110.0, pitch_3pt) * 1000.0, 420.0, delta=1.0)

        out_cal = simulate_preheating_kneading(pitch=pitch_3pt)
        self.assertFalse(out_cal.viscosity_is_estimated)
        self.assertIn("标定", out_cal.viscosity_model_label)

    def test_green_dual_porosity_and_sub_tg_cooling_stress(self):
        f_out = simulate_vibro_forming()
        self.assertGreater(f_out.green_interparticle_porosity_pct, 0.0)
        self.assertLess(f_out.green_interparticle_porosity_pct, f_out.green_total_porosity_pct)
        self.assertAlmostEqual(
            f_out.green_interparticle_porosity_pct + f_out.green_intraparticle_porosity_pct,
            f_out.green_total_porosity_pct,
            delta=0.02,
        )

        # Above Tg (~80.7 C), viscous relaxation prevents elastic quench thermal stress
        block = UpstreamGreenBlockInput(SP_effective_C=110.7)  # Tg = 80.7 C
        above_tg = simulate_green_cooling(
            block=block,
            proc=GreenCoolingProcessInput(
                cooling_mode="air_cooling",
                T_ambient_air_C=85.0,
                T_yard_ambient_C=85.0,
                t_air_cool_h=2.0,
                t_storage_yard_h=2.0,
            ),
        )
        self.assertEqual(above_tg.max_quench_stress_MPa, 0.0)
        self.assertEqual(above_tg.quench_thermal_shock_index, 0.0)

    def test_baking_four_term_mass_loss_and_bruggeman_resistivity(self):
        up = UpstreamGreenAnodeFullState(moisture_in_wt_pct=0.45, coke_residual_vm_wt_pct=0.38)
        op_low_k = RingFurnaceOperatingInput(in_situ_coking_factor=1.00)
        op_hi_k = RingFurnaceOperatingInput(in_situ_coking_factor=1.10)
        b_low = simulate_anode_baking(up=up, op=op_low_k)
        b_hi = simulate_anode_baking(up=up, op=op_hi_k)

        # Higher in-situ coking factor reduces pitch pyrolysis loss and raises BABD
        self.assertLess(b_hi.loss_pitch_pyrolysis_pct, b_low.loss_pitch_pyrolysis_pct)
        self.assertGreater(b_hi.babd_g_cm3, b_low.babd_g_cm3)

        # Exact 3-term dry mass loss sum + 4th moisture term
        dry_sum = (
            b_hi.loss_pitch_pyrolysis_pct
            + b_hi.loss_coke_residual_vm_pct
            + b_hi.loss_oxidation_burnoff_pct
        )
        self.assertAlmostEqual(b_hi.dry_mass_loss_pct, dry_sum, delta=0.02)
        self.assertAlmostEqual(b_hi.loss_moisture_evap_pct, 0.45, delta=0.005)
        self.assertGreater(b_hi.total_wet_mass_loss_pct, b_hi.dry_mass_loss_pct)

        # Under-baking lowers binder Lc, raising binder resistivity & Bruggeman total resistivity
        b_under = simulate_anode_baking(up=up, op=RingFurnaceOperatingInput(T_flue_target_C=1080.0, soaking_flue_h=16.0))
        self.assertLess(b_under.Lc_binder_coke_nm, b_hi.Lc_binder_coke_nm)
        self.assertGreater(b_under.rho_binder_coke_uOhm_m, b_hi.rho_binder_coke_uOhm_m)
        self.assertGreater(b_under.electrical_resistivity_uOhm_m, b_hi.electrical_resistivity_uOhm_m)


if __name__ == "__main__":
    unittest.main()
