"""Convert source runbooks and incidents into whole searchable documents."""

import json
from enum import Enum
from pathlib import Path
from typing import List, Type, TypeVar

from pydantic import Field

from incident_triage.models import Incident, Runbook, StrictModel


ROOT = Path(__file__).resolve().parents[2]
ModelT = TypeVar("ModelT", bound=StrictModel)


class DocumentType(str, Enum):
    RUNBOOK = "runbook"
    INCIDENT = "incident"


class DocumentMetadata(StrictModel):
    id: str = Field(min_length=1)
    type: DocumentType
    service: str = Field(min_length=1)
    status: str = Field(min_length=1)


class SearchDocument(StrictModel):
    page_content: str = Field(min_length=1)
    metadata: DocumentMetadata


def _load_records(path: Path, model_type: Type[ModelT]) -> List[ModelT]:
    with path.open(encoding="utf-8") as source:
        records = json.load(source)
    if not isinstance(records, list):
        raise ValueError("{} must contain a JSON array".format(path))
    return [model_type.model_validate(record) for record in records]


def _runbook_document(runbook: Runbook) -> SearchDocument:
    page_content = "\n".join(
        [
            "Title: {}".format(runbook.title),
            "Service: {}".format(runbook.service),
            "Symptoms:",
            *("- {}".format(symptom) for symptom in runbook.symptoms),
            "Steps:",
            *("- {}".format(step) for step in runbook.steps),
        ]
    )
    return SearchDocument(
        page_content=page_content,
        metadata=DocumentMetadata(
            id=runbook.id,
            type=DocumentType.RUNBOOK,
            service=runbook.service,
            status=runbook.status.value,
        ),
    )


def _incident_document(incident: Incident) -> SearchDocument:
    page_content = "\n".join(
        [
            "Title: {}".format(incident.title),
            "Service: {}".format(incident.service),
            "Symptoms:",
            *("- {}".format(symptom) for symptom in incident.symptoms),
            "Root cause: {}".format(incident.root_cause),
            "Resolution:",
            *("- {}".format(step) for step in incident.resolution_steps),
        ]
    )
    return SearchDocument(
        page_content=page_content,
        metadata=DocumentMetadata(
            id=incident.id,
            type=DocumentType.INCIDENT,
            service=incident.service,
            status="resolved",
        ),
    )


def load_documents(data_dir: Path = ROOT / "data") -> List[SearchDocument]:
    """Load and convert every runbook and incident into one searchable document."""
    runbooks = _load_records(data_dir / "runbooks.json", Runbook)
    incidents = _load_records(data_dir / "incidents.json", Incident)
    return [
        *(_runbook_document(runbook) for runbook in runbooks),
        *(_incident_document(incident) for incident in incidents),
    ]
