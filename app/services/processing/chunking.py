"""Document chunking engine with multiple strategies."""

from abc import ABC, abstractmethod

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import Settings
from app.core.logging import get_logger
from app.models.domain import ChunkStrategy, DocumentChunk

logger = get_logger(__name__)


class BaseChunker(ABC):
    @abstractmethod
    def chunk(
        self,
        text: str,
        document_id: str,
        metadata: dict | None = None,
    ) -> list[DocumentChunk]:
        pass


class RecursiveChunker(BaseChunker):
    def __init__(self, chunk_size: int, chunk_overlap: int) -> None:
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
            length_function=len,
        )

    def chunk(
        self,
        text: str,
        document_id: str,
        metadata: dict | None = None,
    ) -> list[DocumentChunk]:
        splits = self.splitter.split_text(text)
        return [
            DocumentChunk(
                document_id=document_id,
                content=content,
                chunk_index=i,
                metadata={**(metadata or {}), "strategy": "recursive"},
            )
            for i, content in enumerate(splits)
        ]


class SlidingWindowChunker(BaseChunker):
    def __init__(self, chunk_size: int, chunk_overlap: int) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk(
        self,
        text: str,
        document_id: str,
        metadata: dict | None = None,
    ) -> list[DocumentChunk]:
        chunks = []
        start = 0
        index = 0
        step = self.chunk_size - self.chunk_overlap

        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            content = text[start:end]
            if content.strip():
                chunks.append(
                    DocumentChunk(
                        document_id=document_id,
                        content=content,
                        chunk_index=index,
                        metadata={
                            **(metadata or {}),
                            "strategy": "sliding_window",
                            "start_char": start,
                            "end_char": end,
                        },
                    )
                )
                index += 1
            start += step

        return chunks


class SemanticChunker(BaseChunker):
    """Semantic chunking using paragraph boundaries with size constraints."""

    def __init__(self, chunk_size: int, chunk_overlap: int) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk(
        self,
        text: str,
        document_id: str,
        metadata: dict | None = None,
    ) -> list[DocumentChunk]:
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        chunks: list[DocumentChunk] = []
        current = ""
        index = 0

        for para in paragraphs:
            if len(current) + len(para) + 2 <= self.chunk_size:
                current = f"{current}\n\n{para}".strip() if current else para
            else:
                if current:
                    chunks.append(
                        DocumentChunk(
                            document_id=document_id,
                            content=current,
                            chunk_index=index,
                            metadata={**(metadata or {}), "strategy": "semantic"},
                        )
                    )
                    index += 1
                if len(para) > self.chunk_size:
                    sub_chunker = RecursiveChunker(self.chunk_size, self.chunk_overlap)
                    sub_chunks = sub_chunker.chunk(para, document_id, metadata)
                    for sc in sub_chunks:
                        sc.chunk_index = index
                        sc.metadata["strategy"] = "semantic"
                        chunks.append(sc)
                        index += 1
                    current = ""
                else:
                    current = para

        if current:
            chunks.append(
                DocumentChunk(
                    document_id=document_id,
                    content=current,
                    chunk_index=index,
                    metadata={**(metadata or {}), "strategy": "semantic"},
                )
            )

        return chunks


class ChunkingEngine:
    """Factory for document chunking strategies."""

    STRATEGIES = {
        ChunkStrategy.RECURSIVE: RecursiveChunker,
        ChunkStrategy.SLIDING_WINDOW: SlidingWindowChunker,
        ChunkStrategy.SEMANTIC: SemanticChunker,
    }

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def get_chunker(
        self,
        strategy: ChunkStrategy | None = None,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
    ) -> BaseChunker:
        strategy = strategy or ChunkStrategy(self.settings.chunk_strategy)
        size = chunk_size or self.settings.chunk_size
        overlap = chunk_overlap or self.settings.chunk_overlap
        chunker_cls = self.STRATEGIES[strategy]
        return chunker_cls(size, overlap)

    def chunk_document(
        self,
        text: str,
        document_id: str,
        pages: list[dict] | None = None,
        strategy: ChunkStrategy | None = None,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
        metadata: dict | None = None,
    ) -> list[DocumentChunk]:
        chunker = self.get_chunker(strategy, chunk_size, chunk_overlap)

        if pages:
            all_chunks: list[DocumentChunk] = []
            global_index = 0
            for page in pages:
                page_chunks = chunker.chunk(
                    page["text"],
                    document_id,
                    {**(metadata or {}), "page_number": page["page_number"]},
                )
                for chunk in page_chunks:
                    chunk.chunk_index = global_index
                    chunk.page_number = page["page_number"]
                    global_index += 1
                all_chunks.extend(page_chunks)
            logger.info("document_chunked", document_id=document_id, chunks=len(all_chunks))
            return all_chunks

        chunks = chunker.chunk(text, document_id, metadata)
        logger.info("document_chunked", document_id=document_id, chunks=len(chunks))
        return chunks
