#!/usr/bin/env python3
"""Package a clean committed snapshot with its full Git SHA and checksums."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import tempfile
import zipfile

EXPECTED_PATHS = (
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
EXCLUDED_PARTS = {".git", ".venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
                  "workspace", "output", "demo_output", "dist", "models", "model_cache", "checkpoints"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".index", ".faiss", ".bin", ".safetensors", ".onnx",
                     ".pt", ".pth", ".h5", ".model", ".msgpack", ".zip", ".log",
                     ".db", ".sqlite", ".sqlite3"}


def git(*args: str, cwd: Path) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout.strip()


def included(path: str) -> bool:
    item = PurePosixPath(path)
    if item.is_absolute() or ".." in item.parts:
        return False
    if any(part in EXCLUDED_PARTS for part in item.parts):
        return False
    name = item.name.lower()
    if name == ".env" or (name.startswith(".env.") and name != ".env.example") or item.suffix.lower() in EXCLUDED_SUFFIXES:
        return False
    if name.endswith(".env") or name.endswith(".log"):
        return False
    return True


def package(output: Path) -> tuple[Path, str]:
    root = Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd()))
    dirty = git("status", "--porcelain", "--untracked-files=all", cwd=root)
    if dirty:
        raise RuntimeError("Git working tree must be clean before packaging; commit or remove all changes first.")
    commit = git("rev-parse", "HEAD", cwd=root)
    if len(commit) != 40 or any(char not in "0123456789abcdef" for char in commit.lower()):
        raise RuntimeError("Git HEAD did not return a full 40-character commit SHA.")
    output = output.resolve()
    with tempfile.TemporaryDirectory(prefix="sop_release_") as temp:
        source_archive = Path(temp) / "committed-source.zip"
        subprocess.run(["git", "archive", "--format=zip", f"--output={source_archive}", commit],
                       cwd=root, check=True, capture_output=True)
        with zipfile.ZipFile(source_archive) as source_zip:
            source_files = {info.filename: (info, source_zip.read(info.filename))
                            for info in source_zip.infolist() if not info.is_dir() and included(info.filename)}
        missing = set(EXPECTED_PATHS) - set(source_files)
        if missing:
            raise RuntimeError("Committed source is missing required release files: " + ", ".join(sorted(missing)))

        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as release:
            file_manifest = []
            for name in sorted(source_files):
                info, data = source_files[name]
                info.compress_type = zipfile.ZIP_DEFLATED
                release.writestr(info, data)
                file_manifest.append({"path": name, "sha256": hashlib.sha256(data).hexdigest()})
            commit_info = zipfile.ZipInfo("COMMIT_SHA.txt")
            release.writestr(commit_info, commit + "\n")
            file_manifest.append({"path": "COMMIT_SHA.txt",
                                  "sha256": hashlib.sha256((commit + "\n").encode()).hexdigest()})
            manifest = {"manifest_version": 1, "commit_sha": commit,
                        "source": "git archive HEAD", "files": file_manifest}
            release.writestr("RELEASE_MANIFEST.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")

        with zipfile.ZipFile(output) as release:
            bad = release.testzip()
            if bad:
                raise RuntimeError(f"Archive integrity check failed at {bad}.")
            names = set(release.namelist())
            if not set(EXPECTED_PATHS + ("COMMIT_SHA.txt", "RELEASE_MANIFEST.json")) <= names:
                raise RuntimeError("Release archive is missing an expected file.")
            if any(not included(name) for name in names if name not in {"COMMIT_SHA.txt", "RELEASE_MANIFEST.json"}):
                raise RuntimeError("Release archive contains a forbidden runtime or secret artifact.")
            embedded_sha = release.read("COMMIT_SHA.txt").decode("ascii").strip()
            if embedded_sha != commit:
                raise RuntimeError("Embedded commit SHA does not match the packaged Git HEAD.")
            release.extractall(Path(temp) / "extracted")
        checksum = hashlib.sha256(output.read_bytes()).hexdigest()
        sidecar = Path(str(output) + ".sha256")
        sidecar.write_text(f"{checksum}  {output.name}\n", encoding="ascii")
    return output, commit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist/mental_wellness_sop_pipeline.zip"))
    args = parser.parse_args()
    try:
        output, commit = package(args.output)
    except (RuntimeError, OSError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        parser.exit(2, f"package_release: {error}\n")
    print(f"Created {output}")
    print(f"Commit: {commit}")
    print(f"SHA-256: {hashlib.sha256(output.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
