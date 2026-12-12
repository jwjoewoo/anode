"""Golden benchmark tests for Stage 05: preheating_kneading_model."""

import unittest

from baghouse_dust_model import simulate_baghouse_dust
from preheating_kneading_model import (
    CoalTarPitchInput,
    KneaderAndCoolerInput,
    PreheaterInput,
    UpstreamRecipeStateInput,
    simulate_preheating_kneading,
)
from proportioning_packing_model import simulate_proportioning


class TestPreheatingKneadingGolden(unittest.TestCase):
    def test_case1_twin_shaft_continuous_standard(self):
        out = simulate_preheating_kneading()
        self.assertAlmostEqual(out.T_fine_pre_C, 163.0, delta=0.4)
        self.assertAlmostEqual(out.T_coarse_core_C, 159.5, delta=0.5)
        self.assertAlmostEqual(out.dT_core_lag_C, 3.4, delta=0.4)
        self.assertAlmostEqual(out.T_knead_hot_C, 174.6, delta=0.6)
        self.assertAlmostEqual(out.T_throat_C, 171.2, delta=0.6)
        self.assertAlmostEqual(out.SP_effective_C, 110.70, delta=0.08)
        self.assertAlmostEqual(out.eta_throat_Pa_s, 0.534, delta=0.025)
        self.assertAlmostEqual(out.pore_infiltration_efficiency_pct, 97.37, delta=0.8)
        self.assertAlmostEqual(out.false_free_pitch_L, 0.08, delta=0.03)
        self.assertAlmostEqual(out.specific_mixing_energy_kWh_t, 2.15, delta=0.05)
        self.assertAlmostEqual(out.effective_shear_stress_kPa, 3.21, delta=0.12)
        self.assertAlmostEqual(out.fines_dispersion_index_pct, 93.11, delta=1.5)
        self.assertAlmostEqual(out.white_spot_defect_pct, 0.66, delta=0.15)
        self.assertAlmostEqual(out.coarse_crushed_mass_pct, 0.76, delta=0.10)
        self.assertAlmostEqual(out.T_forming_inlet_C, 149.9, delta=0.8)
        self.assertAlmostEqual(out.residual_moisture_wt_pct, 0.038, delta=0.008)
        self.assertAlmostEqual(out.tau_yield_form_kPa, 9.95, delta=0.4)
        self.assertAlmostEqual(out.eta_paste_form_kPa_s, 0.36, delta=0.03)
        self.assertAlmostEqual(out.plasticity_index_pct, 76.1, delta=1.5)
        self.assertAlmostEqual(out.baking_bond_anchor_index_pct, 90.1, delta=1.5)
        self.assertEqual(out.risk_flags, [])

    def test_case2_intensive_mixer_standard(self):
        kc = KneaderAndCoolerInput(
            kneader_type="intensive_mixer",
            v_rotor_tip_m_s=14.0,
            tau_knead_min=3.5,
            T_jacket_C=172.0,
            water_spray_L_per_t_paste=11.0,
        )
        out = simulate_preheating_kneading(kc=kc)
        self.assertAlmostEqual(out.specific_mixing_energy_kWh_t, 5.80, delta=0.10)
        self.assertAlmostEqual(out.T_knead_hot_C, 182.0, delta=0.8)
        self.assertAlmostEqual(out.effective_shear_stress_kPa, 11.05, delta=0.3)
        self.assertAlmostEqual(out.fines_dispersion_index_pct, 100.0, delta=0.1)
        self.assertAlmostEqual(out.white_spot_defect_pct, 0.00, delta=0.02)
        self.assertAlmostEqual(out.pore_infiltration_efficiency_pct, 97.22, delta=0.8)
        self.assertAlmostEqual(out.coarse_crushed_mass_pct, 2.89, delta=0.20)
        self.assertAlmostEqual(out.post_knead_minus_75um_pct, 20.93, delta=0.25)
        self.assertAlmostEqual(out.T_forming_inlet_C, 154.2, delta=0.8)
        self.assertAlmostEqual(out.tau_yield_form_kPa, 7.99, delta=0.4)
        self.assertAlmostEqual(out.plasticity_index_pct, 81.1, delta=1.2)
        self.assertAlmostEqual(out.baking_bond_anchor_index_pct, 95.0, delta=1.5)
        self.assertEqual(out.risk_flags, [])

    def test_case3_preheater_cold_core_thermal_lag(self):
        pre = PreheaterInput(T_preheat_meas_C=160.0, tau_preheat_min=3.2, moisture_dry_mix_wt_pct=0.85)
        out = simulate_preheating_kneading(pre=pre)
        self.assertAlmostEqual(out.T_fine_pre_C, 183.3, delta=1.0)
        self.assertAlmostEqual(out.T_coarse_core_C, 100.2, delta=1.5)
        self.assertAlmostEqual(out.dT_core_lag_C, 83.1, delta=1.8)
        self.assertAlmostEqual(out.T_throat_C, 141.1, delta=1.0)
        self.assertAlmostEqual(out.eta_throat_Pa_s, 6.286, delta=0.35)
        self.assertAlmostEqual(out.pore_infiltration_efficiency_pct, 65.34, delta=1.5)
        self.assertAlmostEqual(out.false_free_pitch_L, 1.03, delta=0.08)
        self.assertAlmostEqual(out.T_forming_inlet_C, 128.5, delta=1.0)
        self.assertAlmostEqual(out.tau_yield_form_kPa, 24.86, delta=1.2)
        self.assertAlmostEqual(out.plasticity_index_pct, 48.1, delta=2.0)
        self.assertAlmostEqual(out.baking_bond_anchor_index_pct, 64.9, delta=2.0)
        for flag in (
            "PREHEATER_COLD_CORE_THERMAL_LAG",
            "FALSE_OVERPITCHING_PORE_STARVATION",
            "STIFF_PASTE_UNDERCOMPACTION_RISK",
        ):
            self.assertIn(flag, out.risk_flags)

    def test_case4_mesophase_qi_blocking_and_white_spot_defect(self):
        up = UpstreamRecipeStateInput(
            wt_baghouse_dust_pct=10.0,
            wt_mill_fines_pct=17.0,
            agglomerate_yield_stress_kPa=4.60,
        )
        pitch = CoalTarPitchInput(QI_wt_pct=15.5, mesophase_QI_wt_pct=5.5, TI_wt_pct=30.0)
        out = simulate_preheating_kneading(up=up, pitch=pitch)
        self.assertAlmostEqual(out.T_knead_hot_C, 174.6, delta=0.6)
        self.assertAlmostEqual(out.pore_infiltration_efficiency_pct, 53.83, delta=1.5)
        self.assertAlmostEqual(out.false_free_pitch_L, 1.38, delta=0.08)
        self.assertAlmostEqual(out.fines_dispersion_index_pct, 70.23, delta=2.0)
        self.assertAlmostEqual(out.white_spot_defect_pct, 5.35, delta=0.4)
        self.assertAlmostEqual(out.baking_bond_anchor_index_pct, 37.6, delta=2.0)
        for flag in (
            "FALSE_OVERPITCHING_PORE_STARVATION",
            "QI_PORE_THROAT_CAKE_BLOCKING",
            "UNDISPERSED_FINES_WHITE_SPOT_DEFECT",
        ):
            self.assertIn(flag, out.risk_flags)

    def test_case5_over_kneading_crushing_dryout_and_steam(self):
        up = UpstreamRecipeStateInput(
            porosity_coke_pct=32.0,
            V_pore_infil_L=4.60,
            V_void_fill_L=8.85,
        )
        kc = KneaderAndCoolerInput(
            kneader_type="intensive_mixer",
            v_rotor_tip_m_s=20.0,
            tau_knead_min=5.5,
            T_jacket_C=172.0,
            water_spray_L_per_t_paste=28.0,
            exhaust_suction_kPa=0.20,
        )
        out = simulate_preheating_kneading(up=up, kc=kc)
        self.assertAlmostEqual(out.specific_mixing_energy_kWh_t, 17.01, delta=0.3)
        self.assertAlmostEqual(out.T_knead_hot_C, 209.1, delta=1.2)
        self.assertAlmostEqual(out.SP_effective_C, 113.58, delta=0.15)
        self.assertAlmostEqual(out.coarse_crushed_mass_pct, 18.58, delta=0.8)
        self.assertAlmostEqual(out.post_knead_minus_75um_pct, 24.65, delta=0.4)
        self.assertAlmostEqual(out.post_knead_external_area_m2, 16119.0, delta=250.0)
        self.assertAlmostEqual(out.tau_yield_form_kPa, 21.98, delta=1.2)
        self.assertAlmostEqual(out.plasticity_index_pct, 52.3, delta=2.0)
        self.assertAlmostEqual(out.residual_moisture_wt_pct, 1.098, delta=0.08)
        for flag in (
            "OVER_KNEADING_AGGREGATE_CRUSHING_DRYOUT",
            "RESIDUAL_STEAM_SPRINGBACK_CRACK_RISK",
            "PITCH_THERMAL_AGING_LIGHT_OIL_LOSS",
        ):
            self.assertIn(flag, out.risk_flags)

        # Verify cascade adapter from Stage 03 + Stage 04
        p_out = simulate_proportioning()
        b_out = simulate_baghouse_dust()
        up_casc = UpstreamRecipeStateInput.from_upstream_outputs(p_out, b_out)
        out_casc = simulate_preheating_kneading(up=up_casc)
        self.assertGreater(out_casc.baking_bond_anchor_index_pct, 85.0)


if __name__ == "__main__":
    unittest.main()
