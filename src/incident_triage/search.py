"""Shared query and result types for incident-document retrieval."""

from typing import List, Protocol

from incident_triage.models import Alert, StrictModel


class SearchResult(StrictModel):
    id: str
    score: float


class Retriever(Protocol):
    def search(self, alert: Alert, k: int = 5) -> List[SearchResult]:
        ...


def build_alert_query(alert: Alert) -> str:
    parts = [alert.service, alert.summary, *alert.symptoms]
    parts.extend(
        "{} {}".format(name, value)
        for name, value in sorted(alert.metrics.items())
    )
    return " ".join(parts)
