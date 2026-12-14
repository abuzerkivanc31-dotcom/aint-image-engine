from .base import GenerationRequest, GenerationResult, Provider, ProviderError, QuotaExceeded
from .cloudflare import CloudflareProvider

# Weitere Generatoren hier registrieren (z. B. OpenAI, BFL), sobald gewuenscht.
REGISTRY: dict[str, type[Provider]] = {"cloudflare": CloudflareProvider}


def get_provider(name: str = "cloudflare", **kwargs) -> Provider:
    try:
        return REGISTRY[name](**kwargs)
    except KeyError:
        raise ProviderError(f"Unbekannter Provider: {name}. Verfuegbar: {', '.join(REGISTRY)}")


__all__ = ["GenerationRequest", "GenerationResult", "Provider", "ProviderError", "QuotaExceeded",
           "CloudflareProvider", "get_provider", "REGISTRY"]
