# DocFlow Cobrança Evolution Specification

**Approved**: 2026-12-29 - user: "Decisões Q1–Q7 aprovadas conforme abaixo."
**Approved**: 2026-12-29 - user: "Você é um Engenheiro de Software Sênior implementando a **Fase 5 completa** (`S9` + `S13`) do projeto **DocFlow Cobrança**, seguindo rigorosamente `.specs/features/docflow-evolution/`."

## Problem Statement

O MVP do **Organizador de Documentos e Cobrança** (`DocFlow Cobrança`) já opera ponta a ponta com FastAPI, React + Vite e Gemini Structured Outputs, mas ainda apresenta lacunas que impedem uso confiável em portfólio técnico e em pilotos reais:

1. Higiene e documentação desalinhadas com o repositório real (`README.md` com `git clone` incompleto, link genérico do Google AI Studio, atributos `alt` incorretos, árvore desatualizada, falta `.pytest-tmp/` no `.gitignore`, `env_file=".env"` dependente de `cwd`, função morta `basic_recompute_batch` e divergência de `GEMINI_MODEL` entre `config.py`, `.env.example`, `gemini_classifier.py`, `conftest.py`, `README.md` e `AD-003`).
2. Bug lógico de revisão humana: documentos classificados como `"Cliente Não Identificado"` com confiança `>= 80%` recebem status `classified` e podem gerar mensagens `"Olá, Cliente Não Identificado!"` sem trava.
3. Problemas de responsividade e leitura na tabela de auditoria (aviso de duplicidade quebrando a coluna `ORIGINAL` no desktop e tabela cortada horizontalmente em `< 640px`).
4. Ausência de containerização (`Dockerfile`/`docker-compose.yml`), persistência real (lotes vivem apenas em memória), demo pública sem consumo de cota, suíte de avaliação (`evals/`) reprodutível, logs estruturados de telemetria/custo, cache SHA-256, hardening contra *prompt injection* e governança de supply chain.

## Goals

- [ ] **G1 (Fase 1)**: Eliminar inconsistências de documentação, higiene do repositório, função morta confirmada, bug lógico de `"Cliente Não Identificado"` e quebras visuais desktop/mobile.
- [ ] **G2 (Fase 2)**: Permitir subir todo o stack com `docker compose up --build`, persistir lotes/itens/presets/correções em SQLite (volume Docker), reconciliar exclusões entre banco e disco sem deixar cache referenciado, e oferecer demo pública de 1 clique com custo zero de API.
- [ ] **G3 (Fase 3)**: Medir qualidade e custo de forma reprodutível via `evals/` 100% sintético (40–60 documentos), cache SHA-256, logs JSON sem PII e gate de regressão offline no CI. (Métricas finais: `[PENDING EXECUTION]`.)
- [ ] **G4 (Fase 4)**: Endurecer o pipeline contra *prompt injection*, saídas inseguras e abuso de recursos, mantendo honestidade técnica (pipeline com *Structured Outputs*, não agente autônomo) e barreira *Human-in-the-Loop* para WhatsApp.
- [ ] **G5 (Fase 5)**: Publicar `README.md` de engenharia em português, com espelho em inglês (`README.en.md`), ADRs curtos em `docs/decisions/` e roteiro de piloto real (`[HUMAN-ONLY]`).

## Out of Scope

Explicitamente excluído para evitar *scope creep* e *over-engineering*:

| Feature | Reason |
| --- | --- |
| Kubernetes, Helm, Terraform ou orquestração distribuída | O escopo alvo é uma aplicação web enxuta com `docker compose`. |
| Microserviços ou filas distribuídas (Kafka/RabbitMQ/Celery) | O pipeline assíncrono em processo + SQLite local atende o volume de lotes atual. |
| Agente autônomo com envio automático de WhatsApp | Viola a barreira *Human-in-the-Loop* obrigatória; cobrança sempre exige revisão humana. |
| Autenticação multi-tenant completa / OAuth / RBAC corporativo | Fora do escopo de portfólio e piloto de 1–2 escritórios com chave dedicada. |
| Integração com Google Drive, SharePoint ou ERP contábil | Candidato futuro pós-validação com usuários reais. |
| Renomear o repositório no GitHub | Mantido como `Organizador-Documentos-Cobranca` para não quebrar links existentes (Q1). |
| Dados reais, CPFs, CNPJs, boletos ou NFs reais em `evals/` ou exemplos | Proibido por LGPD e segurança; datasets serão 100% sintéticos. |
| Progresso em tempo real via SSE no caminho crítico | Adiado para tarefa opcional/isolada fora do caminho crítico; mantém *polling* atual (Q4). |

---

## Must never

| # | Must never | Criterion |
| --- | --- | --- |
| N1 | Expor chaves reais, valores de `.env` ou segredos em commits, logs, respostas HTTP ou relatórios | HYG-01, EVAL-04, SEC-05 |
| N2 | Marcar `"Cliente Não Identificado"` ou documento sem campo essencial como `classified` sem revisão humana | BUG-01 |
| N3 | Gerar ou permitir disparo silencioso de `"Olá, Cliente Não Identificado!"` no WhatsApp sem confirmação/revisão | BUG-02, SEC-04 |
| N4 | Usar dados reais ou PII em `evals/`, fixtures ou screenshots públicos | EVAL-01, DOCS-03 |
| N5 | Registrar conteúdo bruto de PDFs/imagens ou dados pessoais nos logs estruturados JSON | EVAL-04, SEC-05 |
| N6 | Renderizar HTML vindo do LLM ou de documentos extraídos, ou gravar arquivos inseguros no `.zip` exportado | SEC-02 |
| N7 | Executar código de cobrança automática sem ação humana explícita no WhatsApp | SEC-04 |
| N8 | Consumir cota da API Gemini no modo demo de 1 clique ou em PRs do CI (gate offline) | INFRA-05, EVAL-03 |
| N9 | Inventar métricas, benchmarks, tempos economizados ou resultados de piloto no README ou em relatórios | DOCS-01, DOCS-03 |

## External behavior

| Behavior relied on | Verified by | Evidence |
| --- | --- | --- |
| SDK `google-genai` aceita `response_mime_type="application/json"`, `response_schema=DocumentoClassificado` e `temperature=0.0` | test | Exercitado e mockado em `backend/app/services/gemini_classifier.py` e `backend/tests/test_gemini_classifier.py`. |
| API Gemini retorna códigos HTTP `429`/`5xx` em rate limit/instabilidade e `401`/`403` em credencial inválida | test | Tratado e coberto em `backend/app/services/gemini_classifier.py` e `backend/tests/test_gemini_classifier.py`. |
| GitHub Actions executa `pytest` em Python 3.13 e `vitest` + `vite build` em Node 20 | test | Workflow ativo em `.github/workflows/ci.yml`. |
| Remote Git configurado sem `.env` rastreado no índice nem no histórico | production | Verificado em 2026-12-29: `git ls-files .env backend/.env` e `git log --all --full-history --stat -- .env backend/.env frontend/.env` retornaram vazios. |
| Função `basic_recompute_batch` é código morto sem referências externas | production | Verificado em 2026-12-29: `git grep -n "basic_recompute_batch"` retornou apenas `backend/app/services/pipeline.py:50`. |
| Validação de disponibilidade oficial do modelo selecionado para `GEMINI_MODEL` (`gemini-3.5-flash-lite`) na documentação do Google AI | doc | `[PENDING VERIFICATION — HUMAN-ONLY]` (ver Q6 em `## Answers`; os valores ativos foram padronizados pelo ID selecionado pelo usuário, e a confirmação oficial continua necessária antes da release). |

## Assumptions & Open Questions

Todas as decisões `Q1`–`Q7` foram respondidas pelo usuário em 2026-12-29 e registradas verbatim em `## Answers`. Os itens externos/manuais remanescentes (verificação oficial de `GEMINI_MODEL`, escolha de provedor Docker na Fase 2, prints/GIF, Secret Scanning, piloto e vitrine) estão rastreados como gates `[HUMAN-ONLY]` explícitos nos critérios e em `tasks.md`; C1 foi concluído.

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --- | --- | --- | --- |
| Nenhuma decisão pendente de especificação | — | Q1–Q7 respondidos e aplicados em `## Answers` e nos critérios abaixo. | y - Q1..Q7 |

**Open questions:** none - Q1..Q7 answered and recorded in `## Answers`; `[HUMAN-ONLY]` execution gates explicitly tracked in traceability matrix and `tasks.md`.

## Answers

- Q1 Nome oficial do produto: "Aprovado. Usar **DocFlow Cobrança** em PT-BR e **DocFlow** no README em inglês, mantendo o nome atual do repositório no GitHub (`Organizador-Documentos-Cobranca`) para não quebrar links existentes." - criteria HYG-03, DOCS-01 / Out of Scope
- Q2 Banco de dados (Fase 2): "Aprovado. Usar **SQLite** em volume Docker com interface `BatchStore` desacoplada para eventual troca futura por PostgreSQL (sem over-engineering)." - criteria INFRA-02, INFRA-03
- Q3 `.agents/` e `skills-lock.json`: "Aprovado. Manter ignorados no `.gitignore` como estão hoje e documentar `.specs/` em 1 linha no README como histórico de spec-driven development." - criteria HYG-01, HYG-02
- Q4 Progresso em tempo real (SSE): "Aprovado. Adiar para tarefa opcional/isolada fora do caminho crítico; manter o *polling* atual na entrega principal." - criteria INFRA-04 / Out of Scope
- Q5 Hospedagem da demo pública (Fase 2): "Manter escolha final do provedor de backend em aberto até a Fase 2 (`[HUMAN-ONLY]`). Direção inicial: frontend na **Vercel** e backend em container Docker (escolhendo o provedor apenas após conferir limites de plano gratuito e volume persistente para SQLite)." - criteria INFRA-05, INFRA-06
- Q6 Validação do `GEMINI_MODEL` ativo: "Manter como verificação `[HUMAN-ONLY]` obrigatória antes da release. **Não** escolha no chute entre `gemini-2.5-flash` (`backend/app/config.py:17`, `backend/.env.example:5`) e `gemini-3.5-flash-lite` (`README.md:57`, `AD-003` em `.specs/STATE.md`); apenas registre a tarefa de padronizar os 4 arquivos assim que eu confirmar o ID ativo na documentação oficial do Google AI Studio." - criteria HYG-04
- Q7 `.env` duplicado na raiz: "Aprovado **com condição**. Não remova nada agora; na Fase 1, a remoção do `.env` da raiz depende de: 1. Eu confirmar antes via `Get-FileHash .env, backend\.env` (sem exibir conteúdo) que os dois arquivos são idênticos ou que `backend/.env` contém tudo necessário (`[HUMAN-ONLY]`); 2. Ajustar `backend/app/config.py:11` (`env_file=\".env\"`) para resolver o caminho de `backend/.env` via `Path(__file__)`, evitando depender do diretório de execução (`cwd`)." - criteria HYG-02

## User Stories

### P1: Fase 1 — Higiene do repositório, segurança básica e correção de bugs visuais/lógicos

**User Story**: Como mantenedor e usuário do DocFlow, quero o repositório limpo, documentação fiel ao código real e correção dos bugs de revisão humana e layout para que o produto transmita confiabilidade em desktop e mobile.

**Why P1**: Corrige bugs reais visíveis hoje nos screenshots e elimina divergências entre documentação e código antes de adicionar infraestrutura.

**Acceptance Criteria**:

1. **HYG-01** The `.gitignore` file SHALL ignore `.env`, `.pytest-tmp/`, `.pytest_cache/`, `.venv/`, `*.egg-info/`, `__pycache__/`, `*.pyc`, `dist/`, `node_modules/`, `.agents/`, and `skills-lock.json`, and no `.env` file SHALL be tracked in Git.
2. **HYG-02** The backend configuration in `backend/app/config.py` SHALL resolve `backend/.env` via `Path(__file__)` instead of a cwd-relative `".env"`, and WHERE the user confirms via `Get-FileHash .env, backend\.env` (`[HUMAN-ONLY]`, without printing contents) that `backend/.env` is complete, the duplicate root `.env` SHALL be removed and `.specs/` SHALL be documented in one line inside `README.md`.
3. **HYG-03** WHEN product metadata is checked across `README.md`, `frontend/index.html`, and `frontend/src/components/SiteHeader.tsx` THEN the system SHALL use **DocFlow Cobrança** in PT-BR surfaces, **DocFlow** in the English README, and preserve the GitHub repository name `Organizador-Documentos-Cobranca`.
4. **HYG-04** The `README.md` file SHALL include the real `git clone` URL (`https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca.git`), the official Google AI Studio URL (`https://aistudio.google.com/apikey`), distinct accurate `alt` attributes for desktop and mobile screenshots, and a directory tree matching the actual files (`backend/app/api/routes.py`, `pipeline.py`, `storage.py`, `zip_exporter.py`, `sanitizer.py`, `presets.py`, `pyproject.toml`, `.github/workflows/ci.yml`, `MetricsBar.tsx`, `frontend/src/api/client.ts`); and WHEN the user confirms the active `GEMINI_MODEL` ID in official Google AI Studio docs (`[HUMAN-ONLY]`), all references (`backend/app/config.py`, `backend/.env.example`, `backend/app/services/gemini_classifier.py`, `backend/tests/conftest.py`, `README.md`, and `.specs/STATE.md`) SHALL be standardized to that single model ID.
5. **HYG-05** The repository SHALL provide a concise script/checklist in `docs/screenshot-guide.md` (`[AGENT]` draft) guiding the `[HUMAN-ONLY]` recapture of desktop/mobile screenshots showing real human review and recording a 20–30 s GIF/video of the full flow.
6. **HYG-06** The unused dead function `basic_recompute_batch` in `backend/app/services/pipeline.py:50` (confirmed zero external references via `git grep`) SHALL be removed without altering active pipeline behavior.
7. **BUG-01** WHEN a document is classified with `cliente_identificado == "Cliente Não Identificado"` OR with any empty/invalid essential field (`categoria`, `competencia`, `nome_sugerido`) THEN the pipeline SHALL force `status = "needs_review"` regardless of the `confianca` value returned by the LLM.
8. **BUG-02** WHILE a client group has `cliente_identificado == "Cliente Não Identificado"` OR contains a document with `status == "needs_review"` due to missing identification THEN the WhatsApp card SHALL display an explicit warning banner and require review/confirmation before exposing the ready-to-send greeting `"Olá, Cliente Não Identificado!"`.
9. **BUG-03** WHEN an item in `needs_review` receives a valid manual `PATCH` with `cliente_identificado` not empty and not equal to `"Cliente Não Identificado"`, a valid `categoria`, and `competencia` matching `YYYY-MM` THEN the system SHALL transition the item to `classified` and release the WhatsApp card. IF any essential field remains empty, invalid, or `"Cliente Não Identificado"` THEN the item SHALL remain in `needs_review` and the WhatsApp warning/block SHALL remain active.
10. **UI-01** WHILE the viewport width is `>= 640px` (desktop), WHEN a document has a duplicate alert THEN `AuditTable` SHALL render a compact short badge with tooltip or expandable detail row so the `ORIGINAL` column never wraps into multi-line overflow.
11. **UI-02** WHILE the viewport width is `< 640px` (mobile), the `AuditTable` component SHALL render stacked cards instead of a horizontally clipped table, keeping `COMPETÊNCIA`, `CONFIANÇA`, and the `Editar` button directly accessible without horizontal scroll.

**Independent Test**: Rodar `pytest` para `HYG-02`/`HYG-06`/`BUG-01`/`BUG-03`, `vitest` para `BUG-02`/`UI-01`/`UI-02`, conferir `git ls-files .env backend/.env` e validar `README.md` + `.gitignore`.

---

### P1: Fase 2 — Infraestrutura, persistência real e demo pública de 1 clique

**User Story**: Como avaliador ou usuário final, quero subir a aplicação inteira com um único comando Docker, manter meus lotes após reinícios, reconciliar apagamentos entre banco e disco e testar o fluxo sem API key nem cota do Gemini.

**Why P1**: Transforma o MVP em memória em aplicação reproduzível e demonstrável publicamente com custo zero.

**Acceptance Criteria**:

1. **INFRA-01** WHEN a developer runs `docker compose up --build` from the repository root THEN the system SHALL start both `backend` (with `/api/health` `healthcheck`) and `frontend` containers serving the working application.
2. **INFRA-02** The backend persistence layer SHALL store batches, documents, manual edits, and checklist presets in SQLite on a mounted Docker volume behind the decoupled `BatchStore` interface so records survive a backend restart and remain swappable for PostgreSQL later.
3. **INFRA-03** WHEN a batch expires by TTL OR a user triggers `"Apagar lote agora"` (`DELETE /api/batches/{batch_id}`) THEN the system SHALL reconcile deletion across SQLite and disk by marking the batch `deleting`, removing or confirming absence of the temporary directory, and only after disk cleanup SHALL it delete the batch and documents plus unreferenced SHA-256 cache entries in one SQLite transaction. IF disk removal fails with an I/O or permission error THEN the system SHALL retain `deleting`, emit a structured technical log without PII, and retry reconciliation on startup and on TTL sweep. The system SHALL treat `FileNotFoundError` as already cleaned and SHALL never remove a cache entry referenced by another active batch.
4. **INFRA-04** WHERE real-time progress via SSE is enabled in a future optional task (deferred per Q4), the endpoint SHALL remain isolated outside the critical path without breaking the existing polling contract.
5. **INFRA-05** WHEN a visitor clicks `"Testar com lote de exemplo (dados fictícios)"` THEN the system SHALL load a deterministic pre-recorded synthetic batch (JSON + local synthetic files) without calling the Gemini API and without requiring an API key or account. IF `GEMINI_API_KEY` is empty AND `GeminiClassifier` is patched to raise `AssertionError` if constructed or called THEN a separate automated demo test SHALL confirm successful demo loading with no Gemini call.
6. **INFRA-06** WHERE free uploads are enabled on a public deployment (frontend on Vercel + backend Docker container with persistent SQLite volume chosen in Phase 2 `[HUMAN-ONLY]`), the backend SHALL enforce a strict per-IP/dia daily rate limit using `ip_hash = HMAC-SHA256(RATE_LIMIT_SECRET, "{utc_date}:{client_ip}")`, SHALL keep `TRUST_PROXY_HEADERS=false` by default and SHALL read `X-Forwarded-For` only when explicitly enabled, and the UI SHALL display an explicit privacy notice warning against uploading sensitive data. IF `RATE_LIMIT_SECRET` is absent THEN the system SHALL use a per-process CSPRNG ephemeral secret in dev/test and SHALL never hardcode a secret.
7. **INFRA-07** WHEN a pull request or push targets `main` THEN GitHub Actions CI SHALL run `pytest`, `vitest`, `ruff`, static typecheck (`mypy` or `pyright`), `tsc --noEmit`, Docker image builds, OpenAPI ↔ TypeScript contract check, and the offline `evals` gate.

**Independent Test**: Subir `docker compose up --build`, carregar lote de demo com `GEMINI_API_KEY` vazia e `GeminiClassifier` patrônico para `AssertionError`, reiniciar backend e validar persistência SQLite, executar `DELETE` em falha de disco e retry, e confirmar remoção de banco, disco e cache SHA-256 órfão sem remover cache referenciado.

---

### P2: Fase 3 — Avaliação repetível (`evals/`), observabilidade e cache SHA-256

**User Story**: Como engenheiro de IA, quero um dataset sintético de referência, execução offline/live comparável, logs JSON sem PII, telemetria de custo/latência e cache SHA-256 para medir regressões objetivamente antes de mudar prompts ou modelos.

**Why P2**: Fecha o ciclo de engenharia de IA mensurável sem inventar números.

**Acceptance Criteria**:

1. **EVAL-01** The repository SHALL include an `evals/` directory containing a 100% synthetic golden dataset of 40 to 60 fictitious documents (zero real PII) covering clean text PDFs, scanned/low-resolution images, ambiguous documents (missing client name, two dates, misleading filename such as `nf_clinica.pdf`), duplicates (identical and renamed copies), invalid/corrupted files, and 5 to 10 adversarial prompt-injection cases.
2. **EVAL-02** WHEN `python -m evals.run` executes in `--mode offline` (default, deterministic) THEN the runner SHALL validate the 40–60-document dataset structurally at 100%, validate fixture schemas at 100%, enforce 0% deterministic false-negative review for `"Cliente Não Identificado"` or essential fields empty/invalid, enforce 100% deterministic sanitization/Zip-Slip/HTML escaping cases, emit field-level and route-level report data, and write a Markdown comparison report to `evals/reports/`. WHEN the runner executes in `--mode live` (`[HUMAN-ONLY]` key holder, `workflow_dispatch`) THEN it SHALL emit accuracy, calibration, cost and schema metrics as `[PENDING EXECUTION]` until `evals/baseline.json` is created by the first live run.
3. **EVAL-03** WHEN CI runs on a pull request THEN the workflow SHALL execute deterministic dataset validation and `evals` in offline mode (zero API cost) and SHALL fail on structural/schema regressions, deterministic false negatives, sanitization/Zip-Slip/HTML escaping regressions, or any regression versus the offline baseline. WHERE live baseline data exists, live execution SHALL remain restricted to `workflow_dispatch` and SHALL fail when field accuracy drops more than 2 percentage points, deterministic false-negative review rate increases by more than 0 percentage points, or valid-schema rate drops below baseline; these live deltas SHALL be treated as defaults calibráveis after the first live baseline.
4. **EVAL-04** WHEN the pipeline processes a document THEN the backend SHALL emit a single structured JSON log containing `batch_id`, `file_id`, `route`, `model_used`, `fallback_triggered`, `attempt_count`, `status`, and `duration_ms` without logging raw document text or personal data.
5. **EVAL-05** The system SHALL compute and expose latency (`p50`/`p95`), tokens in/out, estimated cost per document and per 1,000 documents (split by text vs vision), and fallback rate in a lightweight metrics view or report in `evals/reports/` (all unmeasured values marked `[PENDING EXECUTION]` until executed).
6. **EVAL-06** WHEN a document with an already-cached SHA-256 hash is ingested THEN the pipeline SHALL reuse the deterministic cached classification before calling the LLM and record cache-hit metrics for before/after savings comparison.

**Independent Test**: Executar `python -m evals.run --mode offline`, validar geração do relatório Markdown em `evals/reports/`, confirmar zero PII e testar acerto/remoção de cache SHA-256 em `pytest`.

---

### P2: Fase 4 — Segurança e limites em IA / Pipeline

**User Story**: Como responsável por segurança e LGPD, quero defesas explícitas contra *prompt injection*, saídas inseguras, abuso de recursos e automação indevida para que documentos não confiáveis não comprometam o sistema nem o cliente.

**Why P2**: Torna o pipeline defensável em revisão técnica e apto a pilotos controlados.

**Acceptance Criteria**:

1. **SEC-01** The classifier (`backend/app/services/gemini_classifier.py:107-113`) SHALL wrap all extracted document text inside explicit untrusted-data delimiters, `backend/app/schemas.py:49-60` SHALL enforce strict Pydantic output schemas (`CategoriaDocumento` enum, `YYYY-MM` regex for `competencia`, and `max_length` bounds for `cliente_identificado`, `nome_sugerido`, and `justificativa`), and the pipeline SHALL pass all adversarial prompt-injection test cases in `evals/`.
2. **SEC-02** WHEN exporting the organized `.zip` THEN the exporter SHALL strip control characters, cap filename length, prevent collisions with deterministic suffixes, and the frontend SHALL never render raw HTML derived from LLM output or PDF content.
3. **SEC-03** The backend SHALL enforce and test explicit resource limits while preserving existing Zip-Slip and Zip Bomb protections: `max_request_bytes = 120 * 1024 * 1024`, `max_file_bytes = 20 * 1024 * 1024`, `max_batch_uncompressed_bytes = 100 * 1024 * 1024`, `max_zip_raw_entries = 200`, `max_files_per_batch = 50`, `gemini_timeout_seconds = 30.0`, `gemini_max_retries = 2`, and `max_pdf_pages = 20`. IF a file or batch exceeds one of these limits THEN the system SHALL return or record a deterministic error, SHALL not exceed the PDF page limit on text or vision routing, and SHALL prove timeout/retry and boundary behavior in tests.
4. **SEC-04** The system SHALL never automatically send WhatsApp messages; documentation SHALL explicitly state that DocFlow is a Structured Outputs classification pipeline (not an autonomous agent) and document future agent guardrails (read-only default, step/cost ceiling, mandatory human approval).
5. **SEC-05** The UI and documentation SHALL display a clear warning against uploading sensitive data on Gemini Free Tier, redact/mask logs, support TTL plus `"Apagar lote agora"`, and note the requirement for paid tier without training retention for real clients (operational/legal adoption `[HUMAN-ONLY]`).

**Independent Test**: Rodar testes unitários/integração para payloads de *prompt injection*, `max_length` em `DocumentoClassificado`, nomes de arquivo maliciosos no `.zip`, limites de páginas/tamanho e ausência de disparo automático.

---

### P3: Fase 5 — README de engenharia (português, com espelho em inglês), ADRs e validação com usuários reais

**User Story**: Como recrutador, engenheiro ou escritório parceiro, quero entender o projeto em 5 segundos em inglês, consultar as decisões de arquitetura e seguir um roteiro claro de piloto real sem promessas não verificadas.

**Why P3**: Maximiza legibilidade técnica do repositório após o produto, testes e evals estarem prontos.

**Acceptance Criteria**:

1. **DOCS-01** O `README.md` raiz SHALL ser escrito em português sob o nome curto **DocFlow**, com um espelho em inglês em `README.en.md` e links entre ambos no topo. Deve incluir uma apresentação de uma frase, badges de CI, link da demo, screenshots, diagrama de arquitetura Mermaid, tabela de resultados de `evals/` (com `[PENDING EXECUTION]` até execução real), decisões e trade-offs, limitações conhecidas, resumo de segurança e quickstart com `docker compose up --build`.
2. **DOCS-02** The repository SHALL include 3 concise ADRs in English under `docs/decisions/` reusing `.specs/` context (deterministic rules outside LLM, Structured Outputs pipeline vs autonomous agent, SQLite persistence & SHA-256 cache strategy).
3. **DOCS-03** The repository SHALL include a draft pilot playbook in `docs/pilot-playbook.md` (`[AGENT]`) for the `[HUMAN-ONLY]` free 2-week validation with 1–2 local offices using protected data, paid API tier without training, and parent/guardian assistance for terms/contracts, stating explicitly that pilot metrics enter the README only if measured in reality.

**Independent Test**: Revisar links relativos entre `README.md`, `README.en.md`, `docs/decisions/` e `docs/pilot-playbook.md`, confirmando zero métricas fabricadas.

---

### P2: Requisitos transversais (Git, supply chain, contratos, acessibilidade e vitrine)

**User Story**: Como mantenedor do repositório, quero governança contínua de branches, dependências auditadas, tipagem ponta a ponta e acessibilidade consistente em todas as fases.

**Why P2**: Garante qualidade sustentável ao longo de cada PR, sem deixar dívida técnica acumulada para o fim.

**Acceptance Criteria**:

1. **XCT-01** The repository SHALL adopt phase/sub-phase branches and PRs with Conventional Commits, maintain `CHANGELOG.md`, and define release tags (`v1.0.0`, `v2.0.0`) for GitHub Releases (`[HYBRID]`).
2. **XCT-02** The repository SHALL pin tested backend dependency versions, configure `.github/dependabot.yml`, and run `pip-audit` and `npm audit` in CI (`[AGENT]`), with GitHub Secret Scanning activation on the GitHub UI tracked separately as `[HUMAN-ONLY]`.
3. **XCT-03** The CI pipeline SHALL run static typechecking in the backend (`mypy` or `pyright`) and validate/generate TypeScript types from the FastAPI OpenAPI schema to prevent API ↔ Frontend drift.
4. **XCT-04** The frontend UI SHALL implement clear error states (API unavailable, timeout, invalid/corrupted `.zip`), empty state, visible keyboard focus rings, and accessible contrast including alert badges.
5. **XCT-05** The project SHALL include a draft showcase checklist in `docs/showcase-checklist.md` (`[AGENT]`) for the `[HUMAN-ONLY]` GitHub/LinkedIn launch covering the 1-line English GitHub description, topics (`fastapi`, `react`, `llm-evaluation`, `structured-outputs`, `document-ai`, `docker`), clickable demo URL, profile pin, and 1 short technical post in English.

**Independent Test**: Verificar existência de `CHANGELOG.md`, `.github/dependabot.yml`, jobs de auditoria/OpenAPI no CI e testes RTL de erro/foco/contraste.

---

## Matriz de Rastreabilidade (Tags Separadas por Execução)

| Item | Req ID | Fase / PR | Tag | Justificativa / Nota |
| --- | --- | --- | --- | --- |
| Auditar `.gitignore` + incluir `.pytest-tmp/` | HYG-01 | Fase 1 / PR-1 | `[AGENT]` | Histórico e índice já limpos |
| Ajustar `config.py:11` (`Path(__file__)` p/ `backend/.env`) | HYG-02 | Fase 1 / PR-1 | `[AGENT]` | Elimina dependência de `cwd` |
| Conferir `Get-FileHash .env, backend\.env` (sem ler conteúdo) | HYG-02 | Fase 1 / Pré PR-1b | `[HUMAN-ONLY]` | Validação local do usuário antes da remoção |
| Remover `.env` duplicado da raiz + 1 linha sobre `.specs/` no README | HYG-02 | Fase 1 / PR-1 | `[HYBRID]` | Remoção condicionada ao hash confirmado |
| Padronizar nome `DocFlow Cobrança` / `DocFlow` | HYG-03 | Fase 1 / PR-1 | `[AGENT]` | Mantém nome do repo GitHub |
| Corrigir `README.md` (clone, AI Studio, `alt`, árvore real) | HYG-04 | Fase 1 / PR-1 | `[AGENT]` | Edição direta no repo |
| Validar ID ativo de `GEMINI_MODEL` na doc oficial Google AI Studio | HYG-04 | Fase 1 / Pré-release | `[HUMAN-ONLY]` | Consulta externa oficial obrigatória (Q6) |
| Padronizar `GEMINI_MODEL` nos 6 locais após confirmação Q6 | HYG-04 | Fase 1 / PR-1b | `[HYBRID]` | Depende do ID confirmado pelo humano |
| Draft de `docs/screenshot-guide.md` | HYG-05 | Fase 1 / PR-1 | `[AGENT]` | Checklist em Markdown |
| Refazer prints desktop/mobile + gravar GIF 20–30 s | HYG-05 | Fase 1 / Pós PR-2 | `[HUMAN-ONLY]` | Captura manual em navegador |
| Remover função morta `basic_recompute_batch` (`pipeline.py:50`) | HYG-06 | Fase 1 / PR-2 | `[AGENT]` | Confirmada zero referências via `git grep` |
| Bug lógico `"Cliente Não Identificado"` → `needs_review` | BUG-01 | Fase 1 / PR-2 | `[AGENT]` | Regra determinística testada em `pytest` |
| Aviso/confirmação no `WhatsAppCard` | BUG-02 | Fase 1 / PR-2 | `[AGENT]` | Trava UX testada em `vitest` |
| Liberação pós-edição humana válida / permanência em revisão | BUG-03 | Fase 1 / PR-2 | `[AGENT]` | Transição determinística no `PATCH` testada em `pytest` |
| Badge/tooltip compacto de duplicidade no desktop | UI-01 | Fase 1 / PR-2 | `[AGENT]` | Ajuste `AuditTable.tsx` |
| Cards empilhados em `< 640px` no mobile | UI-02 | Fase 1 / PR-2 | `[AGENT]` | Ajuste `AuditTable.tsx` |
| Estados de UI, foco por teclado e contraste | XCT-04 | Fase 1 / PR-2 | `[AGENT]` | Testes RTL + CSS |
| `Dockerfile`s + `docker-compose.yml` com `healthcheck` | INFRA-01 | Fase 2 / PR-3 | `[AGENT]` | Build local Docker |
| Persistência SQLite em volume Docker (`BatchStore` desacoplado) | INFRA-02 | Fase 2 / PR-3 | `[AGENT]` | Decisão Q2 aprovada |
| Exclusão reconciliável (estado `deleting`, disco, DB, cache não referenciado) | INFRA-03 | Fase 2 / PR-3 | `[AGENT]` | Falha de disco, retry e cache referenciado testados em `pytest` |
| Progresso via SSE (opcional/isolado) | INFRA-04 | Opcional (adiado) | `[AGENT]` | Fora do caminho crítico (Q4) |
| Botão demo 1 clique (JSON + arquivos sintéticos, zero API Gemini) | INFRA-05 | Fase 2 / PR-4 | `[AGENT]` | Teste negativo independente com `GeminiClassifier` mockado para `AssertionError` |
| Rate limit por IP/dia + aviso de privacidade no código | INFRA-06 | Fase 2 / PR-4 | `[AGENT]` | `ip_hash` HMAC, `TRUST_PROXY_HEADERS=false`, TTL e sweep testados |
| Escolher provedor Docker, configurar Vercel/hosting e secrets | INFRA-06 | Fase 2 / Pós PR-4 | `[HUMAN-ONLY]` | Infra externa + volume SQLite (Q5) |
| CI completo no GitHub Actions | INFRA-07 | Fase 2 / PR-4 | `[AGENT]` | `pytest`, `vitest`, `ruff`, typecheck, Docker, OpenAPI, evals offline |
| Golden dataset sintético `evals/` (40–60 docs + adversariais) | EVAL-01 | Fase 3 / PR-5 | `[AGENT]` | Zero dados reais/PII |
| Runner `python -m evals.run` offline/live + relatório Markdown | EVAL-02 | Fase 3 / PR-5 | `[AGENT]` | Código e modo offline |
| Execução `--mode live` com API key real para baseline oficial | EVAL-02 | Fase 3 / Pós PR-5 | `[HUMAN-ONLY]` | Consome cota com chave do usuário |
| Gate de regressão offline no CI de PR + `workflow_dispatch` live | EVAL-03 | Fase 3 / PR-5 | `[AGENT]` | Custo zero em PRs |
| Logs estruturados JSON sem PII | EVAL-04 | Fase 3 / PR-6 | `[AGENT]` | Allowlist técnica de campos |
| Telemetria `p50`/`p95`, tokens, custo, fallback | EVAL-05 | Fase 3 / PR-6 | `[AGENT]` | Valores não medidos: `[PENDING EXECUTION]` |
| Cache determinístico por hash SHA-256 | EVAL-06 | Fase 3 / PR-6 | `[AGENT]` | Economia antes vs. depois |
| Delimitadores em `gemini_classifier.py` + `max_length` em `schemas.py` | SEC-01 | Fase 4 / PR-7 | `[AGENT]` | Coberto pelos casos adversariais |
| Segurança de saída (`.zip` + sem HTML bruto) | SEC-02 | Fase 4 / PR-7 | `[AGENT]` | Sanitização estrita |
| Limites de execução e páginas PDF | SEC-03 | Fase 4 / PR-7 | `[AGENT]` | Limites existentes preservados; timeout 30 s, retries 2, 20 páginas |
| Barreira *Human-in-the-Loop* e honestidade técnica na doc | SEC-04 | Fase 4 / PR-7 | `[AGENT]` | Não é agente autônomo |
| Aviso Free Tier na UI/docs + redação em logs + TTL | SEC-05 | Fase 4 / PR-7 | `[AGENT]` | Proteções técnicas no app |
| Decisão operacional/jurídica LGPD e tier pago p/ clientes reais | SEC-05 | Fase 5 / Pré-piloto | `[HUMAN-ONLY]` | Governança fora do código |
| `README.md` em português (`DocFlow`) + `README.en.md` | DOCS-01 | Fase 5 / PR-8 | `[AGENT]` | Sem métricas inventadas |
| 3 ADRs em inglês em `docs/decisions/` | DOCS-02 | Fase 5 / PR-8 | `[AGENT]` | Reaproveita `.specs/` |
| Draft `docs/pilot-playbook.md` | DOCS-03 | Fase 5 / PR-8 | `[AGENT]` | Roteiro em Markdown |
| Piloto gratuito 2 semanas (1–2 escritórios + assistência dos pais) | DOCS-03 | Fase 5 / Pós PR-8 | `[HUMAN-ONLY]` | Contratos, termos e execução presencial |
| Branches/PRs por fase, `CHANGELOG.md`, tags e GitHub Releases | XCT-01 | Transversal | `[HYBRID]` | Releases/tags finais aprovados pelo humano |
| Pin de deps + `dependabot.yml` + `pip-audit` + `npm audit` | XCT-02 | Fase 2 / PR-4 | `[AGENT]` | Automação no repo/CI |
| Ativar Secret Scanning na UI do GitHub | XCT-02 | Fase 2 / Pós PR-4 | `[HUMAN-ONLY]` | Configuração externa na UI |
| Typecheck backend (`mypy`/`pyright`) + contrato OpenAPI ↔ TS | XCT-03 | Fase 2 / PR-4 | `[AGENT]` | Evita drift API ↔ UI |
| Draft `docs/showcase-checklist.md` | XCT-05 | Fase 5 / PR-8 | `[AGENT]` | Checklist em Markdown |
| Vitrine GitHub/LinkedIn (description, topics, pin, post EN) | XCT-05 | Fase 5 / Pós PR-8 | `[HUMAN-ONLY]` | Ação manual externa |

**Contagem revisada por tag de execução (48 linhas granulares)**:
- `[AGENT]`: **35** (mudança de código, testes, configs, CI, docs/drafts no repo)
- `[HYBRID]`: **3** (limpeza condicional de `.env`, padronização `GEMINI_MODEL` após confirmação, Releases/tags)
- `[HUMAN-ONLY]`: **10** (`Get-FileHash .env`, validação oficial `GEMINI_MODEL`, prints/GIF, hosting/secrets da demo, execução `--mode live`, decisão LGPD/tier pago, piloto 2 semanas + pais/responsáveis, Secret Scanning UI, vitrine GitHub/LinkedIn + post)

*(Na versão anterior, sub-ações humanas estavam coladas dentro de linhas `[HYBRID]`, resultando em apenas 3 `[HUMAN-ONLY]`. Agora cada ação externa/manual está isolada com sua própria tag.)*

---

## Plano de Fatiamento em PRs Independentes

| PR | Branch sugerida | Conteúdo (IDs) | Depende de | Ordem |
| --- | --- | --- | --- | --- |
| **PR-1** | `chore/phase1-hygiene-docs` | `HYG-01`, `HYG-02` (`config.py` + README `.specs/`), `HYG-03`, `HYG-04` (README), `HYG-05` (draft) | Q1–Q7 aprovados | 1º |
| **PR-1b** | `chore/phase1-env-and-model` | Remoção `.env` raiz (após `Get-FileHash`) + padronização `GEMINI_MODEL` (6 locais após doc oficial) | `[HUMAN-ONLY]` Q6 e Q7 | 1ºb |
| **PR-2** | `fix/phase1-review-rules` | `HYG-06`, `BUG-01`, `BUG-03` | PR-1 (ou paralelo) | 2º |
| **PR-2b** | `fix/phase1-audit-ui` | `BUG-02`, `UI-01`, `UI-02`, `XCT-04` | PR-2 | 2ºb |
| **PR-3** | `feat/phase2-docker-persistence` | `INFRA-01`, `INFRA-02`, `INFRA-03` | PR-2 | 3º |
| **PR-4** | `feat/phase2-demo-rate-limit` | `INFRA-05`, `INFRA-06` | PR-3 | 4º |
| **PR-4b** | `ci/phase2-ci-contracts` | `INFRA-07`, `XCT-02`, `XCT-03` | PR-4 | 4ºb |
| **PR-5** | `feat/phase3-evals-harness` | `EVAL-01`, `EVAL-02`, `EVAL-03` | PR-4 | 5º |
| **PR-6** | `feat/phase3-observability-cache` | `EVAL-04`, `EVAL-05`, `EVAL-06` | PR-3, PR-5 | 6º |
| **PR-7** | `feat/phase4-backend-security` | `SEC-01`, `SEC-02`, `SEC-03`, `SEC-04` | PR-5, PR-6 | 7º |
| **PR-7b** | `feat/phase4-lgpd-ui` | `SEC-05` | PR-7 | 7ºb |
| **PR-8** | `docs/phase5-engineering-docs` | `DOCS-01`, `DOCS-02`, `DOCS-03` (draft), `XCT-05` (draft) | PR-7b | 8º |
| **PR-8b** | `chore/phase5-releases` | `XCT-01` | PR-8 | 8ºb |
| *(Opcional)* | `feat/phase2-sse-progress` | `INFRA-04` | Fora do caminho crítico (Q4) | Opcional |

---

## Riscos e Estratégia de Rollback

| Risco | Impacto | Mitigação | Rollback |
| --- | --- | --- | --- |
| Migração de `BatchStore` em memória para SQLite | Quebra de rotas ou lock de arquivo em concorrência no Docker | Manter interface `BatchStore` existente; testar ciclo CRUD, TTL e reconciliação de exclusão em `pytest` com DB temporário | Reverter PR-3; manter store em memória sem perda de compatibilidade de API |
| Remoção do `.env` duplicado na raiz | Execução fora de `backend/` deixar de encontrar variáveis | Ajustar `config.py:11` via `Path(__file__)` e exigir `Get-FileHash` antes de remover | Restaurar cópia local a partir de `backend/.env` fora do Git |
| Mudança de contrato OpenAPI ↔ TypeScript | Quebra de compilação no frontend ou respostas `422` inesperadas | Adotar mudanças aditivas nos schemas; validar `openapi.json` ↔ tipos TS no CI | Reverter PR específico e regenerar tipos TS a partir do schema anterior |
| Divergência de `GEMINI_MODEL` (6 locais) | Falha `404`/depreciação na API Gemini | Não chutar modelo; padronizar apenas após confirmação oficial Q6 e manter `gemini_fallback_models` por env | Trocar `GEMINI_MODEL` via variável de ambiente sem alteração de código |
| Falso positivo no gate de *prompt injection* ou `max_length` rígido demais | Rejeição de nomes longos de empresas brasileiras | Dimensionar `max_length` com folga (`cliente_identificado`: 160, `nome_sugerido`: 180) e validar com dataset sintético | Ajustar limites no Pydantic e reexecutar `evals/` offline |

---

## Sources

- Repositório local: `C:\Dev\Projetos\Projetos\Organizador-Documentos-e-Cobranca` (remote `https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca`).
- `.specs/STATE.md` (`AD-001`, `AD-002`, `AD-003` e seção `## Testing`).
- `.github/workflows/ci.yml`, `.gitignore`, `README.md`, `backend/.env.example`, `backend/app/config.py`, `backend/app/schemas.py`, `backend/app/domain/rules.py`, `backend/app/domain/whatsapp.py`, `backend/app/domain/sanitizer.py`, `backend/app/services/gemini_classifier.py`, `backend/app/services/pipeline.py`, `backend/app/services/storage.py`, `backend/app/services/zip_exporter.py`, `backend/app/api/routes.py`, `backend/tests/conftest.py`, `frontend/src/components/AuditTable.tsx`, `frontend/src/components/WhatsAppCard.tsx`, `frontend/src/components/SiteHeader.tsx`, `frontend/index.html`.
