"""Unit tests for blob storage validation."""

import pytest

from app.core.config import Settings
from app.core.exceptions import DocumentValidationError
from app.services.azure.blob_storage import BlobStorageService


class TestBlobStorageService:
    def setup_method(self):
        self.service = BlobStorageService(Settings(max_upload_size_mb=10))

    def test_compute_hash(self):
        content = b"test content"
        hash1 = BlobStorageService.compute_hash(content)
        hash2 = BlobStorageService.compute_hash(content)
        assert hash1 == hash2
        assert len(hash1) == 64

    def test_compute_hash_different_content(self):
        h1 = BlobStorageService.compute_hash(b"content a")
        h2 = BlobStorageService.compute_hash(b"content b")
        assert h1 != h2

    def test_validate_supported_extension(self):
        self.service.validate_file("report.pdf", b"content")

    def test_validate_unsupported_extension(self):
        with pytest.raises(DocumentValidationError):
            self.service.validate_file("file.exe", b"content")

    def test_validate_file_too_large(self):
        with pytest.raises(DocumentValidationError):
            self.service.validate_file("big.pdf", b"x" * (11 * 1024 * 1024))

    def test_validate_all_supported_formats(self):
        for ext in [".pdf", ".docx", ".txt", ".csv", ".xlsx"]:
            self.service.validate_file(f"file{ext}", b"content")
