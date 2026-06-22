"""Shared test fixtures and mocks."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import app
from app.services.security.auth import AuthService


@pytest.fixture
def settings() -> Settings:
    return Settings(
        environment="development",
        secret_key="test-secret-key-for-jwt-signing-min-32-chars",
        azure_openai_endpoint="https://test.openai.azure.com",
        azure_openai_api_key="test-key",
        azure_search_endpoint="https://test.search.windows.net",
        azure_search_api_key="test-search-key",
        cosmos_endpoint="https://test.documents.azure.com:443/",
        cosmos_key="test-cosmos-key",
        azure_storage_connection_string=(
            "DefaultEndpointsProtocol=https;AccountName=test;AccountKey=dGVzdA==;EndpointSuffix=core.windows.net"
        ),
    )


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def auth_service() -> AuthService:
    return AuthService(get_settings())


@pytest.fixture
def admin_token() -> str:
    from app.services.security.auth import AuthService, _USERS
    from app.core.config import get_settings

    token, _ = AuthService(get_settings()).create_access_token(_USERS["admin"])
    return token


@pytest.fixture
def analyst_token() -> str:
    from app.services.security.auth import AuthService, _USERS
    from app.core.config import get_settings

    token, _ = AuthService(get_settings()).create_access_token(_USERS["analyst"])
    return token


@pytest.fixture
def viewer_token() -> str:
    from app.services.security.auth import AuthService, _USERS
    from app.core.config import get_settings

    token, _ = AuthService(get_settings()).create_access_token(_USERS["viewer"])
    return token


@pytest.fixture
def auth_headers(admin_token: str) -> dict:
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
def sample_pdf_content() -> bytes:
    return b"%PDF-1.4 sample content for testing revenue $500M profit $120M"


@pytest.fixture
def sample_text_content() -> bytes:
    return b"Company ABC reported revenue of $500M and net profit of $120M for fiscal year 2024."
