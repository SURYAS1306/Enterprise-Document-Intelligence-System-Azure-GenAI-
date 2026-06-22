"""Chat and RAG API routes."""

from fastapi import APIRouter, Depends

from app.core.dependencies import get_rag_engine, get_summarization_engine
from app.models.schemas import ChatQueryRequest, ChatQueryResponse, SummarizeRequest, SummarizeResponse
from app.services.rag.engine import RAGEngine
from app.services.security.auth import Permission, TokenPayload, require_permission
from app.services.summarization.engine import SummarizationEngine

router = APIRouter(prefix="/chat", tags=["Chat & RAG"])


@router.post("/query", response_model=ChatQueryResponse)
async def chat_query(
    request: ChatQueryRequest,
    user: TokenPayload = Depends(require_permission(Permission.QUERY)),
    rag: RAGEngine = Depends(get_rag_engine),
) -> ChatQueryResponse:
    result = await rag.query(
        query=request.query,
        session_id=request.session_id,
        document_ids=request.document_ids,
        search_mode=request.search_mode,
        top_k=request.top_k,
        user_id=user.sub,
    )
    citations = result["citations"] if request.include_citations else []
    return ChatQueryResponse(
        answer=result["answer"],
        session_id=result["session_id"],
        citations=citations,
        confidence_score=result["confidence_score"],
        sources_used=result["sources_used"],
        tokens_used=result.get("tokens_used"),
    )


@router.post("/summarize", response_model=SummarizeResponse)
async def summarize_document(
    request: SummarizeRequest,
    user: TokenPayload = Depends(require_permission(Permission.GENERATE_REPORTS)),
    summarizer: SummarizationEngine = Depends(get_summarization_engine),
) -> SummarizeResponse:
    summary = await summarizer.summarize(
        document_id=request.document_id,
        summary_type=request.summary_type,
        category=request.category,
    )
    return SummarizeResponse(
        document_id=summary.document_id,
        summary_type=summary.summary_type,
        category=summary.category,
        summary=summary.content,
    )
