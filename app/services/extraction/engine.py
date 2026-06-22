"""Information extraction engine for financial, contract, and compliance data."""

import json
import re
from typing import Any

from app.core.config import Settings
from app.core.logging import get_logger
from app.models.domain import (
    ExtractedComplianceData,
    ExtractedContractData,
    ExtractedFinancialData,
    ExtractionResult,
)
from app.services.azure.cosmos_db import CosmosDBService
from app.services.azure.openai_service import AzureOpenAIService
from app.services.azure.search_service import AzureSearchService
from app.services.processing.embedding import EmbeddingPipeline

logger = get_logger(__name__)

FINANCIAL_PATTERNS = {
    "revenue": r"(?:revenue|total\s+revenue|net\s+sales)[:\s]*\$?([\d,.]+[BMK]?)",
    "profit": r"(?:net\s+profit|net\s+income|profit)[:\s]*\$?([\d,.]+[BMK]?)",
    "ebitda": r"ebitda[:\s]*\$?([\d,.]+[BMK]?)",
    "assets": r"(?:total\s+assets|assets)[:\s]*\$?([\d,.]+[BMK]?)",
    "liabilities": r"(?:total\s+liabilities|liabilities)[:\s]*\$?([\d,.]+[BMK]?)",
}

CONTRACT_PATTERNS = {
    "contract_value": r"(?:contract\s+value|total\s+amount|payment)[:\s]*\$?([\d,.]+[BMK]?)",
    "effective_date": r"(?:effective\s+date|commencement)[:\s]*([\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\w+\s+\d{1,2},?\s+\d{4})",
    "expiration_date": r"(?:expiration|termination|end\s+date)[:\s]*([\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\w+\s+\d{1,2},?\s+\d{4})",
}

COMPLIANCE_PATTERNS = {
    "violations": r"(?:violation|non-compliance|breach)[:\s]*([^\n.]+)",
    "risk_indicators": r"(?:risk|material\s+weakness|deficiency)[:\s]*([^\n.]+)",
    "regulatory_references": r"(?:SOX|GDPR|HIPAA|SEC|FINRA|ISO\s+\d+|PCI-DSS)[^\n.]*",
}


class InformationExtractionEngine:
    """Extract structured information from documents using regex + LLM."""

    EXTRACTION_PROMPT = """Extract structured information from the following document text.
Return JSON with these keys:
- financial: {revenue, profit, ebitda, assets, liabilities, year, currency}
- contract: {parties[], effective_date, expiration_date, contract_value, key_clauses[]}
- compliance: {violations[], risk_indicators[], regulatory_references[]}
- entities: {companies[], dates[], amounts[]}

Document text:
{text}

Return ONLY valid JSON."""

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

    def _regex_extract(self, text: str) -> dict[str, Any]:
        financial = {}
        for key, pattern in FINANCIAL_PATTERNS.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                financial[key] = match.group(1)

        contract = {}
        for key, pattern in CONTRACT_PATTERNS.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                contract[key] = match.group(1)

        compliance = {"violations": [], "risk_indicators": [], "regulatory_references": []}
        for key, pattern in COMPLIANCE_PATTERNS.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                compliance[key] = matches if isinstance(matches[0], str) else [m[0] for m in matches]

        year_match = re.search(r"(?:fiscal\s+year|year)\s*(\d{4})", text, re.IGNORECASE)
        if year_match:
            financial["year"] = int(year_match.group(1))

        return {"financial": financial, "contract": contract, "compliance": compliance}

    async def _llm_extract(self, text: str) -> dict[str, Any]:
        truncated = text[:15000]
        messages = [
            {"role": "system", "content": "You are a document intelligence extraction engine."},
            {"role": "user", "content": self.EXTRACTION_PROMPT.format(text=truncated)},
        ]
        response, _ = await self.openai.chat_completion(messages, temperature=0.0)
        try:
            start = response.find("{")
            end = response.rfind("}") + 1
            return json.loads(response[start:end])
        except json.JSONDecodeError:
            logger.warning("llm_extraction_parse_failed")
            return {}

    async def extract(self, document_id: str) -> ExtractionResult:
        query_vector = await self.embedding.embed_query(
            "revenue profit assets liabilities contract compliance violations"
        )
        results = await self.search.search(
            query="financial data contract compliance",
            query_vector=query_vector,
            top_k=20,
            document_ids=[document_id],
        )
        combined_text = "\n\n".join(r.content for r in results)

        regex_data = self._regex_extract(combined_text)
        llm_data = await self._llm_extract(combined_text)

        financial_raw = {**regex_data.get("financial", {}), **llm_data.get("financial", {})}
        contract_raw = {**regex_data.get("contract", {}), **llm_data.get("contract", {})}
        compliance_raw = {**regex_data.get("compliance", {}), **llm_data.get("compliance", {})}

        result = ExtractionResult(
            document_id=document_id,
            financial=ExtractedFinancialData(**self._safe_financial(financial_raw)),
            contract=ExtractedContractData(**self._safe_contract(contract_raw)),
            compliance=ExtractedComplianceData(**self._safe_compliance(compliance_raw)),
            entities=llm_data.get("entities", {}),
        )

        await self.cosmos.save_metadata(document_id, {"extraction": result.model_dump(mode="json")})
        logger.info("extraction_complete", document_id=document_id)
        return result

    @staticmethod
    def _safe_financial(data: dict) -> dict:
        allowed = {"revenue", "profit", "ebitda", "assets", "liabilities", "year", "currency"}
        result = {k: v for k, v in data.items() if k in allowed and v is not None}
        if "year" in result:
            try:
                result["year"] = int(result["year"])
            except (ValueError, TypeError):
                del result["year"]
        result["raw_values"] = data
        return result

    @staticmethod
    def _safe_contract(data: dict) -> dict:
        allowed = {"parties", "effective_date", "expiration_date", "contract_value", "key_clauses"}
        return {k: v for k, v in data.items() if k in allowed and v is not None}

    @staticmethod
    def _safe_compliance(data: dict) -> dict:
        allowed = {"violations", "risk_indicators", "regulatory_references"}
        result = {}
        for k in allowed:
            val = data.get(k, [])
            result[k] = val if isinstance(val, list) else [val] if val else []
        return result
