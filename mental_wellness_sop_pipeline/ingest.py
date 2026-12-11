"""Adapted from DocMind V2 backend/rag/ingest.py; runtime-independent."""

import csv
import json
from pathlib import Path
import hashlib
import re

MODEL_NAME = "BAAI/bge-small-en-v1.5"
SUPPORTED = {".pdf", ".docx", ".txt", ".md", ".csv"}


def merge_metadata(previous: list[dict], incoming: list[dict]) -> tuple[list[dict], list[dict], bool]:
    """Refresh metadata for stable vectors and return only rows needing embeddings."""
    merged = list(previous)
    positions = {row["source_id"]: i for i, row in enumerate(merged)}
    additions = []
    changed = False
    for row in incoming:
        if row["source_id"] in positions:
            index = positions[row["source_id"]]
            if merged[index] != row:
                merged[index] = row
                changed = True
        else:
            positions[row["source_id"]] = len(merged)
            merged.append(row)
            additions.append(row)
    return merged, additions, changed


def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 150) -> list[str]:
    try:
        from nltk.tokenize import sent_tokenize
        sentences = sent_tokenize(text)
    except (ImportError, LookupError):
        sentences = text.split(". ")

    chunks, current = [], ""
    for sentence in sentences:
        if len(current) + len(sentence) > chunk_size and current:
            chunks.append(current.strip())
            overlap_text = current[-overlap:] if len(current) > overlap else current
            first_space = overlap_text.find(" ")
            if first_space >= 0:
                overlap_text = overlap_text[first_space:]
            current = overlap_text.strip() + " " + sentence
        else:
            current += (" " if current else "") + sentence
    if current.strip():
        chunks.append(current.strip())
    return chunks


def _markdown_sections(text: str) -> list[tuple[str | None, str]]:
    matches = list(re.finditer(r"(?m)^#{1,6}\s+(.+?)\s*$", text))
    if not matches:
        return [(None, text)]
    sections = []
    if text[:matches[0].start()].strip():
        sections.append((None, text[:matches[0].start()]))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        sections.append((match.group(1).strip(), text[match.end():end]))
    return sections


def parse_file(path: Path, corpus: str = "institutional_operations", authority: str = "institution",
               authority_rank: int = 2, published_on: str | None = None,
               valid_from: str | None = None, valid_until: str | None = None,
               jurisdiction: str = "global", source_version: str | None = None,
               supersedes: tuple[str, ...] = ()) -> list[dict]:
    """Return text records with page and available section provenance."""
    from .retrieval import CORPORA
    if corpus not in CORPORA:
        raise ValueError(f"corpus must be one of {', '.join(CORPORA)}")
    ext = path.suffix.lower()
    if ext not in SUPPORTED:
        raise ValueError(f"Unsupported file type: {ext}")
    pages = []
    if ext == ".pdf":
        import fitz
        with fitz.open(path) as pdf:
            for number, page in enumerate(pdf, start=1):
                text = page.get_text().strip()
                if text:
                    pages.append((number, None, text))
    elif ext in {".txt", ".md"}:
        text = path.read_text(encoding="utf-8")
        pages.extend((1, section, body) for section, body in (_markdown_sections(text) if ext == ".md" else [(None, text)]))
    elif ext == ".docx":
        from docx import Document
        doc = Document(path)
        current_section, body = None, []
        for paragraph in doc.paragraphs:
            if paragraph.style and paragraph.style.name.lower().startswith("heading"):
                if body:
                    pages.append((1, current_section, "\n".join(body)))
                current_section, body = paragraph.text.strip(), []
            else:
                body.append(paragraph.text)
        if body:
            pages.append((1, current_section, "\n".join(body)))
    else:
        with path.open(encoding="utf-8", newline="") as stream:
            pages.append((1, None, "\n".join(", ".join(row) for row in csv.reader(stream))))

    records = []
    doc_id = hashlib.sha256(path.name.encode("utf-8") + b"\0" + path.read_bytes()).hexdigest()[:16]
    version = source_version or doc_id
    for page, section, text in pages:
        size, overlap = (2000, 200) if ext == ".csv" else (1000, 150)
        for chunk_index, chunk in enumerate(chunk_text(text, size, overlap)):
            if len(chunk.strip()) < 10:
                continue
            records.append({
                "source_id": f"{corpus}:{doc_id}:p{page}:c{chunk_index}",
                "doc_id": doc_id,
                "filename": path.name,
                "page": page,
                "section": section,
                "chunk_index": chunk_index,
                "text": chunk.strip(),
                "corpus": corpus,
                "authority": authority,
                "authority_rank": authority_rank,
                "published_on": published_on,
                "valid_from": valid_from,
                "valid_until": valid_until,
                "jurisdiction": jurisdiction,
                "source_version": version,
                "supersedes": list(supersedes),
            })
    return records


def ingest(paths: list[Path], store: Path, model=None, corpus: str = "institutional_operations",
           authority: str | None = None, authority_rank: int | None = None,
           published_on: str | None = None, valid_from: str | None = None,
           valid_until: str | None = None, jurisdiction: str = "global",
           source_version: str | None = None, supersedes: tuple[str, ...] = ()) -> int:
    """Append new FAISS vectors and refresh metadata for already-indexed chunks."""
    from .retrieval import CORPORA
    if corpus not in CORPORA:
        raise ValueError(f"corpus must be one of {', '.join(CORPORA)}")
    authority = authority or {"legal_regulatory": "regulator", "public_health_guidance": "public_health",
                              "institutional_operations": "institution", "approved_templates": "approved_template"}[corpus]
    authority_rank = authority_rank if authority_rank is not None else {"legal_regulatory": 5,
        "public_health_guidance": 4, "institutional_operations": 2, "approved_templates": 3}[corpus]
    files = sorted({p for source in paths for p in (source.rglob("*") if source.is_dir() else [source])
                    if p.is_file() and p.suffix.lower() in SUPPORTED})
    records = [record for path in files for record in parse_file(path, corpus, authority, authority_rank,
                published_on, valid_from, valid_until, jurisdiction, source_version, supersedes)]
    store = Path(store)
    meta_path = store / "meta.json"
    index_path = store / "faiss.index"
    previous = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else []
    if previous and not index_path.exists():
        raise ValueError("Metadata exists without a FAISS index; restore the index or use a fresh store directory.")
    merged, records, metadata_changed = merge_metadata(previous, records)
    if not records:
        if metadata_changed:
            meta_path.write_text(json.dumps(merged, indent=2), encoding="utf-8")
        if merged:
            return 0
        raise ValueError("No readable SOP text found in the supplied paths.")
    import faiss
    import numpy as np
    from sentence_transformers import SentenceTransformer
    model = model or SentenceTransformer(MODEL_NAME)
    vectors = np.asarray(model.encode([r["text"] for r in records], normalize_embeddings=True), dtype="float32")
    if index_path.exists() and previous:
        index = faiss.read_index(str(index_path))
    else:
        index = faiss.IndexFlatL2(vectors.shape[1])
    index.add(vectors)
    store.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(index_path))
    (store / "meta.json").write_text(json.dumps(merged, indent=2), encoding="utf-8")
    return len(records)
