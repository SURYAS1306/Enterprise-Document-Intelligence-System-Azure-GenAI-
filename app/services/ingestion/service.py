"""Document ingestion service."""

from urllib.parse import urlparse

from app.core.config import Settings
from app.core.exceptions import DuplicateDocumentError
from app.core.logging import get_logger
from app.models.domain import AuditLog, DocumentMetadata, DocumentRecord, DocumentStatus
from app.services.azure.blob_storage import BlobStorageService
from app.services.azure.cosmos_db import CosmosDBService
from app.services.azure.service_bus import ServiceBusService

logger = get_logger(__name__)


class DocumentIngestionService:
    """Handle document upload, validation, deduplication, and queueing."""

    def __init__(
        self,
        settings: Settings,
        blob_service: BlobStorageService,
        cosmos_service: CosmosDBService,
        service_bus: ServiceBusService | None = None,
    ) -> None:
        self.settings = settings
        self.blob = blob_service
        self.cosmos = cosmos_service
        self.service_bus = service_bus

    @staticmethod
    def _blob_name_from_url(blob_url: str) -> str:
        path = urlparse(blob_url).path
        parts = path.split("/", 2)
        return parts[2] if len(parts) > 2 else path.lstrip("/")

    async def upload_document(
        self,
        filename: str,
        content: bytes,
        content_type: str,
        uploaded_by: str,
        metadata: DocumentMetadata | None = None,
        skip_duplicate_check: bool = False,
    ) -> DocumentRecord:
        file_hash = BlobStorageService.compute_hash(content)

        if not skip_duplicate_check:
            existing = await self.cosmos.find_by_hash(file_hash)
            if existing:
                raise DuplicateDocumentError(file_hash)

        blob_url, blob_name, _ = await self.blob.upload_document(
            filename, content, content_type
        )

        document = DocumentRecord(
            file_name=filename,
            file_hash=file_hash,
            blob_url=blob_url,
            content_type=content_type,
            file_size_bytes=len(content),
            status=DocumentStatus.PENDING,
            uploaded_by=uploaded_by,
            metadata=metadata or DocumentMetadata(),
        )
        await self.cosmos.save_document(document)

        await self.cosmos.log_audit(
            AuditLog(
                user_id=uploaded_by,
                action="document_upload",
                resource_type="document",
                resource_id=document.document_id,
                details={"file_name": filename, "size_bytes": len(content)},
            )
        )

        if self.service_bus:
            await self.service_bus.enqueue_document(
                {
                    "document_id": document.document_id,
                    "blob_name": blob_name,
                    "filename": filename,
                }
            )

        logger.info("document_ingested", document_id=document.document_id)
        return document

    async def bulk_upload(
        self,
        files: list[tuple[str, bytes, str]],
        uploaded_by: str,
    ) -> tuple[list[DocumentRecord], list[dict[str, str]]]:
        successful = []
        errors = []

        for filename, content, content_type in files:
            try:
                doc = await self.upload_document(
                    filename, content, content_type, uploaded_by
                )
                successful.append(doc)
            except Exception as exc:
                errors.append({"file_name": filename, "error": str(exc)})

        return successful, errors

    async def get_document(self, document_id: str) -> DocumentRecord:
        return await self.cosmos.get_document(document_id)

    async def list_documents(
        self,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
    ) -> tuple[list[DocumentRecord], int]:
        return await self.cosmos.list_documents(page, page_size, status)

    async def delete_document(self, document_id: str, user_id: str) -> None:
        document = await self.cosmos.get_document(document_id)
        blob_name = self._blob_name_from_url(document.blob_url)
        await self.blob.delete_document(blob_name)
        document.status = DocumentStatus.FAILED  # type: ignore[assignment]
        await self.cosmos.save_document(document)
        await self.cosmos.log_audit(
            AuditLog(
                user_id=user_id,
                action="document_delete",
                resource_type="document",
                resource_id=document_id,
            )
        )
