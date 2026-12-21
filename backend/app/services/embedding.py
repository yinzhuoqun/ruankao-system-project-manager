from functools import lru_cache

import numpy as np

from app.core.config import settings


class EmbeddingError(RuntimeError):
    pass


class BaseEmbeddingProvider:
    model_name: str
    dim: int | None = None

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


class LocalFastEmbedProvider(BaseEmbeddingProvider):
    def __init__(self) -> None:
        self.model_name = settings.embedding_model
        self._model = None

    def _get_model(self):
        if self._model is None:
            try:
                from fastembed import TextEmbedding
            except ImportError as exc:
                raise EmbeddingError(
                    "未安装 fastembed，请先执行 pip install -r requirements.txt"
                ) from exc
            try:
                self._model = TextEmbedding(model_name=self.model_name)
            except Exception as exc:  # noqa: BLE001
                raise EmbeddingError(
                    f"加载本地向量模型失败（{self.model_name}）：{exc}。"
                    "可检查网络或改用 EMBEDDING_PROVIDER=openai"
                ) from exc
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        model = self._get_model()
        vectors = [np.asarray(v, dtype=np.float32) for v in model.embed(texts)]
        if vectors:
            self.dim = int(vectors[0].shape[0])
        return [v.tolist() for v in vectors]

    def embed_query(self, text: str) -> list[float]:
        model = self._get_model()
        try:
            vectors = [np.asarray(v, dtype=np.float32) for v in model.query_embed([text])]
        except Exception:  # noqa: BLE001
            vectors = [np.asarray(v, dtype=np.float32) for v in model.embed([text])]
        if not vectors:
            raise EmbeddingError("本地向量模型未返回结果")
        self.dim = int(vectors[0].shape[0])
        return vectors[0].tolist()


class OpenAIEmbeddingProvider(BaseEmbeddingProvider):
    def __init__(self) -> None:
        self.model_name = settings.embedding_model
        self._client = None

    def _get_client(self):
        if self._client is None:
            from openai import OpenAI

            base_url = settings.embedding_base_url or settings.llm_base_url
            api_key = settings.embedding_api_key or settings.llm_api_key
            if not base_url or not api_key:
                raise EmbeddingError(
                    "未配置 EMBEDDING_BASE_URL / EMBEDDING_API_KEY（或 LLM_*）"
                )
            self._client = OpenAI(base_url=base_url, api_key=api_key, timeout=60)
        return self._client

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        client = self._get_client()
        batch_size = max(1, settings.embedding_batch_size)
        result: list[list[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            try:
                resp = client.embeddings.create(model=self.model_name, input=batch)
            except Exception as exc:  # noqa: BLE001
                raise EmbeddingError(f"调用向量接口失败：{exc}") from exc
            data = sorted(resp.data, key=lambda item: item.index)
            for item in data:
                vector = list(item.embedding)
                self.dim = len(vector)
                result.append(vector)
        return result


@lru_cache
def get_embedding_provider() -> BaseEmbeddingProvider:
    if settings.embedding_provider.lower() == "openai":
        return OpenAIEmbeddingProvider()
    return LocalFastEmbedProvider()


def vector_to_bytes(vector: list[float] | np.ndarray) -> bytes:
    return np.asarray(vector, dtype=np.float32).tobytes()


def bytes_to_vector(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)
