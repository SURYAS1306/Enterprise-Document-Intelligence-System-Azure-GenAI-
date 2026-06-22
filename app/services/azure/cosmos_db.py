"""Azure Cosmos DB service for document metadata and audit logs."""

from typing import Any

from azure.cosmos import CosmosClient, PartitionKey
from azure.cosmos.exceptions import CosmosResourceNotFoundError

from app.core.config import Settings
from app.core.exceptions import DocumentNotFoundError
from app.core.logging import get_logger
from app.models.domain import AuditLog, DocumentRecord, SummaryRecord

logger = get_logger(__name__)


class CosmosDBService:
    """Cosmos DB operations for documents, metadata, summaries, and audit logs."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: CosmosClient | None = None
        self._database = None
        self._containers: dict[str, Any] = {}

    @property
    def client(self) -> CosmosClient:
        if self._client is None:
            endpoint = self.settings.cosmos_endpoint
            key = self.settings.cosmos_key.get_secret_value()
            if not endpoint or not key:
                raise RuntimeError("Cosmos DB not configured")
            self._client = CosmosClient(endpoint, key)
        return self._client

    def _get_container(self, container_name: str):
        if container_name not in self._containers:
            if self._database is None:
                self._database = self.client.create_database_if_not_exists(
                    id=self.settings.cosmos_database_name
                )
            self._containers[container_name] = self._database.create_container_if_not_exists(
                id=container_name,
                partition_key=PartitionKey(path="/document_id"),
                offer_throughput=400,
            )
        return self._containers[container_name]

    async def save_document(self, document: DocumentRecord) -> DocumentRecord:
        container = self._get_container(self.settings.cosmos_documents_container)
        data = document.model_dump(mode="json")
        data["id"] = document.document_id
        container.upsert_item(data)
        logger.info("document_saved", document_id=document.document_id)
        return document

    async def get_document(self, document_id: str) -> DocumentRecord:
        container = self._get_container(self.settings.cosmos_documents_container)
        try:
            item = container.read_item(item=document_id, partition_key=document_id)
            return DocumentRecord.model_validate(item)
        except CosmosResourceNotFoundError as exc:
            raise DocumentNotFoundError(document_id) from exc

    async def list_documents(
        self,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
    ) -> tuple[list[DocumentRecord], int]:
        container = self._get_container(self.settings.cosmos_documents_container)
        query = "SELECT * FROM c"
        params: list[dict[str, Any]] = []
        if status:
            query += " WHERE c.status = @status"
            params.append({"name": "@status", "value": status})

        items = list(
            container.query_items(
                query=query,
                parameters=params,
                enable_cross_partition_query=True,
            )
        )
        total = len(items)
        start = (page - 1) * page_size
        page_items = items[start : start + page_size]
        return [DocumentRecord.model_validate(i) for i in page_items], total

    async def find_by_hash(self, file_hash: str) -> DocumentRecord | None:
        container = self._get_container(self.settings.cosmos_documents_container)
        query = "SELECT * FROM c WHERE c.file_hash = @hash"
        items = list(
            container.query_items(
                query=query,
                parameters=[{"name": "@hash", "value": file_hash}],
                enable_cross_partition_query=True,
            )
        )
        if not items:
            return None
        return DocumentRecord.model_validate(items[0])

    async def update_document_status(
        self,
        document_id: str,
        status: str,
        error_message: str | None = None,
    ) -> None:
        doc = await self.get_document(document_id)
        doc.status = status  # type: ignore[assignment]
        if error_message:
            doc.error_message = error_message
        await self.save_document(doc)

    async def save_metadata(self, document_id: str, metadata: dict[str, Any]) -> None:
        container = self._get_container(self.settings.cosmos_metadata_container)
        item = {"id": document_id, "document_id": document_id, **metadata}
        container.upsert_item(item)

    async def save_summary(self, summary: SummaryRecord) -> None:
        container = self._get_container(self.settings.cosmos_summaries_container)
        data = summary.model_dump(mode="json")
        data["id"] = f"{summary.document_id}_{summary.category.value}_{summary.summary_type.value}"
        container.upsert_item(data)

    async def get_summary(
        self,
        document_id: str,
        category: str,
        summary_type: str,
    ) -> SummaryRecord | None:
        container = self._get_container(self.settings.cosmos_summaries_container)
        item_id = f"{document_id}_{category}_{summary_type}"
        try:
            item = container.read_item(item=item_id, partition_key=document_id)
            return SummaryRecord.model_validate(item)
        except CosmosResourceNotFoundError:
            return None

    async def log_audit(self, audit: AuditLog) -> None:
        container = self._get_container(self.settings.cosmos_audit_container)
        data = audit.model_dump(mode="json")
        data["id"] = audit.log_id
        data["document_id"] = audit.resource_id or audit.log_id
        container.upsert_item(data)

    async def save_chat_session(self, session: dict[str, Any]) -> None:
        container = self._get_container(self.settings.cosmos_sessions_container)
        session["document_id"] = session["session_id"]
        container.upsert_item(session)

    async def get_chat_session(self, session_id: str) -> dict[str, Any] | None:
        container = self._get_container(self.settings.cosmos_sessions_container)
        try:
            return container.read_item(item=session_id, partition_key=session_id)
        except CosmosResourceNotFoundError:
            return None
