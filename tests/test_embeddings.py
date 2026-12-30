import unittest
from unittest.mock import patch

import numpy as np

from incident_triage.embeddings import (
    MODEL_NAME,
    QUERY_INSTRUCTION,
    EmbeddingRetriever,
    cosine_similarity,
)
from incident_triage.ingest import DocumentMetadata, DocumentType, SearchDocument
from incident_triage.models import Alert


def make_document(document_id, text):
    return SearchDocument(
        page_content=text,
        metadata=DocumentMetadata(
            id=document_id,
            type=DocumentType.RUNBOOK,
            service="payments-api",
            status="current",
        ),
    )


def make_alert():
    return Alert(
        id="ALERT-TEST",
        service="payments-api",
        summary="Checkout handlers are waiting for a database slot.",
        symptoms=["connection acquisition time is elevated"],
        started_at="2026-12-31T10:00:00Z",
        impact="high",
        metrics={"pool_wait_ms": 420.0},
    )


class EmbeddingRetrievalTests(unittest.TestCase):
    def test_cosine_similarity_ranks_by_direction_not_vector_magnitude(self):
        scores = cosine_similarity(
            np.array([1.0, 0.0]),
            np.array([[12.0, 0.0], [0.0, 4.0]], dtype=np.float32),
        )

        np.testing.assert_allclose(scores, [1.0, 0.0])

    def test_search_returns_document_ids_sorted_by_cosine_score(self):
        documents = [
            make_document("DOC-1", "database connection pool"),
            make_document("DOC-2", "identity provider tokens"),
        ]
        with patch("incident_triage.embeddings.SentenceTransformer") as model_type:
            model = model_type.return_value
            model.encode.side_effect = [
                np.array([[3.0, 0.0], [0.0, 4.0]], dtype=np.float32),
                np.array([[1.0, 1.0]], dtype=np.float32),
            ]
            retriever = EmbeddingRetriever(documents)
            results = retriever.search(make_alert(), k=2)

        model_type.assert_called_once_with(MODEL_NAME)
        self.assertEqual([result.id for result in results], ["DOC-1", "DOC-2"])
        self.assertAlmostEqual(results[0].score, 2 ** -0.5)
        self.assertAlmostEqual(results[1].score, 2 ** -0.5)
        self.assertEqual(model.encode.call_count, 2)
        query_text = model.encode.call_args_list[1].args[0][0]
        self.assertTrue(query_text.startswith(QUERY_INSTRUCTION))
        self.assertIn("pool_wait_ms 420.0", query_text)

    def test_search_rejects_nonpositive_k(self):
        with patch("incident_triage.embeddings.SentenceTransformer") as model_type:
            model_type.return_value.encode.return_value = np.array([[1.0, 0.0]])
            retriever = EmbeddingRetriever([make_document("DOC-1", "text")])

        with self.assertRaises(ValueError):
            retriever.search(make_alert(), k=0)

    def test_cosine_similarity_rejects_zero_vectors(self):
        with self.assertRaises(ValueError):
            cosine_similarity(
                np.array([0.0, 0.0]),
                np.array([[1.0, 0.0]], dtype=np.float32),
            )
