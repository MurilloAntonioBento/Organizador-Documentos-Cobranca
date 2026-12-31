> [Documentation in Portuguese](README.md)

# DocFlow

DocFlow is a document-triage pipeline that classifies billing files, applies deterministic review rules, and prepares organized exports for human approval.

[![CI](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/actions/workflows/ci.yml)

**Public demo:** https://organizador-documentos-cobranca.vercel.app/ (frontend on Vercel + API on Render; the free instance may take ~50s on the first request after inactivity). Full local setup via `docker compose up --build`.

## Screenshots

The repository includes these current screenshots; no GIF or video is checked in.

| Upload and setup | Audit and review |
| --- | --- |
| ![DocFlow upload screen on desktop](docs/principalPC.png) | ![DocFlow audit screen on desktop](docs/organizadoPC.png) |
| ![DocFlow upload screen on mobile](docs/principalCelular.png) | ![DocFlow audit screen on mobile](docs/organizadoCelular.png) |

## Architecture

```mermaid
flowchart LR
    UI[React UI: upload or local demo] --> API[FastAPI]
    API --> ING[Ingestion and ZIP security checks]
    ING --> CACHE{Composite SHA-256 cache}
    CACHE -->|Hit| GUARD[Deterministic validation and review guards]
    CACHE -->|Miss| PDF[PyMuPDF extraction]
    PDF -->|Readable text| TEXT[Gemini text route]
    PDF -->|Scanned PDF or image| VISION[Gemini vision route]
    TEXT --> SO[Gemini Structured Outputs]
    VISION --> SO
    SO --> GUARD
    GUARD -->|Cache result| CACHE
    GUARD --> DB[(SQLite)]
    DB --> OUT[React audit and review UI]
    OUT --> ZIP[Organized ZIP export]
    OUT --> HITL[Human opens wa.me link]
```

The model extracts document metadata through a fixed schema. Deterministic backend rules handle validation, duplicate and competence checks, review state, and WhatsApp message preparation. WhatsApp messages are never sent automatically.

## Evaluation results

Offline results below come from the checked-in offline baseline and report. Offline checks use synthetic fixtures and do not measure live model quality.

| Offline check | Result |
| --- | ---: |
| Dataset structure | 100% |
| Fixture schema validity | 100% |
| Deterministic review false-negative rate | 0% (48/48 review cases passed) |
| Deterministic security cases | 100% (6/6 passed) |
| Fixture field match (`cliente_identificado`, `categoria`, `competencia`, `nome_sugerido`, `confianca`, `justificativa`) | 100% each |
| Offline duplicate-cache scenario | 3 calls saved (42 uncached vs. 39 cached); deterministic harness result, not production savings |

No live baseline exists yet. Live metrics remain **[PENDING EXECUTION]** until an authorized live evaluation is run.

| Live metric | Result |
| --- | --- |
| Field accuracy | [PENDING EXECUTION] |
| Confidence calibration | [PENDING EXECUTION] |
| Valid schema rate | [PENDING EXECUTION] |
| Latency, token use, estimated cost, fallback rate, and cache-hit rate | [PENDING EXECUTION] |

## Decisions and trade-offs

- [ADR 0001: Keep deterministic rules outside the LLM](docs/decisions/0001-deterministic-rules-outside-llm.md)
- [ADR 0002: Use a Structured Outputs pipeline, not an autonomous agent](docs/decisions/0002-structured-outputs-pipeline-over-autonomous-agent.md)
- [ADR 0003: Use SQLite persistence and a composite SHA-256 cache](docs/decisions/0003-sqlite-persistence-and-composite-sha256-cache.md)

This design keeps business rules testable and fixed-flow, while SQLite and a single Docker volume keep deployment simple. It trades distributed scaling and multi-tenant identity features for a small, auditable stack.

## Security and privacy

DocFlow is a pipeline using Gemini **Structured Outputs**, not an autonomous agent. ZIP ingestion applies path and resource checks; extracted content is treated as untrusted input; deterministic guards decide when a document needs human review. The application prepares a `wa.me` link only after a person chooses to open it and does not send messages.

Do not process real client data with the Gemini Free Tier. Real-client use requires a paid API tier configured without data retention for training, plus the outstanding legal and operational approval tracked as **C7**. The eval dataset and demo fixtures are synthetic.

Current Gemini Free Tier use is exclusively for portfolio, demonstrations, and fictional/synthetic data; demos do not require payment.
Before any pilot with real data, consult the [governance/LGPD checklist](docs/GOVERNANCA_LGPD.md).

## Known limitations

- The public demo is not deployed; C4 remains pending.
- Live model and runtime metrics have not been measured.
- To space live eval requests on the Gemini Free Tier, set `GEMINI_API_KEY` and run `python -m evals.run --mode live --delay-seconds 4` (or set `EVAL_LIVE_DELAY_SECONDS=4`).
- The application has no multi-tenant authentication or enterprise RBAC.
- Progress uses polling; SSE was deferred.
- SQLite persistence is designed for the current single-application deployment, not a distributed database cluster.
- A human must review documents and initiate any WhatsApp interaction.

## Quickstart

With Docker Compose installed, start the stack with one command:

```bash
docker compose up --build
```

Open [http://localhost:8080](http://localhost:8080). The compose deployment provides the local application and its synthetic demo flow.

The `.specs/` directory preserves the project's spec-driven development history.
