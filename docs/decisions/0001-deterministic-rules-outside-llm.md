# ADR 0001: Keep deterministic rules outside the LLM

- **Status:** Accepted
- **Decision:** Keep business rules in the backend domain layer; use the LLM only to extract document metadata.

## Context

Duplicate detection, competence checks, checklist state, review requirements, and WhatsApp message preparation must produce consistent outcomes across initial classification and manual edits. `.specs/STATE.md` records this as AD-002.

## Alternatives considered

- Ask the model to make business decisions along with extraction.
- Reimplement rules in the frontend.

Both alternatives make outcomes harder to reproduce and keep consistent.

## Consequences

Backend rules remain directly testable and are the single source of truth for the UI and exports. The pipeline has explicit validation steps after model output, and business-rule changes must be maintained in the backend domain layer.

**Source:** [Project decision AD-002](../../.specs/STATE.md#decisions), [evolution design](../../.specs/features/docflow-evolution/design.md#architecture-overview).
