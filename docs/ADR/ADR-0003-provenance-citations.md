# ADR-0003: Preserve provenance and validate every citation

## Context
Generated chapters need traceable evidence at section and claim level. A source ID alone does not demonstrate that a claim is supported.

## Problem
Flat document citations lose page/section detail and can permit cross-chapter evidence leakage or source catalog mismatch.

## Options considered
1. Store only source IDs.
2. Store exact quote, ID and chunk metadata, validate local/global membership and support heuristics.
3. Claim semantic correctness from an LLM verifier.

## Decision
Carry exact quote plus source ID and filename/page/section/version metadata. Validate all section and claim citations against the global catalog and the same chapter's local retrieved evidence. Reject invalid dates, jurisdiction, authority, synthetic or superseded sources.

## Trade-offs
Lexical and polarity checks are conservative heuristics; they cannot prove semantic entailment, authenticity, clinical correctness or legal compliance. Metadata must be supplied accurately.

## Consequences
Markdown renders readable metadata. Evidence gaps remain explicit. Audit regressions cover citations only in sections and empty chapter-local evidence.
