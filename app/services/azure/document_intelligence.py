"""Azure Document Intelligence service for text extraction."""

from io import BytesIO

from azure.ai.formrecognizer import DocumentAnalysisClient
from azure.core.credentials import AzureKeyCredential

from app.core.config import Settings
from app.core.exceptions import ProcessingError
from app.core.logging import get_logger

logger = get_logger(__name__)


class DocumentIntelligenceService:
    """Extract text, tables, and layout from documents using Azure DI."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: DocumentAnalysisClient | None = None

    @property
    def client(self) -> DocumentAnalysisClient:
        if self._client is None:
            endpoint = self.settings.azure_document_intelligence_endpoint
            key = self.settings.azure_document_intelligence_key.get_secret_value()
            if not endpoint or not key:
                raise ProcessingError("Azure Document Intelligence not configured")
            self._client = DocumentAnalysisClient(
                endpoint=endpoint,
                credential=AzureKeyCredential(key),
            )
        return self._client

    async def extract_text(self, content: bytes, content_type: str = "application/pdf") -> dict:
        """Extract text, tables, and metadata from document."""
        try:
            poller = self.client.begin_analyze_document(
                "prebuilt-layout",
                document=BytesIO(content),
            )
            result = poller.result()

            pages_text: list[dict] = []
            full_text_parts: list[str] = []
            tables: list[dict] = []

            for page in result.pages:
                page_content = []
                for line in page.lines or []:
                    page_content.append(line.content)
                page_text = "\n".join(page_content)
                pages_text.append({"page_number": page.page_number, "text": page_text})
                full_text_parts.append(page_text)

            for table in result.tables or []:
                cells = []
                for cell in table.cells:
                    cells.append(
                        {
                            "row": cell.row_index,
                            "col": cell.column_index,
                            "content": cell.content,
                        }
                    )
                tables.append({"row_count": table.row_count, "column_count": table.column_count, "cells": cells})

            metadata = {}
            if result.key_value_pairs:
                for kvp in result.key_value_pairs:
                    if kvp.key and kvp.value:
                        metadata[kvp.key.content] = kvp.value.content

            return {
                "full_text": "\n\n".join(full_text_parts),
                "pages": pages_text,
                "tables": tables,
                "metadata": metadata,
                "page_count": len(result.pages) if result.pages else 0,
            }
        except Exception as exc:
            logger.error("document_intelligence_failed", error=str(exc))
            raise ProcessingError(f"Text extraction failed: {exc}") from exc
