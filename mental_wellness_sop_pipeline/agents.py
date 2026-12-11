"""Bounded workflow agents with typed contracts and single-purpose duties."""

from __future__ import annotations

from .audit import CitationValidator
from .models import ChapterOutput, ResearchInput, ResearchOutput, WriterInput
from .retrieval import CORPUS_ROUTING
from .security import contains_prompt_injection

MAX_EVIDENCE_CONTEXT_CHARS = 16000


def fit_evidence_context(evidence: list[dict], max_chars: int = MAX_EVIDENCE_CONTEXT_CHARS):
    selected, warnings, used, omitted = [], [], 0, 0
    for item in evidence:
        size = len(item.get("text", ""))
        if size > max_chars or used + size > max_chars:
            omitted += 1
            continue
        selected.append(item)
        used += size
    if omitted:
        warnings.append(f"Excluded {omitted} retrieved chunk(s) to stay within the {max_chars}-character evidence context budget.")
    return selected, warnings


class ResearchAgent:
    """Only selects eligible evidence; it cannot write or score policy."""
    name = "evidence_researcher"

    def __init__(self, retriever):
        self.retriever = retriever

    def run(self, request: ResearchInput) -> ResearchOutput:
        from datetime import date
        evidence = self.retriever.search(request.chapter.scope, top_k=5,
                                         as_of=date.fromisoformat(request.as_of),
                                         jurisdiction=request.jurisdiction,
                                         corpora=CORPUS_ROUTING[request.chapter.id])
        rows = [item.to_dict() if hasattr(item, "to_dict") else dict(item) for item in evidence]
        safe = [item for item in rows if not contains_prompt_injection(item["text"])]
        rejected = len(rows) - len(safe)
        warnings = [f"Excluded {rejected} retrieved source chunk(s) containing instruction-like text."] if rejected else []
        safe, budget_warnings = fit_evidence_context(safe)
        warnings.extend(budget_warnings)
        return ResearchOutput(request.chapter.id, safe, warnings)


class WriterAgent:
    """Only creates the requested chapter; all outputs are schema-checked."""
    name = "chapter_writer"

    def __init__(self, provider):
        self.provider = provider

    def run(self, request: WriterInput) -> ChapterOutput:
        result = self.provider.generate_chapter(request)
        return ChapterOutput.parse(result, request.chapter)


class EvidenceValidationAgent:
    """Only verifies provenance and support, and rejects unsupported draft claims."""
    name = "provenance_validator"

    def __init__(self):
        self.validator = CitationValidator()

    def run(self, chapter: ChapterOutput, evidence: list[dict]) -> None:
        source_map = {item["source_id"]: item for item in evidence}
        allowed = set(source_map)
        for section in chapter.sections:
            if section["heading"] == "Evidence gap" and not evidence and not section["citations"]:
                continue
            validation = self.validator.validate_claim({"text": section["text"], "citations": section["citations"]}, source_map, allowed)
            if not validation.valid:
                raise ValueError("Section failed evidence validation: " + ",".join(validation.reasons))
        for claim in chapter.claims:
            validation = self.validator.validate_claim(claim, source_map, allowed)
            if not validation.valid:
                raise ValueError("Claim failed evidence validation: " + ",".join(validation.reasons))
