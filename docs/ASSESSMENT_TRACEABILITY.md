# Assessment requirement-to-code-to-test traceability

Review date: 2026-12-11. This matrix is based on the assessment brief pasted in the chat. The exact Google Form URL and full verbatim prompt text were not supplied or recovered. Do not present this as an official rubric transcription. The matrix records the implementation and verification status; source files are the executable authority.

## Section 1 — Design (30 points; RAG 5)

| ID | Requirement | Implementation/document | Verification / status |
|---|---|---|---|
| 1A | SOP architecture and chapter plan | `docs/SECTION_1_DESIGN.md`; `workflow.py:CHAPTERS`, `CHAPTER_DEPENDENCIES` | 12 actual chapters documented; exact 13-vs-12 comparison blocked because authoritative earlier Section 1 document is absent. |
| 1B | Static versus dynamic strategy | `docs/SECTION_1_DESIGN.md` | Governance boundary documented; no external canonical-content system is implemented; missing mandatory data remains gap. |
| 1C | Agents and pipeline architecture | `agents.py`, `workflow.py`, `audit.py`, `docs/SECTION_1_DESIGN.md` | Researcher/writer/validator/orchestrator/auditor inputs, outputs and failure behavior documented. No separate planner agent claimed. |
| 1D.1 | Four RAG corpora, source policy and ingestion | `retrieval.py:CORPORA`, `CorpusPolicy`, `ingest.py` | Keys are legal_regulatory, public_health_guidance, institutional_operations, approved_templates. Mock corpus tests pass; real ingestion requires unverified heavy dependencies. |
| 1D.2 | Why/where RAG is used | `CORPUS_ROUTING`; `docs/SECTION_1_DESIGN.md` | Chapter-stage routing table and reasons documented; `test_each_chapter_has_explicit_four_corpus_routing`. |
| 1D.3 | Retrieval quality, evidence controls and failure | `retrieval.py`, `agents.py`, `security.py`, `audit.py` | Date/jurisdiction/authority/supersession filters, lexical abstention, context cap, injection filtering, strict citations; tests listed below. Lexical support is not semantic entailment. |
| 1E | Generation, audit and scoring | `models.py`, `audit.py`, `publication_rubric.json`, `engineering_rubric.json` | Publication weights sum to 100; engineering total 45, RAG 5, detailed split inferred. Both totals tested. Hard-fail audit and human-approval gate documented. |
| 1F.1 | Context-window strategy | `agents.py:fit_evidence_context`, `providers.py` | 16,000-character evidence cap; Groq output capped. Whole-chunk budget test passes; no tokenizer-exact estimate or finish-reason truncation flag. |
| 1F.2 | Checkpoint/resume | `workflow.py:_run_fingerprint`, `_atomic_json` | Provider/model/prompt, evidence content, jurisdiction/date/template/rubric and artifact hashes verified. Interruption/resume and mismatch tests pass. |
| 1F.3 | Regeneration/re-audit | `workflow.py:_dependent_chapters`, CLI `--repair-chapter`, `--regenerate`, audit modes | CLI-mode and dependency invalidation tests pass; prior artifacts retained; SOP-level audit runs after generation. |
| 1F.4 | Failure/continuation | `workflow.py:run_sop`, chapter checkpoint states | Fault tests assert retry exhaustion, continuation, partial output and audit rejection. No concurrent output-directory lock. |
| 1G | CLI | `__main__.py`; `MANUAL.md` | `run` supports both/generate-only/audit-only/resume/repair/regenerate; `audit`, `demo`, `ingest`; CLI tests pass. |
| 1H | ADRs | `docs/ADR/ADR-0001...0005` | Five ADRs cover requested decisions with context/options/decision/trade-offs/consequences. |

## Section 2 — Working prototype (45 points; RAG 5)

### 2.1 Fault-injection scenarios

| # | Scenario | Test(s) | Expected/observed assertion |
|---:|---|---|---|
| 1 | Malformed/truncated JSON | `test_truncated_provider_response_retries_and_later_chapters_complete`; `test_malformed_output_is_retried_and_failed_chapter_does_not_erase_others` | Retry bounded; failed artifact not written; later chapter persists. |
| 2 | Repeated required placeholder | `test_repeated_required_placeholder_is_retried_and_never_published` | Both attempts fail; chapter absent; publication not eligible. |
| 3 | Unsupported claim/missing evidence | `test_invalid_model_evidence_is_retried_and_never_written`; `test_invalid_citation_and_unsupported_claim_hard_fail`; `test_missing_sources_produce_gaps_and_hold_not_fabricated_claims` | Invalid chapter rejected; gap remains explicit; audit hard-fails/holds. |
| 4 | No adequate/low-confidence retrieval | `test_low_confidence_retrieval_abstains`; `test_missing_sources_produce_gaps_and_hold_not_fabricated_claims` | Unrelated result filtered; no fabricated claim; publication blocked. |
| 5 | Conflicting/superseded/out-of-jurisdiction | `test_superseded_and_out_of_jurisdiction_sources_are_filtered`; `test_conflicting_sources_and_cross_chapter_claims_hard_fail`; `test_wrong_jurisdiction_and_low_authority_hard_fail` | Ineligible source filtered; conflicts and invalid citations hard-fail. |
| 6 | Instruction-like retrieved text | `test_prompt_injection_text_is_not_valid_evidence` | Injection is excluded/rejected; later workflow continues. |
| 7 | Static source conflict/stale version | `test_stale_approved_template_is_not_retrieved`; `test_conflicting_sources_and_cross_chapter_claims_hard_fail` | Stale template filtered; detected contradiction blocks publication. |
| 8 | Provider timeout/retry exhaustion | `test_provider_timeout_exhaustion_preserves_later_chapters`; `test_provider_failure_retries_with_bounded_attempts_and_continues` | Attempt count capped; failed chapter checkpoint retained; later chapters exist. |
| 9 | Resume after interruption | `test_interrupt_persists_progress_and_resume_skips_completed_chapters` | Completed files retained/skipped; interrupted work resumes. |
| 10 | Audit failure without stopping unrelated work | `test_audit_rejection_does_not_stop_independent_chapters` | All chapters finish, audit rejects synthetic source, outputs remain. |
| 11 | Chapter/SOP continuation | `test_retrieval_failure_is_recorded_and_later_chapters_complete`; `test_provider_failure_retries_with_bounded_attempts_and_continues` | Later chapter work continues and partial state is explicit. |
| 12 | Cross-chapter contradiction | `test_conflicting_sources_and_cross_chapter_claims_hard_fail`; `test_conflicting_emergency_sequence_hard_fails` | Contradiction/emergency-order hard-fail emitted. |
| 13 | Publication gate for incomplete SOP | `test_incomplete_sop_is_never_publishable`; `test_synthetic_fixture_cannot_pass_publication_gate` | Missing required chapter or synthetic source cannot publish; human approval remains required. |

Additional regressions: citations in sections only for synthetic/expired/future/not-yet-valid/wrong-jurisdiction sources; empty chapter-local evidence cannot use another chapter's source; mismatched catalog metadata; checkpoint fingerprint changes and artifact tampering; Markdown filename/page/section/source ID; CLI ingestion version/supersession flags; RRF fusion.

### Other Section 2 fields

| ID | Requirement | Evidence/status |
|---|---|---|
| 2.2 | Git repository URL | Placeholder only; project folder has no `.git`; user creates remote/repository. |
| 2.3 | Complete source ZIP | `scripts/package_release.py` packages committed tree and checks expected paths; packager tests run only in temporary local Git repositories. Final assessment ZIP requires user's final commit. |
| 2.4 | Full commit SHA in ZIP | Packager reads exact 40-character HEAD SHA and embeds it; no SHA invented or produced for this no-Git project directory. |
| 2.5 | Demo video URL | Script supplied; no video/URL fabricated. |
| 2.6 | Exact clean setup/run commands | README/MANUAL; mock stdlib-only commands verified from clean extraction. Full optional install blocked by package index network failure. |
| 2.7 | Exact successful command and result | `docs/FINAL_VERIFICATION_REPORT.md` records observed outputs only. |
| 2.8 | Implemented/incomplete | Report separates offline-tested, real-tested, skipped, incomplete and operator setup. |
| 2.9 | AI tools/models | Codex development disclosure; deterministic mock runtime; Groq/BGE configured but not live-verified. User should confirm account/session label. |

RAG implementation is separated into offline lexical tests and opt-in BGE/FAISS/BM25 tests. Real dependencies, model download and vector integration were not run. No real Groq call was run. A clean extraction test asserts mock workflow artifact generation and audit decision.

## Section 3 — Failure analysis (25 points)

| ID | Requirement | Implementation/evidence |
|---|---|---|
| 3A | Continuation and run-state, <=250 words | `docs/SECTION_3_FAILURE_ANALYSIS.md`; exact hypothetical states and preserved artifacts; word count printed. |
| 3B | Root-cause investigation, <=250 words | Same; trace prompts/schema/evidence/source/provider/repair/orchestration/checkpoint; word count printed. |
| 3C | Scoring/publication, <=200 words | Same; separates 100-point audit from 45-point engineering rubric; hard-fail behavior; word count printed. |
| 3D | Metrics over 100 runs | Measurement plan only. No 100-run experiment or metric values fabricated. |

## Cross-cutting release limitations

The authoritative Section 1 source and exact form text/link are unavailable. Dependency resolver could not reach package index, so exact pinned lock files are not claimed. DocMind checkout contained no discovered license/notice file; rights for adapted parsing/retrieval code need operator confirmation before public redistribution. Human approval and real source/legal/clinical review are manual requirements.
