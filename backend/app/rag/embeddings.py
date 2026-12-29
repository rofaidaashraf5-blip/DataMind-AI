"""Embedding providers.

`auto` uses Gemini embeddings when a Gemini key is configured, otherwise a
deterministic offline hashing embedder so RAG works with no key at all. The
embedder name is stored next to every vector so a mixed index is detectable.
"""
from __future__ import annotations

import hashlib
import math
import re
from typing import Sequence

import httpx

from ..core.config import get_settings
from ..core.logging import get_logger

log = get_logger(__name__)
settings = get_settings()
_TOKEN_RE = re.compile(r"[a-zA-Z0-9\u0600-\u06FF]+")


class HashingEmbedder:
    """Signed feature hashing over unigrams and bigrams (offline, deterministic)."""

    name = "hashing-512"

    def __init__(self, dim: int = 512) -> None:
        self.dim = dim
        self.name = f"hashing-{dim}"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    def _one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = [t.lower() for t in _TOKEN_RE.findall(text or "")]
        grams = tokens + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])]
        for gram in grams:
            digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


class GeminiEmbedder:
    name = "gemini-embedding-001"
    ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:embedContent"

    def __init__(self, api_key: str, model: str = "gemini-embedding-001") -> None:
        self.api_key = api_key
        self.model = model
        self.name = model

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        out: list[list[float]] = []
        with httpx.Client(timeout=30.0) as client:
            for text in texts:
                resp = client.post(
                    self.ENDPOINT.format(model=self.model),
                    params={"key": self.api_key},
                    json={"model": f"models/{self.model}", "content": {"parts": [{"text": text[:8000]}]}},
                )
                resp.raise_for_status()
                values = resp.json()["embedding"]["values"]
                norm = math.sqrt(sum(v * v for v in values)) or 1.0
                out.append([v / norm for v in values])
        return out


class OpenAIEmbedder:
    name = "text-embedding-3-small"
    ENDPOINT = "https://api.openai.com/v1/embeddings"

    def __init__(self, api_key: str, model: str = "text-embedding-3-small") -> None:
        self.api_key = api_key
        self.model = model
        self.name = model

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(
                self.ENDPOINT,
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model, "input": [t[:8000] for t in texts]},
            )
            resp.raise_for_status()
            return [item["embedding"] for item in resp.json()["data"]]


def get_embedder():
    provider = settings.embedding_provider.lower()
    if provider in ("auto", "gemini") and settings.gemini_api_key:
        return GeminiEmbedder(settings.gemini_api_key)
    if provider == "openai" and settings.openai_api_key:
        return OpenAIEmbedder(settings.openai_api_key)
    return HashingEmbedder(settings.embedding_dim)
