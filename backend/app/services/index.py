import threading

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Chunk


class VectorIndex:
    """进程内向量索引：全量 chunk 向量常驻内存，暴力余弦检索。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._fingerprint: tuple | None = None
        self._ids = np.array([], dtype=np.int64)
        self._chapter_ids = np.array([], dtype=np.int64)
        self._matrix = np.zeros((0, 0), dtype=np.float32)

    def _db_fingerprint(self, db: Session) -> tuple:
        row = db.execute(
            select(
                func.count(Chunk.id),
                func.coalesce(func.max(Chunk.id), 0),
                func.coalesce(func.sum(Chunk.embedding_dim), 0),
            ).where(
                Chunk.embedding.is_not(None),
                Chunk.embedding_model == settings.embedding_model,
            )
        ).one()
        return tuple(int(v) for v in row)

    def ensure(self, db: Session) -> None:
        fingerprint = self._db_fingerprint(db)
        if self._fingerprint is not None and fingerprint == self._fingerprint:
            return
        with self._lock:
            if self._fingerprint is not None and fingerprint == self._fingerprint:
                return
            rows = db.execute(
                select(Chunk.id, Chunk.chapter_id, Chunk.embedding).where(
                    Chunk.embedding.is_not(None),
                    Chunk.embedding_model == settings.embedding_model,
                )
            ).all()
            ids: list[int] = []
            chapter_ids: list[int] = []
            vectors: list[np.ndarray] = []
            dim: int | None = None
            for chunk_id, chapter_id, blob in rows:
                if blob is None:
                    continue
                vec = np.frombuffer(bytes(blob), dtype=np.float32)
                if vec.size == 0:
                    continue
                if dim is None:
                    dim = int(vec.size)
                if vec.size != dim:
                    continue
                ids.append(int(chunk_id))
                chapter_ids.append(int(chapter_id) if chapter_id is not None else -1)
                vectors.append(vec)
            if vectors:
                matrix = np.stack(vectors).astype(np.float32)
                norms = np.linalg.norm(matrix, axis=1, keepdims=True)
                norms[norms == 0] = 1.0
                matrix = matrix / norms
            else:
                matrix = np.zeros((0, 0), dtype=np.float32)
            self._ids = np.asarray(ids, dtype=np.int64)
            self._chapter_ids = np.asarray(chapter_ids, dtype=np.int64)
            self._matrix = matrix
            self._fingerprint = fingerprint

    def search(
        self,
        db: Session,
        query_vector: np.ndarray,
        top_k: int,
        chapter_id: int | None = None,
    ) -> list[tuple[int, float]]:
        self.ensure(db)
        if self._ids.size == 0 or self._matrix.size == 0:
            return []
        query = np.asarray(query_vector, dtype=np.float32)
        if query.shape[0] != self._matrix.shape[1]:
            return []
        norm = float(np.linalg.norm(query))
        if norm == 0:
            return []
        query = query / norm
        scores = self._matrix @ query
        if chapter_id is not None:
            mask = self._chapter_ids == chapter_id
            if not mask.any():
                return []
            scores = np.where(mask, scores, -np.inf)
        k = min(top_k, int(self._ids.size))
        idx = np.argpartition(-scores, k - 1)[:k]
        idx = idx[np.argsort(-scores[idx])]
        return [
            (int(self._ids[i]), float(scores[i]))
            for i in idx
            if np.isfinite(scores[i])
        ]


vector_index = VectorIndex()
