"""Zero-dependency HTTP server for the Prebaked Anode Simulation Platform."""

import argparse
import json
import mimetypes
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from batch_statistics import (
    EconomicConfig,
    MECHANISTIC_PRESETS,
    PARAMETER_PROVENANCE_LEDGER,
    RISK_FLAG_GLOSSARY,
    YS_285_BATCH_SPECS,
    compare_mechanistic_scenarios,
    compute_batch_economics_summary,
    compute_mechanistic_economics,
    correlations_from_list,
    default_industrial_correlations,
    default_industrial_uncertainties,
    economic_config_from_dict,
    full_chain_config_from_dict,
    full_chain_config_to_dict,
    get_default_mechanistic_config,
    optimize_mechanistic_pitch,
    qc_config_from_dict,
    run_full_chain,
    serialize_batch_report,
    serialize_full_chain_result,
    simulate_batch_statistics,
    uncertainties_from_list,
)
from batch_statistics.web_bridge import _to_json_safe
from engine import (
    DEFAULT_CONFIG,
    PRESETS,
    YS_T_285_SPECS,
    compare_scenarios,
    optimize_formulation,
    run_simulation,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

# Bounded cache for upstream stages (calciner / screening / grinding / baghouse) so that
# interactive edits of downstream parameters do not re-solve unchanged upstream PDEs.
_STAGE_CACHE: dict = {}
_STAGE_CACHE_MAX = 512


def _cached_chain(cfg):
    if len(_STAGE_CACHE) > _STAGE_CACHE_MAX:
        _STAGE_CACHE.clear()
    return run_full_chain(cfg, stage_cache=_STAGE_CACHE)


class AnodeRequestHandler(BaseHTTPRequestHandler):
    """Handles static UI assets and JSON simulation/optimization API routes."""

    def address_string(self):
        return self.client_address[0]

    def log_message(self, format, *args):
        pass  # Keep stdout clean when running as daemon

    def _send_json(self, payload, status=200):
        body = json.dumps(_to_json_safe(payload), ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/defaults":
            try:
                initial_sim = run_simulation(DEFAULT_CONFIG)
                self._send_json({
                    "default_config": DEFAULT_CONFIG,
                    "presets": PRESETS,
                    "specs": YS_T_285_SPECS,
                    "initial_simulation": initial_sim,
                })
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=500)
            return

        if path == "/api/mechanistic/defaults":
            try:
                default_cfg = get_default_mechanistic_config()
                default_econ = EconomicConfig()
                init_res = _cached_chain(default_cfg)
                init_econ = compute_mechanistic_economics(default_cfg, init_res, default_econ)
                self._send_json({
                    "default_config": full_chain_config_to_dict(default_cfg),
                    "default_economics": _to_json_safe(default_econ),
                    "presets": MECHANISTIC_PRESETS,
                    "specs": [_to_json_safe(s) for s in YS_285_BATCH_SPECS],
                    "default_uncertainties": _to_json_safe(default_industrial_uncertainties()),
                    "default_correlations": _to_json_safe(default_industrial_correlations()),
                    "default_qc_config": _to_json_safe(qc_config_from_dict(None)),
                    "risk_glossary": RISK_FLAG_GLOSSARY,
                    "provenance_ledger": PARAMETER_PROVENANCE_LEDGER,
                    "initial_result": serialize_full_chain_result(init_res),
                    "initial_economics": init_econ,
                })
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=500)
            return

        if path == "/api/health":
            self._send_json({"status": "ok"})
            return

        # Serve static files safely
        rel_path = "index.html" if path == "/" else path.lstrip("/")
        target = (STATIC_DIR / rel_path).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self.send_error(404, "Not Found")
            return

        mime_type, _ = mimetypes.guess_type(str(target))
        if target.suffix == ".js":
            mime_type = "application/javascript; charset=utf-8"
        elif target.suffix == ".css":
            mime_type = "text/css; charset=utf-8"
        elif target.suffix == ".html":
            mime_type = "text/html; charset=utf-8"

        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_json({"error": f"Invalid JSON payload: {exc}"}, status=400)
            return

        if path == "/api/simulate":
            try:
                cfg = body.get("config", body) if isinstance(body, dict) else {}
                res = run_simulation(cfg)
                baseline_res = None
                if isinstance(body, dict) and body.get("baseline_config"):
                    baseline_res = run_simulation(body["baseline_config"])
                elif isinstance(body, dict) and body.get("baseline_result"):
                    baseline_res = body["baseline_result"]
                comparison = compare_scenarios(res, baseline_res) if baseline_res else None
                self._send_json({"result": res, "comparison": comparison})
            except Exception as exc:
                self._send_json({"error": f"Simulation error: {exc}"}, status=500)
            return

        if path == "/api/optimize":
            try:
                cfg = body.get("config", {}) if isinstance(body, dict) else {}
                mode = body.get("mode", "min_cost") if isinstance(body, dict) else "min_cost"
                if mode not in ("pitch", "min_cost"):
                    self._send_json({"error": f"Unsupported optimize mode: {mode}"}, status=400)
                    return
                opt_res = optimize_formulation(cfg, mode=mode)
                self._send_json(opt_res)
            except Exception as exc:
                self._send_json({"error": f"Optimization error: {exc}"}, status=500)
            return

        if path == "/api/mechanistic/simulate":
            try:
                t0 = time.perf_counter()
                cfg = full_chain_config_from_dict(body.get("config") if isinstance(body, dict) else None)
                econ = economic_config_from_dict(body.get("economics") if isinstance(body, dict) else None)
                res = _cached_chain(cfg)
                econ_res = compute_mechanistic_economics(cfg, res, econ)

                comparison = None
                if isinstance(body, dict) and body.get("baseline_config"):
                    b_cfg = full_chain_config_from_dict(body.get("baseline_config"))
                    b_econ_cfg = economic_config_from_dict(body.get("baseline_economics", body.get("economics")))
                    b_res = _cached_chain(b_cfg)
                    b_econ_res = compute_mechanistic_economics(b_cfg, b_res, b_econ_cfg)
                    comparison = compare_mechanistic_scenarios(res, econ_res, b_res, b_econ_res)

                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                self._send_json({
                    "result": serialize_full_chain_result(res),
                    "economics": econ_res,
                    "comparison": comparison,
                    "elapsed_ms": round(elapsed_ms, 2),
                })
            except ValueError as exc:
                self._send_json({"error": f"参数超出合理工艺范围: {exc}"}, status=400)
            except Exception as exc:
                self._send_json({"error": f"Mechanistic simulation error: {exc}"}, status=500)
            return

        if path == "/api/mechanistic/optimize_pitch":
            try:
                cfg = full_chain_config_from_dict(body.get("config") if isinstance(body, dict) else None)
                econ = economic_config_from_dict(body.get("economics") if isinstance(body, dict) else None)
                opt_res = optimize_mechanistic_pitch(cfg, econ)
                self._send_json(opt_res)
            except ValueError as exc:
                self._send_json({"error": f"参数超出合理工艺范围: {exc}"}, status=400)
            except Exception as exc:
                self._send_json({"error": f"Pitch optimization error: {exc}"}, status=500)
            return

        if path == "/api/mechanistic/batch_stats":
            try:
                t0 = time.perf_counter()
                b = body if isinstance(body, dict) else {}
                cfg = full_chain_config_from_dict(b.get("config"))
                econ = economic_config_from_dict(b.get("economics"))
                mode = b.get("mode", "lhs_monte_carlo")
                if mode not in ("sigma_point", "lhs_monte_carlo"):
                    self._send_json({"error": f"Unsupported batch mode: {mode}"}, status=400)
                    return
                n_blocks = max(30, min(400, int(b.get("n_blocks", 160))))
                seed = int(b.get("seed", 42))
                uncs = uncertainties_from_list(b.get("uncertainties"))
                corrs = correlations_from_list(b.get("correlations"))
                qc_cfg = qc_config_from_dict(b.get("qc_config"))

                rep = simulate_batch_statistics(
                    base_cfg=cfg,
                    uncertainties=uncs,
                    correlations=corrs,
                    mode=mode,
                    n_blocks=n_blocks,
                    qc_config=qc_cfg,
                    seed=seed,
                )
                batch_econ = compute_batch_economics_summary(cfg, rep, econ)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                self._send_json({
                    "report": serialize_batch_report(rep),
                    "batch_economics_summary": batch_econ,
                    "elapsed_ms": round(elapsed_ms, 1),
                })
            except ValueError as exc:
                self._send_json({"error": f"批次统计参数错误: {exc}"}, status=400)
            except Exception as exc:
                self._send_json({"error": f"Batch statistics error: {exc}"}, status=500)
            return

        self._send_json({"error": "Unknown endpoint"}, status=404)


def main():
    parser = argparse.ArgumentParser(description="Prebaked Anode Simulation Platform Server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), AnodeRequestHandler)
    print(f"Prebaked Anode Simulation Platform running at http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
        server.server_close()


if __name__ == "__main__":
    main()
