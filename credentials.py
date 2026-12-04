"""Provider API-key storage through the operating system's credential vault."""

import keyring


SERVICE_NAME = "YouTubeProductionStudio"
SUPPORTED_PROVIDERS = {"openai", "gemini"}
PLACEHOLDER_KEYS = {
    "your_api_key",
    "your api key",
    "replace_me",
    "replace with your api key",
}


class CredentialStoreError(RuntimeError):
    """The operating-system credential store could not be accessed."""


def _validate_provider(provider: str) -> str:
    normalized = provider.strip().lower()
    if normalized not in SUPPORTED_PROVIDERS:
        raise ValueError(f"Unsupported AI credential provider: {provider}")
    return normalized


def store_api_key(provider: str, api_key: str) -> None:
    provider = _validate_provider(provider)
    key = api_key.strip()
    if not key or key.casefold() in PLACEHOLDER_KEYS or (
        key.startswith("<") and key.endswith(">")
    ):
        raise ValueError("Enter a real API key, not a setup placeholder.")
    try:
        keyring.set_password(SERVICE_NAME, provider, key)
    except Exception as exc:
        raise CredentialStoreError(
            "Could not save the API key to the operating system's secure credential store."
        ) from exc


def load_api_key(provider: str) -> str | None:
    provider = _validate_provider(provider)
    try:
        return keyring.get_password(SERVICE_NAME, provider)
    except Exception as exc:
        raise CredentialStoreError(
            "Could not read the API key from the operating system's secure credential store."
        ) from exc
