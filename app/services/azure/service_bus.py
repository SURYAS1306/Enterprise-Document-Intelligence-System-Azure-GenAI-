"""Azure Service Bus integration for async document processing."""

import json
from typing import Any

from azure.servicebus import ServiceBusClient, ServiceBusMessage
from azure.servicebus.exceptions import ServiceBusError

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class ServiceBusService:
    """Queue-based async processing via Azure Service Bus."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: ServiceBusClient | None = None

    @property
    def client(self) -> ServiceBusClient:
        if self._client is None:
            conn_str = self.settings.service_bus_connection_string.get_secret_value()
            if not conn_str:
                raise RuntimeError("Service Bus connection string not configured")
            self._client = ServiceBusClient.from_connection_string(conn_str)
        return self._client

    async def enqueue_document(self, message: dict[str, Any]) -> None:
        """Send document processing job to queue."""
        try:
            with self.client.get_queue_sender(self.settings.service_bus_queue_name) as sender:
                sb_message = ServiceBusMessage(
                    body=json.dumps(message),
                    content_type="application/json",
                    subject="document-processing",
                )
                sender.send_messages(sb_message)
            logger.info("document_enqueued", document_id=message.get("document_id"))
        except ServiceBusError as exc:
            logger.error("enqueue_failed", error=str(exc))
            raise

    async def enqueue_to_dlq(self, message: dict[str, Any], error: str) -> None:
        """Send failed message to dead letter queue."""
        message["error"] = error
        try:
            with self.client.get_queue_sender(self.settings.service_bus_dlq_name) as sender:
                sb_message = ServiceBusMessage(
                    body=json.dumps(message),
                    content_type="application/json",
                    subject="document-processing-dlq",
                )
                sender.send_messages(sb_message)
            logger.warning("message_sent_to_dlq", document_id=message.get("document_id"))
        except ServiceBusError as exc:
            logger.error("dlq_enqueue_failed", error=str(exc))

    def receive_messages(self, max_messages: int = 10):
        """Receive messages from processing queue (for worker)."""
        receiver = self.client.get_queue_receiver(
            self.settings.service_bus_queue_name,
            max_wait_time=30,
        )
        return receiver.receive_messages(max_message_count=max_messages, max_wait_time=30)
