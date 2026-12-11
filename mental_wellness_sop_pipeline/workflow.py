"""Resumable chapter-by-chapter SOP generation with partial-failure handling."""

from __future__ import annotations

from datetime import date
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

from .agents import EvidenceValidationAgent, ResearchAgent, WriterAgent
from .audit import run_audit
from .models import ChapterSpec, ResearchInput, WriterInput


CHAPTERS = (
    ChapterSpec("document_control", "Document control", "document owner, approval, version, review date, and change history"),
    ChapterSpec("purpose_scope", "Purpose and scope", "purpose, audience, applicability, scope, and limitations of this procedure"),
    ChapterSpec("principles_boundaries", "Principles and boundaries", "voluntary support, respectful practice, role boundaries, and no diagnosis by unqualified staff"),
    ChapterSpec("roles_responsibilities", "Roles and responsibilities", "responsible roles, decision ownership, handoffs, and contact responsibilities"),
    ChapterSpec("intake_consent", "Intake and consent", "how a person requests support, receives information, and chooses whether to participate"),
    ChapterSpec("routine_support", "Routine support", "steps for non-urgent supportive conversations, follow-up, and escalation to qualified support"),
    ChapterSpec("urgent_escalation", "Urgent concern escalation", "immediate safety concerns, responsible contact, emergency escalation, and continuity until handoff"),
    ChapterSpec("referral_follow_up", "Referral and follow-up", "qualified referral pathways, consent, ownership of handoff, and follow-up timing"),
    ChapterSpec("privacy_records", "Privacy and records", "confidentiality, information sharing, access controls, documentation, and retention"),
    ChapterSpec("accessibility_inclusion", "Accessibility and inclusion", "language, disability, cultural, accessibility, and practical accommodations"),
    ChapterSpec("training_supervision", "Training and supervision", "role-based preparation, supervision, and support for staff carrying out the procedure"),
    ChapterSpec("monitoring_review", "Monitoring and review", "incident review, quality monitoring, ownership, review cadence, and change control"),
)
CHAPTER_TEMPLATE_VERSION = "2"
WORKFLOW_VERSION = "2"
CHAPTER_DEPENDENCIES = {
    "document_control": (),
    "purpose_scope": ("document_control",),
    "principles_boundaries": ("purpose_scope",),
    "roles_responsibilities": ("principles_boundaries",),
    "intake_consent": ("roles_responsibilities",),
    "routine_support": ("intake_consent",),
    "urgent_escalation": ("roles_responsibilities", "routine_support"),
    "referral_follow_up": ("urgent_escalation",),
    "privacy_records": ("roles_responsibilities",),
    "accessibility_inclusion": ("intake_consent",),
    "training_supervision": ("roles_responsibilities",),
    "monitoring_review": ("roles_responsibilities", "intake_consent", "routine_support",
                          "urgent_escalation", "referral_follow_up", "privacy_records",
                          "accessibility_inclusion", "training_supervision"),
}


def validate_chapter_dependencies(chapters=None, dependencies=None) -> None:
    """Reject dependency definitions that cannot be scheduled in chapter order."""
    chapters = CHAPTERS if chapters is None else chapters
    dependencies = CHAPTER_DEPENDENCIES if dependencies is None else dependencies
    if not isinstance(dependencies, dict):
        raise ValueError("Chapter dependencies must be a mapping.")
    chapter_ids = [chapter.id for chapter in chapters]
    if any(not isinstance(chapter_id, str) or not chapter_id for chapter_id in dependencies):
        raise ValueError("Dependency chapter IDs must be non-empty strings.")
    known = set(chapter_ids)
    if len(known) != len(chapter_ids):
        raise ValueError("Chapter IDs must be unique.")
    missing = known - set(dependencies)
    if missing:
        raise ValueError("Every chapter must have a dependency entry.")
    extra = set(dependencies) - known
    if extra:
        raise ValueError(f"Dependency entries reference unknown chapters: {', '.join(sorted(extra))}.")
    order = {chapter_id: index for index, chapter_id in enumerate(chapter_ids)}
    for chapter_id, prerequisites in dependencies.items():
        if not isinstance(prerequisites, (list, tuple)):
            raise ValueError(f"Dependencies for {chapter_id} must be a list or tuple of chapter IDs.")
        if any(not isinstance(prerequisite, str) or not prerequisite for prerequisite in prerequisites):
            raise ValueError(f"Dependencies for {chapter_id} must use non-empty chapter ID strings.")
        if chapter_id in prerequisites:
            raise ValueError(f"Chapter {chapter_id} cannot depend on itself.")
        for prerequisite in prerequisites:
            if prerequisite not in known:
                raise ValueError(f"Unknown dependency {prerequisite!r} for chapter {chapter_id}.")
            if order[prerequisite] >= order[chapter_id]:
                raise ValueError(f"Prerequisite {prerequisite} must appear before its dependents.")


class WorkflowInterrupted(Exception):
    """Interruption marker: state is checkpointed and safe to resume."""


def _atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.name, suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, indent=2, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _render_markdown(chapters):
    def source_refs(citations, evidence_by_id):
        refs = []
        for citation in citations if isinstance(citations, list) else []:
            if not isinstance(citation, dict) or not isinstance(citation.get("source_id"), str):
                continue
            source_id = citation["source_id"]
            metadata = evidence_by_id.get(source_id, {})
            label = metadata.get("filename") or metadata.get("title")
            details = ([str(label)] if label else [])
            if metadata.get("page") not in (None, ""):
                details.append(f"p. {metadata['page']}")
            if metadata.get("section"):
                details.append(f"§ {metadata['section']}")
            details.append(f"source_id={source_id}")
            refs.append(", ".join(details))
        return list(dict.fromkeys(refs))

    parts = ["# Mental Wellness Support SOP Draft", "", "This is an evidence-grounded draft for qualified human review. It is not clinical or legal advice.", ""]
    for chapter in chapters:
        evidence_by_id = {item.get("source_id"): item for item in chapter.get("evidence", [])
                          if isinstance(item, dict) and item.get("source_id")}
        shown = set()
        parts.extend([f"## {chapter['title']}", ""])
        for section in chapter["sections"]:
            parts.extend([f"### {section['heading']}", "", section["text"], ""])
            refs = source_refs(section.get("citations", []), evidence_by_id)
            if refs:
                parts.extend([f"Source: {'; '.join(refs)}", ""])
                shown.update(refs)
        for claim in chapter["claims"]:
            refs = [ref for ref in source_refs(claim.get("citations", []), evidence_by_id) if ref not in shown]
            if refs:
                parts.append(f"Source: {'; '.join(refs)}")
                parts.append("")
                shown.update(refs)
    return "\n".join(parts)


def _canonical_hash(value) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _source_store_fingerprint(retriever) -> str:
    records = None
    for attribute in ("sources", "records", "metadata"):
        if getattr(retriever, attribute, None) is not None:
            records = getattr(retriever, attribute)
            break
    store = getattr(retriever, "store", None)
    if records is None and store is not None and (Path(store) / "meta.json").exists():
        records = json.loads((Path(store) / "meta.json").read_text(encoding="utf-8"))
    rows = [item.to_dict() if hasattr(item, "to_dict") else item for item in (records or [])]
    rows.sort(key=lambda row: (str(row.get("source_id", "")), json.dumps(row, sort_keys=True, default=str)))
    identity = {"records": rows}
    if store is not None:
        artifacts = {}
        for name in ("meta.json", "faiss.index"):
            path = Path(store) / name
            if path.is_file():
                artifacts[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        identity["store_artifacts"] = artifacts
        if not rows and not artifacts:
            identity["store_path"] = str(Path(store).resolve())
    return _canonical_hash(identity)


def _run_fingerprint(retriever, provider, jurisdiction, as_of, rubric_path):
    rubric_file = Path(rubric_path) if rubric_path else Path(__file__).resolve().parents[1] / "publication_rubric.json"
    rubric = json.loads(rubric_file.read_text(encoding="utf-8"))
    template = [{"id": chapter.id, "title": chapter.title, "scope": chapter.scope,
                 "dependencies": CHAPTER_DEPENDENCIES.get(chapter.id, ())} for chapter in CHAPTERS]
    inputs = {"provider": provider.provider_name, "model": getattr(provider, "model", None),
              "prompt_version": getattr(provider, "prompt_version", None),
              "timeout": getattr(provider, "timeout", None),
              "temperature": getattr(provider, "temperature", None),
              "max_output_tokens": getattr(provider, "max_output_tokens", None),
              "workflow_version": WORKFLOW_VERSION,
              "source_store_sha256": _source_store_fingerprint(retriever),
              "jurisdiction": jurisdiction, "as_of": as_of.isoformat(),
              "chapter_template_version": CHAPTER_TEMPLATE_VERSION,
              "chapter_template_sha256": _canonical_hash(template),
              "publication_rubric_sha256": _canonical_hash(rubric)}
    return {"inputs": inputs, "sha256": _canonical_hash(inputs)}


def _dependent_chapters(chapter_id: str) -> set[str]:
    affected = {chapter_id}
    changed = True
    while changed:
        changed = False
        for candidate, dependencies in CHAPTER_DEPENDENCIES.items():
            if candidate not in affected and set(dependencies) & affected:
                affected.add(candidate)
                changed = True
    return affected


def audit_package(sop_path: Path, output_path: Path | None = None,
                  rubric_path: Path | None = None) -> dict:
    sop_path = Path(sop_path)
    package = json.loads(sop_path.read_text(encoding="utf-8"))
    audit = run_audit(package.get("chapters", []), package.get("source_catalog", []),
                      rubric_path=rubric_path,
                      as_of=date.fromisoformat(package.get("as_of", date.today().isoformat())),
                      jurisdiction=package.get("jurisdiction", "global"))
    package["audit"] = audit
    package["audit_status"] = "completed"
    _atomic_json(sop_path, package)
    _atomic_json(Path(output_path) if output_path else sop_path.parent / "audit.json", audit)
    return audit


def run_sop(retriever, provider, output_dir: Path, resume: bool = False, max_attempts: int = 2,
            as_of: date | None = None, jurisdiction: str = "global", rubric_path: Path | None = None,
            mode: str = "both", repair_chapter: str | None = None,
            regenerate: bool = False) -> dict:
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1.")
    if mode not in {"both", "generate-only", "audit-only"}:
        raise ValueError("mode must be both, generate-only, or audit-only.")
    validate_chapter_dependencies()
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    if mode == "audit-only":
        audit = audit_package(root / "sop.json", rubric_path=rubric_path)
        package = json.loads((root / "sop.json").read_text(encoding="utf-8"))
        checkpoint_path = root / "checkpoint.json"
        chapter_states = (json.loads(checkpoint_path.read_text(encoding="utf-8")).get("chapters", {})
                          if checkpoint_path.exists() else {})
        return {"provider": None, "workflow_status": "not_run", "audit_status": "completed",
                "completed_chapters": len(package.get("chapters", [])),
                "failed_chapters": [cid for cid, info in chapter_states.items() if info.get("status") == "failed"],
                "blocked_chapters": [cid for cid, info in chapter_states.items() if info.get("status") == "blocked"],
                "audit": audit, "output_dir": str(root)}

    chapter_dir = root / "chapters"
    checkpoint_path = root / "checkpoint.json"
    as_of = as_of or date.today()
    fingerprint = _run_fingerprint(retriever, provider, jurisdiction, as_of, rubric_path)
    if resume and checkpoint_path.exists():
        state = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        if state.get("run_fingerprint") != fingerprint:
            raise ValueError("Cannot resume: run fingerprint differs from the saved checkpoint; use the original configuration or a new output directory.")
        for spec in CHAPTERS:
            entry = state.get("chapters", {}).get(spec.id, {})
            artifact = chapter_dir / f"{spec.id}.json"
            if entry.get("status") == "completed":
                digest = hashlib.sha256(artifact.read_bytes()).hexdigest() if artifact.exists() else None
                if digest is None or entry.get("artifact_sha256") != digest:
                    raise ValueError(f"Cannot resume: artifact hash mismatch for {spec.id}; repair or regenerate it explicitly.")
    else:
        if resume:
            raise ValueError("Cannot resume because checkpoint.json does not exist.")
        state = {"schema_version": 2, "provider": provider.provider_name,
                 "run_fingerprint": fingerprint,
                 "chapters": {spec.id: {"status": "pending", "attempts": 0, "artifact_sha256": None,
                                         "blocked_by": []}
                              for spec in CHAPTERS}}
    state["run_fingerprint"] = fingerprint
    if repair_chapter:
        if not resume:
            raise ValueError("Targeted repair requires resume so the existing checkpoint can be verified.")
        if repair_chapter not in CHAPTER_DEPENDENCIES:
            raise ValueError(f"Unknown chapter for repair: {repair_chapter}")
        targets = _dependent_chapters(repair_chapter)
    elif regenerate:
        targets = {chapter.id for chapter in CHAPTERS}
    else:
        targets = set()
    for chapter_id in targets:
        state["chapters"][chapter_id].update({"status": "pending", "attempts": 0,
                                             "error": None, "artifact_sha256": None, "blocked_by": []})

    research_agent, writer_agent, validator = ResearchAgent(retriever), WriterAgent(provider), EvidenceValidationAgent()
    _atomic_json(checkpoint_path, state)
    for spec in CHAPTERS:
        entry = state["chapters"].setdefault(spec.id, {"status": "pending", "attempts": 0, "artifact_sha256": None})
        artifact_path = chapter_dir / f"{spec.id}.json"
        if entry.get("status") == "completed":
            continue
        if resume and entry.get("status") == "failed" and spec.id not in targets:
            continue
        blocked_by = [chapter_id for chapter_id in CHAPTER_DEPENDENCIES[spec.id]
                      if state["chapters"].get(chapter_id, {}).get("status") != "completed"]
        if blocked_by:
            entry.update({"status": "blocked", "blocked_by": blocked_by,
                          "error": f"Prerequisites are not completed: {', '.join(blocked_by)}."})
            _atomic_json(checkpoint_path, state)
            continue
        entry.update({"status": "running", "blocked_by": [], "error": None})
        for attempt in range(entry.get("attempts", 0) + 1, max_attempts + 1):
            entry["attempts"] = attempt
            _atomic_json(checkpoint_path, state)
            try:
                research = research_agent.run(ResearchInput(spec, as_of.isoformat(), jurisdiction))
                output = writer_agent.run(WriterInput(spec, research.evidence, as_of.isoformat()))
                validator.run(output, research.evidence)
                chapter = {**output.to_dict(), "evidence": research.evidence,
                           "review_warnings": research.warnings or [],
                           "provider": provider.provider_name, "chapter_status": "completed",
                           "run_fingerprint": fingerprint["sha256"]}
                if artifact_path.exists():
                    old_hash = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
                    history = chapter_dir / "history" / f"{spec.id}-{old_hash[:16]}.json"
                    if not history.exists():
                        history.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(artifact_path, history)
                _atomic_json(artifact_path, chapter)
                entry.update({"status": "completed", "error": None,
                              "blocked_by": [],
                              "artifact_sha256": hashlib.sha256(artifact_path.read_bytes()).hexdigest()})
                break
            except (WorkflowInterrupted, KeyboardInterrupt):
                entry.update({"status": "interrupted", "error": "workflow interrupted"})
                _atomic_json(checkpoint_path, state)
                raise
            except Exception as error:
                entry.update({"status": "retrying", "error": f"{type(error).__name__}: {error!r}"})
                _atomic_json(checkpoint_path, state)
        if entry.get("status") != "completed":
            entry["status"] = "failed"
        _atomic_json(checkpoint_path, state)

    chapters = [json.loads(path.read_text(encoding="utf-8")) for spec in CHAPTERS
                if state["chapters"].get(spec.id, {}).get("status") == "completed"
                and (path := chapter_dir / f"{spec.id}.json").exists()]
    sources = {source["source_id"]: source for chapter in chapters for source in chapter.get("evidence", [])}
    status = "completed" if len(chapters) == len(CHAPTERS) else ("partial" if chapters else "blocked")
    if mode == "both":
        try:
            audit = run_audit(chapters, sources, rubric_path=rubric_path, as_of=as_of, jurisdiction=jurisdiction)
            audit_status = "completed"
        except Exception as error:
            audit = {"rubric": "independent publication audit", "score": 0, "max_score": 100,
                     "publication_decision": "reject", "hard_fails": ["independent_audit_failed"],
                     "error": f"{type(error).__name__}: {error}", "requires_human_approval": True}
            audit_status = "failed"
    else:
        audit = {"status": "not_run", "reason": "generation-only mode"}
        audit_status = "not_run"
    state["workflow_status"] = status
    state["audit_status"] = audit_status
    state["audit_decision"] = audit.get("publication_decision", "not_run")
    _atomic_json(checkpoint_path, state)
    package = {"schema_version": 2, "provider": provider.provider_name, "as_of": as_of.isoformat(),
               "jurisdiction": jurisdiction, "run_fingerprint": fingerprint,
               "workflow_status": status, "audit_status": audit_status,
               "chapters": chapters, "source_catalog": list(sources.values()), "audit": audit}
    _atomic_json(root / "sop.json", package)
    _atomic_json(root / "audit.json", audit)
    (root / "SOP.md").write_text(_render_markdown(chapters), encoding="utf-8")
    return {"provider": provider.provider_name, "workflow_status": status,
            "audit_status": audit_status, "completed_chapters": len(chapters),
            "failed_chapters": [cid for cid, info in state["chapters"].items() if info["status"] == "failed"],
            "blocked_chapters": [cid for cid, info in state["chapters"].items() if info["status"] == "blocked"],
            "audit": audit, "output_dir": str(root)}
