"""RAG (Retrieval-Augmented Generation) pipeline."""

from uuid import uuid4

from app.core.config import Settings
from app.core.logging import get_logger
from app.models.domain import Citation, SearchMode
from app.services.azure.cosmos_db import CosmosDBService
from app.services.azure.openai_service import AzureOpenAIService
from app.services.azure.search_service import AzureSearchService
from app.services.processing.embedding import EmbeddingPipeline

logger = get_logger(__name__)

RAG_SYSTEM_PROMPT = """You are an enterprise document intelligence assistant.
Answer questions based ONLY on the provided context from enterprise documents.
Rules:
1. If the answer is not in the context, say "I don't have enough information in the provided documents."
2. Always cite specific data points from the context.
3. For financial figures, include the exact values mentioned.
4. Be precise and professional.
5. Do not hallucinate or invent information."""

RAG_USER_TEMPLATE = """Context from relevant document sections:
{context}

Conversation history:
{history}

User question: {query}

Provide a comprehensive answer based on the context above."""


class RAGEngine:
    """Retrieval-Augmented Generation with citations and confidence scoring."""

    def __init__(
        self,
        settings: Settings,
        openai_service: AzureOpenAIService,
        search_service: AzureSearchService,
        embedding_pipeline: EmbeddingPipeline,
        cosmos_service: CosmosDBService,
    ) -> None:
        self.settings = settings
        self.openai = openai_service
        self.search = search_service
        self.embedding = embedding_pipeline
        self.cosmos = cosmos_service

    def _build_context(self, results: list) -> tuple[str, list[Citation]]:
        context_parts = []
        citations = []

        for i, result in enumerate(results):
            context_parts.append(
                f"[Source {i + 1}] (Document: {result.file_name}, "
                f"Page: {result.page_number or 'N/A'})\n{result.content}"
            )
            citations.append(
                Citation(
                    document_id=result.document_id,
                    file_name=result.file_name or "unknown",
                    page_number=result.page_number,
                    chunk_id=result.chunk_id,
                    excerpt=result.content[:300],
                    relevance_score=result.score,
                )
            )

        return "\n\n---\n\n".join(context_parts), citations

    def _compute_confidence(self, results: list, answer: str) -> float:
        if not results:
            return 0.0
        avg_score = sum(r.score for r in results) / len(results)
        has_info = "don't have enough information" not in answer.lower()
        base = min(avg_score / 10.0, 1.0) if avg_score > 0 else 0.5
        return round(base * (1.0 if has_info else 0.3), 2)

    async def query(
        self,
        query: str,
        session_id: str | None = None,
        document_ids: list[str] | None = None,
        search_mode: SearchMode = SearchMode.HYBRID,
        top_k: int = 10,
        user_id: str = "anonymous",
    ) -> dict:
        session_id = session_id or str(uuid4())
        session = await self.cosmos.get_chat_session(session_id) or {
            "id": session_id,
            "session_id": session_id,
            "user_id": user_id,
            "document_ids": document_ids or [],
            "messages": [],
        }

        query_vector = await self.embedding.embed_query(query)
        results = await self.search.search(
            query=query,
            query_vector=query_vector,
            mode=search_mode,
            top_k=top_k,
            document_ids=document_ids or session.get("document_ids"),
        )

        context, citations = self._build_context(results)
        history = "\n".join(
            f"{m['role']}: {m['content']}"
            for m in session.get("messages", [])[-6:]
        )

        messages = [
            {"role": "system", "content": RAG_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": RAG_USER_TEMPLATE.format(
                    context=context or "No relevant context found.",
                    history=history or "No prior conversation.",
                    query=query,
                ),
            },
        ]

        answer, tokens = await self.openai.chat_completion(messages, temperature=0.1)
        confidence = self._compute_confidence(results, answer)

        session["messages"].append({"role": "user", "content": query})
        session["messages"].append({"role": "assistant", "content": answer})
        if document_ids:
            session["document_ids"] = document_ids
        await self.cosmos.save_chat_session(session)

        logger.info(
            "rag_query_complete",
            session_id=session_id,
            sources=len(results),
            confidence=confidence,
        )

        return {
            "answer": answer,
            "session_id": session_id,
            "citations": [c.model_dump() for c in citations],
            "confidence_score": confidence,
            "sources_used": len(results),
            "tokens_used": tokens,
        }
