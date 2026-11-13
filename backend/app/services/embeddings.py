"""Gemini 임베딩. 무료 티어 한도(429)를 고려해 배치 호출 + 지수 백오프 재시도."""

import logging
import math
import time
from typing import Protocol

from app.core.config import settings
from app.services.extraction import ProcessingError, RetryableError

log = logging.getLogger(__name__)

_MAX_RETRIES = 4  # 문서 처리(백그라운드)용
_QUERY_MAX_RETRIES = 1  # 질문(사용자가 기다리는 요청)용: 프록시 타임아웃(30초) 안에 끝나야 함


class Embedder(Protocol):
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


def _normalize(vec: list[float]) -> list[float]:
    # 3072 미만 차원으로 줄인 임베딩은 정규화되어 있지 않으므로 직접 정규화
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class GeminiEmbedder:
    def __init__(self, api_key: str, client=None, sleep=time.sleep):
        if client is None:
            from google import genai

            client = genai.Client(api_key=api_key)
        self._client = client
        self._sleep = sleep

    def _embed(
        self, texts: list[str], task_type: str, max_retries: int = _MAX_RETRIES
    ) -> list[list[float]]:
        from google.genai import types

        config = types.EmbedContentConfig(
            task_type=task_type, output_dimensionality=settings.embedding_dim
        )
        delay = 2.0
        for attempt in range(max_retries + 1):
            try:
                res = self._client.models.embed_content(
                    model=settings.embedding_model, contents=texts, config=config
                )
                return [_normalize(list(e.values)) for e in res.embeddings]
            except Exception as e:
                code = getattr(e, "code", None)
                retryable = code == 429 or (isinstance(code, int) and code >= 500)
                if not retryable:
                    raise
                if attempt == max_retries:
                    raise RetryableError(
                        "AI 임베딩 호출 한도에 도달했습니다. 잠시 후 다시 시도해 주세요."
                    ) from e
                log.warning("embedding retry %d after %s", attempt + 1, code)
                self._sleep(delay)
                delay *= 2
        raise AssertionError("unreachable")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        step = settings.embedding_batch_size
        for i in range(0, len(texts), step):
            out.extend(self._embed(texts[i : i + step], "RETRIEVAL_DOCUMENT"))
        return out

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY", _QUERY_MAX_RETRIES)[0]


def get_embedder() -> Embedder:
    if not settings.gemini_api_key:
        raise RetryableError("AI 키가 설정되지 않아 문서를 처리할 수 없습니다. (서버 설정 필요)")
    return GeminiEmbedder(settings.gemini_api_key)
