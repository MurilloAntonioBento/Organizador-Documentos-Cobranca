# DocFlow pilot playbook (draft)

**Status:** Draft for a `[HUMAN-ONLY]` decision. This document does not approve or start a pilot.

## Before the pilot

- Confirm C7 with the responsible adults and obtain local legal and operational review.
- Select 1–2 local accounting offices and agree on a free, two-week validation scope.
- Use only protected, access-controlled data with the office's explicit authorization.
- Use a paid API tier configured without retention of submitted data for training. Do not use the Gemini Free Tier with real client data.
- Have parents or legal guardians assist with reviewing and signing any required terms or contracts.
- Agree on deletion, access, incident handling, and a stop procedure before processing any documents.
- Prepare synthetic test files first and verify the review, export, and deletion flows.

## Two-week outline

| Period | Activity |
| --- | --- |
| Before day 1 | Complete approvals, access controls, participant briefing, and synthetic-flow checks. |
| Week 1 | Walk through a small, authorized workflow with office staff present. Record issues without copying personal data into project notes. |
| Week 2 | Repeat only the approved workflow, review usability and safety concerns with participants, then stop processing and follow the agreed retention/deletion procedure. |
| Closeout | Summarize observed issues and participant feedback without including client data. Decide with the office whether any further validation is appropriate. |

## Measurement and reporting

Define each measure with the participating office before the pilot, record how it was measured, and keep source data protected. Do not infer productivity or accuracy from anecdotes. Pilot metrics enter `README.md` only when they were actually measured and approved for publication.

## Stop conditions

Stop the pilot if authorization, paid-tier/no-training-retention configuration, access protection, or human review cannot be confirmed; if unapproved data is submitted; or if a participant reports a privacy or safety concern. Escalate through the office's agreed process and do not resume without human approval.

**Governance reference:** [C7](../.specs/features/docflow-evolution/tasks.md).
