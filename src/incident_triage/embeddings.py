"""Local embedding retrieval using a sentence-transformers model."""

from typing import List, Sequence

import numpy as np
from sentence_transformers import SentenceTransformer

from incident_triage.ingest import SearchDocument
from incident_triage.models import Alert
from incident_triage.search import SearchResult, build_alert_query


MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


def cosine_similarity(
    query_embedding: np.ndarray,
    document_embeddings: np.ndarray,
) -> np.ndarray:
    query = np.asarray(query_embedding, dtype=np.float32)
    documents = np.asarray(document_embeddings, dtype=np.float32)
    if query.ndim != 1 or documents.ndim != 2:
        raise ValueError("query must be a vector and documents must be a matrix")
    if documents.shape[1] != query.shape[0]:
        raise ValueError("query and document embeddings must have matching dimensions")
    if not np.isfinite(query).all() or not np.isfinite(documents).all():
        raise ValueError("embeddings must contain only finite values")

    query_norm = np.linalg.norm(query)
    document_norms = np.linalg.norm(documents, axis=1)
    if query_norm == 0 or np.any(document_norms == 0):
        raise ValueError("cosine similarity is undefined for zero-length embeddings")

    return (documents @ query) / (document_norms * query_norm)


class EmbeddingRetriever:
    def __init__(self, documents: Sequence[SearchDocument]) -> None:
        if not documents:
            raise ValueError("EmbeddingRetriever requires at least one document")
        self.documents = tuple(documents)
        self.model = SentenceTransformer(MODEL_NAME)
        self.document_embeddings = np.asarray(
            self.model.encode(
                [document.page_content for document in self.documents],
                convert_to_numpy=True,
                show_progress_bar=False,
            ),
            dtype=np.float32,
        )
        if (
            self.document_embeddings.ndim != 2
            or self.document_embeddings.shape[0] != len(self.documents)
        ):
            raise ValueError("model returned an invalid document embedding matrix")

    def search(self, alert: Alert, k: int = 5) -> List[SearchResult]:
        if k < 1:
            raise ValueError("k must be at least 1")
        query = QUERY_INSTRUCTION + build_alert_query(alert)
        query_embeddings = np.asarray(
            self.model.encode(
                [query],
                convert_to_numpy=True,
                show_progress_bar=False,
            ),
            dtype=np.float32,
        )
        if query_embeddings.shape != (1, self.document_embeddings.shape[1]):
            raise ValueError("model returned an invalid query embedding")

        scores = cosine_similarity(query_embeddings[0], self.document_embeddings)
        ranked_indexes = sorted(
            range(len(self.documents)),
            key=lambda index: (-scores[index], index),
        )[:k]
        return [
            SearchResult(
                id=self.documents[index].metadata.id,
                score=float(scores[index]),
            )
            for index in ranked_indexes
        ]
