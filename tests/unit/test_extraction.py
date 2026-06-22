"""Unit tests for information extraction engine."""

from app.services.extraction.engine import InformationExtractionEngine


class TestInformationExtraction:
    def setup_method(self):
        self.engine = InformationExtractionEngine(
            settings=None,  # type: ignore
            openai_service=None,  # type: ignore
            search_service=None,  # type: ignore
            embedding_pipeline=None,  # type: ignore
            cosmos_service=None,  # type: ignore
        )

    def test_regex_extract_revenue(self):
        text = "Total Revenue: $500M for fiscal year 2024"
        result = self.engine._regex_extract(text)
        assert "revenue" in result["financial"]
        assert result["financial"]["revenue"] == "500M"

    def test_regex_extract_profit(self):
        text = "Net profit: $120M"
        result = self.engine._regex_extract(text)
        assert result["financial"]["profit"] == "120M"

    def test_regex_extract_assets(self):
        text = "Total assets: $2B"
        result = self.engine._regex_extract(text)
        assert result["financial"]["assets"] == "2B"

    def test_regex_extract_contract_value(self):
        text = "Contract value: $10M effective date 01/15/2024"
        result = self.engine._regex_extract(text)
        assert "contract_value" in result["contract"]

    def test_regex_extract_compliance(self):
        text = "Risk: material weakness in internal controls. SOX compliance required."
        result = self.engine._regex_extract(text)
        assert len(result["compliance"]["risk_indicators"]) >= 1

    def test_regex_extract_year(self):
        text = "Fiscal year 2024 results"
        result = self.engine._regex_extract(text)
        assert result["financial"]["year"] == 2024

    def test_safe_financial(self):
        data = {"revenue": "$500M", "invalid_field": "x", "year": "2024"}
        result = InformationExtractionEngine._safe_financial(data)
        assert result["revenue"] == "$500M"
        assert result["year"] == 2024
        assert "invalid_field" not in result

    def test_safe_contract(self):
        data = {"parties": ["A", "B"], "unknown": "x"}
        result = InformationExtractionEngine._safe_contract(data)
        assert result["parties"] == ["A", "B"]

    def test_safe_compliance(self):
        data = {"violations": "Single violation"}
        result = InformationExtractionEngine._safe_compliance(data)
        assert result["violations"] == ["Single violation"]
