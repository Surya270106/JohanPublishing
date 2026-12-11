"""Verify the standalone ZIP layout can execute its offline demo after extraction."""
import os
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]


class CleanExtractionTests(unittest.TestCase):
    def test_zip_extracts_and_runs_mock_cli_without_docmind_or_runtime_ml_deps(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "pipeline.zip"
            extracted = Path(temp) / "extracted"
            extracted.mkdir()
            with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for path in ROOT.rglob("*"):
                    if path.is_file() and "__pycache__" not in path.parts and path.name != "pipeline.zip":
                        zf.write(path, path.relative_to(ROOT))
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(extracted)
            run = subprocess.run([sys.executable, "-m", "mental_wellness_sop_pipeline", "demo",
                                  "--output", "extracted_demo"], cwd=extracted,
                                 capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertTrue((extracted / "extracted_demo" / "SOP.md").is_file())
            self.assertTrue((extracted / "extracted_demo" / "sop.json").is_file())
            self.assertTrue((extracted / "extracted_demo" / "audit.json").is_file())
            package = json.loads((extracted / "extracted_demo" / "sop.json").read_text(encoding="utf-8"))
            self.assertEqual(package["provider"], "deterministic_mock")
            self.assertEqual(len(package["chapters"]), 12)
            self.assertTrue(all(chapter["chapter_status"] == "completed" for chapter in package["chapters"]))
            self.assertEqual(package["audit"]["publication_decision"], "reject")
            self.assertIn("synthetic_fixture_source_used_for_publication", package["audit"]["hard_fails"])
            self.assertTrue(package["audit"]["requires_human_approval"])
            self.assertTrue(all(chapter["sections"] for chapter in package["chapters"]))
            self.assertTrue(any(chapter["claims"] for chapter in package["chapters"]))
            for chapter in package["chapters"]:
                local_ids = {item["source_id"] for item in chapter["evidence"]}
                for item in chapter["sections"] + chapter["claims"]:
                    for citation in item["citations"]:
                        self.assertIn(citation["source_id"], local_ids)
            markdown = (extracted / "extracted_demo" / "SOP.md").read_text(encoding="utf-8")
            self.assertIn("source_id=", markdown)
            self.assertNotIn("(, p. ?)", markdown)
