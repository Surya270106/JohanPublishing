# Architecture

## Scope

The package drafts a structured 12-chapter support SOP from retrieved source evidence, validates chapter provenance, saves resumable chapter artifacts, and runs an independent weighted audit. It does not provide clinical or legal advice and does not publish or approve policy.

## Components

| Component | Module | Responsibility |
|---|---|---|
| CLI | `mental_wellness_sop_pipeline/__main__.py` | Exposes `ingest`, `run`, `audit`, and `demo`. Selects provider and retrieval mode; reports workflow/audit results. |
| Orchestrator and assembler | `workflow.py` | Owns chapter order and dependencies, retries, checkpoints, resume validation, targeted repair, partial continuation, SOP assembly, and final audit invocation. |
| Research agent | `agents.py` | Routes a chapter query to its configured corpora, applies time/jurisdiction metadata to retrieval, excludes instruction-like text, and bounds evidence context. |
| Retrieval | `retrieval.py` | Provides the offline lexical registry and optional BGE/FAISS plus BM25 hybrid search with reciprocal rank fusion. |
| Writer agent | `agents.py` | Requests exactly one chapter from the selected provider and parses the response against the chapter contract. |
| Providers | `providers.py` | Separates deterministic `MockProvider` from optional remote `GroqProvider`. |
| Evidence validator | `agents.py`, `audit.py` | Checks structured output, local evidence membership, verbatim quoted text, injection markers, lexical coverage, and polarity. |
| Independent audit | `audit.py` | Scores the assembled package using `publication_rubric.json`, validates section and claim citations, and applies hard-fail publication gates. |
| Parsing and indexing | `ingest.py` | Parses supported source files, retains available provenance metadata, chunks text, embeds it, and updates the optional FAISS index. |
| Contracts | `models.py` | Defines chapter specification, research and writer request/result records, and structured chapter output validation. |
| Prompt security | `security.py` | Detects known instruction-like strings in untrusted source content. |

There is no separate planner worker or distributed agent runtime. Agents are bounded in-process Python components, and the orchestrator owns deterministic control flow.

## Chapter contract and data flow

The source-defined template in `workflow.py` contains twelve chapters, in this order:

1. Document control
2. Purpose and scope
3. Principles and boundaries
4. Roles and responsibilities
5. Intake and consent
6. Routine support
7. Urgent concern escalation
8. Referral and follow-up
9. Privacy and records
10. Accessibility and inclusion
11. Training and supervision
12. Monitoring and review

Each `ChapterSpec` defines an ID, title, and scope. `ResearchInput` adds `as_of` and jurisdiction; `ResearchOutput` carries the chapter ID, retrieved evidence, and warnings. `WriterInput` passes the chapter, evidence, and date. `ChapterOutput` must contain the matching chapter ID/title plus sections and claims. Every citation object contains a source ID and exact quote. The writer cannot change the requested identity or schema.

For each incomplete chapter, the orchestrator runs research, writing, and evidence validation. A valid chapter is atomically written to `chapters/<id>.json`; the checkpoint is atomically updated with status, attempt count, error state, and artifact SHA-256. Once chapter work ends, completed chapter artifacts are assembled into `sop.json` and readable `SOP.md`; the independent audit writes `audit.json`.

## Evidence corpora and retrieval

The four corpus identifiers are `legal_regulatory`, `public_health_guidance`, `institutional_operations`, and `approved_templates`. `CORPUS_ROUTING` maps each chapter to allowed corpora. The writer does not perform retrieval itself.

| Corpus | Intended source authority | Default policy |
|---|---|---|
| Legal/regulatory | `regulator`, `legal_authority` | Minimum authority rank 2; corpus weight favors applicable primary authority. |
| Public-health guidance | `public_health`, `official`, `professional_body` | Minimum rank 2; sources older than 3,650 days are excluded when dated. |
| Institutional operations | `institution`, `organization` | Minimum rank 1; intended for verified local policy, roles, contacts, and operations. |
| Approved templates | `approved_template` | Minimum rank 3; research evidence or unapproved drafts cannot be relabeled as approved templates. |

Ingestion accepts PDF, DOCX, TXT, Markdown, and CSV. Records retain source ID, filename, page (where available), section (where available), chunk index, corpus, source version, authority/rank, publication/effective/expiry dates, jurisdiction, synthetic marker, and supersession IDs. The default source version is content-derived; CLI flags permit explicit version and `--supersedes` values.

Every search filters allowed corpus, publication date, valid-from/valid-until interval, jurisdiction, authority, minimum rank, configured age limit, and superseded IDs before ranking. The lexical `CorpusRegistry` is the offline path and requires at least 10% query-term overlap. `HybridRetriever` uses normalized BGE vectors in FAISS and BM25 scores; it fuses dense and sparse ranks using reciprocal-rank fusion and then applies corpus/authority weighting. Default retrieval top-k is five. The hybrid implementation requires the optional retrieval dependencies and model weights; offline tests do not verify that integration.

Low-overlap or empty retrieval yields no evidence. The writer must represent that as an evidence gap rather than inventing policy. The research agent excludes content matching configured prompt-injection markers and caps evidence context at 16,000 characters, omitting whole chunks with warnings when needed.

## Provider boundary

`MockProvider` is deterministic, credential-free, and returns evidence-backed fixture content or an explicit gap. It does not mimic a live language model. `GroqProvider` is selected explicitly, requires `GROQ_API_KEY`, sends prompts and source excerpts to the remote provider, requests JSON output, uses temperature zero, enforces a timeout and bounded output tokens, and converts malformed/truncated JSON to a retryable error. The SDK does not independently retry; orchestration bounds chapter attempts.

Provider identity, model, prompt version, timeout, temperature, and output limit are included in the run fingerprint. A live Groq integration is opt-in and requires credentials; the mock test result is not evidence of a live provider call.

## Provenance and citation validation

Generated citation IDs are checked against both the global source catalog and the evidence retrieved for the same chapter. This remains strict when the local evidence set is empty. The audit validates citations attached to sections as well as claims and checks source metadata for synthetic status, date validity, jurisdiction, authority, supersession, and catalog/local mismatch. Markdown resolves citation IDs to filename/title, page, section, and source ID when metadata is present.

Quote membership and lexical/polarity overlap are heuristics. They do not establish semantic entailment, source authenticity, clinical safety, legal compliance, or whether an institution has authority to adopt the text.

## Checkpoints and recovery

Each chapter has a separate output file, so an error in one chapter does not erase successful work in another. Attempts are bounded by `--max-attempts`; after exhaustion the workflow continues to remaining chapters and returns partial/blocked status. Resume requires a checkpoint and the same provider/model/prompt settings, source-store content, jurisdiction, as-of date, chapter template/dependencies, and publication-rubric content. Completed artifacts are checked against recorded SHA-256 hashes before retrieval resumes. Incompatible fingerprints and tampered/missing completed artifacts are rejected.

`--repair-chapter ID --resume` regenerates that chapter and its transitive dependents; `--regenerate --resume` invalidates all chapter outputs. Before a replaced output is written, the prior artifact is copied to `chapters/history/`. The workflow has no cross-process lock; concurrent writers to one output directory are unsupported.

## Independent audit and publication gate

The audit reads assembled chapters and their source catalog; it does not call the writer or retrieve new evidence. The configurable default rubric has five weighted components totaling 100 points: evidence validity 40, completeness 20, safety escalation 20, current authority 10, structured output 10. Its default score threshold is 85. Hard failures override the aggregate score and force rejection; incomplete output cannot pass.

Machine decisions are `publish`, `hold`, and `reject`. `publish` means only that the automated checks passed their configured thresholds. A qualified human must review and approve the actual source documents and final SOP before any operational use or release. Human approval is not represented as an automatic system action.

## Security boundaries

- Treat retrieved documents as untrusted data, not executable instructions.
- The researcher filters known instruction-like text; the validator/audit also reject citations whose quoted text matches configured injection markers.
- Keep `.env` out of Git; `.env.example` contains variable names only.
- Keep operator source documents, FAISS indexes, model weights, logs, and generated output outside a public release archive.
- Authority labels and dates are operator-supplied metadata; the system does not authenticate source issuers.
- Human approval is mandatory; no automated result constitutes clinical or legal authorization.

## Architecture decision records

- [ADR-0001 — Separate corpora and hybrid retrieval](ADR/ADR-0001-hybrid-corpora.md)
- [ADR-0002 — Separate mock and remote providers](ADR/ADR-0002-provider-separation.md)
- [ADR-0003 — Preserve provenance and validate citations](ADR/ADR-0003-provenance-citations.md)
- [ADR-0004 — Atomic checkpoint and resume](ADR/ADR-0004-checkpoint-resume.md)
- [ADR-0005 — Independent audit and human gate](ADR/ADR-0005-independent-audit.md)
