"""Azure OpenAI service for chat completions and embeddings."""

from openai import AsyncAzureOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import Settings
from app.core.exceptions import LLMError
from app.core.logging import get_logger

logger = get_logger(__name__)


class AzureOpenAIService:
    """Azure OpenAI integration for LLM and embedding operations."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: AsyncAzureOpenAI | None = None

    @property
    def client(self) -> AsyncAzureOpenAI:
        if self._client is None:
            endpoint = self.settings.azure_openai_endpoint
            api_key = self.settings.azure_openai_api_key.get_secret_value()
            if not endpoint or not api_key:
                raise LLMError("Azure OpenAI not configured")
            self._client = AsyncAzureOpenAI(
                azure_endpoint=endpoint,
                api_key=api_key,
                api_version=self.settings.azure_openai_api_version,
            )
        return self._client

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    async def generate_embedding(self, text: str) -> list[float]:
        try:
            response = await self.client.embeddings.create(
                input=text,
                model=self.settings.azure_openai_embedding_deployment,
                dimensions=self.settings.azure_openai_embedding_dimensions,
            )
            return response.data[0].embedding
        except Exception as exc:
            logger.error("embedding_failed", error=str(exc))
            raise LLMError(f"Embedding generation failed: {exc}") from exc

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    async def generate_embeddings_batch(self, texts: list[str]) -> list[list[float]]:
        try:
            response = await self.client.embeddings.create(
                input=texts,
                model=self.settings.azure_openai_embedding_deployment,
                dimensions=self.settings.azure_openai_embedding_dimensions,
            )
            return [item.embedding for item in sorted(response.data, key=lambda x: x.index)]
        except Exception as exc:
            logger.error("batch_embedding_failed", error=str(exc))
            raise LLMError(f"Batch embedding failed: {exc}") from exc

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> tuple[str, int]:
        try:
            response = await self.client.chat.completions.create(
                model=self.settings.azure_openai_chat_deployment,
                messages=messages,  # type: ignore[arg-type]
                temperature=temperature,
                max_tokens=max_tokens,
            )
            content = response.choices[0].message.content or ""
            tokens = response.usage.total_tokens if response.usage else 0
            return content, tokens
        except Exception as exc:
            logger.error("chat_completion_failed", error=str(exc))
            raise LLMError(f"Chat completion failed: {exc}") from exc
