import math
from types import SimpleNamespace

import pytest

from app.core.config import settings
from app.services.embeddings import GeminiEmbedder
from app.services.extraction import ProcessingError


class ApiErr(Exception):
    def __init__(self, code):
        super().__init__(f"api error {code}")
        self.code = code


class StubClient:
    def __init__(self, errors=()):
        self.errors = list(errors)
        self.calls = []
        self.models = SimpleNamespace(embed_content=self._embed)

    def _embed(self, model, contents, config):
        self.calls.append((model, list(contents), config.task_type, config.output_dimensionality))
        if self.errors:
            raise ApiErr(self.errors.pop(0))
        return SimpleNamespace(
            embeddings=[SimpleNamespace(values=[3.0, 4.0] + [0.0] * 10) for _ in contents]
        )


def make(errors=()):
    sleeps = []
    client = StubClient(errors)
    return GeminiEmbedder("k", client=client, sleep=sleeps.append), client, sleeps


def test_batches_vectors_normalized_and_task_types(monkeypatch):
    monkeypatch.setattr(settings, "embedding_batch_size", 2)
    emb, client, _ = make()
    out = emb.embed_documents(["a", "b", "c", "d", "e"])
    assert len(out) == 5 and [len(c[1]) for c in client.calls] == [2, 2, 1]
    assert all(math.isclose(math.sqrt(sum(x * x for x in v)), 1.0) for v in out)
    assert {c[2] for c in client.calls} == {"RETRIEVAL_DOCUMENT"}
    assert client.calls[0][0] == settings.embedding_model
    assert client.calls[0][3] == settings.embedding_dim
    emb.embed_query("q")
    assert client.calls[-1][2] == "RETRIEVAL_QUERY"


def test_retries_rate_limit_with_backoff_then_succeeds():
    emb, client, sleeps = make(errors=[429, 503])
    assert len(emb.embed_documents(["a"])) == 1
    assert len(client.calls) == 3 and sleeps == [2.0, 4.0]


def test_gives_up_after_max_retries_with_user_message():
    emb, client, sleeps = make(errors=[429] * 10)
    with pytest.raises(ProcessingError, match="한도"):
        emb.embed_documents(["a"])
    assert len(client.calls) == 5 and len(sleeps) == 4


def test_non_retryable_error_raises_immediately():
    emb, client, sleeps = make(errors=[400])
    with pytest.raises(ApiErr):
        emb.embed_documents(["a"])
    assert len(client.calls) == 1 and sleeps == []


def test_get_embedder_without_key(monkeypatch):
    from app.services import embeddings

    monkeypatch.undo()  # conftest의 fake 제거
    monkeypatch.setattr(settings, "gemini_api_key", "")
    with pytest.raises(ProcessingError, match="AI 키"):
        embeddings.get_embedder()


def test_query_embedding_retries_only_once():
    from app.services import embeddings as E

    class Err(Exception):
        code = 429

    class C:
        calls = 0

        class models:  # noqa: N801
            @staticmethod
            def embed_content(**kw):
                C.calls += 1
                raise Err()

    sleeps = []
    emb = E.GeminiEmbedder("k", client=C, sleep=sleeps.append)
    import pytest

    with pytest.raises(E.ProcessingError):
        emb.embed_query("q")
    assert C.calls == 2 and sleeps == [2.0]
