"""Azure Monitor / Application Insights integration."""

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class MonitoringService:
    """Track metrics and telemetry via Azure Monitor."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._enabled = bool(settings.applicationinsights_connection_string)
        if self._enabled:
            logger.info("monitoring_enabled")
        else:
            logger.info("monitoring_disabled", reason="No Application Insights connection string")

    def track_event(self, name: str, properties: dict | None = None) -> None:
        if not self._enabled:
            return
        logger.info("telemetry_event", event=name, **(properties or {}))

    def track_metric(self, name: str, value: float, properties: dict | None = None) -> None:
        if not self._enabled:
            return
        logger.info("telemetry_metric", metric=name, value=value, **(properties or {}))

    def track_dependency(
        self,
        name: str,
        dependency_type: str,
        duration_ms: float,
        success: bool,
    ) -> None:
        if not self._enabled:
            return
        logger.info(
            "telemetry_dependency",
            name=name,
            type=dependency_type,
            duration_ms=duration_ms,
            success=success,
        )
