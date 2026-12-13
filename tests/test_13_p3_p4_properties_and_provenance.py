"""Verification suite for v3 Phase P3 (new raw/baked properties & GABD switch) and Phase P4 (provenance & CIs)."""

import json
import unittest

from batch_statistics import (
    FullChainConfig,
    PARAMETER_PROVENANCE_LEDGER,
    PurchasedCPCInput,
    run_full_chain,
)
from green_cooling_model import (
    GreenCoolingProcessInput,
    UpstreamGreenBlockInput,
    simulate_green_cooling,
)
from tests.test_10_web_bridge_and_api import _MockRequestHandler


class TestP3P4PropertiesAndProvenance(unittest.TestCase):
    def test_nominal_thermomechanical_ranges_and_hasselman_identity(self):
        res = run_full_chain()
        s08 = res.stage08_baking

        self.assertTrue(3.5 <= s08.cte_20_300C_1e6_K <= 4.3)
        self.assertTrue(3.6 <= s08.thermal_conductivity_W_mK <= 5.0)
        self.assertTrue(8.5 <= s08.elastic_modulus_GPa <= 13.5)
        self.assertTrue(380.0 <= s08.thermal_shock_R_W_m <= 680.0)
        self.assertTrue(2.40 <= s08.baked_Lc_nm <= 2.85)

        # Verify Hasselman R = 1000 * (0.58 * flex) * (1 - 0.18) * k / (E * CTE)
        r_calc = (
            1000.0
            * (0.58 * s08.flexural_strength_MPa)
            * 0.82
            * s08.thermal_conductivity_W_mK
            / (s08.elastic_modulus_GPa * s08.cte_20_300C_1e6_K)
        )
        self.assertAlmostEqual(s08.thermal_shock_R_W_m, r_calc, delta=3.0)

    def test_shot_coke_raises_cte_and_degrades_thermal_shock(self):
        base = run_full_chain()
        cfg_shot = FullChainConfig()
        cfg_shot.green_coke.shot_coke_pct = 35.0
        shot = run_full_chain(cfg_shot)

        self.assertGreater(shot.stage01_calciner.coke_cte_1e6_K, base.stage01_calciner.coke_cte_1e6_K)
        self.assertGreater(shot.kpis["cte_20_300C_1e6_K"], base.kpis["cte_20_300C_1e6_K"] + 0.40)
        self.assertLess(shot.kpis["thermal_shock_R_W_m"], base.kpis["thermal_shock_R_W_m"])
        self.assertIn("HIGH_SHOT_COKE_CTE_RISK", shot.stage01_calciner.risk_flags)

    def test_purchased_cpc_vbd_override_shifts_packing_and_gabd(self):
        cfg_lo = FullChainConfig(
            coke_source_mode="purchased_cpc",
            purchased_cpc=PurchasedCPCInput(rho_vbd_g_cm3=0.82),
        )
        cfg_hi = FullChainConfig(
            coke_source_mode="purchased_cpc",
            purchased_cpc=PurchasedCPCInput(rho_vbd_g_cm3=0.91),
        )
        res_lo = run_full_chain(cfg_lo)
        res_hi = run_full_chain(cfg_hi)

        self.assertGreater(res_hi.stage04_proportioning.packing_fraction_Phi, res_lo.stage04_proportioning.packing_fraction_Phi)
        self.assertGreater(res_hi.kpis["gabd_g_cm3"], res_lo.kpis["gabd_g_cm3"])

    def test_nine_species_chemistry_including_silicon_closure(self):
        cfg = FullChainConfig()
        cfg.scrap_props.spent_butt_ratio = 0.5
        res = run_full_chain(cfg)
        chem = res.baked_chemistry

        for sp in ("Ash_wt_pct", "S_wt_pct", "V_ppm", "Ni_ppm", "Fe_ppm", "Na_ppm", "Ca_ppm", "Si_ppm", "F_ppm"):
            self.assertIn(sp, chem)

        s04 = res.stage04_proportioning
        m_skel = 100.0 - s04.remelted_old_pitch_kg_per_100kg
        w = cfg.pitch.actual_new_pitch_paste_wt_pct
        m_pitch = 100.0 * w / (100.0 - w) + s04.remelted_old_pitch_kg_per_100kg
        si_in = m_skel * s04.Si_blend_ppm + m_pitch * cfg.pitch.Si_ppm
        si_out = chem["basis_baked_kg"] * chem["Si_ppm"]
        self.assertAlmostEqual(si_in, si_out, delta=0.005 * si_in)

    def test_gabd_post_cooling_measurement_deducts_absorbed_water(self):
        sponge_block = UpstreamGreenBlockInput(
            gabd_measured_pre_cool_g_cm3=1.5200,
            green_block_dry_mass_kg=935.0,
            green_total_porosity_pct=20.5,
            pitch_excess_wt_pct=-1.05,
        )
        pre_out = simulate_green_cooling(
            block=sponge_block,
            proc=GreenCoolingProcessInput(gabd_measurement_point="pre_cooling"),
        )
        post_out = simulate_green_cooling(
            block=sponge_block,
            proc=GreenCoolingProcessInput(gabd_measurement_point="post_cooling"),
        )
        self.assertEqual(pre_out.water_deducted_for_gabd_kg, 0.0)
        self.assertGreater(post_out.moisture_into_baking_wt_pct, 2.0)
        self.assertGreater(post_out.water_deducted_for_gabd_kg, 20.0)
        # Uncorrected wet post-cooling density would be ~3% higher; effective dry GABD deducts water
        self.assertGreater(post_out.gabd_wet_apparent_post_cool_g_cm3, post_out.gabd_dry_post_cool_g_cm3 + 0.03)
        self.assertEqual(post_out.gabd_effective_dry_g_cm3, post_out.gabd_dry_post_cool_g_cm3)

    def test_provenance_ledger_and_empirical_confidence_intervals(self):
        self.assertGreaterEqual(len(PARAMETER_PROVENANCE_LEDGER), 15)
        for row in PARAMETER_PROVENANCE_LEDGER:
            for req in ("stage", "name", "unit", "typical_range", "default_val", "source", "nature", "confidence"):
                self.assertTrue(row.get(req), f"Missing {req} in provenance row {row}")

        res_est = run_full_chain()
        ci_est = res_est.output_confidence
        for key in (
            "babd_g_cm3",
            "electrical_resistivity_uOhm_m",
            "compressive_strength_MPa",
            "cte_20_300C_1e6_K",
            "thermal_conductivity_W_mK",
            "elastic_modulus_GPa",
            "thermal_shock_R_W_m",
        ):
            b = ci_est[key]
            self.assertLessEqual(b["ci_low"], b["point"])
            self.assertGreaterEqual(b["ci_high"], b["point"])
            if b["is_empirical"]:
                self.assertGreater(b["ci_high"], b["ci_low"])

        # Calibrating 3-point pitch viscosity and measured Bond Wi narrows confidence intervals
        cfg_cal = FullChainConfig(grinding_bond_wi_kWh_t=20.8)
        cfg_cal.pitch.viscosity_mode = "lab_two_point"
        res_cal = run_full_chain(cfg_cal)
        w_est_babd = ci_est["babd_g_cm3"]["ci_high"] - ci_est["babd_g_cm3"]["ci_low"]
        w_cal_babd = res_cal.output_confidence["babd_g_cm3"]["ci_high"] - res_cal.output_confidence["babd_g_cm3"]["ci_low"]
        self.assertLess(w_cal_babd, w_est_babd)
        self.assertEqual(res_cal.output_confidence["grinding_specific_energy_kWh_t"]["confidence"], "高")

        # HTTP defaults & KB chapter 11 check
        st, body = _MockRequestHandler("GET", "/api/mechanistic/defaults").dispatch()
        self.assertEqual(st, 200)
        payload = json.loads(body.decode("utf-8"))
        self.assertIn("provenance_ledger", payload)
        self.assertIn("output_confidence", payload["initial_result"])

        st_kb, kb_bytes = _MockRequestHandler("GET", "/kb_data.js").dispatch()
        self.assertEqual(st_kb, 200)
        self.assertIn("kb-11", kb_bytes.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
