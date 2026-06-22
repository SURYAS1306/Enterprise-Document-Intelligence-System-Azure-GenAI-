"""Azure Service Bus document processing worker."""

import asyncio
import json
import sys

from app.core.config import get_settings
from app.core.dependencies import get_ingestion_service, get_processing_pipeline, get_service_bus
from app.core.logging import setup_logging, get_logger

logger = get_logger(__name__)


async def process_message(message_body: dict) -> None:
    settings = get_settings()
    pipeline = get_processing_pipeline()
    ingestion = get_ingestion_service()
    service_bus = get_service_bus()

    document_id = message_body["document_id"]
    blob_name = message_body["blob_name"]
    filename = message_body["filename"]

    try:
        await pipeline.process_document(document_id, blob_name, filename)
        logger.info("worker_processed", document_id=document_id)
    except Exception as exc:
        logger.error("worker_failed", document_id=document_id, error=str(exc))
        if service_bus:
            await service_bus.enqueue_to_dlq(message_body, str(exc))
        raise


def run_worker() -> None:
    settings = get_settings()
    setup_logging(settings.debug)
    service_bus = get_service_bus()

    if not service_bus:
        logger.error("service_bus_not_configured")
        sys.exit(1)

    logger.info("worker_started", queue=settings.service_bus_queue_name)

    while True:
        try:
            messages = service_bus.receive_messages(max_messages=5)
            for message in messages:
                body = json.loads(str(message))
                asyncio.run(process_message(body))
                service_bus.client.get_queue_receiver(
                    settings.service_bus_queue_name
                ).complete_message(message)
        except KeyboardInterrupt:
            logger.info("worker_stopped")
            break
        except Exception as exc:
            logger.error("worker_loop_error", error=str(exc))
            asyncio.run(asyncio.sleep(5))


if __name__ == "__main__":
    run_worker()
