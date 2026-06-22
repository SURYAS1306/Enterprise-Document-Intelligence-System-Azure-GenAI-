"""FastAPI dependency injection."""

from functools import lru_cache

from app.core.config import Settings, get_settings
from app.services.azure.blob_storage import BlobStorageService
from app.services.azure.cosmos_db import CosmosDBService
from app.services.azure.document_intelligence import DocumentIntelligenceService
from app.services.azure.openai_service import AzureOpenAIService
from app.services.azure.search_service import AzureSearchService
from app.services.azure.service_bus import ServiceBusService
from app.services.extraction.engine import InformationExtractionEngine
from app.services.ingestion.service import DocumentIngestionService
from app.services.processing.embedding import EmbeddingPipeline
from app.services.processing.pipeline import DocumentProcessingPipeline
from app.services.rag.engine import RAGEngine
from app.services.summarization.engine import SummarizationEngine


@lru_cache
def get_blob_service() -> BlobStorageService:
    return BlobStorageService(get_settings())


@lru_cache
def get_cosmos_service() -> CosmosDBService:
    return CosmosDBService(get_settings())


@lru_cache
def get_openai_service() -> AzureOpenAIService:
    return AzureOpenAIService(get_settings())


@lru_cache
def get_search_service() -> AzureSearchService:
    return AzureSearchService(get_settings())


@lru_cache
def get_di_service() -> DocumentIntelligenceService:
    return DocumentIntelligenceService(get_settings())


def get_service_bus() -> ServiceBusService | None:
    settings = get_settings()
    if settings.service_bus_connection_string.get_secret_value():
        return ServiceBusService(settings)
    return None


@lru_cache
def get_embedding_pipeline() -> EmbeddingPipeline:
    return EmbeddingPipeline(get_settings(), get_openai_service())


@lru_cache
def get_processing_pipeline() -> DocumentProcessingPipeline:
    settings = get_settings()
    return DocumentProcessingPipeline(
        settings=settings,
        blob_service=get_blob_service(),
        cosmos_service=get_cosmos_service(),
        search_service=get_search_service(),
        openai_service=get_openai_service(),
        di_service=get_di_service() if settings.azure_document_intelligence_endpoint else None,
    )


@lru_cache
def get_ingestion_service() -> DocumentIngestionService:
    return DocumentIngestionService(
        get_settings(),
        get_blob_service(),
        get_cosmos_service(),
        get_service_bus(),
    )


@lru_cache
def get_rag_engine() -> RAGEngine:
    return RAGEngine(
        get_settings(),
        get_openai_service(),
        get_search_service(),
        get_embedding_pipeline(),
        get_cosmos_service(),
    )


@lru_cache
def get_summarization_engine() -> SummarizationEngine:
    return SummarizationEngine(
        get_settings(),
        get_openai_service(),
        get_search_service(),
        get_embedding_pipeline(),
        get_cosmos_service(),
    )


@lru_cache
def get_extraction_engine() -> InformationExtractionEngine:
    return InformationExtractionEngine(
        get_settings(),
        get_openai_service(),
        get_search_service(),
        get_embedding_pipeline(),
        get_cosmos_service(),
    )
