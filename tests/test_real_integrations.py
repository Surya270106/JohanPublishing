"""Opt-in live integrations; deliberately separate from deterministic mock tests."""
import os
from pathlib import Path
import tempfile
import unittest

REAL = os.getenv("RUN_REAL_INTEGRATION") == "1"
GROQ = REAL and bool(os.getenv("GROQ_API_KEY")) and os.getenv("RUN_GROQ_INTEGRATION") == "1"


@unittest.skipUnless(REAL, "set RUN_REAL_INTEGRATION=1 and install requirements for real BGE/FAISS/BM25")
class RealBgeFaissTests(unittest.TestCase):
    def test_real_bge_faiss_bm25_ingest_and_search(self):
        from mental_wellness_sop_pipeline.ingest import ingest
        from mental_wellness_sop_pipeline.retrieval import HybridRetriever
        sample = Path(__file__).resolve().parents[1] / "sample_sops" / "sample_support_sop.md"
        with tempfile.TemporaryDirectory() as temp:
            store = Path(temp) / "store"
            count = ingest([sample], store)
            hits = HybridRetriever(store).search("urgent safety escalation", top_k=3)
            self.assertGreater(count, 0)
            self.assertTrue(hits)
            self.assertEqual(hits[0].filename, sample.name)


@unittest.skipUnless(GROQ, "set RUN_REAL_INTEGRATION=1, RUN_GROQ_INTEGRATION=1, and GROQ_API_KEY")
class RealGroqTests(unittest.TestCase):
    def test_real_groq_structured_provider_call(self):
        from mental_wellness_sop_pipeline.models import ChapterSpec, WriterInput
        from mental_wellness_sop_pipeline.providers import GroqProvider
        result = GroqProvider().generate_chapter(WriterInput(
            ChapterSpec("purpose_scope", "Purpose and scope", "purpose and scope"), [], "2026-01-01"))
        self.assertEqual(result["chapter_id"], "purpose_scope")
        self.assertIsInstance(result["sections"], list)
