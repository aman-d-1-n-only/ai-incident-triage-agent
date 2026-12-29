import json
import unittest
from collections import Counter
from pathlib import Path

from incident_triage.models import Incident


class IncidentDataTests(unittest.TestCase):
    def test_incidents_validate_and_cover_each_service(self):
        data_path = Path(__file__).resolve().parents[1] / "data" / "incidents.json"
        raw_incidents = json.loads(data_path.read_text(encoding="utf-8"))
        incidents = [Incident.model_validate(record) for record in raw_incidents]

        self.assertEqual(len(incidents), 30)
        self.assertEqual(len({incident.id for incident in incidents}), 30)
        self.assertEqual(
            Counter(incident.service for incident in incidents),
            {
                "payments-api": 6,
                "auth-service": 6,
                "redis-cache": 6,
                "event-queue": 6,
                "notifications-worker": 6,
            },
        )
        payment_latency_causes = {
            incident.root_cause
            for incident in incidents
            if "payment request latency above baseline" in incident.symptoms
        }
        queue_lag_causes = {
            incident.root_cause
            for incident in incidents
            if "consumer lag increasing" in incident.symptoms
        }
        self.assertGreaterEqual(len(payment_latency_causes), 3)
        self.assertGreaterEqual(len(queue_lag_causes), 4)
