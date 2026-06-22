"""Document summarization engine."""

from app.core.config import Settings
from app.core.logging import get_logger
from app.models.domain import SummaryCategory, SummaryRecord, SummaryType
from app.services.azure.cosmos_db import CosmosDBService
from app.services.azure.openai_service import AzureOpenAIService
from app.services.azure.search_service import AzureSearchService
from app.services.processing.embedding import EmbeddingPipeline

logger = get_logger(__name__)

SUMMARY_PROMPTS = {
    SummaryCategory.EXECUTIVE: "Provide an executive summary highlighting key findings and strategic implications.",
    SummaryCategory.FINANCIAL: "Summarize the financial performance, key metrics, and trends.",
    SummaryCategory.RISK: "Summarize identified risks, material weaknesses, and risk mitigation strategies.",
    SummaryCategory.COMPLIANCE: "Summarize compliance status, violations, and regulatory requirements.",
}

LENGTH_GUIDANCE = {
    SummaryType.SHORT: "Keep the summary to 2-3 sentences.",
    SummaryType.MEDIUM: "Provide a summary of 1-2 paragraphs.",
    SummaryType.DETAILED: "Provide a comprehensive summary with bullet points covering all major sections.",
}


class SummarizationEngine:
    """Generate document summaries by category and length."""

    def __init__(
        self,
        settings: Settings,
        openai_service: AzureOpenAIService,
        search_service: AzureSearchService,
        embedding_pipeline: EmbeddingPipeline,
        cosmos_service: CosmosDBService,
    ) -> None:
        self.settings = settings
        self.openai = openai_service
        self.search = search_service
        self.embedding = embedding_pipeline
        self.cosmos = cosmos_service

    async def summarize(
        self,
        document_id: str,
        summary_type: SummaryType = SummaryType.MEDIUM,
        category: SummaryCategory = SummaryCategory.EXECUTIVE,
    ) -> SummaryRecord:
        existing = await self.cosmos.get_summary(document_id, category.value, summary_type.value)
        if existing:
            return existing

        query_map = {
            SummaryCategory.EXECUTIVE: "executive overview key findings summary",
            SummaryCategory.FINANCIAL: "revenue profit financial performance metrics",
            SummaryCategory.RISK: "risk factors material weaknesses threats",
            SummaryCategory.COMPLIANCE: "compliance regulatory violations audit findings",
        }

        query_vector = await self.embedding.embed_query(query_map[category])
        results = await self.search.search(
            query=query_map[category],
            query_vector=query_vector,
            top_k=15,
            document_ids=[document_id],
        )

        context = "\n\n".join(r.content for r in results)[:12000]
        prompt = f"""{SUMMARY_PROMPTS[category]}
{LENGTH_GUIDANCE[summary_type]}

Document content:
{context}"""

        messages = [
            {"role": "system", "content": "You are an expert document analyst."},
            {"role": "user", "content": prompt},
        ]
        summary_text, _ = await self.openai.chat_completion(messages, temperature=0.2)

        record = SummaryRecord(
            document_id=document_id,
            summary_type=summary_type,
            category=category,
            content=summary_text,
        )
        await self.cosmos.save_summary(record)
        logger.info("summary_generated", document_id=document_id, category=category.value)
        return record
