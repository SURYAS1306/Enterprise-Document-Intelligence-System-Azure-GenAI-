"""Pydantic domain models."""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class DocumentStatus(str, Enum):
    PENDING = "pending"
    UPLOADING = "uploading"
    PROCESSING = "processing"
    INDEXING = "indexing"
    COMPLETED = "completed"
    FAILED = "failed"


class DocumentType(str, Enum):
    FINANCIAL_REPORT = "financial_report"
    INVOICE = "invoice"
    CONTRACT = "contract"
    AUDIT_REPORT = "audit_report"
    COMPLIANCE = "compliance"
    GENERAL = "general"


class UserRole(str, Enum):
    ADMIN = "admin"
    ANALYST = "analyst"
    VIEWER = "viewer"


class ChunkStrategy(str, Enum):
    RECURSIVE = "recursive"
    SEMANTIC = "semantic"
    SLIDING_WINDOW = "sliding_window"


class SummaryType(str, Enum):
    SHORT = "short"
    MEDIUM = "medium"
    DETAILED = "detailed"


class SummaryCategory(str, Enum):
    EXECUTIVE = "executive"
    FINANCIAL = "financial"
    RISK = "risk"
    COMPLIANCE = "compliance"


class SearchMode(str, Enum):
    VECTOR = "vector"
    KEYWORD = "keyword"
    HYBRID = "hybrid"
    SEMANTIC = "semantic"


class DocumentMetadata(BaseModel):
    company_name: str | None = None
    document_type: DocumentType = DocumentType.GENERAL
    year: int | None = None
    tags: list[str] = Field(default_factory=list)
    language: str = "en"
    page_count: int | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class DocumentRecord(BaseModel):
    document_id: str = Field(default_factory=lambda: str(uuid4()))
    file_name: str
    file_hash: str
    blob_url: str
    content_type: str
    file_size_bytes: int
    status: DocumentStatus = DocumentStatus.PENDING
    version: int = 1
    uploaded_by: str
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    processed_at: datetime | None = None
    error_message: str | None = None
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)


class DocumentChunk(BaseModel):
    chunk_id: str = Field(default_factory=lambda: str(uuid4()))
    document_id: str
    content: str
    page_number: int | None = None
    chunk_index: int
    metadata: dict[str, Any] = Field(default_factory=dict)
    embedding: list[float] | None = None


class SearchResult(BaseModel):
    chunk_id: str
    document_id: str
    content: str
    score: float
    page_number: int | None = None
    file_name: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    document_id: str
    file_name: str
    page_number: int | None = None
    chunk_id: str
    excerpt: str
    relevance_score: float


class ExtractedFinancialData(BaseModel):
    revenue: str | None = None
    profit: str | None = None
    ebitda: str | None = None
    assets: str | None = None
    liabilities: str | None = None
    year: int | None = None
    currency: str | None = None
    raw_values: dict[str, Any] = Field(default_factory=dict)


class ExtractedContractData(BaseModel):
    parties: list[str] = Field(default_factory=list)
    effective_date: str | None = None
    expiration_date: str | None = None
    contract_value: str | None = None
    key_clauses: list[str] = Field(default_factory=list)


class ExtractedComplianceData(BaseModel):
    violations: list[str] = Field(default_factory=list)
    risk_indicators: list[str] = Field(default_factory=list)
    regulatory_references: list[str] = Field(default_factory=list)


class ExtractionResult(BaseModel):
    document_id: str
    financial: ExtractedFinancialData = Field(default_factory=ExtractedFinancialData)
    contract: ExtractedContractData = Field(default_factory=ExtractedContractData)
    compliance: ExtractedComplianceData = Field(default_factory=ExtractedComplianceData)
    entities: dict[str, list[str]] = Field(default_factory=dict)


class SummaryRecord(BaseModel):
    document_id: str
    summary_type: SummaryType
    category: SummaryCategory
    content: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class AuditLog(BaseModel):
    log_id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    action: str
    resource_type: str
    resource_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ChatMessage(BaseModel):
    role: str
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ChatSession(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    document_ids: list[str] = Field(default_factory=list)
    messages: list[ChatMessage] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
