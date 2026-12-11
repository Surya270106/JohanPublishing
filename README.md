# Mental Wellness SOP Pipeline

Standalone assessment prototype that retrieves from four separated evidence corpora, drafts a structured 12-chapter SOP, preserves citations and page/section provenance, checkpoints chapter work, and runs an independent publication audit. It has no runtime import or data dependency on DocMind or Forge. It does not create clinical guidance or approve policy.

## Quick start (Python 3.11+)

The mock path and offline suite use only the Python standard library:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-mock.txt
python -m unittest discover -s tests -v
python -m mental_wellness_sop_pipeline demo --output .\demo_output
```

POSIX activation is `source .venv/bin/activate`. The mock demo uses synthetic fixtures; its audit must reject publication. That is expected and is not an approved institutional or clinical SOP.

Run the mock on an operator-created metadata store:

```powershell
python -m mental_wellness_sop_pipeline run --provider mock --retrieval lexical --store .\workspace --output .\output --mode both
```

See [MANUAL.md](MANUAL.md) for ingestion, modes, resume, repair, optional integrations, CLI defaults and troubleshooting. See [the final verification report](docs/FINAL_VERIFICATION_REPORT.md) for commands actually run and exact passed/skipped status.

## Architecture and evidence controls

The deterministic mock writer and optional Groq writer share typed chapter contracts. Research selects chapter-routed corpora and filters by authority, publication/effective dates, jurisdiction, validity and supersession. Optional live retrieval uses BGE embeddings, FAISS, BM25 and reciprocal-rank fusion; offline retrieval uses deterministic lexical matching. The independent audit checks each section and claim against both the global catalog and the same chapter's retrieved evidence, then applies weighted checks and hard-fail gates. Citations are validated with exact quote and lexical/polarity heuristics; this is not semantic entailment verification. All machine decisions require qualified human approval before any real use.

The current default is the source-code-defined 12-chapter template in `mental_wellness_sop_pipeline/workflow.py`. It is editable in source code; no genuine external chapter-template configuration is implemented. Prior discussion referred to 13 chapters, but its authoritative Section 1 design is absent, so the count difference is documented and the chapter-by-chapter comparison remains blocked. No thirteenth chapter is invented.

## Assessment scores

- Assessment Section 1: **30 points**, including **5 RAG points**.
- Assessment Section 2: **45 points**, including **5 RAG points**. The detailed engineering allocation in `engineering_rubric.json` is an **inferred engineering rubric**, not Johan Brown Publishing's official item weights.
- Assessment Section 3: **25 points**.
- SOP publication audit: a separate configurable **100-point** project rubric in `publication_rubric.json`; it is not an assessment score or external professional standard. Hard failures override its numeric score.

The supplied brief gives section totals and requirement IDs but not the exact Google Form URL or full verbatim question text. The answer pack preserves the IDs and known prompts without claiming to reproduce missing text.

## Dependencies and integrations

`requirements-mock.txt` is intentionally empty of third-party dependencies. Optional real retrieval dependencies are listed in `requirements-rag.in`; optional Groq dependencies are in `requirements-groq.in`; `requirements.txt` combines them. These are ranges, not lock files. The verification environment could not reach its package index, so an exact resolver-generated pinned lock and clean dependency installation remain unverified and are not claimed.

Real BGE/FAISS/BM25 and live Groq integrations are opt-in tests; they were skipped unless their documented environment flags, installed packages/model and credentials are supplied. No live Groq call or downloaded BGE model is represented as verified. See `.env.example` for variable names only; never commit real credentials.

## Release preparation

After your final local commit, run from the repository root:

```powershell
python scripts/package_release.py --output .\dist\mental_wellness_sop_pipeline.zip
```

The script requires a clean Git tree and packages `git archive HEAD`, inserts the exact full commit SHA and a file manifest into the ZIP, verifies extraction/integrity, and writes a `.sha256` sidecar. It is tested in temporary local Git repositories. This project folder currently has no Git metadata; make your own commit before packaging. No GitHub URL, commit hash, ZIP URL or video URL has been fabricated. See [submission answers](submission/GOOGLE_FORM_ANSWERS.md), [demo script](submission/DEMO_VIDEO_SCRIPT.md), [design](docs/SECTION_1_DESIGN.md), and [failure analysis](docs/SECTION_3_FAILURE_ANALYSIS.md).

## AI development disclosure

OpenAI Codex (GPT-6 in the Codex environment) assisted with code edits, review and documentation. Runtime default is the deterministic `MockProvider`, not an LLM. The optional configured runtime provider is Groq via the OpenAI-compatible SDK; live credentials/call were not used in verification. The configured embedding model is `BAAI/bge-small-en-v1.5`; its real download/index/search path was not run in verification. Confirm this development-tool disclosure before submission if your account/session model label differs.

## Attribution and license status

Selected parsing and hybrid-retrieval patterns were adapted from the user's DocMind V2 project into this independent package, with attribution in source. No DocMind or Forge codebase, database, configuration, model cache, or runtime dependency is included. The inspected DocMind checkout did not expose a LICENSE/NOTICE file, so redistribution rights for adapted code remain unconfirmed; obtain the applicable license/permission before public release. This package does not infer a license.
