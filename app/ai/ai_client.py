"""
Unified AI client supporting multiple providers (OpenAI, Google Gemini).
Abstraction layer allows seamless provider switching via configuration.
"""
from __future__ import annotations

import json
import math
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class AIProvider(str, Enum):
    """Supported AI providers."""
    OPENAI = "openai"
    GOOGLE = "google"


class AIClient(ABC):
    """Abstract base class for AI providers."""

    @abstractmethod
    async def chat_complete(
        self,
        prompt: str,
        system: str = "You are a helpful AI assistant.",
        temperature: float = 0.2,
        max_tokens: int = 2000,
    ) -> str:
        """Call the AI model and return raw response text."""
        pass

    @abstractmethod
    async def chat_complete_json(
        self,
        prompt: str,
        system: str = "You are a helpful AI assistant.",
    ) -> dict[str, Any]:
        """Call the AI model and parse response as JSON."""
        pass

    @abstractmethod
    async def get_embedding(self, text: str) -> list[float]:
        """Return a vector embedding for the given text."""
        pass


# ════════════════════════════════════════════════════════════════
# OPENAI PROVIDER
# ════════════════════════════════════════════════════════════════

class OpenAIClient(AIClient):
    """OpenAI provider implementation."""

    def __init__(self, api_key: str, model: str, embedding_model: str):
        import openai
        self._client = openai.AsyncOpenAI(api_key=api_key)
        self.model = model
        self.embedding_model = embedding_model

    async def chat_complete(
        self,
        prompt: str,
        system: str = "You are a helpful AI assistant.",
        temperature: float = 0.2,
        max_tokens: int = 2000,
    ) -> str:
        """Call GPT-4o and return the raw response text."""
        try:
            import openai
            response = await self._client.chat.completions.create(
                model=self.model,
                temperature=temperature,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error("OpenAI completion failed: %s", e)
            raise

    async def chat_complete_json(
        self,
        prompt: str,
        system: str = "You are a helpful AI assistant.",
    ) -> dict[str, Any]:
        """Call GPT and parse response as JSON."""
        raw = await self.chat_complete(prompt, system=system, temperature=0.1)
        # Strip ```json ... ``` fences
        text = raw.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            text = "\n".join(lines[1:-1])
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            logger.error("JSON parse failed.\nRaw response:\n%s\nError: %s", raw, e)
            raise ValueError(f"LLM did not return valid JSON: {e}") from e

    async def get_embedding(self, text: str) -> list[float]:
        """Return a vector embedding for the given text."""
        text = text.replace("\n", " ")[:8000]  # model token limit safety
        try:
            response = await self._client.embeddings.create(
                model=self.embedding_model,
                input=text,
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error("OpenAI embedding failed: %s", e)
            raise


# ════════════════════════════════════════════════════════════════
# GOOGLE GEMINI PROVIDER
# ════════════════════════════════════════════════════════════════

class GoogleGeminiClient(AIClient):
    """Google Gemini provider implementation."""

    def __init__(self, api_key: str, model: str, embedding_model: str):
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        self.model = model
        self.embedding_model = embedding_model
        self.genai = genai

    async def chat_complete(
        self,
        prompt: str,
        system: str = "You are a helpful AI assistant.",
        temperature: float = 0.2,
        max_tokens: int = 2000,
    ) -> str:
        """Call Gemini and return the raw response text."""
        try:
            model = self.genai.GenerativeModel(
                self.model,
                system_instruction=system,
            )
            response = model.generate_content(
                prompt,
                generation_config=self.genai.types.GenerationConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
            )
            return response.text or ""
        except Exception as e:
            logger.error("Google Gemini completion failed: %s", e)
            raise

    async def chat_complete_json(
        self,
        prompt: str,
        system: str = "You are a helpful AI assistant.",
    ) -> dict[str, Any]:
        """Call Gemini and parse response as JSON."""
        raw = await self.chat_complete(prompt, system=system, temperature=0.1)
        # Strip ```json ... ``` fences
        text = raw.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            text = "\n".join(lines[1:-1])
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            logger.error("JSON parse failed.\nRaw response:\n%s\nError: %s", raw, e)
            raise ValueError(f"LLM did not return valid JSON: {e}") from e

    async def get_embedding(self, text: str) -> list[float]:
        """Return a vector embedding for the given text using Gemini API."""
        text = text.replace("\n", " ")[:4000]  # Gemini embedding token limit
        try:
            response = self.genai.embed_content(
                model=self.embedding_model,
                content=text,
            )
            return response["embedding"]
        except Exception as e:
            logger.error("Google Gemini embedding failed: %s", e)
            raise


# ════════════════════════════════════════════════════════════════
# FACTORY & SINGLETON
# ════════════════════════════════════════════════════════════════

_client: AIClient | None = None


def get_ai_client() -> AIClient:
    """
    Factory function to get the configured AI client.
    Instantiates once and reuses the same instance.
    """
    global _client
    if _client is not None:
        return _client

    provider = AIProvider(settings.AI_PROVIDER)

    if provider == AIProvider.OPENAI:
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY not configured")
        _client = OpenAIClient(
            api_key=settings.OPENAI_API_KEY,
            model=settings.OPENAI_MODEL,
            embedding_model=settings.OPENAI_EMBEDDING_MODEL,
        )
        logger.info("Using OpenAI provider: %s", settings.OPENAI_MODEL)

    elif provider == AIProvider.GOOGLE:
        if not settings.GOOGLE_API_KEY:
            raise ValueError("GOOGLE_API_KEY not configured")
        _client = GoogleGeminiClient(
            api_key=settings.GOOGLE_API_KEY,
            model=settings.GOOGLE_MODEL,
            embedding_model=settings.GOOGLE_EMBEDDING_MODEL,
        )
        logger.info("Using Google Gemini provider: %s", settings.GOOGLE_MODEL)

    else:
        raise ValueError(f"Unknown provider: {provider}")

    return _client


# ════════════════════════════════════════════════════════════════
# PUBLIC API - SAME AS BEFORE (backward compatible)
# ════════════════════════════════════════════════════════════════

async def chat_complete(
    prompt: str,
    system: str = "You are a helpful AI assistant.",
    temperature: float = 0.2,
    max_tokens: int = 2000,
) -> str:
    """Call the configured AI provider."""
    client = get_ai_client()
    return await client.chat_complete(prompt, system=system, temperature=temperature, max_tokens=max_tokens)


async def chat_complete_json(
    prompt: str,
    system: str = "You are a helpful AI assistant.",
) -> dict[str, Any]:
    """Call the configured AI provider and parse as JSON."""
    client = get_ai_client()
    return await client.chat_complete_json(prompt, system=system)


async def get_embedding(text: str) -> list[float]:
    """Return a vector embedding using the configured provider."""
    client = get_ai_client()
    return await client.get_embedding(text)


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two vectors (0–1)."""
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a ** 2 for a in vec_a))
    norm_b = math.sqrt(sum(b ** 2 for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


async def semantic_similarity(text_a: str, text_b: str) -> float:
    """
    End-to-end semantic similarity (cosine of embeddings).
    Returns a value in [0, 1] where 1 = identical meaning.
    """
    import asyncio
    vec_a, vec_b = await asyncio.gather(
        get_embedding(text_a),
        get_embedding(text_b),
    )
    return cosine_similarity(vec_a, vec_b)
