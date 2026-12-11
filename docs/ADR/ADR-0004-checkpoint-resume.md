# ADR-0004: Atomic per-chapter checkpoints and fingerprints

## Context
Generation can fail or be interrupted after some chapters have completed. Repeating all work risks wasting cost and losing prior artifacts.

## Problem
A checkpoint without configuration identity may reuse stale evidence/model output; a single aggregate artifact cannot isolate failures.

## Options considered
1. Restart the whole SOP on any error.
2. Persist chapter files and an atomic checkpoint with content/configuration fingerprint.
3. Resume from checkpoint without validating inputs.

## Decision
Write one hashed JSON artifact per chapter and atomically persist state. Fingerprint provider/model/prompt settings, source-store contents, jurisdiction, as-of date, chapter template/dependencies and rubric. Reject incompatible resumes. Targeted repair invalidates transitive dependents; full regeneration invalidates all; preserve prior chapter versions.

## Trade-offs
Fingerprint checks add IO and require exact configuration identity. No inter-process lock exists, so concurrent writers to one output directory are unsupported.

## Consequences
Completed artifacts survive interruptions and unrelated chapter failures. Users must use a new directory or original configuration when inputs change.
