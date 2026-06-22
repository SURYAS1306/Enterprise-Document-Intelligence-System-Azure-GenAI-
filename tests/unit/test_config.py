"""Unit tests for configuration."""

from app.core.config import Settings, get_settings


class TestSettings:
    def test_default_settings(self):
        settings = Settings()
        assert settings.app_name == "Enterprise Document Intelligence"
        assert settings.chunk_size == 1000
        assert settings.chunk_overlap == 200

    def test_is_production(self):
        settings = Settings(environment="production")
        assert settings.is_production is True

    def test_is_not_production(self):
        settings = Settings(environment="development")
        assert settings.is_production is False

    def test_supported_extensions(self):
        settings = Settings()
        assert ".pdf" in settings.supported_extensions
        assert ".docx" in settings.supported_extensions

    def test_settings_singleton(self):
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2

    def test_embedding_dimensions(self):
        settings = Settings()
        assert settings.azure_openai_embedding_dimensions == 3072

    def test_api_prefix(self):
        settings = Settings()
        assert settings.api_prefix == "/api/v1"
