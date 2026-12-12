"""Integration and benchmark tests for Stage 09: batch_statistics full-chain & QC sampling."""

import math
import time
import unittest

from baghouse_dust_model import DosingAndBlendingInput
from batch_statistics import (
    FullChainConfig,
    PurchasedCPCInput,
    QCSamplingConfig,
    run_full_chain,
    simulate_batch_statistics,
)


class TestFullChainAndBatchStatistics(unittest.TestCase):
    def test_full_chain_both_coke_modes_and_speed(self):
        t0 = time.perf_counter()
        res_green = run_full_chain(FullChainConfig(coke_source_mode="green_coke_calcination"))
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(dt_ms, 50.0, f"Single chain too slow: {dt_ms:.1f} ms")
        self.assertEqual(res_green.coke_source_mode, "green_coke_calcination")
        self.assertAlmostEqual(res_green.kpis["babd_g_cm3"], 1.538, delta=0.015)
        self.assertAlmostEqual(res_green.kpis["electrical_resistivity_uOhm_m"], 54.7, delta=3.0)
        self.assertGreater(res_green.kpis["co2_reactivity_residue_pct"], 85.0)

        cfg_cpc = FullChainConfig(
            coke_source_mode="purchased_cpc",
            purchased_cpc=PurchasedCPCInput(
                rho_true_mean_g_cm3=2.055,
                porosity_particle_pct=21.0,
                S_out_wt_pct=2.4,
            ),
        )
        res_cpc = run_full_chain(cfg_cpc)
        self.assertEqual(res_cpc.coke_source_mode, "purchased_cpc")
        self.assertEqual(res_cpc.stage01_calciner.Q_cw_per_pot_kW, 0.0)
        self.assertTrue(1.45 <= res_cpc.kpis["babd_g_cm3"] <= 1.62)

    def test_sigma_point_fast_uncertainty_and_variance_attribution(self):
        t0 = time.perf_counter()
        rep = simulate_batch_statistics(mode="sigma_point")
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 0.5, f"Sigma-point mode took {elapsed:.3f}s")
        self.assertGreater(len(rep.variance_drivers), 5)
        share_sum = sum(d["variance_share_pct"] for d in rep.variance_drivers)
        self.assertAlmostEqual(share_sum, 100.0, delta=1.5)
        for k, st in rep.metric_stats.items():
            self.assertFalse(math.isnan(st.mean), f"NaN mean for {k}")
            self.assertGreaterEqual(st.std, 0.0)

    def test_lhs_monte_carlo_jensen_shift_and_qc_false_pass_risk(self):
        # Simulate an unstable line with rotary-valve baghouse flushing & higher raw moisture/sulfur spread
        cfg_noisy = FullChainConfig(
            baghouse_dosing=DosingAndBlendingInput(dosing_mode="rotary_valve_silo"),
        )
        t0 = time.perf_counter()
        rep_n5 = simulate_batch_statistics(
            base_cfg=cfg_noisy,
            mode="lhs_monte_carlo",
            n_blocks=160,
            qc_config=QCSamplingConfig(sample_size_n=5, n_inspection_trials=500, seed=7),
            seed=42,
        )
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 4.0, f"LHS Monte Carlo (160 blocks) took {elapsed:.2f}s")

        # Verify 16-bin histogram integrity and finite Cpk
        babd_st = rep_n5.metric_stats["babd_g_cm3"]
        self.assertEqual(len(babd_st.hist_counts), 16)
        self.assertEqual(sum(babd_st.hist_counts), 160)
        self.assertEqual(len(babd_st.hist_edges), 17)
        self.assertIsNotNone(babd_st.cpk)

        # Nonlinear Jensen shift: rotary valve flushing + top pit chilling degrades batch mean below nominal
        self.assertLess(babd_st.mean, babd_st.nominal)
        self.assertLess(rep_n5.batch_qualified_yield_pct, 95.0)

        # Increasing QC sample size n from 5 to 25 must reduce false-pass risk on a defective lot
        rep_n25 = simulate_batch_statistics(
            base_cfg=cfg_noisy,
            mode="lhs_monte_carlo",
            n_blocks=160,
            qc_config=QCSamplingConfig(sample_size_n=25, n_inspection_trials=500, seed=7),
            seed=42,
        )
        self.assertIsNotNone(rep_n5.qc_sampling)
        self.assertIsNotNone(rep_n25.qc_sampling)
        self.assertGreater(rep_n5.qc_sampling.false_pass_risk_pct, rep_n25.qc_sampling.false_pass_risk_pct)


if __name__ == "__main__":
    unittest.main()
