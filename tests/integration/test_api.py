"""Integration tests for API endpoints."""

from unittest.mock import AsyncMock, MagicMock, patch


class TestHealthEndpoint:
    def test_health_check(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "services" in data

    def test_root_endpoint(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert "docs" in response.json()


class TestAuthEndpoint:
    def test_login_success(self, client):
        response = client.post(
            "/api/v1/auth/token",
            json={"username": "admin", "password": "admin123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["role"] == "admin"

    def test_login_failure(self, client):
        response = client.post(
            "/api/v1/auth/token",
            json={"username": "admin", "password": "wrong"},
        )
        assert response.status_code == 401

    def test_analyst_login(self, client):
        response = client.post(
            "/api/v1/auth/token",
            json={"username": "analyst", "password": "analyst123"},
        )
        assert response.status_code == 200
        assert response.json()["role"] == "analyst"


class TestDocumentEndpoints:
    def test_upload_requires_auth(self, client, sample_text_content):
        response = client.post(
            "/api/v1/documents/upload",
            files={"file": ("test.txt", sample_text_content, "text/plain")},
        )
        assert response.status_code == 401

    def test_list_requires_auth(self, client):
        response = client.get("/api/v1/documents")
        assert response.status_code == 401

    @patch("app.api.v1.documents.get_ingestion_service")
    def test_upload_with_auth(self, mock_get_ingestion, client, auth_headers, sample_text_content):
        from app.models.domain import DocumentRecord, DocumentStatus

        mock_ingestion = MagicMock()

        async def async_upload(*args, **kwargs):
            return DocumentRecord(
                document_id="test-doc-id",
                file_name="test.txt",
                file_hash="hash",
                blob_url="https://blob/test.txt",
                content_type="text/plain",
                file_size_bytes=100,
                uploaded_by="admin",
                status=DocumentStatus.PENDING,
            )

        mock_ingestion.upload_document = async_upload
        mock_get_ingestion.return_value = mock_ingestion

        from app.core.dependencies import get_ingestion_service

        client.app.dependency_overrides[get_ingestion_service] = lambda: mock_ingestion
        try:
            response = client.post(
                "/api/v1/documents/upload",
                files={"file": ("test.txt", sample_text_content, "text/plain")},
                headers=auth_headers,
            )
            assert response.status_code == 201
        finally:
            client.app.dependency_overrides.pop(get_ingestion_service, None)

    def test_viewer_cannot_upload(self, client, viewer_token, sample_text_content):
        response = client.post(
            "/api/v1/documents/upload",
            files={"file": ("test.txt", sample_text_content, "text/plain")},
            headers={"Authorization": f"Bearer {viewer_token}"},
        )
        assert response.status_code in (403, 401)


class TestSearchEndpoint:
    def test_search_requires_auth(self, client):
        response = client.get("/api/v1/search", params={"query": "revenue"})
        assert response.status_code == 401


class TestChatEndpoint:
    def test_chat_requires_auth(self, client):
        response = client.post(
            "/api/v1/chat/query",
            json={"query": "What was the revenue?"},
        )
        assert response.status_code == 401

    def test_summarize_requires_auth(self, client):
        response = client.post(
            "/api/v1/chat/summarize",
            json={"document_id": "doc-1"},
        )
        assert response.status_code == 401
