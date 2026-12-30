import unittest

from incident_triage.bm25 import BM25Retriever, tokenize_text
from incident_triage.ingest import DocumentMetadata, DocumentType, SearchDocument
from incident_triage.models import Alert
from incident_triage.search import build_alert_query


def make_document(document_id, text, service="payments-api"):
    return SearchDocument(
        page_content=text,
        metadata=DocumentMetadata(
            id=document_id,
            type=DocumentType.RUNBOOK,
            service=service,
            status="current",
        ),
    )


def make_alert(
    service="payments-api",
    summary="Checkout is waiting on a database connection.",
    symptoms=None,
    metrics=None,
):
    return Alert(
        id="ALERT-TEST",
        service=service,
        summary=summary,
        symptoms=symptoms or ["pool acquisition is taking longer"],
        started_at="2026-12-31T10:00:00Z",
        impact="high",
        metrics=metrics or {},
    )


class BM25Tests(unittest.TestCase):
    def test_tokenizer_lowercases_and_preserves_service_and_metric_terms(self):
        self.assertEqual(
            tokenize_text("PAYMENTS-API: Pool_wait_ms=420!"),
            ["payments-api", "pool_wait_ms", "420"],
        )

    def test_alert_query_uses_only_alert_fields(self):
        alert = make_alert(
            summary="Checkout delay",
            symptoms=["DB pool wait"],
            metrics={"pool_wait_ms": 420.0},
        )

        query = build_alert_query(alert)

        self.assertIn("payments-api", query)
        self.assertIn("Checkout delay", query)
        self.assertIn("DB pool wait", query)
        self.assertIn("pool_wait_ms 420.0", query)

    def test_search_ranks_matching_document_and_returns_ids_with_scores(self):
        documents = [
            make_document("RB-PAY-01", "Payment database pool connection waits"),
            make_document("RB-AUTH-01", "Token signing key rotation"),
            make_document("INC-001", "Database pool connections exhausted"),
        ]
        retriever = BM25Retriever(documents)

        results = retriever.search(make_alert(), k=2)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].id, "RB-PAY-01")
        self.assertGreater(results[0].score, results[1].score)

    def test_search_rejects_nonpositive_k(self):
        retriever = BM25Retriever(
            [make_document("RB-PAY-01", "Payment database pool connection waits")]
        )

        with self.assertRaises(ValueError):
            retriever.search(make_alert(), k=0)

    def test_search_returns_no_results_when_query_has_no_tokens(self):
        retriever = BM25Retriever([make_document("RB-PAY-01", "Payment runbook")])

        results = retriever.search(
            make_alert(service="---", summary="!!!", symptoms=["???"]),
        )

        self.assertEqual(results, [])
