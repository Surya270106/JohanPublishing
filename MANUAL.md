# Operator manual

## 1. Prerequisites and offline setup

Python 3.11 or newer is the declared support range; verification ran on Python 3.12.10, Windows 11/PowerShell. From the extracted folder:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-mock.txt
python -m unittest discover -s tests -v
```

On macOS/Linux, activate with `source .venv/bin/activate`. The mock workflow uses the standard library, so dependency installation can be omitted if desired. `requirements.txt` installs optional real retrieval and Groq dependencies; `requirements-rag.in` and `requirements-groq.in` show those groups. They declare version ranges rather than a fully resolved lock.

## 2. Source ingestion and metadata

Four separate corpus keys are accepted: `legal_regulatory`, `public_health_guidance`, `institutional_operations`, and `approved_templates`. Only ingest documents whose authority/category you have independently verified. The sample data is synthetic test data; it is not an authority source.

Example for an operator-provided Markdown source (requires optional BGE/FAISS dependencies and model download):

```powershell
python -m mental_wellness_sop_pipeline ingest .\sources\policy.md --store .\workspace --corpus institutional_operations --authority institution --authority-rank 3 --published-on 2026-01-01 --valid-from 2026-01-01 --jurisdiction US --source-version policy-v3 --supersedes old-source-id
```

Repeat `--supersedes OLD_ID` for each replaced source. Supported file types: PDF, DOCX, TXT, Markdown and CSV. Parsing retains filename, page where available, Markdown/DOCX section, stable source ID and version metadata. PDFs and DOCX need the declared optional parsing packages. Ingestion creates embeddings with `BAAI/bge-small-en-v1.5` and FAISS; the model weights are downloaded by Sentence Transformers. Do not infer or invent source rank, authority, dates or jurisdiction. Store personal or sensitive evidence outside the package and protect the resulting workspace.

The offline mock demo does not require source ingestion. For lexical retrieval from a prepared `meta.json` registry:

```powershell
python -m mental_wellness_sop_pipeline run --provider mock --retrieval lexical --store .\workspace --output .\output --as-of 2026-01-01 --jurisdiction US
```

Real hybrid retrieval uses the indexed FAISS vectors plus BM25 and reciprocal rank fusion, after corpus/date/authority/jurisdiction/supersession filtering:

```powershell
python -m mental_wellness_sop_pipeline run --provider mock --retrieval hybrid --store .\workspace --output .\output --as-of 2026-01-01 --jurisdiction US
```

## 3. Generation, audit and recovery

`run` defaults: provider `mock`; retrieval `auto` (lexical for mock, hybrid for Groq); store `workspace`; output `output`; max attempts 2; `--as-of` current local date; jurisdiction `global`; mode `both`. The default 12-chapter template and dependency graph are source-code editable in `workflow.py`.

```powershell
# Generate chapters without audit
python -m mental_wellness_sop_pipeline run --provider mock --retrieval lexical --store .\workspace --output .\output --mode generate-only

# Audit the saved package without generation/retrieval
python -m mental_wellness_sop_pipeline run --output .\output --mode audit-only

# Equivalent explicit audit command
python -m mental_wellness_sop_pipeline audit --input .\output\sop.json --output .\output\audit.json

# Generate and independently audit
python -m mental_wellness_sop_pipeline run --provider mock --retrieval lexical --store .\workspace --output .\output --mode both

# Resume incomplete work using identical provider, model/prompt, evidence, jurisdiction, dates, template and rubric
python -m mental_wellness_sop_pipeline run --provider mock --retrieval lexical --store .\workspace --output .\output --resume --max-attempts 3

# Rebuild one chapter and every transitive dependent, then re-audit
python -m mental_wellness_sop_pipeline run --provider mock --retrieval lexical --store .\workspace --output .\output --resume --repair-chapter roles_responsibilities

# Regenerate all chapters and re-audit
python -m mental_wellness_sop_pipeline run --provider mock --retrieval lexical --store .\workspace --output .\output --resume --regenerate
```

`--repair-chapter` and `--regenerate` require `--resume`; they invalidate the selected target/dependents or all chapter artifacts and preserve old versions under `output/chapters/history/`. Fingerprints reject changes to provider/model/prompt settings, source-store content, jurisdiction, as-of date, chapter template/dependency, or rubric. Completed untouched chapter files are verified by SHA-256 and skipped. SIGINT/keyboard interruption writes checkpoint state; rerun with the same command plus `--resume`.

`--max-attempts` must be positive. Each failed generation is retried up to the limit. An exhausted chapter remains `failed`; chapters with any prerequisite that is not `completed` become `blocked`, record the unmet IDs in `blocked_by`, and receive no retrieval or provider attempts. Other dependency branches continue. Failed and blocked IDs are returned separately. `workflow_status` is `completed` only when all 12 chapters complete, `partial` when some complete and others fail or block, and `blocked` when no chapter completes. Failed/omitted chapter artifacts are excluded from the final structured SOP, and incomplete work cannot pass audit.

On compatible resume, completed chapters are skipped, failed chapters stay exhausted, and blocked chapters are rechecked against their prerequisites. Ordinary resume does not retry a failed chapter even if `--max-attempts` is increased. Use `--repair-chapter ID --resume` to reset that chapter and all transitive dependents; after the repaired prerequisite completes, those dependents become eligible. Unrelated chapters remain untouched. The workflow version is part of the run fingerprint, so checkpoints created before dependency enforcement are rejected and must be regenerated in a new output directory.

CLI `run` exit codes: `0` workflow completed (the machine audit may still say reject/hold); `1` audit itself failed; `2` workflow partial/blocked. A reject/hold is reported in JSON and does not authorize publication. `audit`/`demo` print machine output and return normal command success unless an error occurs.

Output directory: `chapters/<chapter-id>.json`, `chapters/history/`, `checkpoint.json`, `sop.json`, `SOP.md`, `audit.json`. Section/claim citations resolve to evidence filename, page, section where available, and source ID in Markdown. Every machine audit sets human approval required. `publish` means only that the configured machine gates passed; a qualified human must still approve. Mock fixtures are marked synthetic and must reject publication.

## 4. Optional real Groq provider

Copy `.env.example` to `.env`, supply `GROQ_API_KEY` and optionally `GROQ_MODEL`, then run:

```powershell
python -m pip install -r requirements-groq.in
python -m mental_wellness_sop_pipeline run --provider groq --retrieval lexical --store .\workspace --output .\output
```

Groq receives chapter prompts and retrieved excerpts. Source text is treated as untrusted data; it is not guaranteed safe or semantically verified. Live provider tests are opt-in and require credentials. This environment has not made a live call.

## 5. Troubleshooting and limits

- `Cannot resume: run fingerprint differs`: use the original evidence/configuration or a new output directory. Do not force stale evidence reuse.
- `Cannot resume: artifact hash mismatch`: preserve the output for diagnosis; repair/regenerate explicitly.
- `No module named faiss` or sentence-transformers: install `requirements-rag.in` where a compatible package index is available. Current real dependency installation was not verified.
- BGE model download failures: check network/cache permissions. No model weights are included in the release archive.
- Empty retrieval: expected evidence-gap chapters and a hold/reject; add verified sources and rerun. Do not fill missing contacts or emergency procedures from model memory.
- Citation validation uses exact quote membership and lexical/polarity overlap. It cannot prove semantic entailment, clinical correctness, legal compliance, or source authenticity.
- No real institutional source corpus, legal/clinical review, security assessment, or qualified human approval is bundled.
- Source authority and validity metadata are operator-supplied and must be independently verified before use.

## 6. Release package

After your final local commit and a clean working tree, create the ZIP:

```powershell
python scripts/package_release.py --output .\dist\mental_wellness_sop_pipeline.zip
```

It packages only the exact commit with `git archive`, adds `COMMIT_SHA.txt` and `RELEASE_MANIFEST.json`, validates the archive, and writes the `.sha256` sidecar. Run it after committing all intended changes and confirming the working tree is clean. Never publish secrets, personal source data, or downloaded model artifacts.

## 7. Continuous integration

`.github/workflows/ci.yml` runs on pushes to `main`, pull requests targeting `main`, and manual dispatch. It tests Python 3.11 and 3.12 on Ubuntu using mock requirements only, then runs `pip check`, `compileall`, and the complete unittest suite. It does not require credentials, live provider calls, or model downloads. Local test results do not imply that the GitHub Actions run has passed.
