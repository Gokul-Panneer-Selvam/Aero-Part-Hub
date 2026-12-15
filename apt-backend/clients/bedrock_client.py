"""AWS Bedrock runtime client (Factory + Adapter) for Titan Embeddings V2 and Claude Haiku.

`boto3` is imported lazily inside `Boto3BedrockClient` so local development and test suites
without AWS credentials (or without `boto3` installed) continue to run with `rules`/`local`
or with a test double injected via `BedrockClientFactory.override(...)`.
"""
from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from typing import Any, Protocol

from clients.exceptions import AssistantProviderTimeout, AssistantProviderUnavailable
from config import AppConfig
from utils.logger_util import get_logger

log = get_logger("aeroparthub.bedrock")


class BedrockClient(Protocol):
    """Minimal surface required from Bedrock Runtime for embeddings and chat."""

    def embed(self, text: str, *, dimensions: int | None = None) -> list[float]: ...

    def converse(
        self,
        system: str,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int | None = None,
        temperature: float = 0.2,
    ) -> str: ...

    def converse_stream(
        self,
        system: str,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int | None = None,
        temperature: float = 0.2,
    ) -> Iterator[str]: ...


def _is_timeout(exc: Exception) -> bool:
    name = type(exc).__name__.lower()
    return "timeout" in name or "timed out" in str(exc).lower()


class Boto3BedrockClient:
    """Real AWS Bedrock Runtime adapter backed by `boto3`."""

    def __init__(self, runtime: Any | None = None) -> None:
        cfg = AppConfig.get()
        self.chat_model_id = cfg.bedrock_chat_model_id
        self.embed_model_id = cfg.bedrock_embed_model_id
        self.default_dimensions = cfg.bedrock_embed_dimensions
        self.default_max_tokens = cfg.bedrock_max_tokens
        if runtime is None:
            import boto3
            from botocore.config import Config as BotoConfig

            region = cfg.bedrock_region or cfg.aws_region or "ap-south-1"
            timeout = float(cfg.bedrock_timeout_seconds)
            runtime = boto3.client(
                "bedrock-runtime",
                region_name=region,
                config=BotoConfig(connect_timeout=min(5.0, timeout), read_timeout=timeout, retries={"max_attempts": 2, "mode": "standard"}),
            )
        self._rt = runtime

    def embed(self, text: str, *, dimensions: int | None = None) -> list[float]:
        dims = dimensions or self.default_dimensions
        payload = json.dumps({"inputText": text, "dimensions": dims, "normalize": True})
        try:
            resp = self._rt.invoke_model(
                modelId=self.embed_model_id,
                body=payload,
                contentType="application/json",
                accept="application/json",
            )
            body = json.loads(resp["body"].read())
        except Exception as exc:
            log.warning("Bedrock embed failed: %s", type(exc).__name__)
            if _is_timeout(exc):
                raise AssistantProviderTimeout() from exc
            raise AssistantProviderUnavailable() from exc
        vector = body.get("embedding")
        if not isinstance(vector, list) or len(vector) != dims:
            raise AssistantProviderUnavailable("Invalid embedding vector returned by Bedrock.")
        return [float(x) for x in vector]

    def converse(
        self,
        system: str,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int | None = None,
        temperature: float = 0.2,
    ) -> str:
        try:
            resp = self._rt.converse(
                modelId=self.chat_model_id,
                system=[{"text": system}],
                messages=messages,
                inferenceConfig={"maxTokens": max_tokens or self.default_max_tokens, "temperature": temperature},
            )
        except Exception as exc:
            log.warning("Bedrock converse failed: %s", type(exc).__name__)
            if _is_timeout(exc):
                raise AssistantProviderTimeout() from exc
            raise AssistantProviderUnavailable() from exc
        blocks = (((resp.get("output") or {}).get("message") or {}).get("content")) or []
        return "".join(b.get("text", "") for b in blocks if isinstance(b, dict)).strip()

    def converse_stream(
        self,
        system: str,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int | None = None,
        temperature: float = 0.2,
    ) -> Iterator[str]:
        try:
            resp = self._rt.converse_stream(
                modelId=self.chat_model_id,
                system=[{"text": system}],
                messages=messages,
                inferenceConfig={"maxTokens": max_tokens or self.default_max_tokens, "temperature": temperature},
            )
            stream = resp.get("stream") or []
            for event in stream:
                delta = ((event.get("contentBlockDelta") or {}).get("delta") or {}).get("text")
                if delta:
                    yield delta
        except Exception as exc:
            log.warning("Bedrock converse_stream failed: %s", type(exc).__name__)
            if _is_timeout(exc):
                raise AssistantProviderTimeout() from exc
            raise AssistantProviderUnavailable() from exc


class BedrockClientFactory:
    """Process-wide holder for the active Bedrock runtime client."""

    _instance: BedrockClient | None = None
    _lock = threading.Lock()

    @classmethod
    def create(cls) -> BedrockClient:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = Boto3BedrockClient()
        return cls._instance

    @classmethod
    def override(cls, client: BedrockClient | None) -> None:
        with cls._lock:
            cls._instance = client

    @classmethod
    def reset(cls) -> None:
        cls.override(None)
