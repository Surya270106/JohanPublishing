"""CLI for indexing corpora, generating SOP drafts, and preserving legacy assess."""

import argparse
from datetime import date
import json
import os
from pathlib import Path
import sys

from .providers import GroqProvider, MockProvider
from .retrieval import CORPORA, CorpusRegistry, SourceRecord, HybridRetriever, load_registry
from .workflow import CHAPTERS, audit_package, run_sop


def _load_env():
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass


def main() -> None:
    _load_env()
    parser = argparse.ArgumentParser(description="Generate and audit a citation-backed mental wellness SOP draft")
    commands = parser.add_subparsers(dest="command", required=True)
    index_cmd = commands.add_parser("ingest", help="Parse and index source files into one of four corpora")
    index_cmd.add_argument("paths", nargs="+", type=Path)
    index_cmd.add_argument("--store", type=Path, default=Path("workspace"))
    index_cmd.add_argument("--corpus", choices=CORPORA, default="institutional_operations")
    index_cmd.add_argument("--authority")
    index_cmd.add_argument("--authority-rank", type=int)
    index_cmd.add_argument("--published-on")
    index_cmd.add_argument("--valid-from")
    index_cmd.add_argument("--valid-until")
    index_cmd.add_argument("--jurisdiction", default="global")
    index_cmd.add_argument("--source-version")
    index_cmd.add_argument("--supersedes", action="append", default=[],
                           help="Source ID replaced by this version; may be repeated")

    run_cmd = commands.add_parser("run", help="Generate chaptered SOP JSON/Markdown and an independent audit")
    run_cmd.add_argument("--store", type=Path, default=Path("workspace"))
    run_cmd.add_argument("--output", type=Path, default=Path("output"))
    run_cmd.add_argument("--provider", choices=("mock", "groq"), default="mock")
    run_cmd.add_argument("--retrieval", choices=("auto", "lexical", "hybrid"), default="auto")
    run_cmd.add_argument("--resume", action="store_true")
    run_cmd.add_argument("--mode", choices=("both", "generate-only", "audit-only"), default="both")
    run_cmd.add_argument("--repair-chapter", choices=tuple(spec.id for spec in CHAPTERS))
    run_cmd.add_argument("--regenerate", action="store_true")
    run_cmd.add_argument("--max-attempts", type=int, default=2)
    run_cmd.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    run_cmd.add_argument("--jurisdiction", default="global")
    run_cmd.add_argument("--rubric", type=Path)

    audit_cmd = commands.add_parser("audit", help="Audit an existing SOP package without retrieval or generation")
    audit_cmd.add_argument("--input", type=Path, default=Path("output/sop.json"))
    audit_cmd.add_argument("--output", type=Path, default=Path("output/audit.json"))
    audit_cmd.add_argument("--rubric", type=Path)

    demo_cmd = commands.add_parser("demo", help="Run the complete deterministic mock pipeline on synthetic fixtures")
    demo_cmd.add_argument("--output", type=Path, default=Path("demo_output"))

    assess_cmd = commands.add_parser("assess", help="Legacy evidence report command; requires real BGE/FAISS index")
    assess_cmd.add_argument("--rubric", type=Path, default=Path(__file__).resolve().parent.parent / "rubric.json")
    assess_cmd.add_argument("--store", type=Path, default=Path("workspace"))
    assess_cmd.add_argument("--output", type=Path, default=Path("assessment.json"))
    assess_cmd.add_argument("--top-k", type=int, default=5)

    args = parser.parse_args()
    if args.command == "ingest":
        from .ingest import ingest
        count = ingest(args.paths, args.store, corpus=args.corpus, authority=args.authority,
                       authority_rank=args.authority_rank, published_on=args.published_on,
                       valid_from=args.valid_from, valid_until=args.valid_until,
                       jurisdiction=args.jurisdiction, source_version=args.source_version,
                       supersedes=args.supersedes)
        print(f"Indexed {count} new chunks in corpus {args.corpus} at {args.store.resolve()}")
        return

    if args.command == "demo":
        rows = json.loads((Path(__file__).resolve().parent.parent / "sample_corpus_sources.json").read_text(encoding="utf-8"))
        result = run_sop(CorpusRegistry([SourceRecord.from_dict(row) for row in rows]), MockProvider(), args.output)
        print(json.dumps(result, indent=2))
        return

    if args.command == "run":
        if args.mode == "audit-only":
            report = audit_package(args.output / "sop.json", args.output / "audit.json", args.rubric)
            print(json.dumps(report, indent=2))
            return
        provider = MockProvider() if args.provider == "mock" else GroqProvider()
        retrieval = args.retrieval
        if retrieval == "auto":
            retrieval = "lexical" if args.provider == "mock" else "hybrid"
        retriever = load_registry(args.store) if retrieval == "lexical" else HybridRetriever(args.store)
        result = run_sop(retriever, provider, args.output, resume=args.resume,
                         max_attempts=args.max_attempts, as_of=args.as_of, jurisdiction=args.jurisdiction,
                         rubric_path=args.rubric, mode=args.mode, repair_chapter=args.repair_chapter,
                         regenerate=args.regenerate)
        print(json.dumps(result, indent=2))
        if result["audit_status"] == "failed":
            raise SystemExit(1)
        if result["workflow_status"] != "completed":
            raise SystemExit(2)
        return

    if args.command == "audit":
        report = audit_package(args.input, args.output, args.rubric)
        print(json.dumps(report, indent=2))
        return

    # Preserve DocMind-derived legacy retrieval-and-reporting functionality.
    from .assessment import assess
    retriever = HybridRetriever(args.store)
    client = None
    if os.getenv("GROQ_API_KEY"):
        from openai import OpenAI
        client = OpenAI(api_key=os.environ["GROQ_API_KEY"], base_url="https://api.groq.com/openai/v1")
    rubric = json.loads(args.rubric.read_text(encoding="utf-8"))
    report = assess(rubric, retriever, args.top_k, client)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {report['review_mode']} report to {args.output.resolve()}")


if __name__ == "__main__":
    main()
