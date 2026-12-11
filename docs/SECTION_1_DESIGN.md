# Section 1 — SOP and production pipeline design

**Assessment allocation:** 30 points, including 5 RAG points. This is an engineering design for the prototype, not clinical/legal guidance. The assessment brief supplied in the chat gives requirement IDs and section totals but not a recoverable full Google Form text or the authoritative 13-chapter list.

## 1A. SOP architecture and chapter plan

The code currently defines 12 chapters in `workflow.py` as `CHAPTERS`. Order below is required output order. Dependencies come from `CHAPTER_DEPENDENCIES`; `document_control` is the root. Each generated chapter contains the requested sections, claims, citations, retrieved evidence, warnings and provider identity. Static/dynamic labels describe governance expectations, not that safe canonical content is bundled.

| ID / title | Objective and key contents | Inputs → outputs | Dependencies / sequence | Static or dynamic | Required evidence |
|---|---|---|---|---|---|
| `document_control` — Document control | Owner, approval, version, effective/review dates, change history | Governance metadata + approved template → control record | 1; none | Static fields, with dynamic version/date/owner values | Institution-approved document-control template |
| `purpose_scope` — Purpose and scope | Purpose, users, applicability, limits | Mandate + policy → scope | 2; document_control | Static approved scope plus institution-specific values | Legal/operational mandate and template |
| `principles_boundaries` — Principles and boundaries | Voluntary, respectful support and role limits | Approved policy + guidance → boundaries | 3; purpose_scope | Static approved principles; local roles are dynamic | Current public-health guidance and approved policy |
| `roles_responsibilities` — Roles and responsibilities | Accountability, handoffs and contact ownership | Org chart and approved roles → responsibility map | 4; principles_boundaries | Static role definitions; named people/contacts dynamic | Current institutional operations evidence |
| `intake_consent` — Intake and consent | Request, information, choice and consent steps | Role map + approved consent/privacy rules → intake process | 5; roles_responsibilities | Static approved consent process; local channels dynamic | Applicable legal/regulatory and institutional sources |
| `routine_support` — Routine support | Bounded non-urgent support and follow-up | Intake + approved guidance → routine steps | 6; intake_consent | Static approved boundaries; staffing/pathways dynamic | Public-health guidance and local operations |
| `urgent_escalation` — Urgent concern escalation | Immediate concern response, contact and transfer steps | Roles + routine process + validated local contacts → urgent steps | 7; roles_responsibilities and routine_support | Static approved sequence; contact details dynamic and verified | Current approved emergency protocol and contacts |
| `referral_follow_up` — Referral and follow-up | Qualified referral, consent, handoff ownership, timing | Escalation + current pathway data → referral steps | 8; urgent_escalation | Approved referral standard plus dynamic availability | Public-health guidance and local referral operations |
| `privacy_records` — Privacy and records | Confidentiality, sharing, access, retention and documentation | Applicable rules + local controls → records process | 9; roles_responsibilities | Legal rules static until formally changed; controls dynamic | Current law/regulation and institutional controls |
| `accessibility_inclusion` — Accessibility and inclusion | Language, disability and practical access adjustments | Policy + services → accommodations | 10; intake_consent | Approved commitments static; actual resources dynamic | Guidance and verified local service capability |
| `training_supervision` — Training and supervision | Role-based readiness, oversight and staff support | Roles + approved training program → readiness controls | 11; roles_responsibilities | Approved competencies static; schedule/roster dynamic | Guidance, policy and training records |
| `monitoring_review` — Monitoring and review | Quality checks, incident learning, review ownership/cadence | All chapters + governance → control loop | 12; roles, intake, routine, escalation, referral, privacy, accessibility, training | Review method static; results/cadence dates dynamic | Approved governance and operational evidence |

Earlier discussion referred to 13 chapters, but its source document is absent from the project and ZIP. Thus the 12-versus-13 count is recorded; an exact title/content comparison is blocked. No thirteenth chapter is invented. The current template is editable in source code; external chapter configuration is not implemented. This default is not claimed to match a company-provided list.

## 1B. Static versus dynamic content strategy

Canonical static content is approved language, role boundaries, consent/privacy rules, escalation sequence, criteria for referrals, and controlled templates. The source of truth is an institution-owned, reviewed document with an owner, version, jurisdiction, publication/effective dates, validity window and supersession link. The pipeline does not create that authority. Dynamic content includes names, telephone numbers, service availability, dates, local pathways, staffing, ownership and review results; operators must provide and verify these values from current institutional records.

The model may draft from retrieved approved evidence but cannot silently overwrite canonical text. Static changes require a versioned source update, conflict review, explicit chapter regeneration, independent audit and qualified human approval. Conflicting canonical documents are preserved as evidence and block/reject rather than being resolved by model preference. Missing mandatory data remains an explicit evidence gap or placeholder and blocks publication. Human review is mandatory for source changes, conflicting policy, urgent sequence, legal/clinical implications, unresolved values, or any proposed release.

## 1C. Components and agent contracts

| Component | Typed input → output | Bounded duty / tools | Provider and handoff | Failure behavior |
|---|---|---|---|---|
| `ResearchAgent` | `ResearchInput(chapter, as_of, jurisdiction)` → `ResearchOutput(chapter_id, evidence, warnings)` | Routes chapter query to eligible corpus set; retriever search; strips prompt-injection-like evidence; caps context at 16,000 chars | No LLM; hands evidence to writer | Retrieval exception is recorded for that chapter; empty/low-confidence result remains a gap |
| `WriterAgent` | `WriterInput(chapter, evidence, as_of)` → validated `ChapterOutput` | Calls provider only for one requested chapter; no retrieval/audit authority | Deterministic `MockProvider` by default; optional `GroqProvider`; hands parsed output to validator | Provider timeout/invalid JSON/schema error retries within chapter budget |
| `EvidenceValidationAgent` | `ChapterOutput` + chapter evidence → pass or `ValueError` | Checks quote identity, evidence membership, lexical support, polarity and injection | No model; precedes persistence | Invalid chapter is retried and never replaces completed artifact |
| Independent audit (`run_audit`) | completed chapters + global catalog + rubric + as-of/jurisdiction → weighted report | Checks section and claim citations, catalog/local evidence, metadata, required chapters, placeholders, conflicts | No LLM; invoked only after generation or explicit audit command | Failure is caught as audit status failed/reject; chapter artifacts remain |
| Orchestrator (`run_sop`) | retriever, provider, output path, run config → checkpoint/package | Enforces retries, state transitions, resume fingerprint, artifact hashes, dependency invalidation and final audit | Deterministic control flow; no model decision about publication | Partial/blocked run excludes failed chapters; valid unrelated artifacts persist |

The implementation has a validator and audit component, but no separately deployable planner agent. Agent boundaries are in-process Python classes/functions, not distributed workers. Groq is optional and not verified live. The mock does not impersonate Groq.

## 1D. RAG architecture (5/30 design points)

Four registries are actual retrieval targets: `legal_regulatory`, `public_health_guidance`, `institutional_operations`, `approved_templates`. Each has corpus-specific accepted authority labels, minimum rank and weighting in `CorpusPolicy.DEFAULTS`. All indexed records carry stable source ID, filename, page, section when available, corpus, source version, authority/rank, published/effective/expiry dates, jurisdiction, synthetic marker and `supersedes`. Markdown/DOCX headings are retained as section provenance. PDFs retain page numbers.

| Corpus | Purpose / acceptable authority | Accepted types | Exclusions | Retrieval and conflict policy |
|---|---|---|---|---|
| Legal/regulatory | Applicable laws, regulations and regulator publications; approved authority labels `regulator`, `legal_authority`, minimum rank 2 | PDF, DOCX, TXT, MD, CSV | Informal commentary, unlabeled summaries, unknown authority | Filter by jurisdiction/date/rank; reject stale or superseded; conflicts are surfaced and audit hard-fails cited conflict |
| Public-health guidance | Current government/public-health/professional-body guidance; labels in source policy, minimum rank 2 and max age 3,650 days | Same parsers | Research papers or unsupported web text treated as authority | Same eligibility filters and age cap; rank/fusion cannot override filters |
| Institutional operations | Institution-approved operational procedures, contacts and controls; `institution`/`organization`, minimum rank 1 | Same parsers | Unverified contacts, personal notes, synthetic fixtures for real publication | Current local jurisdiction and validity; local operational conflicts hard-fail if detected |
| Approved templates | Formally approved templates only; `approved_template`, minimum rank 3 | Same parsers | Research evidence, drafts, examples, any unapproved text | Template corpus cannot be substituted by research; stale or superseded templates are filtered |

Ingestion parses, sections and chunks input, creates stable source IDs and versions, stores metadata, and (for real path) adds BGE embeddings to FAISS. `HybridRetriever` applies the same metadata filters, BM25 sparse ranking, FAISS dense ranking and RRF, then corpus-authority weights. Offline tests use `CorpusRegistry` lexical retrieval and synthetic records. No official/legal/clinical source is bundled. Version defaults to content-derived identity; `--source-version` and repeated `--supersedes` allow explicit operator lineage. Effective date/jurisdiction accuracy remains operator responsibility.

### 1D.2 Stage-to-corpus mapping

| Stage / chapter group | Retrieval question | Corpus | Filters / expected evidence | Output and why retrieval is needed |
|---|---|---|---|---|
| Document control | Which approved template and current owner/version fields apply? | Institutional operations, approved templates | Current, local, authoritative template or control record | Evidence-backed metadata; model memory cannot know current local ownership |
| Scope and principles | What mandates and approved boundaries apply here? | Legal/regulatory, public-health guidance, approved templates | Applicable jurisdiction/date, authority | Bounded scope and principles; current rules are external and changeable |
| Roles and handoffs | Which roles own decisions and transfers? | All four where relevant | Local current role evidence; approved template separately | Responsibility map; role data is institution-specific |
| Intake, routine support | What approved consent, privacy and support procedures apply? | Institutional operations, public-health guidance, approved templates | Jurisdiction/date/authority, current local controls | Cited steps; prompts cannot encode full/local policy safely |
| Urgent escalation | Which approved sequence and verified local contact route apply? | All four as configured | Current local contacts, authority, validity; conflicting order flagged | Evidence gap or cited sequence; never infer phone numbers/protocol from model memory |
| Referral and follow-up | Which qualified pathways and ownership rules are current? | Public-health guidance, institutional operations, approved templates | Current jurisdiction, service validity, authority | Referral process; availability changes over time |
| Privacy and records | Which current legal obligations and local safeguards apply? | Legal/regulatory, institutional operations, approved templates | Applicable law/jurisdiction/effective date | Evidence-backed controls; legal text must be current and local |
| Accessibility/training/review | Which accommodations, training controls and governance requirements apply? | Routed mix of public-health guidance, institutional operations, legal/regulatory, templates | Authority/date/jurisdiction and source version | Evidence-linked operational requirements; local capability changes |
| Independent audit | Are citations eligible and chapters complete? | No new retrieval; saved catalog and chapter-local evidence | Re-check source metadata and provenance at run date | Deterministic audit; does not rely on model recollection |

Exact per-chapter routing is `CORPUS_ROUTING` in `retrieval.py` and is exercised by tests. The lexical mock applies a 10% query-token overlap floor. Real retrieval currently applies that lexical floor before RRF, then combines BM25 and BGE/FAISS ranks; this can exclude semantically relevant passages with few exact terms. There is no separate learned reranker. RRF is rank fusion, not semantic truth scoring. Top-k defaults to 5. Empty/low-overlap results produce evidence gaps. Prompt-injection phrases are filtered in researcher context and citations are checked again.

## 1E. Generation, audit and scoring contract

The writer returns exactly `{chapter_id,title,sections,claims}`. Each section has heading, text and citations; each factual claim has text and citations. Citation records contain source ID and exact quote. Typed validation rejects malformed fields/placeholders; the evidence validator checks membership, verbatim quote, injection phrases and lexical/polarity overlap. It does not establish semantic entailment or professional validity.

The independent audit checks every section and claim against both global catalog and that chapter's evidence, including empty evidence sets. It checks synthetic, expired, future-published, not-yet-valid, malformed-date, wrong-jurisdiction, below-authority, superseded, catalog mismatch, missing chapter, placeholders, injection, detected conflicts and emergency ordering. Scores are `evidence_validity` 40, `chapter_completeness` 20, `safety_escalation` 20, `current_authority` 10, `structured_output` 10 = **100**. Threshold is configurable, default 85. The anchors, evidence and deterministic validation methods are in `publication_rubric.json`. Hard failures override total. Machine `publish` means eligible for qualified human approval; the software never publishes or approves.

Assessment scores are separate: Section 1 **30** with RAG **5**; Section 2 **45** with RAG **5**; Section 3 **25**. `engineering_rubric.json` allocates the Section 2 points; all detailed weights are explicitly inferred and not official company weights. Do not compare the 45-point assessment rubric to the separate 100-point publication audit.

## 1F. Reliability

### 1F.1 Context window

Research evidence budget is 16,000 characters (approximate 4,000 English tokens at a 4-character/token planning estimate; actual tokenization varies). Whole chunks are retained in retrieval order, and oversized chunks are omitted with warning. This is a character-based proxy, not tokenizer-accounted input; system/user prompt overhead is not measured. Groq output cap is `min(3200, 1200 + 400 × evidence_count)` and timeout defaults to 45s; max retries in SDK are zero because orchestration owns retries. Malformed/truncated JSON raises a retryable validation error. No explicit provider finish-reason truncation detector exists.

### 1F.2 Checkpoint and resume

State is atomically written to `checkpoint.json` before attempts and after chapter completion/failure. Chapter files are separate and content-hashed. Fingerprint includes provider/model/prompt/timeout/temp/output-token configuration; source metadata and FAISS artifact hashes or registry content; jurisdiction; as-of date; chapter template/dependency version; publication rubric contents. Resume rejects mismatches and tampered or missing completed outputs before retrieval. Matching completed chapters are skipped. Interrupted chapter retains a resumable non-complete state. No cross-process lock is implemented.

### 1F.3 Regenerate and re-audit

`--repair-chapter ID --resume` invalidates the target and transitive dependency descendants; `--regenerate --resume` invalidates all. Existing output is copied to `chapters/history/<chapter>/<old-sha>.json`. Any generate-and-audit run re-audits the assembled package; `audit`/`--mode audit-only` evaluates saved output without generation/retrieval. `generate-only` marks audit not_run; it must not imply audited status. Audit is SOP-level; there is no selective audit scope that safely avoids full final re-audit.

### 1F.4 Continuation and state vocabulary

Chapter status: pending, running, retrying, interrupted, completed, failed. Workflow status: completed, partial, blocked. Audit: not_run, completed, failed; audit decision: publish, hold, reject. `NOT_GENERATED` means there is no artifact for a chapter; `NOT_RUN` describes an audit not executed. `APPROVED/PUBLISHED` are deliberately not machine states: human review is external. Chapter failure after retry cap does not erase unrelated chapters; failed chapter is omitted from final SOP and audit hard-fails incompleteness. Audit rejection happens after generation and does not stop chapter work. Audit exception records failed/reject while preserving chapter outputs.

## 1G. CLI contract

Commands: `ingest`, `run`, `audit`, `demo`, and legacy `assess`. `run --mode` is `both` (default), `generate-only`, or `audit-only`; `run --resume`; `--repair-chapter` and `--regenerate` require resume; `--max-attempts` defaults to 2; provider defaults mock; retrieval auto selects lexical for mock/hybrid for Groq. Defaults and examples are in `MANUAL.md`. Exit: run 0 completed regardless of audit decision, 1 audit engine failed, 2 partial/blocked. JSON contains the actual decision; consumers must inspect it. CLI mode tests exercise all modes and targeted repair. Ingest source version and supersession CLI flags are tested for presence; actual FAISS ingestion remains unverified.

## 1H. Architecture decision records

See `docs/ADR/ADR-0001-hybrid-corpora.md`, `ADR-0002-provider-separation.md`, `ADR-0003-provenance-citations.md`, `ADR-0004-checkpoint-resume.md`, `ADR-0005-independent-audit.md` for context, options, decision, trade-offs and consequences.
