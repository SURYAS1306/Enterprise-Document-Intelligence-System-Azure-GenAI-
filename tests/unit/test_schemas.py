"""Tests for API schemas."""

from app.models.schemas import (
    SearchRequest,
    ChatQueryRequest,
    DocumentProcessRequest,
    SummarizeRequest,
)
from app.models.domain import SearchMode, SummaryType, SummaryCategory


class TestSchemas:
    def test_search_request_defaults(self):
        req = SearchRequest(query="revenue 2024")
        assert req.mode == SearchMode.HYBRID
        assert req.top_k == 10

    def test_chat_query_request(self):
        req = ChatQueryRequest(query="What was the net profit?")
        assert req.include_citations is True
        assert req.search_mode == SearchMode.HYBRID

    def test_document_process_request(self):
        req = DocumentProcessRequest(document_id="doc-1")
        assert req.force_reprocess is False

    def test_summarize_request(self):
        req = SummarizeRequest(document_id="doc-1")
        assert req.summary_type == SummaryType.MEDIUM
        assert req.category == SummaryCategory.EXECUTIVE
