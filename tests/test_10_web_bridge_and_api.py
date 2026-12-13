"""Integration tests for Phase 2 mechanistic web bridge, cost closure, and HTTP API."""

import io
import json
import time
import unittest

from batch_statistics import (
    EconomicConfig,
    MECHANISTIC_PRESETS,
    compute_mechanistic_economics,
    economic_config_from_dict,
    full_chain_config_from_dict,
    optimize_mechanistic_pitch,
    run_full_chain,
)
from server import AnodeRequestHandler


class _MockRequestHandler(AnodeRequestHandler):
    """In-memory BaseHTTPRequestHandler harness that avoids socket binding in sandboxed runs."""

    def __init__(self, method: str, path: str, body_bytes: bytes = b""):
        self.command = method
        self.path = path
        self.request_version = "HTTP/1.1"
        self.requestline = f"{method} {path} HTTP/1.1"
        self.client_address = ("127.0.0.1", 0)
        self.headers = {
            "Content-Length": str(len(body_bytes)),
            "Content-Type": "application/json",
        }
        self.rfile = io.BytesIO(body_bytes)
        self.wfile = io.BytesIO()
        self._headers_buffer = []

    def dispatch(self):
        if self.command == "GET":
            self.do_GET()
        else:
            self.do_POST()
        raw = self.wfile.getvalue()
        head, _, body = raw.partition(b"\r\n\r\n")
        status_line = head.split(b"\r\n", 1)[0].decode("ascii", errors="replace")
        status_code = int(status_line.split()[1])
        return status_code, body


class TestWebBridgeAndHTTPAPI(unittest.TestCase):
    def test_mass_balance_closure_and_presets(self):
        for name, preset in MECHANISTIC_PRESETS.items():
            cfg = full_chain_config_from_dict(preset["config"])
            econ_cfg = economic_config_from_dict(preset["economics"])
            res = run_full_chain(cfg)
            econ = compute_mechanistic_economics(cfg, res, econ_cfg)

            mb = econ["mass_balance"]
            self.assertAlmostEqual(mb["external_closure_error_t"], 0.0, places=6, msg=f"Mass closure failed for {name}")
            self.assertGreater(econ["total_cost_rmb_t"], 2500.0)
            self.assertLess(econ["total_cost_rmb_t"], 7500.0)
            self.assertIn("comprehensive_cost_rmb_t_al", econ["smelter_impact"])

            if cfg.coke_source_mode == "purchased_cpc":
                self.assertEqual(mb["m_green_coke_wet_t"], 0.0)
                self.assertEqual(econ["energy_balance"]["steam_credit_t"], 0.0)
            else:
                self.assertGreater(mb["m_green_coke_wet_t"], mb["m_ext_cpc_t"])
                self.assertGreater(econ["energy_balance"]["steam_credit_t"], 0.0)

    def test_mechanistic_pitch_optimizer(self):
        cfg = full_chain_config_from_dict(MECHANISTIC_PRESETS["standard_healthy"]["config"])
        # Ball-mill variant passes all spec limits nominally, so the optimizer must find a feasible point
        cfg.grinding_op.mill_type = "ball_mill"
        t0 = time.perf_counter()
        opt = optimize_mechanistic_pitch(cfg, EconomicConfig())
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(elapsed_ms, 800.0)
        self.assertTrue(opt["feasible"])
        self.assertTrue(13.5 <= opt["recommended_pitch_pct"] <= 16.5)

    def test_http_handler_routes(self):
        def get_raw(path: str):
            return _MockRequestHandler("GET", path).dispatch()

        def post_json(path: str, payload: dict):
            raw = json.dumps(payload).encode("utf-8")
            st, body = _MockRequestHandler("POST", path, raw).dispatch()
            return st, json.loads(body.decode("utf-8"))

        # Static HTML + Health + Legacy Defaults + Mechanistic Defaults
        st_html, html_bytes = get_raw("/")
        self.assertEqual(st_html, 200)
        self.assertIn("预焙阳极全流程机理模拟与成本核算平台", html_bytes.decode("utf-8"))

        st_kb, kb_bytes = get_raw("/kb_data.js")
        self.assertEqual(st_kb, 200)
        kb_txt = kb_bytes.decode("utf-8")
        for idx in range(11):
            self.assertIn(f"kb-{idx:02d}", kb_txt)
        self.assertIn("kb-01b", kb_txt)

        st_h, h_bytes = get_raw("/api/health")
        self.assertEqual(st_h, 200)
        self.assertEqual(json.loads(h_bytes.decode("utf-8"))["status"], "ok")

        st_leg, leg_bytes = get_raw("/api/defaults")
        self.assertEqual(st_leg, 200)
        self.assertIn("initial_simulation", json.loads(leg_bytes.decode("utf-8")))

        st_def, def_bytes = get_raw("/api/mechanistic/defaults")
        self.assertEqual(st_def, 200)
        defaults = json.loads(def_bytes.decode("utf-8"))
        self.assertEqual(len(defaults["presets"]), 6)
        self.assertIn("initial_result", defaults)
        self.assertIn("initial_economics", defaults)

        # POST simulate with baseline What-if comparison
        sim_payload = {
            "config": defaults["presets"]["high_sulfur_puffing_flushing"]["config"],
            "economics": defaults["presets"]["high_sulfur_puffing_flushing"]["economics"],
            "baseline_config": defaults["default_config"],
            "baseline_economics": defaults["default_economics"],
        }
        st_sim, sim_res = post_json("/api/mechanistic/simulate", sim_payload)
        self.assertEqual(st_sim, 200)
        self.assertIsNotNone(sim_res["comparison"])
        self.assertLess(sim_res["elapsed_ms"], 200.0)

        # POST pitch optimize
        st_opt, opt_res = post_json("/api/mechanistic/optimize_pitch", {
            "config": defaults["default_config"],
            "economics": defaults["default_economics"],
        })
        self.assertEqual(st_opt, 200)
        self.assertIn("feasible", opt_res)
        self.assertTrue(13.5 <= opt_res["recommended_pitch_pct"] <= 16.5)

        # POST batch_stats (sigma_point + lhs_monte_carlo)
        st_sp, sp_res = post_json("/api/mechanistic/batch_stats", {
            "config": defaults["default_config"],
            "economics": defaults["default_economics"],
            "mode": "sigma_point",
        })
        self.assertEqual(st_sp, 200)
        self.assertGreater(len(sp_res["report"]["variance_drivers"]), 5)

        st_lhs, lhs_res = post_json("/api/mechanistic/batch_stats", {
            "config": defaults["default_config"],
            "economics": defaults["default_economics"],
            "mode": "lhs_monte_carlo",
            "n_blocks": 60,
            "qc_config": {"sample_size_n": 10, "max_allowable_defects_c": 0, "n_inspection_trials": 200},
        })
        self.assertEqual(st_lhs, 200)
        self.assertEqual(lhs_res["report"]["n_blocks"], 60)
        self.assertIsNotNone(lhs_res["report"]["qc_sampling"])
        self.assertIn("batch_effective_anode_cost_rmb_t", lhs_res["batch_economics_summary"])


if __name__ == "__main__":
    unittest.main()
