"""Unit tests for the Prebaked Anode Simulation Engine."""

from copy import deepcopy
import math
import unittest

from engine import DEFAULT_CONFIG, PRESETS, compare_scenarios, optimize_formulation, run_simulation


class TestAnodeSimulationEngine(unittest.TestCase):
    def test_mass_balance_closure_both_feed_modes(self):
        for mode in ("green_coke", "purchased_cpc"):
            cfg = deepcopy(DEFAULT_CONFIG)
            cfg["materials"]["coke_feed_mode"] = mode
            res = run_simulation(cfg)
            mb = res["process"]["mass_balance"]

            # Total raw input minus all losses must equal 1.0000 t qualified baked anode
            closure = mb["total_raw_input_t"] - mb["total_losses_t"]
            self.assertAlmostEqual(closure, 1.0000, places=3, msg=f"Mass closure failed for {mode}")

            if mode == "purchased_cpc":
                self.assertEqual(mb["green_coke_t"], 0.0)
                self.assertEqual(mb["calc_loss_t"], 0.0)
                self.assertGreater(mb["cpc_purchased_t"], 0.5)
            else:
                self.assertEqual(mb["cpc_purchased_t"], 0.0)
                self.assertGreater(mb["green_coke_t"], mb["cpc_needed_t"])

    def test_exact_physical_identities(self):
        res = run_simulation(DEFAULT_CONFIG)
        qm = res["quality"]["metrics"]
        phys = res["process"]["physical_states"]

        expected_babd = phys["gabd_g_cm3"] * (1.0 - phys["baking_weight_loss_frac"]) / (
            1.0 - phys["baking_vol_shrinkage_frac"]
        )
        self.assertAlmostEqual(qm["babd_g_cm3"], expected_babd, places=3)

        expected_porosity = (1.0 - qm["babd_g_cm3"] / qm["real_density_g_cm3"]) * 100.0
        self.assertAlmostEqual(qm["total_porosity_pct"], expected_porosity, places=1)

    def test_sensitivity_and_monotonicity(self):
        base = run_simulation(DEFAULT_CONFIG)

        # 1. Higher Na/Ca drops CO2 reactivity
        cfg_na = deepcopy(DEFAULT_CONFIG)
        cfg_na["materials"]["butts"]["na_ppm"] = 1800.0
        res_na = run_simulation(cfg_na)
        self.assertLess(
            res_na["quality"]["metrics"]["co2_reactivity_residue_pct"],
            base["quality"]["metrics"]["co2_reactivity_residue_pct"],
        )

        # 2. Higher V/Ni drops air reactivity
        cfg_v = deepcopy(DEFAULT_CONFIG)
        cfg_v["materials"]["coke_a"]["v_ppm"] = 550.0
        cfg_v["materials"]["coke_a"]["ni_ppm"] = 450.0
        res_v = run_simulation(cfg_v)
        self.assertLess(
            res_v["quality"]["metrics"]["air_reactivity_residue_pct"],
            base["quality"]["metrics"]["air_reactivity_residue_pct"],
        )

        # 3. Faster 250-550 C heating rate raises crack risk
        cfg_rate = deepcopy(DEFAULT_CONFIG)
        cfg_rate["process"]["baking"]["heating_rate_250_550_c_h"] = 18.0
        res_rate = run_simulation(cfg_rate)
        self.assertGreater(
            res_rate["quality"]["metrics"]["crack_risk_index"],
            base["quality"]["metrics"]["crack_risk_index"],
        )

        # 4. Higher baking temp lowers resistivity and raises gas consumption
        cfg_temp = deepcopy(DEFAULT_CONFIG)
        cfg_temp["process"]["baking"]["max_temp_c"] = 1210.0
        res_temp = run_simulation(cfg_temp)
        self.assertLess(
            res_temp["quality"]["metrics"]["resistivity_uohm_m"],
            base["quality"]["metrics"]["resistivity_uohm_m"],
        )
        self.assertGreater(
            res_temp["process"]["energy_balance"]["baking_gas_nm3"],
            base["process"]["energy_balance"]["baking_gas_nm3"],
        )

        # 5. Higher sulfur raises environmental desulfurization cost
        cfg_s = deepcopy(DEFAULT_CONFIG)
        cfg_s["materials"]["coke_a"]["sulfur_pct"] = 4.2
        res_s = run_simulation(cfg_s)
        self.assertGreater(
            res_s["cost"]["subtotals"]["environmental_rmb_t"],
            base["cost"]["subtotals"]["environmental_rmb_t"],
        )

    def test_all_presets_realistic_ranges(self):
        for preset_id, preset in PRESETS.items():
            res = run_simulation(preset["config"])
            m = res["quality"]["metrics"]
            c = res["cost"]["total_cost_rmb_t"]

            self.assertTrue(1.45 <= m["babd_g_cm3"] <= 1.65, f"{preset_id} BABD out of range: {m['babd_g_cm3']}")
            self.assertTrue(40.0 <= m["resistivity_uohm_m"] <= 80.0, f"{preset_id} res out of range: {m['resistivity_uohm_m']}")
            self.assertTrue(3000.0 <= c <= 7000.0, f"{preset_id} cost out of range: {c}")

    def test_optimizers(self):
        # Pitch optimizer
        cfg_bad_pitch = deepcopy(DEFAULT_CONFIG)
        cfg_bad_pitch["materials"]["pitch"]["ratio_pct"] = 17.2
        opt_pitch = optimize_formulation(cfg_bad_pitch, mode="pitch")
        self.assertTrue(12.5 <= opt_pitch["optimized_config"]["materials"]["pitch"]["ratio_pct"] <= 16.5)
        self.assertLess(
            opt_pitch["result"]["quality"]["metrics"]["crack_risk_index"],
            run_simulation(cfg_bad_pitch)["quality"]["metrics"]["crack_risk_index"],
        )

        # Min-cost constrained optimizer
        base_res = run_simulation(DEFAULT_CONFIG)
        opt_cost = optimize_formulation(DEFAULT_CONFIG, mode="min_cost")
        self.assertTrue(opt_cost["feasible"])
        self.assertLessEqual(opt_cost["result"]["cost"]["total_cost_rmb_t"], base_res["cost"]["total_cost_rmb_t"] + 1e-3)
        f = opt_cost["optimized_config"]["formulation"]
        frac_sum = f["coarse_4_12_pct"] + f["medium_1_4_pct"] + f["fine_0075_1_pct"] + f["dust_lt_0075_pct"]
        self.assertAlmostEqual(frac_sum, 100.0, places=1)
        self.assertFalse(math.isnan(opt_cost["result"]["cost"]["total_cost_rmb_t"]))

    def test_what_if_comparison(self):
        base = run_simulation(PRESETS["standard"]["config"])
        alt = run_simulation(PRESETS["high_sulfur_cost"]["config"])
        comp = compare_scenarios(alt, base)
        self.assertIsNotNone(comp)
        self.assertEqual(len(comp["kpis"]), 8)


if __name__ == "__main__":
    unittest.main()
