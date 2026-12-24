"""Opt-in live smoke test of the assessment seam with an OpenCode model.

Skipped unless QUALITY_GATES_LIVE_SMOKE=1. Needs only the `opencode` CLI: the
test starts the local OpenAI-compatible adapter from
scripts/run_evals_opencode.py and points the seam at it. The model defaults to
the runner's default; set QUALITY_GATES_LIVE_SMOKE_MODEL to use another one.
The config is built here, so exported QUALITY_GATES_LLM_* settings cannot
redirect the test to a real gateway. The target is tiny and synthetic. The
test asserts the seam contract: a completed/partial assessment whose final
result carries the trusted deterministic review unchanged with source-backed
observations.
"""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = ROOT / "skill" / "quality-gates" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(ROOT / "scripts"))

from llm_assessment_contract import build_input_package  # noqa: E402
from llm_assessment_execute import execute_assessment, load_config  # noqa: E402
import run_evals_opencode as opencode_runner  # noqa: E402

TIMEOUT_SECONDS = 300


def _live_opt_in():
    return os.environ.get("QUALITY_GATES_LIVE_SMOKE") == "1"


@unittest.skipUnless(
    _live_opt_in(),
    "live OpenCode smoke test: set QUALITY_GATES_LIVE_SMOKE=1 with the "
    "opencode CLI installed",
)
class LiveOpenCodeSmokeTests(unittest.TestCase):
    def _start_adapter(self, base):
        """Serve the model on localhost; return the seam config for it."""
        model = (
            os.environ.get("QUALITY_GATES_LIVE_SMOKE_MODEL")
            or opencode_runner.parse_args([]).model
        )
        session_cwd = base / "session"
        session_cwd.mkdir()
        # Passing an env makes the adapter use a private OpenCode server. The
        # background service would keep session_cwd open, which blocks its
        # cleanup on Windows. The tool-less ISOLATED_AGENT is not used because
        # OpenCode's free models refuse it with a "free usage limit" error.
        server = opencode_runner.start_shim(
            model, session_cwd, TIMEOUT_SECONDS, env=dict(os.environ)
        )
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        endpoint = f"http://127.0.0.1:{server.server_address[1]}/v1/chat/completions"
        dotenv = opencode_runner.write_env_config(
            base / "llm-config", endpoint, model, TIMEOUT_SECONDS
        )
        return load_config(env={}, dotenv_path=dotenv)

    def test_live_assessment_completes_and_preserves_deterministic_review(self):
        self.assertIsNotNone(
            shutil.which("opencode"), "the live smoke test needs the opencode CLI on PATH"
        )
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        config = self._start_adapter(base)

        target = base / "target"
        target.mkdir()
        (target / "README.md").write_text(
            "# sample-service\n\nA tiny Python service.\n", encoding="utf-8"
        )
        (target / "service.conf").write_text(
            "[runtime]\nframework = frobnicate\nbuilder = muddle\n",
            encoding="utf-8",
        )
        deterministic = {"gate_states": {"1": "applies", "7": "no-op"}}

        package = build_input_package(
            target, deterministic, config.get("exclude_patterns", [])
        )
        self.assertTrue(package["materials"], "smoke target must yield materials")
        material_ids = {item["material_id"] for item in package["materials"]}

        result, metadata = execute_assessment(
            package, deterministic, material_ids, config
        )
        self.assertIn(
            result["status"],
            ("completed", "partial"),
            f"live assessment did not complete: {result.get('status')}: "
            f"{result.get('failure_reason')}",
        )
        self.assertEqual(result["deterministic_review"], deterministic)
        for obs in result.get("observations", []):
            refs = obs.get("source_references", [])
            self.assertTrue(refs, f"observation {obs.get('id')} lacks source references")
            for ref in refs:
                self.assertIn(ref["material_id"], material_ids)
