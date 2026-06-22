"""Azure service client factory with Key Vault integration."""

from functools import lru_cache

from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class AzureClientFactory:
    """Centralized factory for Azure service clients."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._credential = DefaultAzureCredential()
        self._secret_cache: dict[str, str] = {}

    def get_secret(self, secret_name: str, env_fallback: str = "") -> str:
        """Retrieve secret from Key Vault or environment."""
        if secret_name in self._secret_cache:
            return self._secret_cache[secret_name]

        if self.settings.use_key_vault and self.settings.azure_key_vault_url:
            try:
                client = SecretClient(
                    vault_url=self.settings.azure_key_vault_url,
                    credential=self._credential,
                )
                secret = client.get_secret(secret_name)
                self._secret_cache[secret_name] = secret.value
                return secret.value
            except Exception as exc:
                logger.warning("key_vault_fallback", secret=secret_name, error=str(exc))

        return env_fallback


@lru_cache
def get_azure_factory() -> AzureClientFactory:
    return AzureClientFactory()
