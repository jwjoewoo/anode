"""Tests for Stage 01b crushing & screening, baked-scrap butt ratio and element mass balance."""

import unittest

from batch_statistics import FullChainConfig, run_full_chain
from crushing_screening_model import ScreeningInput, simulate_screening
from proportioning_packing_model.grid_40bin import EDGES_40, passing_fraction_40


class TestCrushingScreening(unittest.TestCase):
    def test_mass_balance_and_efficiency(self):
        out = simulate_screening()
        self.assertAlmostEqual(out.mass_balance_error_t, 0.0, places=9)
        self.assertAlmostEqual(sum(out.bin_mass_t.values()), 100.0, places=6)
        self.assertAlmostEqual(sum(out.true_class_mass_t.values()), 100.0, places=6)
        self.assertAlmostEqual(out.screen_feed_t, 115.0, places=6)
        self.assertAlmostEqual(out.circulating_load_pct, 15.0, places=6)
        # Default matrix: coarse bin 88/9/3, medium bin 0/88/12, fine bin 0/0/100; shares 33/22/45
        self.assertAlmostEqual(out.true_class_mass_t["coarse"], 33.0 * 0.88, places=3)
        self.assertAlmostEqual(out.true_class_mass_t["medium"], 33.0 * 0.09 + 22.0 * 0.88, places=3)
        self.assertAlmostEqual(out.screening_efficiency_pct["coarse"], 100.0, places=2)
        exp_fine_eff = 100.0 * 45.0 / (33.0 * 0.03 + 22.0 * 0.12 + 45.0)
        self.assertAlmostEqual(out.screening_efficiency_pct["fine"], exp_fine_eff, places=1)
        self.assertEqual(out.risk_flags, [])

    def test_bin_psd_respects_boundaries(self):
        out = simulate_screening(ScreeningInput(d1_mm=10.0, d2_mm=6.0, d3_mm=2.0, P_a=[100.0, 0.0, 0.0]))
        # Pure coarse bin: no mass in grid bins lying fully below 6 mm or fully above 10 mm
        below = sum(w for i, w in enumerate(out.psd_a_40) if EDGES_40[i] <= 6000.0)
        above = sum(w for i, w in enumerate(out.psd_a_40) if EDGES_40[i + 1] >= 10000.0)
        self.assertAlmostEqual(below, 0.0, places=9)
        self.assertAlmostEqual(above, 0.0, places=9)
        self.assertAlmostEqual(sum(out.psd_a_40), 1.0, places=9)
        self.assertEqual(out.class_bounds_mm["coarse"], [6.0, 10.0])

    def test_dust_loss_and_normalization(self):
        out = simulate_screening(ScreeningInput(dust_loss_pct=2.0, share_a_pct=30, share_b_pct=30, share_c_pct=30))
        self.assertAlmostEqual(out.dust_to_baghouse_t, 2.0, places=6)
        self.assertAlmostEqual(out.product_total_t, 98.0, places=6)
        self.assertAlmostEqual(out.mass_balance_error_t, 0.0, places=9)
        self.assertIn("SCREEN_SHARES_NORMALIZED", out.risk_flags)

    def test_chain_screening_supply_and_mill_feed(self):
        res = run_full_chain()
        sup = res.screening_supply
        # Surpluses close to zero-sum (product fully allocated to recipe streams)
        self.assertAlmostEqual(sup["surplus_a_t"] + sup["surplus_b_t"] + sup["surplus_c_t"], 0.0, places=3)
        self.assertGreater(sup["mill_draw_from_c_pct"], 0.0)
        self.assertEqual(res.stage02_grinding.N_sep_rpm_used > 0, True)
        self.assertAlmostEqual(res.stage02_grinding.minus_75um_pct, 65.0, delta=0.1)

    def test_more_misplaced_fines_shift_recipe_finer(self):
        base = run_full_chain()
        cfg = FullChainConfig()
        cfg.screening.P_a = [70.0, 15.0, 15.0]
        cfg.screening.P_b = [0.0, 70.0, 30.0]
        dirty = run_full_chain(cfg)
        self.assertGreater(dirty.stage04_proportioning.cold_minus_75um_pct + 0.0, base.stage04_proportioning.cold_minus_75um_pct - 1e-9)
        self.assertLess(dirty.stage00_screening.screening_efficiency_pct["fine"], base.stage00_screening.screening_efficiency_pct["fine"])


class TestButtRatioAndElementBalance(unittest.TestCase):
    def test_butt_ratio_raises_na_and_f(self):
        clean = run_full_chain()
        cfg = FullChainConfig()
        cfg.scrap_props.spent_butt_ratio = 0.5
        dirty = run_full_chain(cfg)
        self.assertEqual(clean.baked_chemistry["F_ppm"], 0.0)
        self.assertGreater(dirty.baked_chemistry["F_ppm"], 0.0)
        self.assertGreater(dirty.baked_chemistry["Na_ppm"], clean.baked_chemistry["Na_ppm"])
        self.assertGreaterEqual(clean.kpis["co2_reactivity_residue_pct"], dirty.kpis["co2_reactivity_residue_pct"])

    def test_nonvolatile_element_closure(self):
        res = run_full_chain()
        chem = res.baked_chemistry
        cfg = FullChainConfig()
        s04 = res.stage04_proportioning
        m_skel = 100.0 - s04.remelted_old_pitch_kg_per_100kg
        w = cfg.pitch.actual_new_pitch_paste_wt_pct
        m_pitch = 100.0 * w / (100.0 - w) + s04.remelted_old_pitch_kg_per_100kg
        ash_in = m_skel * s04.Ash_blend_wt_pct + m_pitch * cfg.pitch.Ash_wt_pct
        ash_out = chem["basis_baked_kg"] * chem["Ash_wt_pct"]
        self.assertAlmostEqual(ash_in, ash_out, delta=0.01 * ash_in)
        # Baking removes mass, so non-volatile concentrations rise vs. dry skeleton blend
        self.assertGreater(chem["Ash_wt_pct"], s04.Ash_blend_wt_pct * m_skel / (m_skel + m_pitch))


if __name__ == "__main__":
    unittest.main()
