"""Typed agent contracts and structured SOP artifacts."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any

_UNRESOLVED = re.compile(r"\b(?:TBD|TODO|FIXME|INSERT REQUIRED|REPLACE ME)\b|\[[A-Z][A-Z _-]{2,}\]|\{\{[^{}]+\}\}", re.I)


@dataclass(frozen=True)
class ChapterSpec:
    id: str
    title: str
    scope: str


@dataclass(frozen=True)
class ResearchInput:
    chapter: ChapterSpec
    as_of: str
    jurisdiction: str


@dataclass(frozen=True)
class ResearchOutput:
    chapter_id: str
    evidence: list[dict[str, Any]]
    warnings: list[str] | None = None


@dataclass(frozen=True)
class WriterInput:
    chapter: ChapterSpec
    evidence: list[dict[str, Any]]
    as_of: str


@dataclass(frozen=True)
class ChapterOutput:
    chapter_id: str
    title: str
    sections: list[dict[str, Any]]
    claims: list[dict[str, Any]]

    def to_dict(self):
        return asdict(self)

    @classmethod
    def parse(cls, value: Any, chapter: ChapterSpec):
        if not isinstance(value, dict) or set(value) != {"chapter_id", "title", "sections", "claims"}:
            raise ValueError("Chapter output must contain exactly chapter_id, title, sections, and claims.")
        if value["chapter_id"] != chapter.id or value["title"] != chapter.title:
            raise ValueError("Chapter output identity does not match its request.")
        if not isinstance(value["sections"], list) or not value["sections"] or not isinstance(value["claims"], list):
            raise ValueError("Chapter sections and claims must be arrays.")
        for section in value["sections"]:
            if (not isinstance(section, dict) or set(section) != {"heading", "text", "citations"}
                    or not isinstance(section["heading"], str) or not section["heading"].strip()
                    or not isinstance(section["text"], str) or not section["text"].strip()
                    or not isinstance(section["citations"], list)):
                raise ValueError("Each section must contain heading, non-empty text, and citations fields.")
            if _UNRESOLVED.search(section["heading"]) or _UNRESOLVED.search(section["text"]):
                raise ValueError("Required chapter section contains an unresolved placeholder.")
            for citation in section["citations"]:
                if (not isinstance(citation, dict) or set(citation) != {"source_id", "quote"}
                        or not isinstance(citation["source_id"], str) or not citation["source_id"].strip()
                        or not isinstance(citation["quote"], str) or not citation["quote"].strip()):
                    raise ValueError("Each section citation must contain source_id and quote.")
        for claim in value["claims"]:
            if not isinstance(claim, dict) or set(claim) != {"text", "citations"} or not isinstance(claim["text"], str) or not isinstance(claim["citations"], list):
                raise ValueError("Each claim must contain string text and citations array.")
            for citation in claim["citations"]:
                if (not isinstance(citation, dict) or set(citation) != {"source_id", "quote"}
                        or not isinstance(citation["source_id"], str) or not citation["source_id"].strip()
                        or not isinstance(citation["quote"], str) or not citation["quote"].strip()):
                    raise ValueError("Each citation must contain source_id and quote.")
            if _UNRESOLVED.search(claim["text"]):
                raise ValueError("Required chapter claim contains an unresolved placeholder.")
        return cls(**value)
