# ADR-0002: Separate deterministic mock and remote model providers

## Context
The prototype must run repeatably without API credentials or model weights while retaining a clearly distinct optional real provider.

## Problem
Using one mock to imply live model behavior would make results irreproducible and misrepresent integration verification.

## Options considered
1. Always call a remote model.
2. Use deterministic mock by default and an explicit Groq provider on request.
3. Bundle downloaded weights for a local model.

## Decision
`MockProvider` is deterministic, standard-library only and labeled `deterministic_mock`. `GroqProvider` is separate, requires credentials, has a timeout, zero SDK retries, bounded output tokens and structured JSON parsing.

## Trade-offs
Mock output is intentionally not natural model behavior and cannot establish provider quality. Groq sends retrieved excerpts externally. Dependency installation and live calls need separate verification.

## Consequences
Artifacts store provider identity. Resume fingerprint includes model and prompt configuration. Documentation and tests separate mock, fake-client tests and live integration tests.
