"""The release packager is exercised in temporary local Git repositories only."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = (
    ".github/workflows/ci.yml",
    "README.md", "MANUAL.md", ".env.example", "requirements-mock.txt", "requirements-rag.in",
    "requirements-groq.in", "requirements.txt", "publication_rubric.json",
    "mental_wellness_sop_pipeline/__init__.py", "mental_wellness_sop_pipeline/__main__.py",
    "tests/test_workflow.py", "tests/test_assessment_scenarios.py",
    "docs/ARCHITECTURE.md", "docs/ADR/ADR-0001-hybrid-corpora.md",
    "docs/ADR/ADR-0002-provider-separation.md", "docs/ADR/ADR-0003-provenance-citations.md",
    "docs/ADR/ADR-0004-checkpoint-resume.md", "docs/ADR/ADR-0005-independent-audit.md",
    "docs/THIRD_PARTY_NOTICES.md", "sample_corpus_sources.json",
    "sample_sops/sample_support_sop.md",
)


class ReleasePackageTests(unittest.TestCase):
    def make_repo(self, root):
        for name in EXPECTED:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"fixture: {name}\n", encoding="utf-8")
        (root / "scripts").mkdir(exist_ok=True)
        shutil.copy2(ROOT / "scripts" / "package_release.py", root / "scripts" / "package_release.py")
        (root / ".env").write_text("must not ship\n", encoding="utf-8")
        (root / ".env.production").write_text("secret must not ship\n", encoding="utf-8")
        (root / ".env.example").write_text("placeholder only\n", encoding="utf-8")
        (root / "workspace").mkdir()
        (root / "workspace" / "faiss.index").write_bytes(b"vector index")
        (root / "models").mkdir()
        (root / "models" / "weights.safetensors").write_bytes(b"model weights")
        subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "release-test@example.invalid"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.name", "Release Test"], cwd=root, check=True)
        subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=root, check=True)
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-m", "test release source"], cwd=root, check=True, capture_output=True)

    def test_package_contains_exact_full_commit_manifest_and_checksum(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repo"
            root.mkdir()
            self.make_repo(root)
            archive = Path(temp) / "release.zip"
            packaged = subprocess.run([sys.executable, str(root / "scripts" / "package_release.py"),
                                       "--output", str(archive)], cwd=root, capture_output=True, text=True)
            self.assertEqual(packaged.returncode, 0, packaged.stderr)
            commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                                    capture_output=True, text=True).stdout.strip()
            with zipfile.ZipFile(archive) as package:
                self.assertIsNone(package.testzip())
                names = set(package.namelist())
                self.assertTrue(set(EXPECTED) <= names)
                self.assertEqual(package.read("COMMIT_SHA.txt").decode().strip(), commit)
                manifest = json.loads(package.read("RELEASE_MANIFEST.json"))
                self.assertEqual(manifest["commit_sha"], commit)
                self.assertTrue(all(item["path"] in names for item in manifest["files"]))
                self.assertFalse(any(name.startswith("workspace/") for name in names))
                self.assertFalse(any(name.startswith("models/") for name in names))
                self.assertNotIn(".env", names)
                self.assertNotIn(".env.production", names)
                self.assertIn(".env.example", names)
            checksum = Path(str(archive) + ".sha256").read_text(encoding="utf-8").split()[0]
            self.assertEqual(checksum, hashlib.sha256(archive.read_bytes()).hexdigest())

    def test_package_refuses_dirty_git_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repo"
            root.mkdir()
            self.make_repo(root)
            (root / "uncommitted.txt").write_text("dirty", encoding="utf-8")
            result = subprocess.run([sys.executable, str(root / "scripts" / "package_release.py"),
                                     "--output", str(Path(temp) / "release.zip")], cwd=root,
                                   capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("clean", result.stderr.lower())


if __name__ == "__main__":
    unittest.main()
