"""Azure Blob Storage service for document storage."""

import hashlib
from datetime import UTC, datetime
from io import BytesIO
from uuid import uuid4

from azure.storage.blob import BlobServiceClient, ContentSettings

from app.core.config import Settings
from app.core.exceptions import DocumentValidationError
from app.core.logging import get_logger

logger = get_logger(__name__)


class BlobStorageService:
    """Manages document upload and retrieval from Azure Blob Storage."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: BlobServiceClient | None = None

    @property
    def client(self) -> BlobServiceClient:
        if self._client is None:
            conn_str = self.settings.azure_storage_connection_string.get_secret_value()
            if not conn_str:
                raise DocumentValidationError("Azure Storage connection string not configured")
            self._client = BlobServiceClient.from_connection_string(conn_str)
        return self._client

    @staticmethod
    def compute_hash(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    def validate_file(self, filename: str, content: bytes) -> None:
        ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in self.settings.supported_extensions:
            raise DocumentValidationError(
                f"Unsupported file type: {ext}",
                details={"supported": self.settings.supported_extensions},
            )
        max_bytes = self.settings.max_upload_size_mb * 1024 * 1024
        if len(content) > max_bytes:
            raise DocumentValidationError(
                f"File exceeds maximum size of {self.settings.max_upload_size_mb}MB",
                details={"size_bytes": len(content), "max_bytes": max_bytes},
            )

    async def upload_document(
        self,
        filename: str,
        content: bytes,
        content_type: str,
        metadata: dict[str, str] | None = None,
    ) -> tuple[str, str, str]:
        """Upload document and return (blob_url, blob_name, file_hash)."""
        self.validate_file(filename, content)
        file_hash = self.compute_hash(content)
        blob_name = f"{datetime.now(UTC).strftime('%Y/%m/%d')}/{uuid4()}_{filename}"

        container = self.client.get_container_client(self.settings.azure_storage_container_name)
        try:
            container.create_container()
        except Exception:
            pass  # Container already exists

        blob_client = container.get_blob_client(blob_name)
        blob_client.upload_blob(
            content,
            overwrite=True,
            content_settings=ContentSettings(content_type=content_type),
            metadata={"file_hash": file_hash, **(metadata or {})},
        )

        blob_url = blob_client.url
        logger.info("document_uploaded", blob_name=blob_name, size=len(content))
        return blob_url, blob_name, file_hash

    async def download_document(self, blob_name: str) -> bytes:
        container = self.client.get_container_client(self.settings.azure_storage_container_name)
        blob_client = container.get_blob_client(blob_name)
        return blob_client.download_blob().readall()

    async def delete_document(self, blob_name: str) -> None:
        container = self.client.get_container_client(self.settings.azure_storage_container_name)
        container.delete_blob(blob_name)
        logger.info("document_deleted", blob_name=blob_name)
