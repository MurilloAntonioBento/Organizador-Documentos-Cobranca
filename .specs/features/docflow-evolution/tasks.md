# DocFlow Cobrança Evolution Tasks

**Approved**: 2026-12-29 - user: "Você é um Engenheiro de Software Sênior implementando a **Fase 5 completa** (`S9` + `S13`) do projeto **DocFlow Cobrança**, seguindo rigorosamente `.specs/features/docflow-evolution/`."

**Slice gate**: `python -m pytest -v backend/tests && npm --prefix frontend test -- --run --reporter=verbose`
**Run backend**: `python -m pytest -v backend/tests`
**Run frontend**: `npm --prefix frontend test -- --run --reporter=verbose`
**Build activation**:
- S1-S2: `pytest -v backend/tests; npm --prefix frontend test -- --run --reporter=verbose`
- S3-S4/S11: backend/frontend tests + `npm --prefix frontend run typecheck; npm --prefix frontend run build; docker compose build`
- S6-S7: adiciona `python -m evals.run --mode offline` e as ferramentas de regressão da Fase 3
- S8/S12-S13: matriz completa abaixo a partir da conclusão de `INFRA-07` e do gate da Fase 3
**Build**: `python -m pytest -v backend/tests; npm --prefix frontend test -- --run --reporter=verbose; npm --prefix frontend run typecheck; npm --prefix frontend run build; ruff check backend; mypy backend/app; docker compose build; python scripts/check_openapi_types.py; pip-audit -r backend/requirements.txt; npm --prefix frontend audit`

> Organizado por PR/branch independente (Fase 1 → Fase 5) para execução incremental (incluindo implementação da Fase 1 em outra ferramenta).

## Slices

- [x] **S1** Fase 1 hygiene, config path fix, brand alignment, README fixes and screenshot guide draft - HYG-01, HYG-02, HYG-03, HYG-04, HYG-05
  Branch: `chore/phase1-hygiene-docs` (PR 1)
  Where: `.gitignore`, `backend/app/config.py`, `README.md`, `docs/screenshot-guide.md`
  Nota: PR 1b (`chore/phase1-env-and-model`) fecha C1 após confirmação do usuário de que `.env` e `backend/.env` tinham hashes SHA-256 idênticos e remove a cópia da raiz. O modelo selecionado pelo usuário (`gemini-3.5-flash-lite`) é padronizado nos valores ativos; C2 permanece `[HUMAN-ONLY]` pendente de validação na documentação oficial antes da release.

- [x] **S2** Fase 1 backend: dead code removal, review guard and post-edit WhatsApp state - HYG-06, BUG-01, BUG-03
  Branch: `fix/phase1-review-and-ui` (PR 2)
  Where: `backend/app/domain/rules.py`, `backend/app/services/pipeline.py`, `backend/app/schemas.py`, `backend/app/api/routes.py`

- [x] **S10** Fase 1 UI: WhatsApp warning, audit badge/cards and accessible states - BUG-02, UI-01, UI-02, XCT-04
  Branch: `fix/phase1-review-and-ui` (PR 2, combined with S2)
  Where: `frontend/src/components/AuditTable.tsx`, `frontend/src/components/WhatsAppCard.tsx`, `frontend/src/types/batch.ts`, `frontend/src/index.css`

- [x] **S3** Fase 2 Docker Compose packaging, SQLite persistence and reconciled batch deletion - INFRA-01, INFRA-02, INFRA-03
  Branch: `feat/phase2-infra-demo-ci` (combined Phase 2 PR)
  Where: `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `backend/app/config.py`, `backend/app/services/storage.py`

- [x] **S4** Fase 2 demo and IP rate limit - INFRA-05, INFRA-06
  Branch: `feat/phase2-infra-demo-ci` (combined Phase 2 PR)
  Where: `backend/app/api/routes.py`, `backend/fixtures/demo/`, `backend/app/config.py`, `frontend/src/components/UploadDropzone.tsx`

- [x] **S11** Fase 2 full CI, supply chain and OpenAPI contract - INFRA-07, XCT-02, XCT-03
  Branch: `feat/phase2-infra-demo-ci` (combined Phase 2 PR)
  Where: `.github/workflows/ci.yml`, `.github/dependabot.yml`, `backend/requirements.txt`, `backend/pyproject.toml`, `frontend/package.json`

- [ ] **S5** Fase 2 optional isolated SSE progress stream (deferred per Q4) - INFRA-04
  Branch: `feat/phase2-sse-progress` (opcional)

- [x] **S6** Fase 3 synthetic eval dataset, offline and live runner and CI regression gate - EVAL-01, EVAL-02, EVAL-03
  Branch: `feat/phase3-evals-observability` (combined Phase 3 PR)
  Where: `evals/`, `.github/workflows/ci.yml`

- [x] **S7** Fase 3 structured JSON logs, telemetry and composite hash cache - EVAL-04, EVAL-05, EVAL-06
  Branch: `feat/phase3-evals-observability` (combined Phase 3 PR)
  Where: `backend/app/services/gemini_classifier.py`, `backend/app/services/pipeline.py`, `backend/app/services/telemetry.py`, `backend/app/services/storage.py`

- [x] **S8** Fase 4 backend security: prompt injection, strict outputs, resource limits and HITL - SEC-01, SEC-02, SEC-03, SEC-04
  Branch: `feat/phase4-security-lgpd` (PR 7, combined with S12)
  Where: `backend/app/services/gemini_classifier.py`, `backend/app/schemas.py`, `backend/app/domain/sanitizer.py`, `backend/app/services/zip_exporter.py`, `backend/app/services/pdf_extractor.py`, `backend/app/services/pipeline.py`, `backend/app/config.py`

- [x] **S12** Fase 4 LGPD UI/docs and deletion/privacy warnings - SEC-05
  Branch: `feat/phase4-security-lgpd` (PR 7, combined with S8)
  Where: `frontend/src/components/UploadDropzone.tsx`, `frontend/src/components/ConfigPanel.tsx`, `README.md`

- [x] **S9** Fase 5 Portuguese README with English mirror, ADRs and pilot/showcase drafts - DOCS-01, DOCS-02, DOCS-03, XCT-05
  Branch: `docs/phase5-engineering-docs` (PR 8)
  Where: `README.md`, `README.en.md`, `docs/decisions/`, `docs/pilot-playbook.md`, `docs/showcase-checklist.md`

- [x] **S13** Fase 5 release governance and changelog - XCT-01
  Branch: `chore/phase5-releases` (PR 8b)
  Where: `CHANGELOG.md`, GitHub Releases

## Run proofs

**Run HYG-01-HYG-06**: `pytest -v backend/tests/test_domain_*.py backend/tests/test_api_*.py; npm --prefix frontend test -- --run --reporter=verbose -t "HYG-|BUG-|UI-|XCT-04"` prints requirement-named test names for repository hygiene and Phase 1.
**Run BUG-01**: `pytest -v backend/tests/test_domain_rules.py -k "BUG-01"`
**Run BUG-02**: `npm --prefix frontend test -- --run --reporter=verbose -t "BUG-02"`
**Run BUG-03**: `pytest -v backend/tests/test_api_pipeline_and_audit.py -k "BUG-03"`
**Run UI-01**: `npm --prefix frontend test -- --run --reporter=verbose -t "UI-01"`
**Run UI-02**: `npm --prefix frontend test -- --run --reporter=verbose -t "UI-02"`
**Run INFRA-01-INFRA-03**: `python -m pytest -v backend/tests/test_infra_storage.py; docker compose build`
**Run INFRA-02**: `python -m pytest -v backend/tests/test_infra_storage.py -k "INFRA_02"`
**Run INFRA-03**: `python -m pytest -v backend/tests/test_infra_storage.py -k "INFRA_03"; npm --prefix frontend test -- --run --reporter=verbose -t "INFRA-03"`
**Run INFRA-05**: `python -m pytest -v backend/tests/test_infra_demo_and_rate_limit.py -k "INFRA_05"; npm --prefix frontend test -- --run --reporter=verbose -t "INFRA-05"`
**Run INFRA-06**: `python -m pytest -v backend/tests/test_infra_demo_and_rate_limit.py -k "INFRA_06"`
**Run INFRA-07-XCT-03**: `python -m pytest -v backend/tests; npm --prefix frontend test -- --run --reporter=verbose; ruff check backend; mypy backend/app; npm --prefix frontend run typecheck; npm --prefix frontend run build; docker compose build; python scripts/check_openapi_types.py; pip-audit -r backend/requirements.txt; npm --prefix frontend audit`
**Run EVAL-01-EVAL-03**: `python -m evals.run --mode offline`
**Run EVAL-04-EVAL-06**: `pytest -v backend/tests/test_gemini_classifier.py backend/tests/test_api_pipeline_and_audit.py -k "EVAL-04 or EVAL-05 or EVAL-06"`
**Run SEC-01-SEC-04**: `python -m pytest -v backend/tests/test_gemini_classifier.py backend/tests/test_domain_sanitizer.py backend/tests/test_security_and_health.py backend/tests/test_api_pipeline_and_audit.py backend/tests/test_api_ingestion.py backend/tests/test_api_export_and_lifecycle.py backend/tests/test_config.py -k "SEC_01 or SEC_02 or SEC_03 or SEC_04"`
**Run SEC-05**: `python -m pytest -v backend/tests/test_security_and_health.py; python -m pytest -v backend/tests/test_eval_observability.py -k "SEC_05"; npm --prefix frontend test -- --run --reporter=verbose -t "SEC-05"`

## Checks

Gates `[HUMAN-ONLY]` que testes automatizados não substituem:

**C1** - Conferência dos hashes locais de `.env` e `backend/.env` (sem exibir conteúdo) antes de remover `.env` da raiz (HYG-02) — **concluído**
Proof: usuário confirmou que `sha256sum .env backend/.env` produziu hashes idênticos (`2a90c03bfc79e6fc5ade8d477d261316fc22e956c4ba22c8448e9c74ba1de3e0`); `.env` da raiz removido e `backend/.env` preservado.

**C2** - Verificação oficial de que `gemini-3.5-flash-lite` é o ID ativo de `GEMINI_MODEL` na documentação do Google AI Studio — **pendente antes da release** (HYG-04)
Proof: o usuário selecionou `gemini-3.5-flash-lite` para padronização neste PR; a confirmação na documentação oficial ainda não foi realizada.

**C3** - Recaptura de screenshots desktop/mobile (revisão humana real) e GIF/vídeo de 20–30 s seguindo `docs/screenshot-guide.md` (HYG-05)
Proof: arquivos atualizados em `docs/` pós PR 2

**C4** - Escolha do provedor de backend Docker (com volume persistente SQLite), configuração de Vercel + secrets da demo pública (INFRA-06)
Proof: URL pública funcional confirmada pelo usuário pós PR 4

**C5** - Ativação do GitHub Secret Scanning nas configurações de segurança do repositório (XCT-02)
Proof: confirmação na UI do GitHub pós PR 4

**C6** - Execução opcional `--mode live` de `python -m evals.run` com API key real para baseline oficial (EVAL-02)
Proof: relatório gerado em `evals/reports/` pós PR 5

**C7** - Decisão jurídica/operacional de LGPD, tier pago sem retenção para treino e piloto gratuito de 2 semanas com 1–2 escritórios (com assistência dos pais/responsáveis para termos/contratos) (SEC-05, DOCS-03)
Proof: confirmação do usuário pós PR 8 (métricas entram no README apenas se realmente medidas)

**C8** - Vitrine no GitHub (description EN, topics, link da demo, pin) e 1 post técnico em inglês no LinkedIn (XCT-05)
Proof: publicação externa confirmada pelo usuário pós PR 8

## Handoff

**Settled mid-build:** none
**Dispatched:** Cold Plan Reviewer (`4d0b99f9-6010-4540-bde8-ac6782ba6895`) — returned 0 Blockers, 7 Majors (todos resolvidos em `review.md` e `design.md`).
**Walked:** none (implementação não iniciada)
