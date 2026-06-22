"""Unit tests for RAG engine."""

from app.services.rag.engine import RAGEngine
from app.models.domain import SearchResult


class TestRAGEngine:
    def setup_method(self):
        self.engine = RAGEngine(
            settings=None,  # type: ignore
            openai_service=None,  # type: ignore
            search_service=None,  # type: ignore
            embedding_pipeline=None,  # type: ignore
            cosmos_service=None,  # type: ignore
        )

    def test_build_context(self):
        results = [
            SearchResult(
                chunk_id="c1",
                document_id="d1",
                content="Revenue was $500M",
                score=0.9,
                page_number=5,
                file_name="report.pdf",
            ),
            SearchResult(
                chunk_id="c2",
                document_id="d1",
                content="Profit was $120M",
                score=0.85,
                page_number=6,
                file_name="report.pdf",
            ),
        ]
        context, citations = self.engine._build_context(results)
        assert "Revenue was $500M" in context
        assert len(citations) == 2
        assert citations[0].file_name == "report.pdf"

    def test_confidence_with_results(self):
        results = [
            SearchResult(chunk_id="c1", document_id="d1", content="data", score=8.0),
        ]
        confidence = self.engine._compute_confidence(results, "The revenue was $500M.")
        assert 0 < confidence <= 1.0

    def test_confidence_no_results(self):
        confidence = self.engine._compute_confidence([], "I don't have enough information.")
        assert confidence == 0.0

    def test_confidence_no_info_response(self):
        results = [
            SearchResult(chunk_id="c1", document_id="d1", content="data", score=5.0),
        ]
        confidence = self.engine._compute_confidence(
            results, "I don't have enough information in the provided documents."
        )
        assert confidence < 0.5

    def test_empty_context(self):
        context, citations = self.engine._build_context([])
        assert context == ""
        assert citations == []
