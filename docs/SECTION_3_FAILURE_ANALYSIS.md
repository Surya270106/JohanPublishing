# Section 3 — Failure analysis and engineering review

**Assessment allocation: 25 points.** The following CH-01..CH-05 state is the assessment's hypothetical case. It has not been executed as a real workflow run.

## 3A. Run-state and continuation decisions (maximum 250 words)

CH-01 remains `COMPLETED` because its chapter artifact passed local validation. CH-02 is `FAILED` after its configured repair/retry budget because the mandatory placeholder remains; preserve its failed checkpoint entry and all prior artifact versions, but do not include it as a completed chapter in the final SOP. CH-03 is `COMPLETED` as a generated artifact, yet its contradiction with CH-01 makes the independent SOP audit `REJECTED`. CH-04 is `NOT_GENERATED`: provider timeout exhausted retries, so its audit state is `NOT_RUN`; later independent chapters may continue, and the run is `PARTIAL` or `BLOCKED` depending on whether any chapters completed. CH-05 is static and `FAILED` because its canonical source lacks required evidence; preserve the source version and gap record, do not synthesize missing content.

Continue unaffected chapters within their retry budgets. Do not claim the SOP is complete or publishable. Preserve `checkpoint.json`, each completed `chapters/<id>.json`, failed attempt/error state, `chapters/history/`, source catalog/version metadata, `sop.json`, `SOP.md`, and `audit.json` with the contradiction and rejection. After correcting CH-02/CH-04/CH-05 and resolving CH-03/CH-01, regenerate affected dependency descendants and run a full SOP-level audit. Qualified human approval remains mandatory even if a later audit is eligible.

**Word count: 197 (limit 250).**

## 3B. Root-cause investigation (maximum 250 words)

Start with the saved run fingerprint, checkpoint lineage, artifact hashes, timestamps and exact failed field/chapter. Reproduce from a copy of the run without overwriting the evidence. Inspect the chapter contract, static/dynamic classification, prompt version and provider/model configuration. Confirm the expected schema and placeholder rule, then inspect raw model response and retry history for truncation, repeated text or stale output. Verify the source catalog and chapter-local evidence: source ID, quote, filename/page/section, version, authority, jurisdiction, publication/effective/expiry dates and supersession chain. For CH-05, locate the canonical source owner and version and identify which required evidence is absent; do not fill it from model memory. For CH-03, inspect both claims, exact cited passages, polarity and emergency sequencing, then identify the dependency or review that should resolve the conflict. Review validator results and whether it rejected or incorrectly accepted the field. Examine repair inputs, retry count, generated artifact hashes and whether history preserved the previous version. Finally inspect orchestrator transitions, continuation, audit output and checkpoint writes. Add a focused deterministic regression test for each root cause before repair. Resume only with matching fingerprint after evidence or templates are corrected; changed inputs require explicit regeneration and a fresh final audit.

**Word count: 201 (limit 250).**

## 3C. Scoring and publication decision (maximum 200 words)

Score each required parameter from its cited evidence and validated chapter field; do not award points for a source ID without a valid local citation and support check. The 100-point SOP audit weights evidence 40, completeness 20, safety escalation 20, current authority 10 and structured output 10. CH-02's unresolved mandatory placeholder fails structure and triggers a hard gate. CH-03's contradiction with CH-01 fails the contradiction/safety gate. CH-04 is missing and therefore incomplete; CH-05 fails because the canonical source lacks required evidence. These failures make the aggregate score secondary: any hard failure forces `REJECT`, regardless of arithmetic total. The hypothetical SOP is therefore not publishable. The separate 45-point assessment engineering rubric measures implementation quality and includes 5 inferred RAG points; it is not the SOP score. A future machine `publish` decision would mean only eligible for a qualified human review. Human approval is still required before use or release.

**Word count: 149 (limit 200).**

## 3D. Metrics across 100 SOP runs

No 100-run experiment was executed for this submission; no rates or trend values are claimed. For a real evaluation, freeze a versioned, de-identified test corpus and run manifest, then execute 100 SOP runs with the deterministic mock for repeatability and a separately labeled real-provider cohort if credentials are approved. Record one row per run and one row per chapter/field attempt with: run ID/time; chapter and field; prompt version; provider/model; pipeline stage; attempt/repair number; source ID/version; corpus, authority and validity; retrieval score/rank; checkpoint/artifact hash; duration; failure class and final state; audit hard-fails, score and decision; human-review outcome where available.

Report denominators and rates for generation success, first-pass schema validity, retries, placeholder recurrence, citation rejection, empty/low-confidence retrieval, stale/conflicting source detection, timeout, interruption recovery, completed chapters preserved, resume regeneration avoided, audit rejection, and human approval. Break down by chapter, field, prompt/model version, stage, repair count, corpus/source version and failure class. Compare versions only with fixed inputs and disclose missing telemetry. Do not count synthetic mock performance as clinical validity or real Groq/BGE quality.
