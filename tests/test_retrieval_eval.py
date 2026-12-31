import unittest

from incident_triage.ingest import DocumentMetadata, DocumentType, SearchDocument
from incident_triage.models import Alert, EvalCase
from incident_triage.search import SearchResult
from evals.run_retrieval import evaluate_retriever


class FixedRetriever:
    def __init__(self, rankings):
        self.rankings = rankings

    def search(self, alert, k=5):
        return [
            SearchResult(id=doc_id, score=float(k - rank))
            for rank, doc_id in enumerate(self.rankings[alert.id][:k])
        ]


def make_alert(alert_id):
    return Alert(
        id=alert_id,
        service="payments-api",
        summary="Synthetic test alert",
        symptoms=["synthetic test symptom"],
        started_at="2026-12-31T10:00:00Z",
        impact="high",
    )


def make_case(case_id, alert_id, relevant_doc_ids, is_unanswerable=False):
    return EvalCase(
        id=case_id,
        alert=make_alert(alert_id),
        expected_severity=None if is_unanswerable else "SEV2",
        expected_root_cause=None if is_unanswerable else "Synthetic test cause",
        relevant_doc_ids=relevant_doc_ids,
        is_unanswerable=is_unanswerable,
        rationale="Synthetic test rationale",
    )


def make_document(document_id, status="current"):
    return SearchDocument(
        page_content="Synthetic test document",
        metadata=DocumentMetadata(
            id=document_id,
            type=DocumentType.RUNBOOK,
            service="payments-api",
            status=status,
        ),
    )


class RetrievalEvaluationTests(unittest.TestCase):
    def test_metrics_average_answerable_cases_and_count_stale_top_five_hits(self):
        cases = [
            make_case("EVAL-1", "ALERT-1", ["INC-1", "INC-2"]),
            make_case("EVAL-2", "ALERT-2", ["INC-2"]),
            make_case("EVAL-3", "ALERT-3", [], is_unanswerable=True),
        ]
        documents = [
            make_document("INC-1"),
            make_document("INC-2"),
            make_document("RB-OLD", status="outdated"),
            make_document("OTHER"),
        ]
        retriever = FixedRetriever(
            {
                "ALERT-1": ["INC-1", "RB-OLD"],
                "ALERT-2": ["OTHER", "INC-2"],
                "ALERT-3": ["OTHER"],
            }
        )

        metrics = evaluate_retriever(retriever, cases, documents, k=5)

        self.assertEqual(len(metrics.case_results), 2)
        self.assertEqual(metrics.recall_at_k, 0.75)
        self.assertEqual(metrics.mrr, 0.75)
        self.assertEqual(metrics.outdated_rate, 0.5)

    def test_recall_and_rank_capture_missing_relevant_documents(self):
        cases = [make_case("EVAL-1", "ALERT-1", ["INC-1", "INC-2"])]
        documents = [make_document("INC-1"), make_document("OTHER")]
        retriever = FixedRetriever({"ALERT-1": ["OTHER", "INC-1"]})

        metrics = evaluate_retriever(retriever, cases, documents, k=2)

        self.assertEqual(metrics.recall_at_k, 0.5)
        self.assertEqual(metrics.mrr, 0.5)
        self.assertEqual(metrics.case_results[0].missing_doc_ids, ("INC-2",))


if __name__ == "__main__":
    unittest.main()
