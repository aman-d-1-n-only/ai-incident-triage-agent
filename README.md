# AI Incident Triage Agent

### Product

Given an operational alert, the assistant returns a severity, a likely cause, similar past incidents, suggested investigation steps, and citations to the evidence it used. If it does not have enough evidence, it should say so.

### User

The primary user is the on-call engineer investigating an alert.

### Input

An alert containing the affected service, a short summary, observed symptoms, impact, and any available metrics.

### Output

A triage response containing severity, suspected cause, relevant past
incidents, suggested steps, cited document IDs, confidence, and an explicit
"I don't know" outcome when evidence is insufficient.

### Out of scope

- The assistant will not execute a fix or change production systems.
- The assistant will not replace the on-call engineer's judgment or make the final incident decision.

## Synthetic data

The runbooks in `data/runbooks.json` are fictional examples created for this project. They cover five services and include a few explicitly outdated documents so triage must consider document freshness as well as symptom similarity. `data/incidents.json` contains 30 fictional past incidents. Some incidents have overlapping symptoms but different root causes, so symptom similarity alone is not enough to identify the right explanation.

## Evaluation set

`evals/alerts.json` contains 25 labeled synthetic alerts: 20 answerable from the included documents and 5 deliberately unanswerable. Each answerable case has an expected severity, root cause, relevant document IDs, and rationale. Outdated documents that should be warned about, not followed, are tracked separately in `should_warn_doc_ids`.

The evaluation labels include severity rationale based on measured blast
radius and user impact; alert impact is not a direct lookup for severity.
Documents in `should_warn_doc_ids` are outdated guidance that should be
flagged, not rewarded as relevant retrieval.

Three cases are deliberately difficult:

- `EVAL-004`: payment latency could point to a processor or database problem;
  high transaction lock waits, with normal pool-acquire and processor metrics,
  point to a reporting-query lock.
- `EVAL-007`: login failures overlap between expired signing keys and provider outages; provider timeouts and the absence of key mismatches matter.
- `EVAL-018`: queue lag could come from retries, partition skew, or excess
  producer load; normal retries, balanced partitions, and doubled backfill
  traffic point to the producer burst.

### Current limitations

This is a small, synthetic, hand-authored benchmark, not a representative
sample of production alerts. The paraphrases and near-miss cases are still
synthetic, and severity labels have not been independently reviewed. Treat
results as a starting point, not as evidence of production-level accuracy.

## Data contracts

Pydantic models define the shape and basic validity rules for each record:

- `Alert` is the incoming signal: service, symptoms, impact, timestamp, and
  optional metrics.
- `Incident` records what happened previously, including severity, symptoms, root cause, and resolution steps.
- `Runbook` contains service-specific guidance, symptoms, steps, and whether the guidance is current or outdated.
- `TriageResult` is the assistant's response, with severity, suspected cause, suggested steps, cited document IDs, confidence from 0 to 1, and an explicit unknown state with a reason.
- `EvalCase` pairs an alert with expected labels, relevant document IDs,
  warning-only document IDs, and whether the case is answerable from the
  available data.

Pydantic validates records against these contracts so malformed inputs and
responses can be caught by the application.

## Document ingestion

`src/incident_triage/ingest.py` turns each runbook and incident into one whole search document; these short documents are not chunked. The searchable text contains the title, service, symptoms, and runbook steps or incident cause and resolution. Metadata keeps the document ID, type, service, and status. Runbook status is preserved (`current` or `outdated`); past incident records use `resolved`.

## Keyword retrieval

`BM25Retriever` ranks whole documents by token overlap with an alert. It
lowercases and tokenizes text before indexing; the shared alert query includes only service, summary, symptoms, and metrics. Results contain document IDs and BM25 scores. BM25 scores are ranking signals, not confidence probabilities.

## Embedding retrieval

`EmbeddingRetriever` uses the local `BAAI/bge-small-en-v1.5` model (384-
dimensional vectors; 512-token input limit) and NumPy cosine similarity.
Weights download once; inference runs locally without an API key or vector
database. Longer inputs are truncated; ingestion does not yet detect or chunk
them.

### Baseline retrieval evaluation

Run `PYTHONPATH=src python evals/run_retrieval.py` to reproduce the comparison. It evaluates the 20 answerable alerts; the 5 unanswerable alerts are excluded because they have no relevant documents to retrieve. Recall@5 is averaged per alert (relevant documents found divided by relevant documents labeled), and MRR is the average reciprocal rank of the first relevant result. Outdated rate is the share of answerable alerts whose top five contain at least one outdated runbook.

| Retriever | Recall@5 | MRR | Outdated rate |
| --- | ---: | ---: | ---: |
| BM25 | 82.5% | 0.838 | 15.0% |
| Embeddings | 95.0% | 0.925 | 45.0% |

The embedding model retrieves more relevant documents overall, but its higher outdated rate shows that semantic similarity alone does not ensure safe, current guidance.

Three retrieval failures illustrate the tradeoffs:

- `EVAL-001`: BM25 misses both relevant documents. The alert says “provider,”
  “acquirer,” and “504,” while those documents use “processor”; keyword
  matching does not bridge the vocabulary difference. Embeddings retrieve
  both relevant documents for this alert.
- `EVAL-002`: BM25 finds the matching incident first but misses the relevant
  runbook. The alert describes waiting for a “database slot” and a
  “connection-acquire” histogram, while the runbook says “database pool wait.”
  Different wording affects lexical ranking even when the symptoms overlap.
- `EVAL-016`: BM25 finds `RB-QUE-01` at rank 5, while embeddings miss both
  labeled documents and place outdated `RB-QUE-03` in the top five. The stale
  runbook's generic consumer-lag wording is semantically close, but similarity
  does not account for freshness.

These are small synthetic-baseline results, not production quality claims.
They measure document retrieval only, not the accuracy of a generated triage answer.

## Validation

Python 3.11 or newer is required. The project development version is recorded
in `.python-version`. Create a virtual environment with that Python version,
then install dependencies and run the tests:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
PYTHONPATH=src python -m unittest discover -s tests
```

If you use a different Python 3.11+ version, replace `python3.13` with its
executable name.
