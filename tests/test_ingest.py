import json
import unittest
from pathlib import Path

from incident_triage.ingest import DocumentType, load_documents


class IngestionTests(unittest.TestCase):
    def test_ingestion_creates_one_search_document_per_source(self):
        documents = load_documents()

        self.assertEqual(len(documents), 45)
        self.assertEqual(len({document.metadata.id for document in documents}), 45)
        self.assertEqual(
            sum(
                document.metadata.type == DocumentType.RUNBOOK
                for document in documents
            ),
            15,
        )
        self.assertEqual(
            sum(
                document.metadata.type == DocumentType.INCIDENT
                for document in documents
            ),
            30,
        )

    def test_metadata_and_page_content_preserve_source_fields(self):
        root = Path(__file__).resolve().parents[1]
        with (root / "data" / "runbooks.json").open(encoding="utf-8") as source:
            runbooks = json.load(source)
        with (root / "data" / "incidents.json").open(encoding="utf-8") as source:
            incidents = json.load(source)

        documents_by_id = {
            document.metadata.id: document for document in load_documents()
        }

        for runbook in runbooks:
            document = documents_by_id[runbook["id"]]
            self.assertEqual(document.metadata.type, DocumentType.RUNBOOK)
            self.assertEqual(document.metadata.service, runbook["service"])
            self.assertEqual(document.metadata.status, runbook["status"])
            self.assertLess(
                document.page_content.index("Title:"),
                document.page_content.index("Service:"),
            )
            self.assertLess(
                document.page_content.index("Service:"),
                document.page_content.index("Symptoms:"),
            )
            self.assertLess(
                document.page_content.index("Symptoms:"),
                document.page_content.index("Steps:"),
            )
            source_fields = (
                [runbook["title"], runbook["service"]]
                + runbook["symptoms"]
                + runbook["steps"]
            )
            for item in source_fields:
                self.assertIn(item, document.page_content)
            self.assertNotIn(runbook["id"], document.page_content)

        for incident in incidents:
            document = documents_by_id[incident["id"]]
            self.assertEqual(document.metadata.type, DocumentType.INCIDENT)
            self.assertEqual(document.metadata.service, incident["service"])
            self.assertEqual(document.metadata.status, "resolved")
            self.assertLess(
                document.page_content.index("Symptoms:"),
                document.page_content.index("Root cause:"),
            )
            self.assertLess(
                document.page_content.index("Root cause:"),
                document.page_content.index("Resolution:"),
            )
            source_fields = (
                [incident["title"], incident["service"], incident["root_cause"]]
                + incident["symptoms"]
                + incident["resolution_steps"]
            )
            for item in source_fields:
                self.assertIn(item, document.page_content)
            self.assertNotIn(incident["id"], document.page_content)
