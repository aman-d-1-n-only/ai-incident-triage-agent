"""Compare BM25 and embedding retrieval against the labeled eval alerts."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from incident_triage.bm25 import BM25Retriever
from incident_triage.embeddings import EmbeddingRetriever
from incident_triage.ingest import SearchDocument, load_documents
from incident_triage.models import EvalCase
from incident_triage.search import Retriever


ROOT = Path(__file__).resolve().parents[1]
K = 5


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    retrieved_doc_ids: tuple[str, ...]
    missing_doc_ids: tuple[str, ...]
    outdated_doc_ids: tuple[str, ...]
    recall: float
    reciprocal_rank: float


@dataclass(frozen=True)
class RetrievalMetrics:
    recall_at_k: float
    mrr: float
    outdated_rate: float
    case_results: tuple[CaseResult, ...]


def load_eval_cases(path: Path = ROOT / "evals" / "alerts.json") -> list[EvalCase]:
    with path.open(encoding="utf-8") as source:
        records = json.load(source)
    if not isinstance(records, list):
        raise ValueError("{} must contain a JSON array".format(path))
    return [EvalCase.model_validate(record) for record in records]


def evaluate_retriever(
    retriever: Retriever,
    cases: Sequence[EvalCase],
    documents: Sequence[SearchDocument],
    k: int = K,
) -> RetrievalMetrics:
    if k < 1:
        raise ValueError("k must be at least 1")
    answerable_cases = [case for case in cases if not case.is_unanswerable]
    if not answerable_cases:
        raise ValueError("evaluation requires at least one answerable case")

    document_by_id = {document.metadata.id: document for document in documents}
    case_results = []
    for case in answerable_cases:
        results = retriever.search(case.alert, k=k)
        retrieved_ids = tuple(result.id for result in results)
        retrieved_set = set(retrieved_ids)
        relevant_ids = set(case.relevant_doc_ids)
        missing_ids = tuple(
            doc_id for doc_id in case.relevant_doc_ids if doc_id not in retrieved_set
        )
        outdated_ids = tuple(
            doc_id
            for doc_id in retrieved_ids
            if doc_id in document_by_id
            and document_by_id[doc_id].metadata.status == "outdated"
        )
        reciprocal_rank = next(
            (
                1.0 / rank
                for rank, doc_id in enumerate(retrieved_ids, start=1)
                if doc_id in relevant_ids
            ),
            0.0,
        )
        case_results.append(
            CaseResult(
                case_id=case.id,
                retrieved_doc_ids=retrieved_ids,
                missing_doc_ids=missing_ids,
                outdated_doc_ids=outdated_ids,
                recall=len(relevant_ids & retrieved_set) / len(relevant_ids),
                reciprocal_rank=reciprocal_rank,
            )
        )

    count = len(case_results)
    return RetrievalMetrics(
        recall_at_k=sum(result.recall for result in case_results) / count,
        mrr=sum(result.reciprocal_rank for result in case_results) / count,
        outdated_rate=sum(bool(result.outdated_doc_ids) for result in case_results)
        / count,
        case_results=tuple(case_results),
    )


def main() -> None:
    documents = load_documents()
    cases = load_eval_cases()
    retrievers = (
        ("BM25", BM25Retriever(documents)),
        ("Embeddings", EmbeddingRetriever(documents)),
    )

    print("| Retriever | Recall@5 | MRR | Outdated rate |")
    print("| --- | ---: | ---: | ---: |")
    for name, retriever in retrievers:
        metrics = evaluate_retriever(retriever, cases, documents)
        print(
            "| {} | {:.1%} | {:.3f} | {:.1%} |".format(
                name,
                metrics.recall_at_k,
                metrics.mrr,
                metrics.outdated_rate,
            )
        )
        for result in metrics.case_results:
            if result.missing_doc_ids or result.outdated_doc_ids:
                print(
                    "- {} {}: top-{} {}; missing {}; outdated retrieved {}".format(
                        name,
                        result.case_id,
                        K,
                        ", ".join(result.retrieved_doc_ids) or "none",
                        ", ".join(result.missing_doc_ids) or "none",
                        ", ".join(result.outdated_doc_ids) or "none",
                    )
                )


if __name__ == "__main__":
    main()
