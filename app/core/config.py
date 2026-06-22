"""Application configuration with Azure Key Vault support."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "Enterprise Document Intelligence"
    app_version: str = "1.0.0"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])

    # Security
    secret_key: SecretStr = Field(default=SecretStr("change-me-in-production"))
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 60
    azure_ad_tenant_id: str = ""
    azure_ad_client_id: str = ""
    rate_limit: str = "100/minute"

    # Azure OpenAI
    azure_openai_endpoint: str = ""
    azure_openai_api_key: SecretStr = Field(default=SecretStr(""))
    azure_openai_api_version: str = "2024-08-01-preview"
    azure_openai_chat_deployment: str = "gpt-4o"
    azure_openai_embedding_deployment: str = "text-embedding-3-large"
    azure_openai_embedding_dimensions: int = 3072

    # Azure AI Search
    azure_search_endpoint: str = ""
    azure_search_api_key: SecretStr = Field(default=SecretStr(""))
    azure_search_index_name: str = "document-chunks"
    azure_search_semantic_config: str = "default-semantic-config"

    # Azure Document Intelligence
    azure_document_intelligence_endpoint: str = ""
    azure_document_intelligence_key: SecretStr = Field(default=SecretStr(""))

    # Azure Blob Storage
    azure_storage_connection_string: SecretStr = Field(default=SecretStr(""))
    azure_storage_container_name: str = "documents"

    # Cosmos DB
    cosmos_endpoint: str = ""
    cosmos_key: SecretStr = Field(default=SecretStr(""))
    cosmos_database_name: str = "document-intelligence"
    cosmos_documents_container: str = "documents"
    cosmos_metadata_container: str = "metadata"
    cosmos_summaries_container: str = "summaries"
    cosmos_audit_container: str = "audit_logs"
    cosmos_sessions_container: str = "chat_sessions"

    # Azure Service Bus
    service_bus_connection_string: SecretStr = Field(default=SecretStr(""))
    service_bus_queue_name: str = "document-processing"
    service_bus_dlq_name: str = "document-processing-dlq"

    # Azure Key Vault
    azure_key_vault_url: str = ""
    use_key_vault: bool = False

    # Azure Monitor
    applicationinsights_connection_string: str = ""

    # Processing
    chunk_size: int = 1000
    chunk_overlap: int = 200
    chunk_strategy: Literal["recursive", "semantic", "sliding_window"] = "recursive"
    max_upload_size_mb: int = 100
    supported_extensions: list[str] = Field(
        default_factory=lambda: [".pdf", ".docx", ".txt", ".csv", ".xlsx", ".xls"]
    )
    embedding_batch_size: int = 16
    search_top_k: int = 10
    rag_max_context_tokens: int = 8000

    # Redis (session memory)
    redis_url: str = "redis://localhost:6379/0"
    session_ttl_seconds: int = 3600

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
