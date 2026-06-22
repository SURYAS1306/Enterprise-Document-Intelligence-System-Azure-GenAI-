"""Azure AI Search integration for vector, semantic, and hybrid search."""

from typing import Any

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SemanticConfiguration,
    SemanticField,
    SemanticPrioritizedFields,
    SemanticSearch,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)

from app.core.config import Settings
from app.core.exceptions import SearchError
from app.core.logging import get_logger
from app.models.domain import SearchMode, SearchResult

logger = get_logger(__name__)


class AzureSearchService:
    """Azure AI Search for indexing and retrieval."""

    INDEX_FIELDS = [
        SimpleField(name="chunk_id", type=SearchFieldDataType.String, key=True),
        SimpleField(name="document_id", type=SearchFieldDataType.String, filterable=True),
        SearchableField(name="content", type=SearchFieldDataType.String),
        SearchableField(name="file_name", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="page_number", type=SearchFieldDataType.Int32, filterable=True),
        SimpleField(name="chunk_index", type=SearchFieldDataType.Int32),
        SearchableField(name="company_name", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="document_type", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="year", type=SearchFieldDataType.Int32, filterable=True),
        SearchField(
            name="content_vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=3072,
            vector_search_profile_name="default-vector-profile",
        ),
    ]

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._index_client: SearchIndexClient | None = None
        self._search_client: SearchClient | None = None

    def _get_credential(self) -> AzureKeyCredential:
        key = self.settings.azure_search_api_key.get_secret_value()
        if not key:
            raise SearchError("Azure Search API key not configured")
        return AzureKeyCredential(key)

    @property
    def index_client(self) -> SearchIndexClient:
        if self._index_client is None:
            endpoint = self.settings.azure_search_endpoint
            if not endpoint:
                raise SearchError("Azure Search endpoint not configured")
            self._index_client = SearchIndexClient(endpoint, self._get_credential())
        return self._index_client

    @property
    def search_client(self) -> SearchClient:
        if self._search_client is None:
            self._search_client = SearchClient(
                endpoint=self.settings.azure_search_endpoint,
                index_name=self.settings.azure_search_index_name,
                credential=self._get_credential(),
            )
        return self._search_client

    async def ensure_index_exists(self) -> None:
        """Create search index if it doesn't exist."""
        index_name = self.settings.azure_search_index_name
        try:
            self.index_client.get_index(index_name)
            return
        except Exception:
            pass

        vector_search = VectorSearch(
            algorithms=[HnswAlgorithmConfiguration(name="default-hnsw")],
            profiles=[
                VectorSearchProfile(
                    name="default-vector-profile",
                    algorithm_configuration_name="default-hnsw",
                )
            ],
        )
        semantic_search = SemanticSearch(
            configurations=[
                SemanticConfiguration(
                    name=self.settings.azure_search_semantic_config,
                    prioritized_fields=SemanticPrioritizedFields(
                        content_fields=[SemanticField(field_name="content")],
                        title_fields=[SemanticField(field_name="file_name")],
                    ),
                )
            ]
        )
        index = SearchIndex(
            name=index_name,
            fields=self.INDEX_FIELDS,
            vector_search=vector_search,
            semantic_search=semantic_search,
        )
        self.index_client.create_or_update_index(index)
        logger.info("search_index_created", index=index_name)

    async def index_chunks(self, chunks: list[dict[str, Any]]) -> int:
        if not chunks:
            return 0
        await self.ensure_index_exists()
        result = self.search_client.upload_documents(documents=chunks)
        succeeded = sum(1 for r in result if r.succeeded)
        logger.info("chunks_indexed", total=len(chunks), succeeded=succeeded)
        return succeeded

    async def delete_by_document(self, document_id: str) -> None:
        results = self.search_client.search(
            search_text="*",
            filter=f"document_id eq '{document_id}'",
            select=["chunk_id"],
        )
        docs = [{"chunk_id": r["chunk_id"]} for r in results]
        if docs:
            self.search_client.delete_documents(documents=docs)

    def _build_filter(
        self,
        document_ids: list[str] | None = None,
        document_type: str | None = None,
        company_name: str | None = None,
        year: int | None = None,
    ) -> str | None:
        filters = []
        if document_ids:
            ids_filter = " or ".join(f"document_id eq '{d}'" for d in document_ids)
            filters.append(f"({ids_filter})")
        if document_type:
            filters.append(f"document_type eq '{document_type}'")
        if company_name:
            filters.append(f"company_name eq '{company_name}'")
        if year:
            filters.append(f"year eq {year}")
        return " and ".join(filters) if filters else None

    async def search(
        self,
        query: str,
        query_vector: list[float] | None = None,
        mode: SearchMode = SearchMode.HYBRID,
        top_k: int = 10,
        document_ids: list[str] | None = None,
        document_type: str | None = None,
        company_name: str | None = None,
        year: int | None = None,
    ) -> list[SearchResult]:
        try:
            odata_filter = self._build_filter(document_ids, document_type, company_name, year)
            search_kwargs: dict[str, Any] = {
                "search_text": query if mode != SearchMode.VECTOR else None,
                "top": top_k,
                "filter": odata_filter,
                "select": [
                    "chunk_id",
                    "document_id",
                    "content",
                    "file_name",
                    "page_number",
                    "company_name",
                    "document_type",
                    "year",
                ],
            }

            if mode in (SearchMode.VECTOR, SearchMode.HYBRID) and query_vector:
                search_kwargs["vector_queries"] = [
                    {
                        "kind": "vector",
                        "vector": query_vector,
                        "fields": "content_vector",
                        "k": top_k,
                    }
                ]

            if mode in (SearchMode.SEMANTIC, SearchMode.HYBRID):
                search_kwargs["query_type"] = "semantic"
                search_kwargs["semantic_configuration_name"] = (
                    self.settings.azure_search_semantic_config
                )

            results = self.search_client.search(**search_kwargs)
            search_results = []
            for r in results:
                search_results.append(
                    SearchResult(
                        chunk_id=r["chunk_id"],
                        document_id=r["document_id"],
                        content=r["content"],
                        score=r.get("@search.score", 0.0),
                        page_number=r.get("page_number"),
                        file_name=r.get("file_name"),
                        metadata={
                            "company_name": r.get("company_name"),
                            "document_type": r.get("document_type"),
                            "year": r.get("year"),
                        },
                    )
                )
            return search_results
        except Exception as exc:
            logger.error("search_failed", error=str(exc))
            raise SearchError(f"Search failed: {exc}") from exc
