"""Local text extraction fallback for supported formats."""

from io import BytesIO

from docx import Document as DocxDocument
from pypdf import PdfReader

from app.core.exceptions import ProcessingError
from app.core.logging import get_logger

logger = get_logger(__name__)


class TextExtractor:
    """Extract text from various document formats."""

    @staticmethod
    def extract_from_pdf(content: bytes) -> dict:
        reader = PdfReader(BytesIO(content))
        pages = []
        full_parts = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            pages.append({"page_number": i + 1, "text": text})
            full_parts.append(text)
        return {
            "full_text": "\n\n".join(full_parts),
            "pages": pages,
            "tables": [],
            "metadata": {},
            "page_count": len(reader.pages),
        }

    @staticmethod
    def extract_from_docx(content: bytes) -> dict:
        doc = DocxDocument(BytesIO(content))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        full_text = "\n".join(paragraphs)
        return {
            "full_text": full_text,
            "pages": [{"page_number": 1, "text": full_text}],
            "tables": [],
            "metadata": {},
            "page_count": 1,
        }

    @staticmethod
    def extract_from_txt(content: bytes) -> dict:
        text = content.decode("utf-8", errors="replace")
        return {
            "full_text": text,
            "pages": [{"page_number": 1, "text": text}],
            "tables": [],
            "metadata": {},
            "page_count": 1,
        }

    @staticmethod
    def extract_from_csv(content: bytes) -> dict:
        import csv
        from io import StringIO

        text_content = content.decode("utf-8", errors="replace")
        reader = csv.reader(StringIO(text_content))
        rows = list(reader)
        text = "\n".join(",".join(row) for row in rows)
        columns = rows[0] if rows else []
        return {
            "full_text": text,
            "pages": [{"page_number": 1, "text": text}],
            "tables": [{"row_count": len(rows), "column_count": len(columns), "cells": []}],
            "metadata": {"columns": columns},
            "page_count": 1,
        }

    @staticmethod
    def extract_from_excel(content: bytes) -> dict:
        import pandas as pd

        df = pd.read_excel(BytesIO(content))
        text = df.to_string(index=False)
        return {
            "full_text": text,
            "pages": [{"page_number": 1, "text": text}],
            "tables": [{"row_count": len(df), "column_count": len(df.columns), "cells": []}],
            "metadata": {"columns": list(df.columns)},
            "page_count": 1,
        }

    def extract(self, content: bytes, filename: str) -> dict:
        ext = filename.rsplit(".", 1)[-1].lower()
        extractors = {
            "pdf": self.extract_from_pdf,
            "docx": self.extract_from_docx,
            "txt": self.extract_from_txt,
            "csv": self.extract_from_csv,
            "xlsx": self.extract_from_excel,
            "xls": self.extract_from_excel,
        }
        extractor = extractors.get(ext)
        if not extractor:
            raise ProcessingError(f"No extractor for extension: {ext}")
        try:
            return extractor(content)
        except Exception as exc:
            logger.error("text_extraction_failed", filename=filename, error=str(exc))
            raise ProcessingError(f"Text extraction failed for {filename}: {exc}") from exc
