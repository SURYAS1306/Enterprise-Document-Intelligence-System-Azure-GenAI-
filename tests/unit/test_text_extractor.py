"""Unit tests for text extraction."""

from app.services.processing.text_extractor import TextExtractor


class TestTextExtractor:
    def setup_method(self):
        self.extractor = TextExtractor()

    def test_extract_txt(self):
        content = b"Hello, this is a test document with revenue $500M."
        result = self.extractor.extract(content, "test.txt")
        assert "Hello" in result["full_text"]
        assert result["page_count"] == 1

    def test_extract_csv(self):
        content = b"name,revenue\nABC Corp,500M\nXYZ Inc,300M"
        result = self.extractor.extract(content, "data.csv")
        assert "ABC Corp" in result["full_text"]
        assert result["metadata"]["columns"] == ["name", "revenue"]

    def test_extract_unsupported_format(self):
        import pytest
        from app.core.exceptions import ProcessingError

        with pytest.raises(ProcessingError):
            self.extractor.extract(b"data", "file.xyz")

    def test_extract_docx(self):
        from docx import Document
        from io import BytesIO

        doc = Document()
        doc.add_paragraph("Revenue was $500M in 2024.")
        buf = BytesIO()
        doc.save(buf)
        result = self.extractor.extract(buf.getvalue(), "report.docx")
        assert "Revenue" in result["full_text"]

    def test_pages_structure(self):
        content = b"Line one\nLine two"
        result = self.extractor.extract(content, "test.txt")
        assert len(result["pages"]) == 1
        assert result["pages"][0]["page_number"] == 1
