# ADR-0005: Keep audit and publication decision independent of generation

## Context
The writer is not an authority on the validity or safety of its own output. A numerical score alone must not authorize a mental-wellness procedure.

## Problem
Self-assessment can overlook missing citations, stale sources, incomplete chapters or unsafe contradictions.

## Options considered
1. Let the writer self-score.
2. Run a deterministic audit over assembled chapter artifacts and source catalog.
3. Treat an LLM judge as the final publisher.

## Decision
The independent deterministic audit checks every section and claim, metadata eligibility, required structure, conflicts, placeholders and weighted rubric. Hard failures override score. `publish` means eligible for qualified human approval; the software does not publish.

## Trade-offs
Heuristic contradiction/support checks can miss subtle semantics and can flag benign overlap. Human review and domain authority remain essential.

## Consequences
Audit can reject fully generated work while retaining all chapter files for repair. Audit exceptions fail closed. Mock synthetic sources demonstrate rejection, not a publishable policy.
