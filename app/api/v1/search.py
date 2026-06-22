"""Search API routes."""

from fastapi import APIRouter, Depends

from app.core.dependencies import get_embedding_pipeline, get_search_service
from app.models.schemas import SearchRequest, SearchResponse
from app.services.processing.embedding import EmbeddingPipeline
from app.services.security.auth import Permission, TokenPayload, require_permission
from app.services.azure.search_service import AzureSearchService

router = APIRouter(prefix="/search", tags=["Search"])


@router.get("", response_model=SearchResponse)
async def search_documents(
    query: str,
    mode: str = "hybrid",
    top_k: int = 10,
    document_type: str | None = None,
    company_name: str | None = None,
    year: int | None = None,
    user: TokenPayload = Depends(require_permission(Permission.QUERY)),
    search_service: AzureSearchService = Depends(get_search_service),
    embedding_pipeline: EmbeddingPipeline = Depends(get_embedding_pipeline),
) -> SearchResponse:
    from app.models.domain import SearchMode

    search_mode = SearchMode(mode)
    query_vector = await embedding_pipeline.embed_query(query)
    results = await search_service.search(
        query=query,
        query_vector=query_vector,
        mode=search_mode,
        top_k=top_k,
        document_type=document_type,
        company_name=company_name,
        year=year,
    )
    return SearchResponse(
        query=query,
        mode=search_mode,
        results=[r.model_dump() for r in results],
        total=len(results),
    )


@router.post("", response_model=SearchResponse)
async def search_documents_post(
    request: SearchRequest,
    user: TokenPayload = Depends(require_permission(Permission.QUERY)),
    search_service: AzureSearchService = Depends(get_search_service),
    embedding_pipeline: EmbeddingPipeline = Depends(get_embedding_pipeline),
) -> SearchResponse:
    query_vector = await embedding_pipeline.embed_query(request.query)
    results = await search_service.search(
        query=request.query,
        query_vector=query_vector,
        mode=request.mode,
        top_k=request.top_k,
        document_ids=request.document_ids,
        document_type=request.document_type.value if request.document_type else None,
        company_name=request.company_name,
        year=request.year,
    )
    return SearchResponse(
        query=request.query,
        mode=request.mode,
        results=[r.model_dump() for r in results],
        total=len(results),
    )
