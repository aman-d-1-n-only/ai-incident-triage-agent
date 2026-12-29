import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from incident_triage.models import Alert, EvalCase


def document_strings(value):
    if isinstance(value, str):
        yield value.casefold()
    elif isinstance(value, dict):
        for nested_value in value.values():
            yield from document_strings(nested_value)
    elif isinstance(value, list):
        for nested_value in value:
            yield from document_strings(nested_value)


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
        documents_by_id = {
            document["id"]: document for document in runbooks + incidents
        }
        incidents_by_id = {incident["id"]: incident for incident in incidents}
        cited_doc_ids = {
            doc_id
            for case in cases
            for doc_id in case.relevant_doc_ids + case.should_warn_doc_ids
        }

        self.assertEqual(len(cases), 25)
        self.assertEqual(len({case.id for case in cases}), 25)
        self.assertEqual(len({case.alert.id for case in cases}), 25)
        self.assertEqual(sum(case.is_unanswerable for case in cases), 5)
        self.assertTrue(cited_doc_ids.issubset(documents_by_id))
        for case in cases:
            self.assertFalse(
                set(case.relevant_doc_ids) & set(case.should_warn_doc_ids),
                case.id,
            )
            self.assertTrue(
                all(
                    documents_by_id[doc_id].get("status") == "outdated"
                    for doc_id in case.should_warn_doc_ids
                ),
                case.id,
            )
            if case.is_unanswerable:
                continue
            cited_content = {
                text
                for doc_id in case.relevant_doc_ids
                for text in document_strings(documents_by_id[doc_id])
            }
            self.assertFalse(
                {symptom.casefold() for symptom in case.alert.symptoms}
                & cited_content,
                case.id,
            )
            cited_incidents = [
                incidents_by_id[doc_id]
                for doc_id in case.relevant_doc_ids
                if doc_id in incidents_by_id
            ]
            self.assertTrue(
                any(
                    incident["root_cause"] == case.expected_root_cause
                    for incident in cited_incidents
                ),
                case.id,
            )

    def test_severity_is_not_a_direct_mapping_from_impact(self):
        root = Path(__file__).resolve().parents[1]
        with (root / "evals" / "alerts.json").open(encoding="utf-8") as source:
            cases = [EvalCase.model_validate(record) for record in json.load(source)]

        baseline = {
            "critical": "SEV1",
            "high": "SEV2",
            "medium": "SEV3",
            "low": "SEV4",
        }
        answerable_cases = [case for case in cases if not case.is_unanswerable]
        mismatches = [
            case
            for case in answerable_cases
            if case.expected_severity.value != baseline[case.alert.impact.value]
        ]

        self.assertGreaterEqual(len(mismatches), 4)
        self.assertTrue(
            any(case.expected_severity.value == "SEV4" for case in answerable_cases)
        )

    def test_near_miss_unanswerable_cases_have_disconfirming_metrics(self):
        root = Path(__file__).resolve().parents[1]
        with (root / "evals" / "alerts.json").open(encoding="utf-8") as source:
            cases = {
                case.id: case
                for case in (
                    EvalCase.model_validate(record) for record in json.load(source)
                )
            }

        self.assertLess(cases["EVAL-005"].alert.metrics["pool_wait_ms"], 50.0)
        self.assertEqual(
            cases["EVAL-005"].alert.metrics["processor_timeout_rate"],
            0.0,
        )
        self.assertEqual(
            cases["EVAL-010"].alert.metrics["issuer_key_mismatch_rate"],
            0.0,
        )
        self.assertEqual(
            cases["EVAL-015"].alert.metrics["evictions_per_minute"],
            0.0,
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
