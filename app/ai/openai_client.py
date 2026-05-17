"""
OpenAI API client wrapper.
- Completions (GPT-4o) for structured JSON scoring and text generation
- Embeddings (text-embedding-3-small) for semantic similarity via cosine
"""
from __future__ import annotations

import json
import math
from typing import Any

import openai

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Single async client shared across the process
_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


async def chat_complete(
    prompt: str,
    system: str = "You are a helpful AI assistant.",
    temperature: float = 0.2,
    max_tokens: int = 2000,
) -> str:
    """Call GPT-4o and return the raw response text."""
    try:
        response = await _client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            temperature=temperature,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        )
        return response.choices[0].message.content or ""
    except openai.OpenAIError as e:
        logger.error("OpenAI completion failed: %s", e)
        raise


async def chat_complete_json(prompt: str, system: str = "You are a helpful AI assistant.") -> dict[str, Any]:
    """
    Like chat_complete but parses the response as JSON.
    Strips markdown fences if the model wraps output in ```json.
    """
    raw = await chat_complete(prompt, system=system, temperature=0.1)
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


async def get_embedding(text: str) -> list[float]:
    """Return a vector embedding for the given text."""
    text = text.replace("\n", " ")[:8000]  # model token limit safety
    try:
        response = await _client.embeddings.create(
            model=settings.OPENAI_EMBEDDING_MODEL,
            input=text,
        )
        return response.data[0].embedding
    except openai.OpenAIError as e:
        logger.error("OpenAI embedding failed: %s", e)
        raise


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
    vec_a, vec_b = await asyncio_gather(
        get_embedding(text_a), get_embedding(text_b)
    )
    return cosine_similarity(vec_a, vec_b)


# ── Helper ───────────────────────────────────────────────────
async def asyncio_gather(*coros):
    import asyncio
    return await asyncio.gather(*coros)
