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

## Data contracts

Pydantic models define the shape and basic validity rules for each record:

- `Alert` is the incoming signal: service, symptoms, impact, timestamp, and
  optional metrics.
- `Incident` records what happened previously, including severity, symptoms, root cause, and resolution steps.
- `Runbook` contains service-specific guidance, symptoms, steps, and whether the guidance is current or outdated.
- `TriageResult` is the assistant's response, with severity, suspected cause, suggested steps, cited document IDs, confidence from 0 to 1, and an explicit unknown state with a reason.

Pydantic validates records against these contracts so malformed inputs and
responses can be caught by the application.

## Validation

Install the dependencies and run the model tests:

```bash
python3 -m pip install -r requirements.txt
PYTHONPATH=src python3 -m unittest discover -s tests
```
