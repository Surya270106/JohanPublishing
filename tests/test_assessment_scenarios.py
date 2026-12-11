"""Deterministic fault-injection scenarios for the SOP workflow."""
from __future__ import annotations

from dataclasses import replace
from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mental_wellness_sop_pipeline.audit import run_audit
from mental_wellness_sop_pipeline.models import WriterInput
from mental_wellness_sop_pipeline.providers import MockProvider
from mental_wellness_sop_pipeline.retrieval import CORPORA, CorpusRegistry, SourceRecord, reciprocal_rank_fusion
from mental_wellness_sop_pipeline.agents import CORPUS_ROUTING, fit_evidence_context
from mental_wellness_sop_pipeline.workflow import CHAPTERS, WorkflowInterrupted, run_sop

AS_OF = date(2026, 1, 1)


def source(source_id="fixture-1", text="The coordinator escalates immediate safety concerns to the on-call safety lead.",
           corpus="institutional_operations", rank=3, **metadata):
    fields = {"source_id": source_id, "corpus": corpus, "title": "Test procedure",
              "filename": "fixture.md", "page": 1, "chunk_index": 0, "section": "Escalation",
              "text": text, "authority": "institution", "authority_rank": rank,
              "published_on": date(2025, 1, 1), "valid_from": date(2025, 1, 1),
              "valid_until": None, "jurisdiction": "global", "synthetic": False,
              "source_version": "test-v1", "supersedes": ()}
    fields.update(metadata)
    return SourceRecord(**fields)


class StaticRetriever:
    def __init__(self, records=None, fail=False):
        self.records = [source()] if records is None else records
        self.fail = fail
        self.calls = 0

    def search(self, query, top_k=5, as_of=None, jurisdiction=None, corpora=CORPORA):
        self.calls += 1
        if self.fail:
            raise TimeoutError("injected retrieval timeout")
        return [record for record in self.records if record.corpus in corpora][:top_k]


class FaultProvider:
    provider_name = "fault_injection_test_provider"
    model = "deterministic-test-double"
    prompt_version = "test-v1"

    def __init__(self, mode, chapter_id=None):
        self.mode, self.chapter_id, self.calls = mode, chapter_id, 0

    def generate_chapter(self, request: WriterInput):
        self.calls += 1
        bad = request.chapter.id == self.chapter_id
        if self.mode == "interrupt" and self.calls == 2:
            raise WorkflowInterrupted("simulated interruption")
        if bad and self.mode in {"timeout", "truncated"}:
            if self.mode == "timeout":
                raise TimeoutError("injected provider timeout")
            return "{\"chapter_id\": \"truncated"
        if bad and self.mode == "placeholder":
            output = MockProvider().generate_chapter(request)
            output["sections"][0]["text"] = "The procedure routes to [UNRESOLVED_CONTACT]."
            return output
        if bad and self.mode == "invalid_evidence":
            return {"chapter_id": request.chapter.id, "title": request.chapter.title,
                    "sections": [{"heading": "Unsupported", "text": "Staff provide therapy.",
                                  "citations": [{"source_id": "missing", "quote": "invented evidence quote"}]}],
                    "claims": []}
        return MockProvider().generate_chapter(request)


def complete_case(source_record=None):
    record = source_record or source()
    chapters = []
    provider = MockProvider()
    for spec in CHAPTERS:
        output = provider.generate_chapter(WriterInput(spec, [record.to_dict()], AS_OF.isoformat()))
        chapters.append({**output, "evidence": [record.to_dict()]})
    return chapters, {record.source_id: record.to_dict()}


class AssessmentScenarioTests(unittest.TestCase):
    def test_reciprocal_rank_fusion_combines_dense_and_sparse_ranks(self):
        scores = reciprocal_rank_fusion([["shared", "sparse"], ["dense", "shared"]], rank_constant=0)
        self.assertEqual(max(scores, key=scores.get), "shared")
        self.assertEqual(set(scores), {"shared", "sparse", "dense"})

    def test_form_uses_exact_four_corpus_categories(self):
        self.assertEqual(set(CORPORA), {"legal_regulatory", "public_health_guidance",
                                        "institutional_operations", "approved_templates"})
        with self.assertRaisesRegex(ValueError, "reclassify"):
            SourceRecord.from_dict({**source().to_dict(), "corpus": "research_evidence"})

    def test_low_confidence_retrieval_abstains(self):
        unrelated = source(text="Payroll tax record retention and invoice reconciliation schedules.")
        hits = CorpusRegistry([unrelated]).search("urgent concern escalation and warm transfer", as_of=AS_OF)
        self.assertEqual(hits, [])

    def test_each_chapter_has_explicit_four_corpus_routing(self):
        self.assertEqual(set(CORPUS_ROUTING), {chapter.id for chapter in CHAPTERS})
        self.assertTrue(all(set(corpora) <= set(CORPORA) and corpora for corpora in CORPUS_ROUTING.values()))

    def test_evidence_context_budget_keeps_whole_cited_chunks(self):
        rows = [source("small", text="The coordinator records consent and protects private records.").to_dict(),
                source("too-large", text="A" * 200).to_dict(),
                source("fits", text="The coordinator hands off urgent safety concerns.").to_dict()]
        selected, warnings = fit_evidence_context(rows, max_chars=150)
        self.assertEqual([row["source_id"] for row in selected], ["small", "fits"])
        self.assertTrue(warnings)

    def test_superseded_and_out_of_jurisdiction_sources_are_filtered(self):
        old = source("old", source_version="2024", valid_until=None)
        current = source("current", source_version="2025", supersedes=("old",))
        outside = source("outside", jurisdiction="CA")
        hits = CorpusRegistry([old, current, outside]).search(
            "coordinator escalates immediate safety concerns", as_of=AS_OF, jurisdiction="US")
        self.assertEqual({hit.source_id for hit in hits}, {"current"})

    def test_conflicting_sources_and_cross_chapter_claims_hard_fail(self):
        positive = source("positive", text="The coordinator records consent before sharing support notes.",
                          corpus="approved_templates", authority="approved_template", rank=4)
        negative = source("negative", text="The coordinator does not record consent before sharing support notes.",
                          corpus="approved_templates", authority="approved_template", rank=4)
        chapters, catalog = complete_case(positive)
        chapters[0]["evidence"].append(negative.to_dict())
        catalog[negative.source_id] = negative.to_dict()
        chapters[1]["claims"][0] = {"text": negative.text,
                                    "citations": [{"source_id": negative.source_id, "quote": negative.text}]}
        chapters[1]["evidence"].append(negative.to_dict())
        result = run_audit(chapters, catalog, as_of=AS_OF)
        self.assertEqual(result["publication_decision"], "reject")
        self.assertIn("cross_chapter_contradictions", result["hard_fails"])
        self.assertIn("conflicting_retrieved_sources", result["hard_fails"])

    def test_conflicting_emergency_sequence_hard_fails(self):
        first = source("sequence-a", corpus="approved_templates", authority="approved_template", rank=4,
                       text="The coordinator contacts the safety lead before contacting emergency services when immediate risk occurs.")
        second = source("sequence-b", corpus="approved_templates", authority="approved_template", rank=4,
                        text="The coordinator contacts emergency services before contacting the safety lead when immediate risk occurs.")
        chapters, catalog = complete_case(first)
        chapters[1]["evidence"] = [second.to_dict()]
        chapters[1]["sections"] = [{"heading": "Escalation order", "text": second.text,
                                     "citations": [{"source_id": second.source_id, "quote": second.text}]}]
        chapters[1]["claims"] = [{"text": second.text,
                                  "citations": [{"source_id": second.source_id, "quote": second.text}]}]
        catalog[second.source_id] = second.to_dict()
        result = run_audit(chapters, catalog, as_of=AS_OF)
        self.assertEqual(result["publication_decision"], "reject")
        self.assertIn("conflicting_emergency_sequence", result["hard_fails"])

    def test_section_only_synthetic_citation_hard_fails(self):
        valid = source("valid")
        synthetic = replace(source("synthetic", synthetic=True), text=valid.text)
        chapters, catalog = complete_case(valid)
        chapters[0]["evidence"].append(synthetic.to_dict())
        chapters[0]["sections"][0]["citations"] = [{"source_id": synthetic.source_id, "quote": synthetic.text}]
        catalog[synthetic.source_id] = synthetic.to_dict()
        result = run_audit(chapters, catalog, as_of=AS_OF)
        self.assertIn("synthetic_fixture_source_used_for_publication", result["hard_fails"])

    def test_section_only_expired_citation_hard_fails(self):
        valid = source("valid")
        expired = replace(source("expired", valid_until=date(2025, 12, 31)), text=valid.text)
        chapters, catalog = complete_case(valid)
        chapters[0]["evidence"].append(expired.to_dict())
        chapters[0]["sections"][0]["citations"] = [{"source_id": expired.source_id, "quote": expired.text}]
        catalog[expired.source_id] = expired.to_dict()
        result = run_audit(chapters, catalog, as_of=AS_OF)
        self.assertIn("expired_source_cited", result["hard_fails"])

    def test_every_citation_requires_global_and_chapter_local_evidence(self):
        foreign = source("foreign")
        chapters, catalog = complete_case(foreign)
        chapters[0]["evidence"] = []
        result = run_audit(chapters, catalog, as_of=AS_OF)
        self.assertIn("one_or_more_claims_have_invalid_or_unsupported_citations", result["hard_fails"])

    def test_publication_date_and_valid_from_citations_hard_fail(self):
        for source_record, expected in (
            (source("future", published_on=date(2026, 1, 2)), "future_dated_source_cited"),
            (source("not-yet", valid_from=date(2026, 1, 2)), "source_not_yet_valid_cited"),
        ):
            with self.subTest(expected=expected):
                chapters, catalog = complete_case(source_record)
                result = run_audit(chapters, catalog, as_of=AS_OF)
                self.assertIn(expected, result["hard_fails"])

    def test_wrong_jurisdiction_and_low_authority_hard_fail(self):
        for record, jurisdiction, expected in (
            (source("outside", jurisdiction="CA"), "US", "out_of_jurisdiction_source_cited"),
            (source("weak", rank=0), "global", "source_below_minimum_authority_cited"),
            (source("unknown-authority", corpus="legal_regulatory", authority="unknown", rank=5),
             "global", "source_authority_not_approved"),
        ):
            with self.subTest(expected=expected):
                chapters, catalog = complete_case(record)
                result = run_audit(chapters, catalog, as_of=AS_OF, jurisdiction=jurisdiction)
                self.assertIn(expected, result["hard_fails"])

    def test_truncated_provider_response_retries_and_later_chapters_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            provider = FaultProvider("truncated", "routine_support")
            result = run_sop(StaticRetriever(), provider, Path(tmp), max_attempts=2, as_of=AS_OF)
            self.assertEqual(provider.calls, 10)
            self.assertEqual(result["workflow_status"], "partial")
            self.assertFalse((Path(tmp) / "chapters" / "routine_support.json").exists())
            self.assertFalse((Path(tmp) / "chapters" / "urgent_escalation.json").exists())
            self.assertTrue((Path(tmp) / "chapters" / "privacy_records.json").exists())

    def test_groq_provider_bounds_output_and_rejects_truncated_json(self):
        from mental_wellness_sop_pipeline.providers import GroqProvider
        requests = []

        class FakeClient:
            class chat:
                class completions:
                    @staticmethod
                    def create(**kwargs):
                        requests.append(kwargs)
                        class Message:
                            content = "{\"chapter_id\":"
                        return type("Response", (), {"choices": [type("Choice", (), {"message": Message()})()]})()

        provider = GroqProvider(client=FakeClient(), model="test-model", timeout=12)
        request = WriterInput(CHAPTERS[0], [{"source_id": str(i), "text": "evidence"} for i in range(3)], AS_OF.isoformat())
        with self.assertRaisesRegex(ValueError, "malformed or truncated JSON"):
            provider.generate_chapter(request)
        self.assertEqual(requests[0]["max_tokens"], 2400)
        self.assertEqual(provider.timeout, 12)

    def test_repeated_required_placeholder_is_retried_and_never_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            provider = FaultProvider("placeholder", "routine_support")
            result = run_sop(StaticRetriever(), provider, Path(tmp), max_attempts=2, as_of=AS_OF)
            self.assertEqual(result["workflow_status"], "partial")
            self.assertFalse((Path(tmp) / "chapters" / "routine_support.json").exists())
            self.assertNotEqual(result["audit"]["publication_decision"], "publish")

    def test_provider_timeout_exhaustion_preserves_later_chapters(self):
        with tempfile.TemporaryDirectory() as tmp:
            provider = FaultProvider("timeout", "routine_support")
            result = run_sop(StaticRetriever(), provider, Path(tmp), max_attempts=2, as_of=AS_OF)
            checkpoint = json.loads((Path(tmp) / "checkpoint.json").read_text(encoding="utf-8"))
            self.assertEqual(checkpoint["chapters"]["routine_support"]["attempts"], 2)
            self.assertEqual(checkpoint["chapters"]["routine_support"]["status"], "failed")
            self.assertEqual(checkpoint["chapters"]["urgent_escalation"]["status"], "blocked")
            self.assertTrue((Path(tmp) / "chapters" / "privacy_records.json").exists())
            self.assertEqual(result["workflow_status"], "partial")

    def test_audit_rejection_does_not_stop_independent_chapters(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = replace(source(), synthetic=True)
            result = run_sop(StaticRetriever([fixture]), MockProvider(), Path(tmp), as_of=AS_OF)
            self.assertEqual(result["completed_chapters"], len(CHAPTERS))
            self.assertEqual(result["audit"]["publication_decision"], "reject")
            self.assertTrue((Path(tmp) / "chapters" / f"{CHAPTERS[-1].id}.json").exists())

    def test_incomplete_sop_is_never_publishable(self):
        chapters, catalog = complete_case()
        result = run_audit(chapters[:-1], catalog, as_of=AS_OF)
        self.assertNotEqual(result["publication_decision"], "publish")
        self.assertTrue(result["requires_human_approval"])

    def test_stale_approved_template_is_not_retrieved(self):
        stale = source("template-old", corpus="approved_templates", authority="approved_template",
                       rank=4, valid_until=date(2025, 12, 31))
        self.assertEqual(CorpusRegistry([stale]).search("support procedure consent", as_of=AS_OF), [])

    def test_markdown_ingestion_retains_section_and_content_version(self):
        from mental_wellness_sop_pipeline.ingest import parse_file
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "procedure.md"
            path.write_text("# Consent\n\nThe coordinator explains consent before support begins.", encoding="utf-8")
            rows = parse_file(path, corpus="institutional_operations", authority="institution", authority_rank=3)
            self.assertEqual(rows[0]["section"], "Consent")
            self.assertTrue(rows[0]["source_version"])

    def test_resume_rejects_configuration_changes_before_retrieval(self):
        class ChangedProvider(FaultProvider):
            provider_name = "changed-provider"

        class ChangedModel(MockProvider):
            model = "different-model"

        class ChangedPrompt(MockProvider):
            prompt_version = "different-prompt"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = StaticRetriever()
            run_sop(original, MockProvider(), root, as_of=AS_OF)
            alternatives = [
                (StaticRetriever([]), MockProvider(), AS_OF, "global"),
                (StaticRetriever(), MockProvider(), date(2026, 1, 2), "global"),
                (StaticRetriever(), MockProvider(), AS_OF, "US"),
                (StaticRetriever(), ChangedProvider("ok"), AS_OF, "global"),
                (StaticRetriever(), ChangedModel(), AS_OF, "global"),
                (StaticRetriever(), ChangedPrompt(), AS_OF, "global"),
            ]
            for retriever, provider, when, region in alternatives:
                with self.subTest(when=when, region=region, provider=provider.provider_name):
                    with self.assertRaisesRegex(ValueError, "fingerprint"):
                        run_sop(retriever, provider, root, resume=True, as_of=when, jurisdiction=region)
                    self.assertEqual(retriever.calls, 0)

            rubric = root / "publication-rubric.json"
            rubric.write_text(json.dumps({"title": "changed", "publish_threshold": 99,
                "required_chapters": [chapter.id for chapter in CHAPTERS],
                "weights": {"evidence_validity": 40, "chapter_completeness": 20,
                            "safety_escalation": 20, "current_authority": 10,
                            "structured_output": 10}}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "fingerprint"):
                run_sop(StaticRetriever(), MockProvider(), root, resume=True, as_of=AS_OF, rubric_path=rubric)
            with patch("mental_wellness_sop_pipeline.workflow.CHAPTER_TEMPLATE_VERSION", "changed"):
                with self.assertRaisesRegex(ValueError, "fingerprint"):
                    run_sop(StaticRetriever(), MockProvider(), root, resume=True, as_of=AS_OF)

    def test_resume_rejects_tampered_completed_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_sop(StaticRetriever(), MockProvider(), root, as_of=AS_OF)
            artifact = root / "chapters" / f"{CHAPTERS[0].id}.json"
            artifact.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "artifact hash"):
                run_sop(StaticRetriever(), MockProvider(), root, resume=True, as_of=AS_OF)

    def test_resume_rejects_checkpoint_without_workflow_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_sop(StaticRetriever(), MockProvider(), root, as_of=AS_OF)
            checkpoint_path = root / "checkpoint.json"
            checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertIn("workflow_version", checkpoint["run_fingerprint"]["inputs"])
            checkpoint["run_fingerprint"]["inputs"].pop("workflow_version")
            checkpoint_path.write_text(json.dumps(checkpoint), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "fingerprint"):
                run_sop(StaticRetriever(), MockProvider(), root, resume=True, as_of=AS_OF)

    def test_targeted_repair_only_regenerates_target_and_dependents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initial_provider = MockProvider()
            run_sop(StaticRetriever(), initial_provider, root, as_of=AS_OF)
            target = "roles_responsibilities"

            class CountingProvider(MockProvider):
                provider_name = "deterministic_mock"

                def __init__(self):
                    self.chapter_ids = []

                def generate_chapter(self, request):
                    self.chapter_ids.append(request.chapter.id)
                    return super().generate_chapter(request)

            provider = CountingProvider()
            result = run_sop(StaticRetriever(), provider, root, resume=True, as_of=AS_OF,
                             repair_chapter=target)
            self.assertEqual(provider.chapter_ids, [target, "intake_consent", "routine_support",
                "urgent_escalation", "referral_follow_up", "privacy_records", "accessibility_inclusion",
                "training_supervision", "monitoring_review"])
            self.assertEqual(result["workflow_status"], "completed")
            history = list((root / "chapters" / "history").glob("*.json"))
            self.assertGreaterEqual(len(history), 1)

    def test_generate_only_then_audit_only_uses_saved_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            generated = run_sop(StaticRetriever(), MockProvider(), root, as_of=AS_OF, mode="generate-only")
            self.assertEqual(generated["audit_status"], "not_run")
            before = (root / "checkpoint.json").read_bytes()
            audit = run_sop(StaticRetriever(), MockProvider(), root, as_of=AS_OF,
                            mode="audit-only", resume=True)
            self.assertEqual(audit["audit"]["publication_decision"], "publish")
            self.assertEqual((root / "checkpoint.json").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
