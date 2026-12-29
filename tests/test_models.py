import unittest
from datetime import datetime, timezone

from pydantic import ValidationError

from incident_triage.models import (
    Alert,
    Impact,
    Incident,
    Runbook,
    RunbookStatus,
    Severity,
    TriageResult,
)


class SchemaTests(unittest.TestCase):
    def test_models_accept_well_formed_records(self):
        timestamp = datetime(2026, 12, 30, tzinfo=timezone.utc)

        alert = Alert(
            id="ALERT-001",
            service="payments-api",
            summary="Synthetic payment latency alert.",
            symptoms=["payment latency elevated"],
            started_at=timestamp,
            impact=Impact.HIGH,
        )
        incident = Incident(
            id="INC-001",
            service="payments-api",
            title="Synthetic latency incident",
            occurred_at=timestamp,
            severity=Severity.SEV2,
            symptoms=["payment latency elevated"],
            root_cause="Synthetic database connection exhaustion.",
            resolution_steps=["Escalated to the synthetic service owner."],
        )
        runbook = Runbook(
            id="RB-PAY-01",
            service="payments-api",
            title="Synthetic latency investigation",
            status=RunbookStatus.CURRENT,
            updated_at=timestamp,
            symptoms=["payment latency elevated"],
            steps=["Check a synthetic latency metric."],
        )
        result = TriageResult(
            severity=Severity.SEV2,
            suspected_cause="Synthetic database connection exhaustion.",
            steps=["Check a synthetic latency metric."],
            cited_doc_ids=["INC-001"],
            confidence=0.75,
            is_unknown=False,
        )

        self.assertEqual(alert.impact, Impact.HIGH)
        self.assertEqual(incident.severity, Severity.SEV2)
        self.assertEqual(runbook.status, RunbookStatus.CURRENT)
        self.assertEqual(result.confidence, 0.75)

    def test_alert_rejects_timestamp_without_timezone(self):
        with self.assertRaises(ValidationError):
            Alert(
                id="ALERT-001",
                service="payments-api",
                summary="Synthetic alert.",
                symptoms=["synthetic symptom"],
                started_at=datetime(2026, 12, 30),
                impact="high",
            )

    def test_unknown_result_requires_reason(self):
        with self.assertRaises(ValidationError):
            TriageResult(
                steps=[],
                cited_doc_ids=[],
                confidence=0.0,
                is_unknown=True,
            )

    def test_unknown_result_can_abstain_with_reason(self):
        result = TriageResult(
            steps=[],
            cited_doc_ids=[],
            confidence=0.0,
            is_unknown=True,
            unknown_reason="No matching evidence in the available documents.",
        )

        self.assertTrue(result.is_unknown)

    def test_answered_result_requires_severity_and_cause(self):
        with self.assertRaises(ValidationError):
            TriageResult(
                steps=[],
                cited_doc_ids=[],
                confidence=0.5,
                is_unknown=False,
            )

    def test_confidence_must_be_between_zero_and_one(self):
        with self.assertRaises(ValidationError):
            TriageResult(
                steps=[],
                cited_doc_ids=[],
                confidence=1.1,
                is_unknown=False,
            )
