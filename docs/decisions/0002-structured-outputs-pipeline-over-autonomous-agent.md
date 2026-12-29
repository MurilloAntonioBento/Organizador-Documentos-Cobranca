# ADR 0002: Use a Structured Outputs pipeline, not an autonomous agent

- **Status:** Accepted
- **Decision:** Keep document classification as a fixed pipeline using Gemini Structured Outputs. Do not introduce an autonomous agent.

## Context

DocFlow has a bounded workflow: ingest files, extract or inspect their contents, classify metadata, apply deterministic guards, persist results, and wait for a person to act. The project specification explicitly excludes autonomous WhatsApp sending.

## Alternatives considered

- Use an agent loop to choose and execute workflow steps.
- Let the model perform review, persistence, or external actions.

These approaches add cost, latency, and action risk without a required workflow benefit.

## Consequences

The model returns schema-bound metadata, while deterministic backend checks control review and output. A person reviews results and explicitly opens the prepared `wa.me` link; the application does not send messages.

**Source:** [Evolution design](../../.specs/features/docflow-evolution/design.md#architecture-overview), [security and human-review requirements](../../.specs/features/docflow-evolution/spec.md#must-never).
