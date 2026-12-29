import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from incident_triage.models import Alert, EvalCase


class EvaluationDataTests(unittest.TestCase):
    def test_eval_cases_validate_and_cite_existing_documents(self):
        root = Path(__file__).resolve().parents[1]
        with (root / "evals" / "alerts.json").open(encoding="utf-8") as source:
            raw_cases = json.load(source)
        with (root / "data" / "runbooks.json").open(encoding="utf-8") as source:
            runbooks = json.load(source)
        with (root / "data" / "incidents.json").open(encoding="utf-8") as source:
            incidents = json.load(source)

        cases = [EvalCase.model_validate(record) for record in raw_cases]
        available_doc_ids = {
            document["id"] for document in runbooks + incidents
        }
        incidents_by_id = {incident["id"]: incident for incident in incidents}
        cited_doc_ids = {
            doc_id for case in cases for doc_id in case.relevant_doc_ids
        }

        self.assertEqual(len(cases), 25)
        self.assertEqual(len({case.id for case in cases}), 25)
        self.assertEqual(len({case.alert.id for case in cases}), 25)
        self.assertEqual(sum(case.is_unanswerable for case in cases), 5)
        self.assertTrue(cited_doc_ids.issubset(available_doc_ids))
        for case in cases:
            if case.is_unanswerable:
                continue
            cited_incidents = [
                incidents_by_id[doc_id]
                for doc_id in case.relevant_doc_ids
                if doc_id in incidents_by_id
            ]
            self.assertTrue(
                any(
                    incident["root_cause"] == case.expected_root_cause
                    and incident["severity"] == case.expected_severity.value
                    for incident in cited_incidents
                ),
                case.id,
            )

    def test_unanswerable_eval_cannot_include_expected_answer_or_citations(self):
        with self.assertRaises(ValidationError):
            EvalCase(
                id="EVAL-INVALID",
                alert=Alert(
                    id="ALERT-INVALID",
                    service="payments-api",
                    summary="Synthetic unanswerable alert.",
                    symptoms=["synthetic unmatched symptom"],
                    started_at=datetime(2026, 12, 30, tzinfo=timezone.utc),
                    impact="high",
                ),
                expected_severity="SEV2",
                expected_root_cause="Synthetic cause",
                relevant_doc_ids=["INC-001"],
                is_unanswerable=True,
                rationale="An unanswerable case must not carry answer labels.",
            )
