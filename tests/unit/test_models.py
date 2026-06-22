"""Unit tests for domain models."""

from app.models.domain import (
    DocumentRecord,
    DocumentStatus,
    DocumentType,
    DocumentMetadata,
    DocumentChunk,
    SearchResult,
    ExtractionResult,
    SummaryRecord,
    SummaryType,
    SummaryCategory,
    UserRole,
)


class TestDomainModels:
    def test_document_record_defaults(self):
        doc = DocumentRecord(
            file_name="report.pdf",
            file_hash="abc123",
            blob_url="https://storage.blob/report.pdf",
            content_type="application/pdf",
            file_size_bytes=1024,
            uploaded_by="admin",
        )
        assert doc.status == DocumentStatus.PENDING
        assert doc.version == 1
        assert doc.document_id is not None

    def test_document_metadata(self):
        meta = DocumentMetadata(
            company_name="Acme Corp",
            document_type=DocumentType.FINANCIAL_REPORT,
            year=2024,
            tags=["audit", "Q4"],
        )
        assert meta.company_name == "Acme Corp"
        assert meta.document_type == DocumentType.FINANCIAL_REPORT

    def test_document_chunk(self):
        chunk = DocumentChunk(
            document_id="doc-1",
            content="Sample chunk text",
            chunk_index=0,
        )
        assert chunk.chunk_id is not None

    def test_search_result(self):
        result = SearchResult(
            chunk_id="c-1",
            document_id="doc-1",
            content="Revenue $500M",
            score=0.95,
        )
        assert result.score == 0.95

    def test_extraction_result(self):
        result = ExtractionResult(document_id="doc-1")
        assert result.financial.revenue is None

    def test_summary_record(self):
        summary = SummaryRecord(
            document_id="doc-1",
            summary_type=SummaryType.MEDIUM,
            category=SummaryCategory.FINANCIAL,
            content="Financial summary text",
        )
        assert summary.category == SummaryCategory.FINANCIAL

    def test_user_roles(self):
        assert UserRole.ADMIN.value == "admin"
        assert UserRole.ANALYST.value == "analyst"
        assert UserRole.VIEWER.value == "viewer"

    def test_document_status_values(self):
        assert DocumentStatus.COMPLETED.value == "completed"
        assert DocumentStatus.FAILED.value == "failed"
