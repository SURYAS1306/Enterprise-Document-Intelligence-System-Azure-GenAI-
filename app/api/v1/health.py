"""Health check API routes."""

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.models.schemas import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    services = {
        "api": "healthy",
        "azure_openai": "configured" if settings.azure_openai_endpoint else "not_configured",
        "azure_search": "configured" if settings.azure_search_endpoint else "not_configured",
        "cosmos_db": "configured" if settings.cosmos_endpoint else "not_configured",
        "blob_storage": "configured"
        if settings.azure_storage_connection_string.get_secret_value()
        else "not_configured",
        "service_bus": "configured"
        if settings.service_bus_connection_string.get_secret_value()
        else "not_configured",
    }
    return HealthResponse(
        status="healthy",
        version=settings.app_version,
        environment=settings.environment,
        services=services,
    )
