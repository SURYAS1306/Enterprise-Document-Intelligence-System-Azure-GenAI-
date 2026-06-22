"""Document management API routes."""

from urllib.parse import urlparse

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from app.core.dependencies import (
    get_extraction_engine,
    get_ingestion_service,
    get_processing_pipeline,
)
from app.services.extraction.engine import InformationExtractionEngine
from app.core.exceptions import AppException
from app.models.domain import DocumentMetadata, DocumentType
from app.models.schemas import (
    BulkUploadResponse,
    DocumentListResponse,
    DocumentProcessRequest,
    DocumentProcessResponse,
    DocumentUploadResponse,
    ExtractionRequest,
    ExtractionResponse,
)
from app.services.extraction.engine import InformationExtractionEngine
from app.services.ingestion.service import DocumentIngestionService
from app.services.processing.pipeline import DocumentProcessingPipeline
from app.services.security.auth import Permission, TokenPayload, require_permission

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    document_type: DocumentType = Form(DocumentType.GENERAL),
    company_name: str | None = Form(None),
    year: int | None = Form(None),
    tags: str | None = Form(None),
    user: TokenPayload = Depends(require_permission(Permission.UPLOAD)),
    ingestion: DocumentIngestionService = Depends(get_ingestion_service),
) -> DocumentUploadResponse:
    content = await file.read()
    metadata = DocumentMetadata(
        document_type=document_type,
        company_name=company_name,
        year=year,
        tags=[t.strip() for t in tags.split(",")] if tags else [],
    )
    doc = await ingestion.upload_document(
        filename=file.filename or "unnamed",
        content=content,
        content_type=file.content_type or "application/octet-stream",
        uploaded_by=user.sub,
        metadata=metadata,
    )
    return DocumentUploadResponse(
        document_id=doc.document_id,
        file_name=doc.file_name,
        status=doc.status,
        message="Document uploaded successfully. Processing queued.",
    )


@router.post("/bulk-upload", response_model=BulkUploadResponse)
async def bulk_upload(
    files: list[UploadFile] = File(...),
    user: TokenPayload = Depends(require_permission(Permission.UPLOAD)),
    ingestion: DocumentIngestionService = Depends(get_ingestion_service),
) -> BulkUploadResponse:
    file_data = []
    for f in files:
        content = await f.read()
        file_data.append((f.filename or "unnamed", content, f.content_type or "application/octet-stream"))

    successful, errors = await ingestion.bulk_upload(file_data, user.sub)
    return BulkUploadResponse(
        total=len(files),
        successful=len(successful),
        failed=len(errors),
        documents=[
            DocumentUploadResponse(
                document_id=d.document_id,
                file_name=d.file_name,
                status=d.status,
                message="Uploaded",
            )
            for d in successful
        ],
        errors=errors,
    )


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    page: int = 1,
    page_size: int = 20,
    status_filter: str | None = None,
    user: TokenPayload = Depends(require_permission(Permission.READ)),
    ingestion: DocumentIngestionService = Depends(get_ingestion_service),
) -> DocumentListResponse:
    docs, total = await ingestion.list_documents(page, page_size, status_filter)
    return DocumentListResponse(documents=docs, total=total, page=page, page_size=page_size)


@router.get("/{document_id}")
async def get_document(
    document_id: str,
    user: TokenPayload = Depends(require_permission(Permission.READ)),
    ingestion: DocumentIngestionService = Depends(get_ingestion_service),
):
    return await ingestion.get_document(document_id)


@router.post("/process", response_model=DocumentProcessResponse)
async def process_document(
    request: DocumentProcessRequest,
    user: TokenPayload = Depends(require_permission(Permission.UPLOAD)),
    pipeline: DocumentProcessingPipeline = Depends(get_processing_pipeline),
    ingestion: DocumentIngestionService = Depends(get_ingestion_service),
) -> DocumentProcessResponse:
    doc = await ingestion.get_document(request.document_id)
    blob_name = ingestion._blob_name_from_url(doc.blob_url)
    chunks = await pipeline.process_document(
        document_id=request.document_id,
        blob_name=blob_name,
        filename=doc.file_name,
        chunk_strategy=request.chunk_strategy,
        chunk_size=request.chunk_size,
        chunk_overlap=request.chunk_overlap,
        force_reprocess=request.force_reprocess,
    )
    return DocumentProcessResponse(
        document_id=request.document_id,
        status=doc.status,
        chunks_created=chunks,
        message=f"Processing complete. {chunks} chunks indexed.",
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: str,
    user: TokenPayload = Depends(require_permission(Permission.DELETE)),
    ingestion: DocumentIngestionService = Depends(get_ingestion_service),
):
    await ingestion.delete_document(document_id, user.sub)


@router.post("/extract", response_model=ExtractionResponse)
async def extract_information(
    request: ExtractionRequest,
    user: TokenPayload = Depends(require_permission(Permission.GENERATE_REPORTS)),
    extraction_engine: InformationExtractionEngine = Depends(get_extraction_engine),
) -> ExtractionResponse:
    result = await extraction_engine.extract(request.document_id)
    return ExtractionResponse(
        document_id=request.document_id,
        extraction=result.model_dump(),
    )
