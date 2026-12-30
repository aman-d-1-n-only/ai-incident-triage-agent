"""Keyword retrieval using BM25."""

import re
from typing import List, Sequence

from rank_bm25 import BM25Okapi

from incident_triage.ingest import SearchDocument
from incident_triage.models import Alert
from incident_triage.search import SearchResult, build_alert_query


TOKEN_PATTERN = re.compile(r"(?u)[^\W_]+(?:[_-][^\W_]+)*")


def tokenize_text(text: str) -> List[str]:
    return TOKEN_PATTERN.findall(text.casefold())


class BM25Retriever:
    def __init__(self, documents: Sequence[SearchDocument]) -> None:
        if not documents:
            raise ValueError("BM25Retriever requires at least one document")
        self.documents = tuple(documents)
        tokenized_documents = [
            tokenize_text(document.page_content) for document in self.documents
        ]
        self.index = BM25Okapi(tokenized_documents)

    def search(self, alert: Alert, k: int = 5) -> List[SearchResult]:
        if k < 1:
            raise ValueError("k must be at least 1")
        query_tokens = tokenize_text(build_alert_query(alert))
        if not query_tokens:
            return []

        scores = self.index.get_scores(query_tokens)
        ranked_indexes = sorted(
            range(len(self.documents)),
            key=lambda index: (-scores[index], index),
        )[:k]
        return [
            SearchResult(
                id=self.documents[index].metadata.id,
                score=float(scores[index]),
            )
            for index in ranked_indexes
        ]
