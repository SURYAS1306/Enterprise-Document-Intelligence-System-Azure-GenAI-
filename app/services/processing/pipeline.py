"""Document processing pipeline orchestrator."""

from datetime import UTC, datetime

from app.core.config import Settings
from app.core.exceptions import ProcessingError
from app.core.logging import get_logger
from app.models.domain import ChunkStrategy, DocumentStatus
from app.services.azure.blob_storage import BlobStorageService
from app.services.azure.cosmos_db import CosmosDBService
from app.services.azure.document_intelligence import DocumentIntelligenceService
from app.services.azure.openai_service import AzureOpenAIService
from app.services.azure.search_service import AzureSearchService
from app.services.processing.chunking import ChunkingEngine
from app.services.processing.embedding import EmbeddingPipeline
from app.services.processing.text_extractor import TextExtractor

logger = get_logger(__name__)


class DocumentProcessingPipeline:
    """End-to-end document processing: extract → chunk → embed → index."""

    def __init__(
        self,
        settings: Settings,
        blob_service: BlobStorageService,
        cosmos_service: CosmosDBService,
        search_service: AzureSearchService,
        openai_service: AzureOpenAIService,
        di_service: DocumentIntelligenceService | None = None,
    ) -> None:
        self.settings = settings
        self.blob = blob_service
        self.cosmos = cosmos_service
        self.search = search_service
        self.openai = openai_service
        self.di = di_service
        self.text_extractor = TextExtractor()
        self.chunking_engine = ChunkingEngine(settings)
        self.embedding_pipeline = EmbeddingPipeline(settings, openai_service)

    async def _extract_text(self, content: bytes, filename: str) -> dict:
        if self.di and self.settings.azure_document_intelligence_endpoint:
            try:
                return await self.di.extract_text(content)
            except ProcessingError:
                logger.warning("di_fallback", filename=filename)
        return self.text_extractor.extract(content, filename)

    async def process_document(
        self,
        document_id: str,
        blob_name: str,
        filename: str,
        chunk_strategy: ChunkStrategy | None = None,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
        force_reprocess: bool = False,
    ) -> int:
        document = await self.cosmos.get_document(document_id)

        if document.status == DocumentStatus.COMPLETED and not force_reprocess:
            logger.info("document_already_processed", document_id=document_id)
            return 0

        await self.cosmos.update_document_status(document_id, DocumentStatus.PROCESSING.value)

        try:
            content = await self.blob.download_document(blob_name)
            extraction = await self._extract_text(content, filename)

            document.metadata.page_count = extraction["page_count"]
            await self.cosmos.save_document(document)
            await self.cosmos.save_metadata(
                document_id,
                {
                    "company_name": document.metadata.company_name,
                    "document_type": document.metadata.document_type.value,
                    "year": document.metadata.year,
                    "tags": document.metadata.tags,
                    "extraction_metadata": extraction.get("metadata", {}),
                },
            )

            chunks = self.chunking_engine.chunk_document(
                text=extraction["full_text"],
                document_id=document_id,
                pages=extraction.get("pages"),
                strategy=chunk_strategy,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                metadata={
                    "file_name": filename,
                    "document_type": document.metadata.document_type.value,
                    "company_name": document.metadata.company_name or "",
                    "year": document.metadata.year,
                },
            )

            await self.cosmos.update_document_status(document_id, DocumentStatus.INDEXING.value)

            embedded_chunks = await self.embedding_pipeline.embed_chunks(chunks)

            if force_reprocess:
                await self.search.delete_by_document(document_id)

            search_docs = self.embedding_pipeline.chunks_to_search_documents(
                embedded_chunks,
                filename,
                {
                    "company_name": document.metadata.company_name or "",
                    "document_type": document.metadata.document_type.value,
                    "year": document.metadata.year,
                },
            )
            await self.search.index_chunks(search_docs)

            document.status = DocumentStatus.COMPLETED
            document.processed_at = datetime.now(UTC)
            await self.cosmos.save_document(document)

            logger.info(
                "document_processed",
                document_id=document_id,
                chunks=len(embedded_chunks),
            )
            return len(embedded_chunks)

        except Exception as exc:
            await self.cosmos.update_document_status(
                document_id,
                DocumentStatus.FAILED.value,
                error_message=str(exc),
            )
            logger.error("processing_failed", document_id=document_id, error=str(exc))
            raise ProcessingError(str(exc), document_id=document_id) from exc
