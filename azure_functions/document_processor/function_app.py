# Azure Function trigger for document processing
import azure.functions as func
import json
import logging

app = func.FunctionApp()


@app.service_bus_queue_trigger(
    arg_name="msg",
    queue_name="%SERVICE_BUS_QUEUE_NAME%",
    connection="SERVICE_BUS_CONNECTION",
)
def process_document(msg: func.ServiceBusMessage) -> None:
    """Process document from Service Bus queue."""
    body = json.loads(msg.get_body().decode("utf-8"))
    logging.info("Processing document: %s", body.get("document_id"))
    # Delegates to the same pipeline as the worker process
    import asyncio
    from app.workers.document_processor import process_message

    asyncio.run(process_message(body))
