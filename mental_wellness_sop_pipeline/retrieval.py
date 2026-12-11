"""Four-corpus retrieval with date/authority filtering and DocMind hybrid search."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
import json
from pathlib import Path
import re
from typing import ClassVar
import hashlib


CORPORA = ("legal_regulatory", "public_health_guidance", "institutional_operations", "approved_templates")
LEGACY_CORPORA = {"organization_sops": "institutional_operations",
                  "clinical_guidance": "public_health_guidance"}
STOP_WORDS = {"the", "and", "for", "with", "from", "that", "this", "into", "are", "was", "were",
              "may", "can", "will", "shall", "must", "not", "have", "has", "their", "they", "you",
              "your", "who", "when", "where", "what", "how", "all", "any", "only", "each", "before",
              "after", "about", "under", "over", "should", "would", "could", "does", "did", "been",
              "being", "its", "our", "use", "used", "using", "provide", "provides", "procedure"}
MIN_LEXICAL_OVERLAP = 0.1

CORPUS_ROUTING = {
    "document_control": ("institutional_operations", "approved_templates"),
    "purpose_scope": ("legal_regulatory", "institutional_operations", "approved_templates"),
    "principles_boundaries": ("public_health_guidance", "approved_templates"),
    "roles_responsibilities": CORPORA,
    "intake_consent": ("institutional_operations", "public_health_guidance", "approved_templates"),
    "routine_support": ("public_health_guidance", "institutional_operations", "approved_templates"),
    "urgent_escalation": CORPORA,
    "referral_follow_up": ("public_health_guidance", "institutional_operations", "approved_templates"),
    "privacy_records": ("legal_regulatory", "institutional_operations", "approved_templates"),
    "accessibility_inclusion": CORPORA,
    "training_supervision": ("public_health_guidance", "institutional_operations", "approved_templates"),
    "monitoring_review": ("legal_regulatory", "institutional_operations", "approved_templates"),
}


def _day(value):
    return date.fromisoformat(value) if isinstance(value, str) and value else value


@dataclass(frozen=True)
class SourceRecord:
    source_id: str
    corpus: str
    title: str
    filename: str
    page: int
    chunk_index: int
    text: str
    authority: str
    authority_rank: int
    published_on: date | None = None
    valid_from: date | None = None
    valid_until: date | None = None
    jurisdiction: str = "global"
    synthetic: bool = False
    rrf_score: float = 0.0
    section: str | None = None
    source_version: str | None = None
    supersedes: tuple[str, ...] = ()

    def __post_init__(self):
        if self.corpus not in CORPORA:
            raise ValueError(f"Unknown corpus: {self.corpus}")
        if not self.source_id or not self.text.strip():
            raise ValueError("Sources require a stable ID and non-empty text.")
        for field in ("published_on", "valid_from", "valid_until"):
            object.__setattr__(self, field, _day(getattr(self, field)))
        object.__setattr__(self, "supersedes", tuple(self.supersedes or ()))

    def eligible(self, as_of: date, jurisdiction: str | None = None) -> bool:
        if self.published_on and self.published_on > as_of:
            return False
        if self.valid_from and self.valid_from > as_of:
            return False
        if self.valid_until and self.valid_until < as_of:
            return False
        if jurisdiction and self.jurisdiction not in ("global", jurisdiction):
            return False
        return True

    def to_dict(self) -> dict:
        result = asdict(self)
        for field in ("published_on", "valid_from", "valid_until"):
            result[field] = getattr(self, field).isoformat() if getattr(self, field) else None
        return result

    def __getitem__(self, key):
        return self.to_dict()[key]

    @classmethod
    def from_dict(cls, data):
        values = {"corpus": "institutional_operations", "title": data.get("filename", "Untitled"),
                  "authority": "unknown", "authority_rank": 1, "jurisdiction": "global",
                  "page": 1, "chunk_index": 0, "text": ""}
        values.update(data)
        if values["corpus"] in LEGACY_CORPORA:
            values["corpus"] = LEGACY_CORPORA[values["corpus"]]
        elif values["corpus"] in {"official_guidance", "research_evidence"}:
            raise ValueError(f"Legacy corpus {values['corpus']!r} is ambiguous; reclassify it explicitly as one of {', '.join(CORPORA)}. Research evidence cannot be treated as approved templates.")
        values.setdefault("source_id", f"legacy:{values.get('doc_id', hashlib.sha256(values['text'].encode()).hexdigest()[:16])}:p{values['page']}:c{values['chunk_index']}")
        if not values.get("source_id"):
            values["source_id"] = f"legacy:{values.get('doc_id', 'unknown')}:p{values['page']}:c{values['chunk_index']}"
        return cls(**{key: value for key, value in values.items() if key in cls.__dataclass_fields__})


@dataclass(frozen=True)
class CorpusPolicy:
    corpus: str
    priority: float
    authority_weights: dict[str, float]
    minimum_authority_rank: int = 1
    max_age_days: int | None = None

    DEFAULTS: ClassVar[dict] = {
        "legal_regulatory": {"priority": 1.4, "authority_weights": {"regulator": 1.4, "legal_authority": 1.3}, "accepted_authorities": ("regulator", "legal_authority"), "minimum_authority_rank": 2},
        "public_health_guidance": {"priority": 1.3, "authority_weights": {"public_health": 1.3, "official": 1.2, "professional_body": 1.1}, "accepted_authorities": ("public_health", "official", "professional_body"), "minimum_authority_rank": 2, "max_age_days": 3650},
        "institutional_operations": {"priority": 1.1, "authority_weights": {"institution": 1.1, "organization": 1.0}, "accepted_authorities": ("institution", "organization"), "minimum_authority_rank": 1},
        "approved_templates": {"priority": 1.25, "authority_weights": {"approved_template": 1.3}, "accepted_authorities": ("approved_template",), "minimum_authority_rank": 3},
    }


def superseded_source_ids(records, as_of: date, jurisdiction: str | None = None) -> set[str]:
    return {source_id for record in records if record.eligible(as_of, jurisdiction)
            for source_id in record.supersedes}


def reciprocal_rank_fusion(rankings: list[list[int]], rank_constant: int = 60,
                           weights: list[float] | None = None) -> dict[int, float]:
    weights = weights or [1.0] * len(rankings)
    scores: dict[int, float] = {}
    for ranking, weight in zip(rankings, weights):
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + weight / (rank_constant + rank)
    return scores


class CorpusRegistry:
    """Deterministic lexical registry used by the mock workflow and offline tests."""
    def __init__(self, sources: list[SourceRecord], policies: dict | None = None):
        self.sources = list(sources)
        self.policies = policies or CorpusPolicy.DEFAULTS

    def search(self, query: str, top_k: int = 5, as_of: date | None = None,
               jurisdiction: str | None = None, corpora: tuple[str, ...] = CORPORA) -> list[SourceRecord]:
        as_of = as_of or date.today()
        terms = {term for term in re.findall(r"[a-z0-9]+", query.lower()) if term not in STOP_WORDS}
        replaced = superseded_source_ids(self.sources, as_of, jurisdiction)
        candidates = []
        for source in self.sources:
            if source.corpus not in corpora or source.source_id in replaced or not source.eligible(as_of, jurisdiction):
                continue
            policy = self.policies[source.corpus]
            if source.authority_rank < policy.get("minimum_authority_rank", 1):
                continue
            if source.authority not in policy.get("accepted_authorities", (source.authority,)):
                continue
            if policy.get("max_age_days") and source.published_on and (as_of - source.published_on).days > policy["max_age_days"]:
                continue
            words = set(re.findall(r"[a-z0-9]+", source.text.lower())) - STOP_WORDS
            lexical = len(terms & words) / max(len(terms), 1)
            if lexical < MIN_LEXICAL_OVERLAP:
                continue
            authority = policy["authority_weights"].get(source.authority, policy["authority_weights"].get("unknown", 0.5))
            priority = policy["priority"] * authority * source.authority_rank
            # Authority only breaks nearby relevance scores; it cannot make an unrelated source rank first.
            score = lexical + min(priority, 3.0) * 0.01
            candidates.append((score, source))
        candidates.sort(key=lambda pair: (pair[0], pair[1].published_on or date.min), reverse=True)
        return [SourceRecord(**{**source.to_dict(), "rrf_score": score}) for score, source in candidates[:top_k]]


class HybridRetriever:
    """Real BGE/FAISS + BM25 retrieval. Heavy dependencies load only when instantiated."""
    def __init__(self, store: Path, model=None):
        import faiss
        from rank_bm25 import BM25Okapi
        from sentence_transformers import SentenceTransformer
        from .ingest import MODEL_NAME

        self.store = Path(store)
        self.metadata = json.loads((self.store / "meta.json").read_text(encoding="utf-8"))
        self.index = faiss.read_index(str(self.store / "faiss.index"))
        self.model = model or SentenceTransformer(MODEL_NAME)
        self.bm25 = BM25Okapi([self._tokenize(row["text"]) for row in self.metadata])

    @staticmethod
    def _tokenize(text):
        return re.findall(r"[a-z0-9]+", text.lower())

    def search(self, query: str, top_k: int = 5, as_of: date | None = None,
               jurisdiction: str | None = None, corpora: tuple[str, ...] = CORPORA) -> list[SourceRecord]:
        import numpy as np
        if not query.strip():
            raise ValueError("Search query must not be empty.")
        as_of = as_of or date.today()
        allowed = []
        records = [SourceRecord.from_dict(row) for row in self.metadata]
        replaced = superseded_source_ids(records, as_of, jurisdiction)
        terms = {term for term in self._tokenize(query) if term not in STOP_WORDS}
        for i, row in enumerate(self.metadata):
            corpus = row.get("corpus", "institutional_operations")
            if corpus not in corpora:
                continue
            record = SourceRecord.from_dict(row)
            policy = CorpusPolicy.DEFAULTS[corpus]
            too_old = (policy.get("max_age_days") and record.published_on and
                       (as_of - record.published_on).days > policy["max_age_days"])
            if (record.eligible(as_of, jurisdiction)
                    and record.source_id not in replaced
                    and record.authority in policy.get("accepted_authorities", (record.authority,))
                    and len(terms & (set(self._tokenize(record.text)) - STOP_WORDS)) / max(len(terms), 1) >= MIN_LEXICAL_OVERLAP
                    and record.authority_rank >= policy.get("minimum_authority_rank", 1)
                    and not too_old):
                allowed.append(i)
        if not allowed:
            return []
        tokens = self._tokenize(query)
        bm25_scores = self.bm25.get_scores(tokens)
        sparse = sorted((i for i in allowed if bm25_scores[i] > 0), key=lambda i: bm25_scores[i], reverse=True)
        vector = np.asarray(self.model.encode([query], normalize_embeddings=True), dtype="float32")
        _, dense_rows = self.index.search(vector, len(self.metadata))
        dense = [int(i) for i in dense_rows[0] if int(i) in set(allowed)]
        scores = reciprocal_rank_fusion([sparse, dense])
        scores = {i: scores.get(i, 0.0) for i in allowed}
        for idx in allowed:
            row = self.metadata[idx]
            policy = CorpusPolicy.DEFAULTS[row.get("corpus", "institutional_operations")]
            weight = policy["priority"] * policy["authority_weights"].get(row.get("authority", "unknown"), 0.5)
            scores[idx] *= weight
        ordered = sorted(allowed, key=lambda idx: scores[idx], reverse=True)[:top_k]
        return [SourceRecord.from_dict({**self.metadata[i], "rrf_score": scores[i]}) for i in ordered]


def load_registry(store: Path) -> CorpusRegistry:
    rows = json.loads((Path(store) / "meta.json").read_text(encoding="utf-8"))
    return CorpusRegistry([SourceRecord.from_dict(row) for row in rows])
