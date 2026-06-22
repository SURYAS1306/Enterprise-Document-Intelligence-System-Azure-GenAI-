"""Embedding generation pipeline."""

from app.core.config import Settings
from app.core.logging import get_logger
from app.models.domain import DocumentChunk
from app.services.azure.openai_service import AzureOpenAIService

logger = get_logger(__name__)


class EmbeddingPipeline:
    """Generate and attach embeddings to document chunks."""

    def __init__(self, settings: Settings, openai_service: AzureOpenAIService) -> None:
        self.settings = settings
        self.openai = openai_service

    async def embed_chunks(self, chunks: list[DocumentChunk]) -> list[DocumentChunk]:
        if not chunks:
            return []

        batch_size = self.settings.embedding_batch_size
        embedded_chunks: list[DocumentChunk] = []

        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            texts = [c.content for c in batch]
            embeddings = await self.openai.generate_embeddings_batch(texts)

            for chunk, embedding in zip(batch, embeddings, strict=True):
                chunk.embedding = embedding
                embedded_chunks.append(chunk)

        logger.info("embeddings_generated", count=len(embedded_chunks))
        return embedded_chunks

    async def embed_query(self, query: str) -> list[float]:
        return await self.openai.generate_embedding(query)

    def chunks_to_search_documents(
        self,
        chunks: list[DocumentChunk],
        file_name: str,
        metadata: dict | None = None,
    ) -> list[dict]:
        docs = []
        meta = metadata or {}
        for chunk in chunks:
            if chunk.embedding is None:
                continue
            docs.append(
                {
                    "chunk_id": chunk.chunk_id,
                    "document_id": chunk.document_id,
                    "content": chunk.content,
                    "file_name": file_name,
                    "page_number": chunk.page_number,
                    "chunk_index": chunk.chunk_index,
                    "company_name": meta.get("company_name", ""),
                    "document_type": meta.get("document_type", "general"),
                    "year": meta.get("year"),
                    "content_vector": chunk.embedding,
                }
            )
        return docs
