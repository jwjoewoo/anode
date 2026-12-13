"""Golden benchmark tests for Stage 01: shaft_calciner_model.

Re-baselined (v3 co-current calibration):
- Default Chinese co-current shaft calciner operates with Layer 2 combustion peak (1320 C)
  and Layer 8 exhaust exit (1000 C) at 68 kg/h per pot (~1.63 t/day per pot).
- Core peaks at ~1210 C in Layers 3-5 (t_soak_1200_core ~4.5 h, RD ~2.059 g/cm3) before
  cooling smoothly to ~1118 C at Layer 8 exit prior to the water-cooling jacket.
"""

import unittest

from shaft_calciner_model import (
    FurnaceGeometryInput,
    GreenCokeInput,
    OperatingInput,
    simulate_calciner,
)


class TestShaftCalcinerGolden(unittest.TestCase):
    def test_case1_normal_baseline(self):
        out = simulate_calciner()
        self.assertAlmostEqual(out.T_peak_wall_C, 1218.8, delta=5.0)
        self.assertAlmostEqual(out.T_peak_core_C, 1210.3, delta=5.0)
        self.assertAlmostEqual(out.T_heat_exit_wall_C, 1078.6, delta=5.0)
        self.assertAlmostEqual(out.T_heat_exit_core_C, 1117.9, delta=5.0)
        self.assertAlmostEqual(out.T_discharge_mean_C, 118.6, delta=5.0)
        self.assertAlmostEqual(out.Q_cw_per_pot_kW, 28.40, delta=1.0)
        self.assertAlmostEqual(out.rho_true_mean_g_cm3, 2.0594, delta=0.005)
        self.assertAlmostEqual(out.rho_true_core_g_cm3, 2.0579, delta=0.005)
        self.assertAlmostEqual(out.rho_true_wall_g_cm3, 2.0626, delta=0.005)
        self.assertEqual(out.under_calcined_pct, 0.0)
        self.assertAlmostEqual(out.Lc_mean_nm, 2.638, delta=0.04)
        self.assertAlmostEqual(out.rho_vbd_g_cm3, 0.865, delta=0.012)
        self.assertAlmostEqual(out.porosity_particle_pct, 20.77, delta=0.8)
        self.assertAlmostEqual(out.resistivity_powder_uOhm_m, 511.0, delta=12.0)
        self.assertAlmostEqual(out.S_out_wt_pct, 1.95, delta=0.05)
        self.assertAlmostEqual(out.desulfurization_pct, 22.9, delta=1.5)
        self.assertAlmostEqual(out.t_soak_1200_core_h, 4.54, delta=0.3)
        self.assertEqual(out.risk_flags, [])

    def test_case2_bimodal_under_calcined_trap(self):
        coke = GreenCokeInput(moisture_wt_pct=8.5, d_p_mean_mm=6.2, fines_lt_1mm_pct=18.0)
        op = OperatingInput(T_flue_2_C=1310.0, T_flue_8_C=1350.0, M_dis_kg_h=93.5)
        geom = FurnaceGeometryInput(R_fouling=0.008, wall_slip_factor=0.30)
        out = simulate_calciner(coke=coke, op=op, geom=geom)

        self.assertAlmostEqual(out.T_heat_exit_wall_C, 1241.8, delta=6.0)
        self.assertAlmostEqual(out.T_heat_exit_core_C, 1159.0, delta=8.0)
        self.assertEqual(out.t_soak_1200_core_h, 0.0)
        self.assertAlmostEqual(out.rho_true_mean_g_cm3, 2.0316, delta=0.008)
        self.assertAlmostEqual(out.rho_true_wall_g_cm3, 2.0648, delta=0.006)
        self.assertAlmostEqual(out.rho_true_core_g_cm3, 2.0063, delta=0.008)
        self.assertAlmostEqual(out.under_calcined_pct, 39.1, delta=5.0)
        self.assertAlmostEqual(out.T_discharge_mean_C, 243.9, delta=8.0)
        self.assertAlmostEqual(out.resistivity_powder_uOhm_m, 590.3, delta=18.0)
        for flag in ("CORE_UNDER_CALCINED", "BIMODAL_SHRINKAGE_TRAP", "HOT_DISCHARGE_OXIDATION"):
            self.assertIn(flag, out.risk_flags)

    def test_case3_high_sulfur_puffing_paradox(self):
        coke = GreenCokeInput(S_db_wt_pct=4.8, V_ppm=550.0)
        op = OperatingInput(T_flue_2_C=1345.0, T_flue_8_C=1390.0, M_dis_kg_h=95.0)
        out = simulate_calciner(coke=coke, op=op)

        self.assertAlmostEqual(out.rho_true_mean_g_cm3, 2.0730, delta=0.006)
        self.assertAlmostEqual(out.resistivity_powder_uOhm_m, 455.9, delta=15.0)
        self.assertAlmostEqual(out.desulfurization_pct, 36.4, delta=2.5)
        self.assertAlmostEqual(out.S_out_wt_pct, 3.55, delta=0.10)
        self.assertAlmostEqual(out.porosity_particle_pct, 37.28, delta=1.5)
        self.assertAlmostEqual(out.rho_vbd_g_cm3, 0.689, delta=0.015)
        self.assertIn("HIGH_S_PUFFING_ALERT", out.risk_flags)

    def test_case4_calorimetric_fouling_inversion_and_multipot_cv(self):
        true_out = simulate_calciner(geom=FurnaceGeometryInput(R_fouling=0.045))
        q_cw_w = true_out.Q_cw_per_pot_kW * 1000.0
        q_flow_m3_h = 100.0
        m_dot_cw = q_flow_m3_h * 1000.0 / 3600.0
        t_cw_out_synth = 32.0 + (q_cw_w * 28 * 0.93) / (m_dot_cw * 4184.0)

        inv_op = OperatingInput(
            T_cw_in_C=32.0,
            T_cw_out_C=t_cw_out_synth,
            Q_cw_m3_h_total=q_flow_m3_h,
            auto_calibrate_fouling=True,
        )
        inv_out = simulate_calciner(op=inv_op, geom=FurnaceGeometryInput(R_fouling=0.006))
        self.assertAlmostEqual(inv_out.R_fouling_used, 0.045, delta=0.001)
        self.assertIn("WALL_FOULING_SEVERE", inv_out.risk_flags)
        self.assertIn("CORE_UNDER_CALCINED", inv_out.risk_flags)

        # Multi-pot flow maldistribution increases RD variance
        single = simulate_calciner(geom=FurnaceGeometryInput(pot_flow_cv=0.0))
        multi = simulate_calciner(geom=FurnaceGeometryInput(pot_flow_cv=0.10))
        self.assertGreater(multi.rho_true_std_g_cm3, single.rho_true_std_g_cm3)


if __name__ == "__main__":
    unittest.main()
