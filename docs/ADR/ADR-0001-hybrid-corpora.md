# ADR-0001: Separate four evidence corpora and use hybrid retrieval

## Context
Legal/regulatory rules, public-health guidance, local operations and formally approved templates have different authority and change policies. The project must keep these domains distinct and work offline for tests.

## Problem
One undifferentiated index can let research or stale materials stand in for local policy or approved templates. Pure mock retrieval cannot verify production vector behavior.

## Options considered
1. One corpus and one shared ranker.
2. Four named corpus registries with chapter routing and metadata policy.
3. Four independent applications/indexes with no shared retrieval abstraction.

## Decision
Use four explicit corpus keys and chapter routing. Apply authority, date, jurisdiction, validity and supersession filtering before scoring. Offline workflow uses lexical `CorpusRegistry`; optional real retrieval fuses BM25 and BGE/FAISS ranks with RRF.

## Trade-offs
Routing and policy metadata add operator burden. The lexical overlap threshold may miss paraphrases; RRF is not a semantic reranker. Separate corpus labels do not authenticate sources.

## Consequences
Source authority and jurisdiction must be verified at ingestion. Research cannot become an approved template by relabeling. Real BGE/FAISS path remains opt-in and unverified in the current environment.
