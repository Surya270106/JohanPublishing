# Google Form answer pack — copy/paste draft

**Source note:** This follows the numbered requirements and headings in the assessment brief pasted into chat. The exact Google Form URL and full verbatim question text were not supplied or recovered; wording below must not be represented as a verbatim form transcription. Verify any field-specific character limits in the live form.

## Section 1: Design the SOP and production pipeline — 30 points

### 1A SOP architecture and chapter plan

The implementation's source-code-defined default has 12 chapters: document control; purpose and scope; principles and boundaries; roles and responsibilities; intake and consent; routine support; urgent concern escalation; referral and follow-up; privacy and records; accessibility and inclusion; training and supervision; monitoring and review. Chapter objectives, key contents, inputs/outputs, dependencies, sequence, static/dynamic classification and evidence are in `docs/SECTION_1_DESIGN.md`. Earlier discussion referred to 13 chapters, but the authoritative design source is unavailable. The known count difference is recorded; exact chapter comparison is blocked and no thirteenth chapter is invented. The template is editable in source code, not externally configured.

### 1B Static versus dynamic content strategy

Approved policy language, role boundaries, consent/privacy rules, escalation sequence and templates are canonical static content. Names, contacts, service availability, owners, dates, staffing and review results are dynamic and must come from verified institutional records. Each source should have an owner, version, jurisdiction, publication/effective/expiry dates and supersession lineage. Models may draft but cannot silently overwrite canonical content. Conflicts, missing critical values, urgent-sequence edits and legal/clinical implications require correction, re-audit and qualified human review.

### 1C Agents and pipeline architecture

The in-process researcher retrieves chapter-routed evidence and applies date/jurisdiction/injection/context filters. The writer creates one typed chapter using deterministic mock by default or optional Groq. The provenance validator checks schema, exact quote/source membership and lexical/polarity support. The orchestrator owns retries, checkpoints, fingerprint validation, repair and continuation. An independent deterministic audit checks assembled chapters and source catalog; it does not generate. There is no separate planner agent. Contracts and errors are described in `docs/SECTION_1_DESIGN.md`.

### 1D.1 RAG knowledge bases, sources and ingestion

Four actual corpus categories are implemented: `legal_regulatory`, `public_health_guidance`, `institutional_operations` and `approved_templates`. Ingestion supports PDF, DOCX, TXT, Markdown and CSV, with source IDs, version, authority/rank, jurisdiction, dates, supersession and page/section provenance. Offline workflow tests use lexical retrieval. Optional real retrieval uses BGE embeddings, FAISS, BM25 and RRF. No authoritative source documents are bundled; sample sources are synthetic. Real dependency integration was not run.

### 1D.2 Why RAG and exactly where it is used

Each researcher request routes by chapter to appropriate corpora in `CORPUS_ROUTING`. Retrieval is used for roles, local contacts, legal/privacy duties, approved procedures, current referral options and template language because these are jurisdiction-specific and change over time. Audit uses the saved evidence/catalog rather than a new model call. The stage mapping and rationale are in `docs/SECTION_1_DESIGN.md`.

### 1D.3 Retrieval quality, evidence controls and failure behaviour

Retrieval filters corpus, publication/effective/expiry dates, jurisdiction, authority and supersession before ranking. Mock lexical search abstains below a 10% token-overlap floor; real hybrid mode combines BM25 and BGE/FAISS ranks via RRF and corpus authority weights. Research context is capped at 16,000 characters and injection-like text is excluded. Empty results remain explicit evidence gaps. Audit validates every section and claim against global catalog and same-chapter evidence, including empty local sets. Quote/lexical/polarity checks are heuristics and do not prove semantic entailment, authenticity, clinical validity or legal compliance.

### 1E Generation, audit and scoring contract

The typed writer emits chapter ID/title, sections, claims and citation objects containing source IDs and exact quotes; evidence metadata is preserved. The separate publication audit has weights 40/20/20/10/10 = 100, a default threshold of 85, and hard-fail gates for invalid/ineligible citations, missing chapters, unresolved placeholders and detected conflicts. A hard fail overrides score. Machine `publish` means eligible for qualified human approval, not actual publication. Assessment scoring is distinct: Section 1=30 (RAG=5), Section 2=45 (RAG=5), Section 3=25. Detailed Section 2 weights are inferred, not official.

### 1F.1 Context-window strategy

Research passes whole evidence chunks up to 16,000 characters (rough planning estimate only; no tokenizer-exact accounting). Groq response output is bounded to at most 3,200 tokens and request timeout defaults to 45 seconds. Malformed/truncated JSON is retryable. Provider finish-reason truncation detection and tokenizer-exact prompt accounting remain limitations.

### 1F.2 Checkpoint/resume strategy

Each chapter has a separate artifact and atomic checkpoint entry. Resume fingerprints provider/model/prompt configuration, evidence/store content, jurisdiction, as-of date, chapter template/dependencies and publication rubric, then verifies completed artifact hashes. Incompatible or tampered resume is rejected. Completed chapters are skipped; interruption resumes incomplete work only.

### 1F.3 Regeneration/re-audit strategy

`--repair-chapter ID --resume` regenerates that chapter and transitive dependents; `--regenerate --resume` rebuilds all chapters. Previous versions are retained. Both/audit-only runs re-audit the assembled SOP. `generate-only` records audit as not run. CLI behavior is covered by tests.

### 1F.4 Failure/continuation strategy

Attempts are bounded per chapter; later chapters continue after provider or retrieval failure, and completed files persist. Failed chapters are excluded from the final SOP and prevent publication. Audit rejection preserves generated outputs. State distinguishes pending/running/retrying/interrupted/completed/failed chapters; workflow completed/partial/blocked; audit not_run/completed/failed; and decision publish/hold/reject. Human approved/published is not a software state.

### 1G CLI

See `MANUAL.md` for exact PowerShell and POSIX commands, defaults and exit codes. `run` supports `both`, `generate-only`, `audit-only`, resume, targeted repair and full regeneration. `ingest`, `audit` and `demo` are implemented. `run` exits 0 on completed workflow even when audit decision is reject/hold; inspect `audit_status` and `publication_decision` in JSON. Exit 1 means audit engine failed; 2 means partial/blocked workflow.

### 1H Architecture decision records

Five ADRs document decisions on four-corpus hybrid retrieval, mock/Groq separation, provenance, checkpoint/resume, and independent audit/publication gate under `docs/ADR/`.

## Section 2: Build a working end-to-end prototype — 45 points

### 2.1 Thirteen specified test/fault-injection scenarios

All 13 deterministic local scenario mappings, test names and expected behavior are in `docs/ASSESSMENT_TRACEABILITY.md`. The suite also covers prior audit-bypass and resume-fingerprint regressions. The exact final count is given in `docs/FINAL_VERIFICATION_REPORT.md` after the last run; real BGE/FAISS and Groq integrations are opt-in and separately classified.

### 2.2 Git repository URL

`[PASTE YOUR GITHUB REPOSITORY URL AFTER YOU CREATE IT]`

### 2.3 Complete source-code ZIP

`[PASTE YOUR UPLOADED ZIP URL AFTER YOU UPLOAD IT]`

Generate the ZIP after the final local commit using the instructions in Section 2.6/README. The script packages committed source and excludes local runtime data.

### 2.4 Full Git commit SHA included in ZIP

`[PASTE THE 40-CHARACTER SHA FROM COMMIT_SHA.txt AFTER PACKAGING]`

The release script obtains the actual `HEAD` SHA and embeds it. No placeholder or fabricated SHA is included in the archive.

### 2.5 Demonstration video URL

`[PASTE YOUR RECORDED 2–3 MINUTE VIDEO URL]`

Recording outline is in `submission/DEMO_VIDEO_SCRIPT.md`.

### 2.6 Exact clean-environment setup and execution commands

From a fresh extraction in Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-mock.txt
python -m unittest discover -s tests -v
python -m mental_wellness_sop_pipeline demo --output .\demo_output
```

The deterministic mock path needs no third-party packages. Optional real dependencies are listed in `requirements-rag.in` and `requirements-groq.in`; the dependency index was unreachable in verification, so installation and a generated pinned lock are not claimed. POSIX uses `source .venv/bin/activate`.

### 2.7 Exact successfully executed command and observed result

From a fresh ZIP extraction, the executed commands included `python -m unittest discover -s tests -v` (**48 tests run, 46 passed, 2 skipped, 0 failed**) and `python -m mental_wellness_sop_pipeline demo --output demo_output` (**exit 0; 12 chapters written; audit decision `reject`; hard-fail `synthetic_fixture_source_used_for_publication`; human approval required**). `run --mode generate-only`, `run --mode audit-only`, explicit `audit`, `run --resume` and `run --resume --repair-chapter purpose_scope` also exited 0 using the bundled synthetic metadata store. The repair left all 12 chapters complete and preserved prior artifacts. The full command table and limitations are in `docs/FINAL_VERIFICATION_REPORT.md`.

### 2.8 Implemented versus incomplete functionality

Implemented and offline-tested: 12-chapter generation contract, deterministic mock, lexical four-corpus routing/filters, citation provenance, independent weighted audit, hard-fail gates, checkpoint/resume/repair, CLI modes, 13 fault scenarios and release packager. Not verified with real dependencies: BGE model download, FAISS indexing/search, BM25 live index integration and live Groq call. Incomplete/blocked: authoritative 13-chapter comparison, exact pinned dependency lock due network outage, real legal/clinical source ingestion/review, semantic entailment, 100-run metrics experiment, external hosting URLs and license confirmation for adapted code. Human approval is required.

### 2.9 AI tools, models and coding assistants used

Development assistance: OpenAI Codex (GPT-6 as identified by the current Codex environment) assisted with code, review and documentation. Runtime default: deterministic `MockProvider`, not an LLM. Configured optional runtime model: Groq via OpenAI-compatible SDK; no live call was run. Configured embedding model: `BAAI/bge-small-en-v1.5`; no real download/index integration was run. Confirm the development model label against your own session before submission.

## Section 3: Failure analysis and engineering review — 25 points

Use the copy-ready answers in `docs/SECTION_3_FAILURE_ANALYSIS.md`. They use the assessment's hypothetical CH-01..CH-05 state, meet each stated word limit, and explicitly state that this case was not run as a live experiment. No 100-SOP-run metric result is claimed; 3D gives a measurement plan.
