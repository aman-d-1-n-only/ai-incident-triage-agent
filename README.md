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

`evals/alerts.json` contains 25 labeled synthetic alerts: 20 answerable from the included documents and 5 deliberately unanswerable. Each answerable case has an expected severity, root cause, relevant document IDs, and rationale. Every unanswerable case has no expected cause or severity and cites no relevant documents.

Three cases are deliberately difficult:

- `EVAL-004`: payment latency could point to either database or processor
  problems; pool-wait and processor-timeout metrics distinguish them.
- `EVAL-007`: login failures overlap between expired signing keys and provider outages; provider timeouts and the absence of key mismatches matter.
- `EVAL-018`: queue lag overlaps between poison-message retries and partition imbalance; retry counts and per-partition traffic distinguish the causes.

### Current limitations

This is a small, synthetic, hand-authored benchmark, not a representative sample of production alerts. Some answerable alerts reuse wording from the source documents, and most unanswerable alerts describe entirely new topics; both can make retrieval and abstention look easier than they are in practice. Severity labels are subjective and have not been independently reviewed. Treat results as a starting point, not as evidence of production-level accuracy.

## Data contracts

Pydantic models define the shape and basic validity rules for each record:

- `Alert` is the incoming signal: service, symptoms, impact, timestamp, and
  optional metrics.
- `Incident` records what happened previously, including severity, symptoms, root cause, and resolution steps.
- `Runbook` contains service-specific guidance, symptoms, steps, and whether the guidance is current or outdated.
- `TriageResult` is the assistant's response, with severity, suspected cause, suggested steps, cited document IDs, confidence from 0 to 1, and an explicit unknown state with a reason.
- `EvalCase` pairs an alert with expected labels, relevant document IDs, and whether the case is answerable from the available data.

Pydantic validates records against these contracts so malformed inputs and
responses can be caught by the application.

## Validation

Install the dependencies and run the model tests:

```bash
python3 -m pip install -r requirements.txt
PYTHONPATH=src python3 -m unittest discover -s tests
```
