"""CLI modes operate only on local package/checkpoint files."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests.test_assessment_scenarios import source

ROOT = Path(__file__).resolve().parents[1]


class CliModeTests(unittest.TestCase):
    def test_help_lists_only_sop_pipeline_commands(self):
        result = subprocess.run([sys.executable, "-m", "mental_wellness_sop_pipeline", "--help"],
                                cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ingest", result.stdout)
        self.assertIn("run", result.stdout)
        self.assertIn("audit", result.stdout)
        self.assertIn("demo", result.stdout)
        self.assertNotIn("assess", result.stdout)

    def test_ingest_exposes_source_version_and_supersedes_metadata(self):
        result = subprocess.run([sys.executable, "-m", "mental_wellness_sop_pipeline", "ingest", "--help"],
                                cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--source-version", result.stdout)
        self.assertIn("--supersedes", result.stdout)

    def test_generate_only_audit_only_resume_and_targeted_repair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store, output = root / "store", root / "output"
            store.mkdir()
            (store / "meta.json").write_text(json.dumps([source().to_dict()]), encoding="utf-8")

            def cli(*args):
                return subprocess.run([sys.executable, "-m", "mental_wellness_sop_pipeline", *args],
                                      cwd=ROOT, capture_output=True, text=True, timeout=90)

            generated = cli("run", "--provider", "mock", "--retrieval", "lexical", "--store", str(store),
                            "--output", str(output), "--mode", "generate-only", "--as-of", "2026-01-01")
            self.assertEqual(generated.returncode, 0, generated.stderr)
            package = json.loads((output / "sop.json").read_text(encoding="utf-8"))
            self.assertEqual(package["audit_status"], "not_run")
            self.assertEqual(json.loads((output / "audit.json").read_text(encoding="utf-8"))["status"], "not_run")

            audited = cli("audit", "--input", str(output / "sop.json"), "--output", str(output / "audit.json"))
            self.assertEqual(audited.returncode, 0, audited.stderr)
            self.assertEqual(json.loads((output / "sop.json").read_text(encoding="utf-8"))["audit_status"], "completed")

            repaired = cli("run", "--provider", "mock", "--retrieval", "lexical", "--store", str(store),
                           "--output", str(output), "--mode", "generate-only", "--as-of", "2026-01-01",
                           "--resume", "--repair-chapter", "purpose_scope")
            self.assertEqual(repaired.returncode, 0, repaired.stderr)
            self.assertEqual(json.loads((output / "checkpoint.json").read_text(encoding="utf-8"))[
                "chapters"]["purpose_scope"]["status"], "completed")

            both = cli("run", "--provider", "mock", "--retrieval", "lexical", "--store", str(store),
                       "--output", str(output), "--mode", "both", "--as-of", "2026-01-01", "--resume")
            self.assertEqual(both.returncode, 0, both.stderr)
            self.assertEqual(json.loads((output / "sop.json").read_text(encoding="utf-8"))["audit_status"], "completed")


if __name__ == "__main__":
    unittest.main()
