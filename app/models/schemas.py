"""API request and response schemas."""

from typing import Any

from pydantic import BaseModel, Field

from app.models.domain import (
    ChunkStrategy,
    DocumentRecord,
    DocumentStatus,
    DocumentType,
    SearchMode,
    SummaryCategory,
    SummaryType,
    UserRole,
)


# --- Auth ---


class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: UserRole


class UserCreate(BaseModel):
    username: str
    password: str
    email: str
    role: UserRole = UserRole.VIEWER


# --- Documents ---


class DocumentUploadResponse(BaseModel):
    document_id: str
    file_name: str
    status: DocumentStatus
    message: str


class BulkUploadResponse(BaseModel):
    total: int
    successful: int
    failed: int
    documents: list[DocumentUploadResponse]
    errors: list[dict[str, str]] = Field(default_factory=list)


class DocumentListResponse(BaseModel):
    documents: list[DocumentRecord]
    total: int
    page: int
    page_size: int


class DocumentProcessRequest(BaseModel):
    document_id: str
    chunk_strategy: ChunkStrategy | None = None
    chunk_size: int | None = None
    chunk_overlap: int | None = None
    force_reprocess: bool = False


class DocumentProcessResponse(BaseModel):
    document_id: str
    status: DocumentStatus
    chunks_created: int
    message: str


# --- Search ---


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    mode: SearchMode = SearchMode.HYBRID
    top_k: int = Field(default=10, ge=1, le=50)
    document_ids: list[str] | None = None
    document_type: DocumentType | None = None
    company_name: str | None = None
    year: int | None = None


class SearchResponse(BaseModel):
    query: str
    mode: SearchMode
    results: list[dict[str, Any]]
    total: int


# --- Chat / RAG ---


class ChatQueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    session_id: str | None = None
    document_ids: list[str] | None = None
    search_mode: SearchMode = SearchMode.HYBRID
    top_k: int = Field(default=10, ge=1, le=20)
    include_citations: bool = True


class ChatQueryResponse(BaseModel):
    answer: str
    session_id: str
    citations: list[dict[str, Any]] = Field(default_factory=list)
    confidence_score: float
    sources_used: int
    tokens_used: int | None = None


class SummarizeRequest(BaseModel):
    document_id: str
    summary_type: SummaryType = SummaryType.MEDIUM
    category: SummaryCategory = SummaryCategory.EXECUTIVE


class SummarizeResponse(BaseModel):
    document_id: str
    summary_type: SummaryType
    category: SummaryCategory
    summary: str


class ExtractionRequest(BaseModel):
    document_id: str
    extraction_types: list[str] = Field(
        default_factory=lambda: ["financial", "contract", "compliance"]
    )


class ExtractionResponse(BaseModel):
    document_id: str
    extraction: dict[str, Any]


# --- Health ---


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str
    services: dict[str, str]
