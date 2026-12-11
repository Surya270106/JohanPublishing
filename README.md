# Mental Wellness SOP Pipeline

A standalone Python pipeline that retrieves policy evidence, drafts a structured 12-chapter mental-wellness support SOP, preserves citations and provenance, and produces an independent audit report. The default mock workflow runs locally without API credentials or downloaded model weights.

## What the pipeline does

For each chapter, the workflow selects eligible evidence from chapter-routed corpora, asks a provider for structured chapter output, validates its citations, and saves the chapter with an atomic checkpoint. It enforces chapter prerequisites, continues independent branches after failures, can resume compatible runs, and audits the assembled SOP before returning a publication decision.

The built-in demo uses synthetic fixture records. It creates complete chapter artifacts, then the audit rejects publication because those sources are synthetic. This rejection is expected; the demo is not institutional or clinical guidance.

## Implemented capabilities

- Typed chapter, research, and writer contracts with deterministic orchestration.
- Four corpus categories with source authority, jurisdiction, validity dates, version, and supersession metadata.
- Offline lexical retrieval for mock runs; optional BGE/FAISS plus BM25 reciprocal-rank fusion for hybrid retrieval.
- Deterministic `MockProvider` and a separately configured optional Groq provider.
- Section- and claim-level citations with source ID, quote, filename, page, and section provenance where available.
- Independent weighted publication audit with hard-fail gates.
- Per-chapter checkpoints, prerequisite blocking, bounded retries, resume fingerprints, targeted repair, and preservation of previous chapter artifacts.

## Architecture

```mermaid
flowchart LR
    CLI[CLI<br/>__main__.py] --> ORCH[Workflow orchestrator<br/>workflow.py]
    ORCH --> RESEARCH[Research agent<br/>agents.py]
    RESEARCH --> RETRIEVAL[Retrieval component]
    subgraph SOURCES[Evidence corpora]
      LEGAL[Legal / regulatory]
      HEALTH[Public-health guidance]
      OPS[Institutional operations]
      TEMPLATES[Approved templates]
    end
    LEGAL --> RETRIEVAL
    HEALTH --> RETRIEVAL
    OPS --> RETRIEVAL
    TEMPLATES --> RETRIEVAL
    RETRIEVAL --> RESEARCH
    RESEARCH --> WRITER[Writer agent<br/>agents.py]
    subgraph PROVIDERS[Provider boundary]
      MOCK[Deterministic MockProvider]
      GROQ[Optional GroqProvider]
    end
    WRITER --> MOCK
    WRITER --> GROQ
    MOCK --> WRITER
    GROQ --> WRITER
    WRITER --> VALIDATE[Evidence / schema validator<br/>agents.py + models.py]
    VALIDATE --> CHECKPOINT[Per-chapter artifact<br/>and checkpoint]
    CHECKPOINT --> ASSEMBLE[SOP assembly<br/>workflow.py]
    ASSEMBLE --> AUDIT[Independent publication audit<br/>audit.py]
    AUDIT --> DECISION[Publish-eligible / hold / reject]
    DECISION --> HUMAN[Qualified human approval]
    classDef corpus fill:#e7f1ff,stroke:#3572b0,color:#10253a;
    classDef provider fill:#fff0db,stroke:#bd7013,color:#402900;
    class LEGAL,HEALTH,OPS,TEMPLATES corpus;
    class MOCK,GROQ provider;
```

Detailed component contracts and data boundaries are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Operational commands and configuration are in [MANUAL.md](MANUAL.md).

## End-to-end workflow

```mermaid
flowchart TD
    START[CLI invocation] --> CONFIG[Load CLI options and provider]
    CONFIG --> RESUME{Resume requested?}
    RESUME -- Yes --> FINGERPRINT[Check run fingerprint and artifact hashes]
    FINGERPRINT -->|Mismatch| REFUSE[Reject resume; preserve checkpoint]
    FINGERPRINT -->|Match| LOOP[Process pending chapters; skip completed]
    RESUME -- No --> LOOP
    LOOP --> GATE{All prerequisites completed?}
    GATE -- No --> BLOCKED[Persist blocked status and blocked_by; continue]
    GATE -- Yes --> RESEARCH[Retrieve chapter evidence]
    RESEARCH --> EVIDENCE[Filter eligible evidence and instruction-like text]
    EVIDENCE --> WRITER[Generate structured chapter]
    WRITER --> VALIDATE[Validate schema and citation provenance]
    VALIDATE -->|Invalid / provider error| RETRY{Attempts remain?}
    RETRY -- Yes --> WRITER
    RETRY -- No --> FAILED[Mark chapter failed; retain other chapters]
    VALIDATE -->|Valid| SAVE[Persist chapter artifact and checkpoint]
    SAVE --> MORE{More chapters?}
    FAILED --> MORE
    BLOCKED --> MORE
    MORE -- Yes --> LOOP
    MORE -- No --> ASSEMBLE[Assemble completed chapters]
    ASSEMBLE --> MODE{Audit requested?}
    MODE -- No --> NOTRUN[Record audit not run]
    MODE -- Yes --> AUDIT[Run independent SOP audit]
    AUDIT --> HARDFAIL{Hard failure?}
    HARDFAIL -- Yes --> REJECT[Reject publication]
    HARDFAIL -- No --> SCORE{Meets configured threshold?}
    SCORE -- No --> HOLD[Hold for correction]
    SCORE -- Yes --> ELIGIBLE[Eligible for human review]
    NOTRUN --> END[Write SOP JSON / Markdown]
    REJECT --> END
    HOLD --> END
    ELIGIBLE --> HUMAN[Qualified human approval remains required]
```

An exhausted chapter is `failed`; a chapter with any incomplete prerequisite is `blocked` without retrieval or provider attempts. Independent branches continue. The run is `completed` only when every chapter completes, `partial` when some complete and others fail or block, and `blocked` when none complete. Compatible resume rechecks blocked chapters but leaves exhausted failures unchanged; targeted repair resets its target and transitive dependents, allowing them to run once prerequisites complete. Resume rejects changed provider/model/prompt, evidence, jurisdiction, as-of date, template, rubric, or workflow-version fingerprints. A machine `publish` result means eligible for human review only.

## Retrieval and evidence

The four registries are kept separate and routed by chapter. Metadata filters are applied before ranking; a source ID alone is not treated as evidence that a claim is supported.

```mermaid
flowchart LR
    subgraph CORPORA[Retrieved evidence]
      C1[Legal / regulatory]
      C2[Public-health guidance]
      C3[Institutional operations]
      C4[Approved templates]
    end
    C1 --> FILTER[Corpus route + authority + jurisdiction + date + validity + supersession filters]
    C2 --> FILTER
    C3 --> FILTER
    C4 --> FILTER
    FILTER --> CHOICE{Retrieval mode}
    CHOICE -->|Offline mock| LEX[CorpusRegistry lexical match]
    CHOICE -->|Optional hybrid| DENSE[BGE embeddings + FAISS]
    CHOICE -->|Optional hybrid| SPARSE[BM25]
    DENSE --> RRF[Reciprocal Rank Fusion]
    SPARSE --> RRF
    LEX --> META[Top-k chunks + provenance metadata]
    RRF --> META
    META --> WRITER[Writer receives bounded evidence]
    META --> AUDITOR[Audit checks cited source and chapter-local evidence]
```

Lexical retrieval is the credential-free mock path. The hybrid path requires optional packages and BGE model weights; it was not exercised in the offline verification run. Citation checks use exact quote membership and lexical/polarity heuristics. They do not prove semantic entailment, source authenticity, legal compliance, or clinical correctness.

## Quick start

Python 3.11 or newer is recommended. From a clone:

```powershell
git clone https://github.com/Surya270106/JohanPublishing.git
cd JohanPublishing
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-mock.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m mental_wellness_sop_pipeline demo --output .\demo_output
```

POSIX setup uses `python3 -m venv .venv`, `source .venv/bin/activate`, then the same `python -m pip`, test, and demo commands. `requirements-mock.txt` has no third-party packages; the workflow and suite use the Python standard library by default.

Inspect `demo_output/SOP.md`, `demo_output/sop.json`, `demo_output/audit.json`, and `demo_output/checkpoint.json`. The audit must reject the demo's synthetic sources.

## CLI commands

The commands below use the synthetic registry bundled for offline evaluation. Create it once before running the `run` examples. The resulting audit must reject the synthetic sources.

```powershell
New-Item -ItemType Directory -Force .\workspace | Out-Null
Copy-Item .\sample_corpus_sources.json .\workspace\meta.json
```

These commands run against the bundled fixture. `ingest --help` checks the CLI interface; actual document ingestion requires an operator source file plus the optional parsing/embedding dependencies described in [MANUAL.md](MANUAL.md).

```text
python -m mental_wellness_sop_pipeline --help
python -m mental_wellness_sop_pipeline ingest --help
python -m mental_wellness_sop_pipeline demo --output demo_output
python -m mental_wellness_sop_pipeline run --provider mock --retrieval lexical --store workspace --output output --mode both
python -m mental_wellness_sop_pipeline run --provider mock --retrieval lexical --store workspace --output generate_output --mode generate-only
python -m mental_wellness_sop_pipeline run --output output --mode audit-only
python -m mental_wellness_sop_pipeline audit --input output/sop.json --output output/audit.json
python -m mental_wellness_sop_pipeline run --provider mock --retrieval lexical --store workspace --output output --resume
python -m mental_wellness_sop_pipeline run --provider mock --retrieval lexical --store workspace --output output --resume --repair-chapter roles_responsibilities
```

`run` defaults to `--provider mock`, `--retrieval auto`, two attempts, global jurisdiction, and both generation and audit. `auto` selects lexical retrieval for mock and hybrid retrieval for Groq. `run` expects a registry at `<store>/meta.json`; use verified, appropriately authorized sources for operational work. See [MANUAL.md](MANUAL.md) for source metadata and mode details.

## Output structure

```text
output/
├── chapters/<chapter-id>.json
├── chapters/history/<chapter-id>-<hash>.json
├── checkpoint.json
├── SOP.md
├── sop.json
└── audit.json
```

Failed chapters are not inserted as completed chapters in the assembled SOP. The audit rejects an incomplete package.

## Testing

Run the offline suite with:

```powershell
python -m unittest discover -s tests -v
```

The suite covers deterministic generation, retrieval policy, citations, checkpoint/resume, CLI modes, failure injection, clean extraction, and packaging. `test_real_integrations.py` contains separate opt-in BGE/FAISS/BM25 and live Groq tests; those integrations are not part of the offline mock result and require packages, model weights, flags, and (for Groq) an API key.

Latest local verification: 56 tests run, 54 passed, 2 skipped, 0 failed. The two skipped tests are the opt-in real BGE/FAISS/BM25 and live Groq checks; neither integration is claimed as verified.

The GitHub Actions workflow is configured for Ubuntu with Python 3.11 and 3.12 on pushes to `main`, pull requests targeting `main`, and manual dispatch. It installs only `requirements-mock.txt`, checks dependencies, and compiles the application, tests, and scripts. It makes no provider calls and downloads no models. No GitHub Actions run has been claimed as passed from local verification.

## Project structure

```text
mental_wellness_sop_pipeline/
├── mental_wellness_sop_pipeline/   # CLI, ingestion, retrieval, agents, audit, workflow
├── tests/                           # Offline, extraction, packaging, and opt-in integrations
├── sample_sops/                     # Clearly synthetic structure example
├── sample_corpus_sources.json       # Synthetic demo evidence
├── .github/workflows/ci.yml          # Offline CI on Python 3.11 and 3.12
├── docs/ARCHITECTURE.md             # Component and data-flow details
├── docs/ADR/                        # Five architecture decision records
├── docs/THIRD_PARTY_NOTICES.md
├── scripts/package_release.py
├── publication_rubric.json
├── requirements*.txt / *.in
├── README.md
└── MANUAL.md
```

## Configuration

The mock path requires no credentials. Optional Groq configuration uses `GROQ_API_KEY` and `GROQ_MODEL` from a local `.env` file; `.env.example` contains names only. Optional BGE/FAISS/BM25 and parsing packages are declared in `requirements-rag.in`; Groq packages are in `requirements-groq.in`. `requirements.txt` combines the optional groups. These files specify version ranges, not a resolver-generated lock.

## Human review and publication approval

The weighted audit emits `publish`, `hold`, or `reject`; hard failures override its score. `publish` means only that configured automated checks passed. A qualified human must verify source authority, local applicability, contacts, clinical/legal requirements, and the final text before any SOP is used or released. The mock demo is synthetic and must be rejected.
