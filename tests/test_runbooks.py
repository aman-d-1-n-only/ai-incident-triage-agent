import json
import unittest
from collections import Counter
from pathlib import Path

from incident_triage.models import Runbook, RunbookStatus


class RunbookDataTests(unittest.TestCase):
    def test_runbooks_validate_and_cover_the_synthetic_service_set(self):
        data_path = Path(__file__).resolve().parents[1] / "data" / "runbooks.json"
        raw_runbooks = json.loads(data_path.read_text(encoding="utf-8"))
        runbooks = [Runbook.model_validate(record) for record in raw_runbooks]

        self.assertEqual(len(runbooks), 15)
        self.assertEqual(len({runbook.id for runbook in runbooks}), 15)
        self.assertEqual(
            set(Counter(runbook.service for runbook in runbooks).values()),
            {3},
        )
        self.assertEqual(
            sum(runbook.status == RunbookStatus.OUTDATED for runbook in runbooks),
            3,
        )
