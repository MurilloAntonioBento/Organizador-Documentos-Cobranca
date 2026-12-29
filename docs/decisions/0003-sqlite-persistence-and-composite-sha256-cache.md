# ADR 0003: Use SQLite persistence and a composite SHA-256 cache

- **Status:** Accepted
- **Decision:** Persist application state in SQLite on the Docker volume and key cached classifications by a composite SHA-256 value.

## Context

The application needs persistent batches, document state, and classification results without adding an external database service. A file hash alone is insufficient: classification also depends on the reference competence, file extension, model, and prompt version.

## Alternatives considered

- Keep all application state in memory.
- Add PostgreSQL or another separately operated database for the current deployment.
- Cache by file-content hash alone.

These options either lose state on restart, add deployment complexity, or risk reusing an outdated classification.

## Consequences

SQLite keeps persistence local to the Compose volume and supports the current deployment scale. The cache key is computed as `sha256(f"{file_sha256}|{competencia_referencia}|{extension.lower()}|{model_id}|{PROMPT_VERSION}")`, so changing any classification input selects a different entry. A future deployment that needs multiple application instances may require a different persistence strategy.

**Source:** [SQLite and cache design](../../.specs/features/docflow-evolution/design.md#3-persistent-sqlite-batch--sha-256-cache-store), [project decisions](../../.specs/STATE.md#decisions).
