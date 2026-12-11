# Final Assessment Release Preparation Plan

> **Execution:** Work completed in the 2026-12-11 release pass; this is the plan record, while current acceptance evidence is in `docs/FINAL_VERIFICATION_REPORT.md`. No remote repository operations were performed.

**Goal:** Align the standalone SOP pipeline, tests, assessment answers, manuals, and reproducible release process with the supplied Sections 1–3 requirements.

**Architecture:** Preserve the current Python package and standard-library mock path. Make corpus categories, retrieval routing, audit and CLI contracts explicit; keep heavyweight retrieval/provider integrations optional and separately tested. Add assessment documents and a Git-archive-based release packager without initializing or pushing the user's project repository.

**Tech Stack:** Python 3.11+, standard-library `unittest`, optional Sentence Transformers/FAISS/BM25/PyMuPDF/python-docx, optional Groq-compatible OpenAI client.

**Spec:** User-pasted assessment brief in this chat. The final `docs/ASSESSMENT_TRACEABILITY.md` maps the actual three sections and thirteen Section 2 scenarios to code and tests. The exact Google Form URL/full wording and authoritative thirteenth chapter were unavailable.

## Global Constraints

- Section totals remain 30 (RAG exactly 5), 45 (RAG exactly 5, detailed distribution inferred), 25; SOP publication audit remains 100.
- Never fabricate official assessment language, chapter 13, source guidance, credentials, successful integration results, commit SHA, or URLs.
- Keep mock-only workflow offline and separate from live BGE/FAISS/Groq runs.
- Do not modify DocMind or Forge; no runtime import/path dependence on them.
- Preserve human approval and do not describe lexical citation checks as semantic entailment.
- Do not create/push a GitHub repository; test the packager only in a temporary local Git repo.

## Review Focus

- A legacy `research_evidence` corpus cannot be silently reclassified as approved templates.
- Generated or repaired chapters must not leave stale completed artifacts eligible for final audit.
- Audit-only and publish/reject decisions must not be conflated with execution exit status.
- Packaging must contain only a clean committed snapshot plus generated commit/manifest metadata.
- Exact Google Form wording and the 13th chapter remain unavailable and must be disclosed.

---

### Task 1: Verify baseline and preserve existing behaviors

**Files:** `docs/ASSESSMENT_TRACEABILITY.md`, existing package/tests/config.  
**Interfaces:** Current `run_sop`, `run_audit`, `SourceRecord`, `CorpusRegistry`, `HybridRetriever`, and CLI are the baseline.  
**Check:** Run the baseline suite; record actual result and existing failures before edits.

### Task 2: Make assessment-critical pipeline behavior executable

**Files:** `models.py`, `retrieval.py`, `ingest.py`, `agents.py`, `providers.py`, `audit.py`, `workflow.py`, `__main__.py`, `tests/test_workflow.py`.  
**Interfaces:** Preserve typed `ChapterSpec`, `ResearchInput/Output`, `WriterInput`, `ChapterOutput`; add only explicit corpus routing, confidence/contradiction/checkpoint/CLI contracts needed by supplied requirements.  
**Check:** Add tests first for all 13 fault scenarios, corpus routing, audit citation/date/authority/jurisdiction/hard-fail/contradiction handling, context limits, resume, and CLI modes; run RED, implement smallest fixes, run GREEN.

### Task 3: Reproducible package and dependency honesty

**Files:** `.gitignore`, `requirements*.txt`, `scripts/package_release.py`, `tests/test_release_package.py`.  
**Interfaces:** Packager uses local Git CLI, a clean full-SHA HEAD, `git archive`, standard-library ZIP verification, and a sidecar SHA-256.  
**Check:** Test in a temporary initialized Git repository; test install/lock generation only where network permits; distinguish mock and optional live dependencies.

### Task 4: Submission materials

**Files:** `README.md`, `MANUAL.md`, `docs/SECTION_1_DESIGN.md`, `docs/SECTION_3_FAILURE_ANALYSIS.md`, `docs/FINAL_VERIFICATION_REPORT.md`, `docs/ADR/`, `submission/GOOGLE_FORM_ANSWERS.md`, `submission/DEMO_VIDEO_SCRIPT.md`, rubrics and traceability.  
**Check:** Cross-check every claim against code/tests; verify three section totals, inferred weights, ADR contents, 3A–3C word caps, placeholders, URLs, and 100-run metrics plan without fabricated measurements.

### Task 5: Final quality gates

**Files:** All release contents.  
**Check:** Run complete deterministic suite, compile/static checks, JSON/config validation, all 13 named fault tests, every implemented CLI mode, mock end-to-end output, audit rejection, resume, provenance, import/path scan, and a fresh extraction. Report skipped real integrations and any blocked install exactly.
