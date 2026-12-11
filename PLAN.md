# Assessment implementation map

The authoritative requirement-to-code-to-test mapping is `docs/ASSESSMENT_TRACEABILITY.md`, with the same assessment IDs in `assessment_traceability.json`. This file replaces the earlier ten-priority planning note, which predated the full three-section brief.

Current architecture: typed 12-chapter generator; bounded researcher, writer and evidence-validator agents; deterministic mock plus optional Groq provider; four routed corpora; separate weighted audit; content/configuration fingerprinted checkpoints and targeted dependency-aware repair. See `docs/SECTION_1_DESIGN.md`, `MANUAL.md` and five ADRs for actual contracts and limitations.

Current acceptance results are recorded only in `docs/FINAL_VERIFICATION_REPORT.md`. The last verified offline suite ran 48 tests: 46 passed, 2 opt-in integrations skipped, 0 failed. Exact BGE/FAISS/Groq integrations remain unverified; package-index resolution did not return versions. Detailed Section 2 score allocation is inferred, not official. The audit is a separate 100-point project rubric.
