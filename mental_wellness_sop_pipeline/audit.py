"""Independent claim-level provenance and publication audit."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import json
from pathlib import Path
import re

from .models import _UNRESOLVED
from .retrieval import CorpusPolicy
from .security import contains_prompt_injection

_WORDS = re.compile(r"[a-z0-9]+")
_STOP = {"the", "and", "for", "with", "from", "that", "this", "into", "are", "was", "were", "may", "can", "will", "shall", "must", "not", "have", "has", "their", "they", "you", "your", "who", "when", "where", "what", "how", "all", "any", "only", "each", "before", "after", "about", "under", "over", "should", "would", "could", "does", "did", "been", "being", "its", "our", "use", "used", "using", "provide", "provides"}


@dataclass(frozen=True)
class Validation:
    valid: bool
    reasons: tuple[str, ...]


class CitationValidator:
    """Checks exact provenance and whether claim terms occur in the cited passage."""
    def validate_claim(self, claim: dict, sources: dict[str, dict], allowed_ids: set[str] | None = None) -> Validation:
        reasons = []
        text = claim.get("text", "")
        claim_words = set(_WORDS.findall(text.lower()))
        claims = claim_words - _STOP
        citations = claim.get("citations")
        if not isinstance(text, str) or not text.strip():
            reasons.append("empty_claim")
        if not isinstance(citations, list) or not citations:
            reasons.append("missing_citation")
            return Validation(False, tuple(reasons))
        supported = False
        for citation in citations:
            if not isinstance(citation, dict):
                reasons.append("malformed_citation")
                continue
            source_id, quote = citation.get("source_id"), citation.get("quote")
            if not isinstance(source_id, str) or source_id not in sources or (allowed_ids is not None and source_id not in allowed_ids):
                reasons.append("unknown_or_unretrieved_source")
                continue
            source_data = sources[source_id]
            if hasattr(source_data, "to_dict"):
                source_data = source_data.to_dict()
            source_text = source_data.get("text", "")
            if not isinstance(quote, str) or len(quote.strip()) < 12 or quote not in source_text:
                reasons.append("quote_not_verbatim_source_text")
                continue
            if contains_prompt_injection(quote):
                reasons.append("untrusted_instruction_in_quote")
                continue
            evidence = set(t for t in _WORDS.findall(quote.lower()) if t not in _STOP)
            evidence_words = set(_WORDS.findall(quote.lower()))
            if not claims:
                reasons.append("claim_has_no_checkable_terms")
            elif len(claims & evidence) / len(claims) < 0.7:
                reasons.append("claim_terms_not_supported_by_quote")
            elif bool(claim_words & {"no", "not", "never", "without", "decline", "cannot"}) != bool(evidence_words & {"no", "not", "never", "without", "decline", "cannot"}):
                reasons.append("claim_polarity_not_supported_by_quote")
            else:
                supported = True
        return Validation(supported and not reasons, tuple(dict.fromkeys(reasons)))


_NEGATION = re.compile(r"\b(?:no|not|never|without|cannot|can't|unable|decline)\b", re.I)
_EMERGENCY_ACTORS = {
    "emergency_services": re.compile(r"\bemergency (?:services|responders|response)\b", re.I),
    "safety_lead": re.compile(r"\b(?:safety lead|supervisor)\b", re.I),
}


def _sequence_order(text: str):
    mentions = []
    for actor, pattern in _EMERGENCY_ACTORS.items():
        match = pattern.search(text)
        if match:
            mentions.append((match.start(), match.end(), actor))
    if len(mentions) != 2:
        return None
    mentions.sort()
    start, end = mentions[0][1], mentions[1][0]
    if re.search(r"\b(before|prior to)\b", text[start:end], re.I):
        return mentions[0][2], mentions[1][2]
    return None


def _sequence_conflicts(rows):
    conflicts = []
    for index, left in enumerate(rows):
        left_order = _sequence_order(left["text"])
        if not left_order:
            continue
        for right in rows[index + 1:]:
            if left["owner"][0] == right["owner"][0]:
                continue
            right_order = _sequence_order(right["text"])
            if right_order == tuple(reversed(left_order)):
                conflicts.append({"left": left["owner"], "right": right["owner"],
                                  "left_order": list(left_order), "right_order": list(right_order)})
    return conflicts


def _contradiction_pairs(rows, threshold: float = 0.75):
    pairs = []
    for index, left in enumerate(rows):
        left_terms = {word for word in _WORDS.findall(left["text"].lower())
                      if word not in _STOP and word not in {"no", "not", "never", "without", "cannot", "decline"}}
        if len(left_terms) < 3:
            continue
        for right in rows[index + 1:]:
            right_terms = {word for word in _WORDS.findall(right["text"].lower())
                           if word not in _STOP and word not in {"no", "not", "never", "without", "cannot", "decline"}}
            overlap = len(left_terms & right_terms) / max(min(len(left_terms), len(right_terms)), 1)
            if overlap >= threshold and bool(_NEGATION.search(left["text"])) != bool(_NEGATION.search(right["text"])):
                pairs.append({"left": left["owner"], "right": right["owner"],
                              "left_text": left["text"], "right_text": right["text"],
                              "shared_terms": sorted(left_terms & right_terms)})
    return pairs


def run_audit(chapters: list[dict], sources: list[dict] | dict[str, dict],
              rubric_path: Path | None = None, require_safety_chapter: bool = True,
              as_of: date | None = None, jurisdiction: str = "global") -> dict:
    as_of = as_of or date.today()
    if isinstance(sources, list):
        source_map = {s["source_id"]: s for s in sources}
    else:
        source_map = sources
    source_map = {key: value.to_dict() if hasattr(value, "to_dict") else value
                  for key, value in source_map.items()}
    rubric_path = rubric_path or Path(__file__).resolve().parents[1] / "publication_rubric.json"
    rubric = json.loads(Path(rubric_path).read_text(encoding="utf-8"))
    validator = CitationValidator()
    chapter_map = {c.get("chapter_id", c.get("id")): c for c in chapters}
    expected = rubric["required_chapters"]
    chapter_completeness = sum(1 for chapter_id in expected if chapter_id in chapter_map) / max(len(expected), 1)
    claim_checks = []
    total_claims = 0
    valid_claims = 0
    citations_invalid = 0
    all_citations = []
    all_text = []
    source_conflicts = []
    for chapter in chapters:
        chapter_id = chapter.get("chapter_id", chapter.get("id"))
        local_sources = {item.get("source_id"): item for item in chapter.get("evidence", [])
                         if isinstance(item, dict) and isinstance(item.get("source_id"), str)}
        allowed = set(local_sources)
        source_rows = [{"owner": (chapter_id, item.get("source_id")), "text": item.get("text", "")}
                       for item in local_sources.values() if isinstance(item.get("text"), str)]
        source_conflicts.extend({"chapter_id": chapter_id, **pair}
                                for pair in _contradiction_pairs(source_rows))
        for section in chapter.get("sections", []):
            if section.get("heading") == "Evidence gap" and not section.get("citations"):
                continue
            total_claims += 1
            item = {"text": section.get("text", ""), "citations": section.get("citations", [])}
            all_text.append({"owner": (chapter_id, section.get("heading", "section")), "text": item["text"]})
            citations = item.get("citations", [])
            if isinstance(citations, list):
                all_citations.extend((chapter_id, citation, local_sources)
                                     for citation in citations if isinstance(citation, dict))
            local_check = validator.validate_claim(item, local_sources, allowed)
            global_check = validator.validate_claim(item, source_map, allowed)
            check = Validation(local_check.valid and global_check.valid,
                               tuple(dict.fromkeys((*local_check.reasons, *global_check.reasons))))
            valid_claims += int(check.valid)
            citations_invalid += int(not check.valid)
            if not check.valid:
                claim_checks.append({"chapter_id": chapter.get("chapter_id", chapter.get("id")),
                                     "section": section.get("heading", ""), "reasons": list(check.reasons)})
        for claim in chapter.get("claims", []):
            total_claims += 1
            all_text.append({"owner": (chapter_id, claim.get("text", "claim")), "text": claim.get("text", "")})
            citations = claim.get("citations", [])
            if isinstance(citations, list):
                all_citations.extend((chapter_id, citation, local_sources)
                                     for citation in citations if isinstance(citation, dict))
            local_check = validator.validate_claim(claim, local_sources, allowed)
            global_check = validator.validate_claim(claim, source_map, allowed)
            check = Validation(local_check.valid and global_check.valid,
                               tuple(dict.fromkeys((*local_check.reasons, *global_check.reasons))))
            valid_claims += int(check.valid)
            citations_invalid += int(not check.valid)
            if not check.valid:
                claim_checks.append({"chapter_id": chapter.get("chapter_id", chapter.get("id")),
                                     "claim": claim.get("text", ""), "reasons": list(check.reasons)})
    evidence_score = valid_claims / max(total_claims, 1)
    safety_chapter = chapter_map.get("urgent_escalation")
    safety_has_cited_claim = bool(safety_chapter and any(c.get("citations") for c in safety_chapter.get("claims", [])))

    def parse_day(value):
        try:
            return (date.fromisoformat(value), False) if value else (None, False)
        except (TypeError, ValueError):
            return None, True

    def authority_rank(source):
        try:
            return int(source.get("authority_rank", 0))
        except (TypeError, ValueError):
            return 0

    current_sources = [s for s in source_map.values()
                       if not parse_day(s.get("valid_until"))[1]
                       and (not parse_day(s.get("valid_until"))[0] or parse_day(s.get("valid_until"))[0] >= as_of)]
    authority_score = sum(1 for s in current_sources if authority_rank(s) >= 2) / max(len(current_sources), 1)
    structure_score = sum(1 for c in chapters if isinstance(c.get("sections"), list) and c.get("title")) / max(len(chapters), 1)
    components = {
        "evidence_validity": evidence_score,
        "chapter_completeness": chapter_completeness,
        "safety_escalation": float(safety_has_cited_claim),
        "current_authority": authority_score,
        "structured_output": structure_score,
    }
    weighted = round(sum(components[key] * rubric["weights"][key] for key in components))
    hard_fails = []
    if citations_invalid:
        hard_fails.append("one_or_more_claims_have_invalid_or_unsupported_citations")
    cited_source_rows = []
    superseded_ids = {source_id for source in source_map.values() for source_id in source.get("supersedes", [])}
    metadata_mismatch = False
    for chapter_id, citation, local_sources in all_citations:
        source_id = citation.get("source_id")
        global_source = source_map.get(source_id)
        local_source = local_sources.get(source_id)
        if global_source:
            cited_source_rows.append(global_source)
        if local_source:
            cited_source_rows.append(local_source)
        if global_source and local_source and any(
                global_source.get(field) != local_source.get(field)
                for field in ("text", "corpus", "published_on", "valid_from", "valid_until", "jurisdiction", "authority_rank", "synthetic")):
            metadata_mismatch = True
    if metadata_mismatch:
        hard_fails.append("source_catalog_and_chapter_evidence_mismatch")
    if any(source.get("synthetic", False) for source in cited_source_rows):
        hard_fails.append("synthetic_fixture_source_used_for_publication")
    if require_safety_chapter and safety_chapter is None:
        hard_fails.append("mandatory_urgent_escalation_chapter_missing")
    if any((day := parse_day(s.get("valid_until")))[0] and day[0] < as_of for s in cited_source_rows):
        hard_fails.append("expired_source_cited")
    if any((day := parse_day(s.get("published_on")))[0] and day[0] > as_of for s in cited_source_rows):
        hard_fails.append("future_dated_source_cited")
    if any((day := parse_day(s.get("valid_from")))[0] and day[0] > as_of for s in cited_source_rows):
        hard_fails.append("source_not_yet_valid_cited")
    if any(any(parse_day(s.get(field))[1] for field in ("published_on", "valid_from", "valid_until"))
           for s in cited_source_rows):
        hard_fails.append("invalid_source_date_metadata_cited")
    if any(s.get("jurisdiction", "global") not in ("global", jurisdiction) for s in cited_source_rows):
        hard_fails.append("out_of_jurisdiction_source_cited")
    if any(authority_rank(s) < CorpusPolicy.DEFAULTS.get(s.get("corpus"), {}).get("minimum_authority_rank", 1)
           for s in cited_source_rows):
        hard_fails.append("source_below_minimum_authority_cited")
    if any(s.get("authority") not in CorpusPolicy.DEFAULTS.get(s.get("corpus"), {}).get(
            "accepted_authorities", (s.get("authority"),)) for s in cited_source_rows):
        hard_fails.append("source_authority_not_approved")
    if any(citation.get("source_id") in superseded_ids for _, citation, _ in all_citations):
        hard_fails.append("superseded_source_cited")
    if source_conflicts:
        hard_fails.append("conflicting_retrieved_sources")
    contradiction_pairs = _contradiction_pairs(all_text)
    cross_chapter_contradictions = [pair for pair in contradiction_pairs if pair["left"][0] != pair["right"][0]]
    if cross_chapter_contradictions:
        hard_fails.append("cross_chapter_contradictions")
    sequence_conflicts = _sequence_conflicts(all_text)
    source_sequence_rows = [{"owner": (chapter.get("chapter_id", chapter.get("id")), item.get("source_id")),
                             "text": item.get("text", "")}
                            for chapter in chapters for item in chapter.get("evidence", [])
                            if isinstance(item, dict) and isinstance(item.get("text"), str)]
    source_sequence_conflicts = _sequence_conflicts(source_sequence_rows)
    if sequence_conflicts or source_sequence_conflicts:
        hard_fails.append("conflicting_emergency_sequence")
    unresolved_fields = [row for row in all_text if isinstance(row.get("text"), str) and _UNRESOLVED.search(row["text"])]
    if unresolved_fields:
        hard_fails.append("unresolved_required_placeholder")
    if chapter_completeness < 1.0:
        hard_fails.append("incomplete_required_chapters")
    if hard_fails:
        decision = "reject"
    elif len(chapters) < len(expected) or not safety_has_cited_claim or weighted < rubric["publish_threshold"]:
        decision = "hold"
    else:
        decision = "publish"
    return {"rubric": rubric["title"], "score": weighted, "max_score": sum(rubric["weights"].values()),
            "components": {key: {"fraction": round(value, 4), "weight": rubric["weights"][key],
                                 "points": round(value * rubric["weights"][key], 2)}
                           for key, value in components.items()},
            "publication_decision": decision, "hard_fails": hard_fails,
            "requires_human_approval": True,
            "claim_validation_failures": claim_checks,
            "source_conflicts": source_conflicts,
            "cross_chapter_contradictions": cross_chapter_contradictions,
            "emergency_sequence_conflicts": sequence_conflicts,
            "source_sequence_conflicts": source_sequence_conflicts,
            "unresolved_required_fields": [{"owner": row["owner"], "text": row["text"]} for row in unresolved_fields],
            "claims_checked": total_claims, "claims_supported": valid_claims}
