"""Unit tests for chunking engine."""

from app.core.config import Settings
from app.models.domain import ChunkStrategy
from app.services.processing.chunking import (
    ChunkingEngine,
    RecursiveChunker,
    SemanticChunker,
    SlidingWindowChunker,
)


class TestRecursiveChunker:
    def test_basic_chunking(self):
        chunker = RecursiveChunker(chunk_size=100, chunk_overlap=20)
        text = "A" * 250
        chunks = chunker.chunk(text, "doc-1")
        assert len(chunks) >= 2
        assert all(c.document_id == "doc-1" for c in chunks)

    def test_empty_text(self):
        chunker = RecursiveChunker(100, 20)
        chunks = chunker.chunk("", "doc-1")
        assert len(chunks) == 0

    def test_metadata_preserved(self):
        chunker = RecursiveChunker(100, 20)
        chunks = chunker.chunk("Hello world " * 20, "doc-1", {"source": "test"})
        assert chunks[0].metadata.get("source") == "test"


class TestSlidingWindowChunker:
    def test_sliding_window(self):
        chunker = SlidingWindowChunker(chunk_size=50, chunk_overlap=10)
        text = "X" * 120
        chunks = chunker.chunk(text, "doc-2")
        assert len(chunks) >= 2
        assert chunks[0].metadata["strategy"] == "sliding_window"

    def test_single_chunk_small_text(self):
        chunker = SlidingWindowChunker(100, 20)
        chunks = chunker.chunk("Short text", "doc-2")
        assert len(chunks) == 1


class TestSemanticChunker:
    def test_paragraph_chunking(self):
        chunker = SemanticChunker(500, 50)
        text = "Paragraph one.\n\nParagraph two.\n\nParagraph three."
        chunks = chunker.chunk(text, "doc-3")
        assert len(chunks) >= 1
        assert chunks[0].metadata["strategy"] == "semantic"

    def test_large_paragraph_splits(self):
        chunker = SemanticChunker(50, 10)
        text = "Word " * 100
        chunks = chunker.chunk(text, "doc-3")
        assert len(chunks) >= 2


class TestChunkingEngine:
    def test_default_strategy(self):
        engine = ChunkingEngine(Settings())
        chunker = engine.get_chunker()
        assert isinstance(chunker, RecursiveChunker)

    def test_semantic_strategy(self):
        engine = ChunkingEngine(Settings())
        chunker = engine.get_chunker(ChunkStrategy.SEMANTIC)
        assert isinstance(chunker, SemanticChunker)

    def test_sliding_window_strategy(self):
        engine = ChunkingEngine(Settings())
        chunker = engine.get_chunker(ChunkStrategy.SLIDING_WINDOW)
        assert isinstance(chunker, SlidingWindowChunker)

    def test_chunk_with_pages(self):
        engine = ChunkingEngine(Settings(chunk_size=100, chunk_overlap=20))
        pages = [
            {"page_number": 1, "text": "Page one content " * 10},
            {"page_number": 2, "text": "Page two content " * 10},
        ]
        chunks = engine.chunk_document("", "doc-4", pages=pages)
        assert len(chunks) >= 2
        assert any(c.page_number == 1 for c in chunks)
        assert any(c.page_number == 2 for c in chunks)

    def test_chunk_indices_sequential(self):
        engine = ChunkingEngine(Settings(chunk_size=50, chunk_overlap=10))
        chunks = engine.chunk_document("Word " * 50, "doc-5")
        indices = [c.chunk_index for c in chunks]
        assert indices == list(range(len(chunks)))
