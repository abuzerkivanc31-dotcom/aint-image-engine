from .base import GenerationRequest, GenerationResult, Provider, ProviderError, QuotaExceeded
from .cloudflare import CloudflareProvider
from .gemini import GeminiProvider

# Weitere Generatoren hier registrieren (z. B. OpenAI, BFL), sobald gewuenscht.
REGISTRY: dict[str, type[Provider]] = {"cloudflare": CloudflareProvider, "gemini": GeminiProvider}


def get_provider(name: str = "cloudflare", **kwargs) -> Provider:
    try:
        return REGISTRY[name](**kwargs)
    except KeyError:
        raise ProviderError(f"Unbekannter Provider: {name}. Verfuegbar: {', '.join(REGISTRY)}")


__all__ = ["GenerationRequest", "GenerationResult", "Provider", "ProviderError", "QuotaExceeded",
           "CloudflareProvider", "GeminiProvider", "get_provider", "REGISTRY"]
