"""Gemeinsame Schnittstelle. Neue Generatoren werden als weitere Provider ergaenzt."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class ProviderError(Exception):
    pass


class QuotaExceeded(ProviderError):
    """Das (Gratis-)Tageskontingent des Anbieters ist aufgebraucht."""


@dataclass
class GenerationRequest:
    prompt: str
    model: str
    width: int = 1024
    height: int = 1024
    steps: int | None = None
    input_images: list[bytes] = field(default_factory=list)  # fuer Bearbeitung


@dataclass
class GenerationResult:
    image: bytes
    model: str
    meta: dict = field(default_factory=dict)


class Provider(ABC):
    name: str

    @abstractmethod
    def generate(self, req: GenerationRequest) -> GenerationResult: ...
