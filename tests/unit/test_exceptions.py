"""Tests for exception handling."""

from app.core.exceptions import (
    AppException,
    DocumentNotFoundError,
    DocumentValidationError,
    DuplicateDocumentError,
    ProcessingError,
    SearchError,
    LLMError,
    AuthenticationError,
    AuthorizationError,
)


class TestExceptions:
    def test_app_exception(self):
        exc = AppException("Test error", status_code=400)
        assert exc.message == "Test error"
        assert exc.status_code == 400

    def test_document_not_found(self):
        exc = DocumentNotFoundError("doc-123")
        assert exc.status_code == 404
        assert "doc-123" in exc.message

    def test_document_validation(self):
        exc = DocumentValidationError("Invalid file")
        assert exc.status_code == 400

    def test_duplicate_document(self):
        exc = DuplicateDocumentError("hash-abc")
        assert exc.status_code == 409

    def test_processing_error(self):
        exc = ProcessingError("OCR failed", document_id="doc-1")
        assert exc.status_code == 422

    def test_search_error(self):
        exc = SearchError("Index not found")
        assert exc.status_code == 502

    def test_llm_error(self):
        exc = LLMError("Rate limited")
        assert exc.status_code == 502

    def test_authentication_error(self):
        exc = AuthenticationError()
        assert exc.status_code == 401

    def test_authorization_error(self):
        exc = AuthorizationError()
        assert exc.status_code == 403
