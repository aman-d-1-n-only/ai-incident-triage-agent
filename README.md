# AI Incident Triage Agent

### Product

Given an operational alert, the assistant returns a severity, a likely cause, similar past incidents, suggested investigation steps, and citations to theevidence it used. If it does not have enough evidence, it should say so.

### User

The primary user is the on-call engineer investigating an alert.

### Input

An alert containing the affected service, a short summary, observed symptoms,
impact, and any available metrics.

### Output

A triage response containing severity, suspected cause, relevant past
incidents, suggested steps, cited document IDs, confidence, and an explicit
"I don't know" outcome when evidence is insufficient.

### Out of scope

- The assistant will not execute a fix or change production systems.
- The assistant will not replace the on-call engineer's judgment or make the final incident decision.
