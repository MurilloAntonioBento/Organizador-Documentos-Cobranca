# DocFlow Cobrança Evolution Design

**Spec**: `.specs/features/docflow-evolution/spec.md`
**Status**: Approved
**Reviewed**: review.md

---

## Architecture Overview

A evolução preserva integralmente as decisões ativas em `.specs/STATE.md` (`AD-001` FastAPI + React/Vite, `AD-002` regras determinísticas centralizadas em `backend/app/domain/`, `AD-003` `GEMINI_MODEL` parametrizado por ambiente com padrão `gemini-3.5-flash-lite`; a confirmação oficial Q6 continua pendente antes da release).

O **DocFlow** permanece um **pipeline de classificação determinístico + Structured Outputs**, não um agente autônomo. A IA extrai metadados sob schema Pydantic rígido e delimitadores de dado não confiável; regras de negócio, cache SHA-256, auditoria, alertas, exportação `.zip` e montagem de texto para WhatsApp permanecem determinísticos e testáveis no back-end.

```mermaid
flowchart LR
    U[Browser / React UI] -->|Upload ou Demo 1 clique| API[FastAPI Routes]
    API --> ING[Ingestion & Zip Security]
    ING --> CACHE{SHA-256 Cache Hit?}
    CACHE -->|Sim| RULES[Domain Rules]
    CACHE -->|Não| PDF[PyMuPDF Extractor]
    PDF -->|Texto suficiente| LLM_T[Gemini Text Route]
    PDF -->|Escaneado / Imagem| LLM_V[Gemini Vision Route]
    LLM_T --> GUARD[Pydantic Strict + Review Guard]
    LLM_V --> GUARD
    GUARD --> CACHE_W[Save SHA-256 Cache]
    CACHE_W --> RULES
    RULES --> DB[(SQLite Volume / BatchStore)]
    RULES --> LOG[JSON Structured Logger]
    DB --> UI_OUT[Audit Table + Cards Mobile + WhatsApp Card]
    RULES --> ZIP[Safe ZIP Exporter]
```

---

## Code Reuse Analysis

### Existing Components to Leverage

| Component | Location | How to Use |
| --- | --- | --- |
| Configuração Pydantic | `backend/app/config.py:11` | Trocar `env_file=".env"` por `Path(__file__).resolve().parent.parent / ".env"` para nunca depender de `cwd` (`HYG-02`). |
| Regras determinísticas de lote | `backend/app/domain/rules.py` | Adicionar `should_require_review()` como helper puro reutilizado por `pipeline.py` e `routes.py` (`BUG-01`). |
| Sanitização de nomes e caminhos | `backend/app/domain/sanitizer.py` | Estender para remoção de caracteres de controle, limite de comprimento e segurança de saída do `.zip` (`SEC-02`). |
| Armazenamento de lotes | `backend/app/services/storage.py` | Manter a assinatura assíncrona (`create_batch`, `get_batch`, `update_batch`, `delete_batch`, `purge_expired`) sobre SQLite em volume Docker (`INFRA-02`, `INFRA-03`). |
| Pipeline assíncrono | `backend/app/services/pipeline.py` | Remover `basic_recompute_batch` (linha 50, zero referências externas — `HYG-06`), inserir lookup/gravação do cache SHA-256 (`EVAL-06`), logs JSON sem PII (`EVAL-04`, `EVAL-05`) e regra `BUG-01`. |
| Classificador Gemini | `backend/app/services/gemini_classifier.py:107-113` | Delimitar texto extraído como dado não confiável (`SEC-01`) e retornar metadados técnicos de execução (`model_used`, `attempt_count`, `fallback_triggered`, tokens se disponíveis). |
| Schemas Pydantic | `backend/app/schemas.py:49-60` | Adicionar `max_length` em `cliente_identificado` (160) e `nome_sugerido` (180) (`SEC-01`). |
| Exportador `.zip` | `backend/app/services/zip_exporter.py` | Reaproveitar resolução de colisões e adicionar limite de comprimento de nome e limpeza estrita (`SEC-02`). |
| Componentes UI | `frontend/src/components/AuditTable.tsx`, `WhatsAppCard.tsx` | Compactar aviso de duplicidade no desktop (`UI-01`), renderizar cards empilhados em `< 640px` (`UI-02`) e exibir aviso/confirmação no `WhatsAppCard` (`BUG-02`). |

### Integration Points

| System | Integration Method |
| --- | --- |
| Persistência SQLite (Fase 2) | Adapter SQLite implementando a interface `BatchStore` em `backend/app/services/storage.py` (volume `/data/docflow.db` no Docker Compose), desacoplado para eventual troca futura por PostgreSQL (Q2). |
| Demo pública 1 clique (Fase 2) | Novo endpoint `POST /api/batches/demo` carregando fixture JSON + arquivos sintéticos locais pré-gravados, sem invocar `DocumentClassifier` nem exigir `GEMINI_API_KEY` (`INFRA-05`). |
| Harness de avaliação (Fase 3) | Módulo `evals/` reutilizando `DocumentoClassificado` e `domain/rules.py` em modo `offline` (default, custo zero) e `live` (opcional, manual/`workflow_dispatch`). |
| Contrato OpenAPI ↔ Frontend | Script no CI exportando `/openapi.json` do FastAPI e validando divergência contra `frontend/src/types/`. |

---

## Components

### 1. Config Path Fix & Dead Code Removal (`HYG-02`, `HYG-06`)
- **Purpose**: Eliminar dependência de `cwd` ao carregar `backend/.env` e remover código morto confirmado.
- **Location**: `backend/app/config.py:11`, `backend/app/services/pipeline.py:50`.
- **Interfaces**: `ENV_FILE = Path(__file__).resolve().parent.parent / ".env"` passado em `SettingsConfigDict(env_file=ENV_FILE, ...)`.

### 2. Review Guard & WhatsApp Safety (`BUG-01`, `BUG-02`)
- **Purpose**: Impedir que `"Cliente Não Identificado"` ou campos essenciais vazios/inválidos passem como `classified`, e liberar o aviso após revisão humana válida.
- **Location**: `backend/app/domain/rules.py`, `backend/app/services/pipeline.py`, `backend/app/schemas.py`, `backend/app/api/routes.py`, `frontend/src/components/WhatsAppCard.tsx`.
- **Interfaces**:
  - `should_require_review(doc: DocumentoRecord) -> bool` retorna `True` quando:
    - `doc.confianca is None or doc.confianca < 80`, OR
    - `slug_key(doc.cliente_identificado or "") == "cliente-nao-identificado"`, OR
    - `doc.categoria is None`, OR
    - `not COMPETENCIA_RE.match((doc.competencia or "").strip())`, OR
    - `sanitize_filename_preserving_ext(doc.nome_sugerido or "", doc.extension) is None`.
  - **Transição no `PATCH`**: ao aplicar edição manual válida em `update_documento`, o back-end reavalia o item: se `not should_require_review(item)`, transita `status` de `needs_review` para `classified` (ou mantém `classified` caso o usuário tenha corrigido os campos essenciais e a confiança original seja `>= 80`; se o usuário editou explicitamente `cliente_identificado` para um nome válido não genérico, `status` vai para `classified`).
  - **Contrato para `WhatsAppCard`**: adicionar campo booleano aditivo `requer_revisao: bool = False` (e `motivo_revisao: Optional[str] = None`) em `MensagemWhatsAppResponse` (`backend/app/schemas.py:114-116`). Quando `requer_revisao == True`, `WhatsAppCard` exibe banner de alerta explícito e oculta/desabilita os botões de copiar/abrir WhatsApp até que o usuário confirme explicitamente via checkbox ou conclua a revisão na tabela.
  - **Transição `PATCH` (`BUG-03`)**: após editar um item em `needs_review`, reavaliar `cliente_identificado`, `categoria` e `competencia`; somente cliente não vazio e diferente de `"Cliente Não Identificado"`, categoria válida e competência `YYYY-MM` fazem transitar para `classified`; qualquer campo essencial vazio, inválido ou genérico mantém `needs_review` e o bloqueio do WhatsApp.
- **Reuses**: `slug_key` e `sanitize_filename_preserving_ext` em `backend/app/domain/sanitizer.py`.

### 3. Persistent SQLite Batch & SHA-256 Cache Store (`INFRA-02`, `INFRA-03`, `EVAL-06`)
- **Purpose**: Persistir lotes, itens, correções manuais, presets e cache SHA-256 com deleção reconciliável.
- **Location**: `backend/app/services/storage.py` (`sqlite3` nativo), `backend/app/config.py` (`sqlite_db_path: Path = Path(tempfile.gettempdir()) / "organizador_batches" / "docflow.db"`, sobrescrito para `/data/docflow.db` no Docker Compose).
- **Concurrency strategy**: uma conexão por operação (ou conexão gerenciada com `check_same_thread=False`), `PRAGMA journal_mode=WAL;`, `PRAGMA foreign_keys=ON;`, `PRAGMA busy_timeout=5000;` e serialização de escritas pelo `asyncio.Lock` existente do `BatchStore` + `asyncio.to_thread` para não bloquear o event loop.
- **Schema DDL**:
  - `batches (batch_id TEXT PRIMARY KEY, status TEXT NOT NULL, preset_id TEXT NOT NULL, competencia_referencia TEXT NOT NULL, telefone_whatsapp TEXT, payload_json TEXT NOT NULL, batch_dir TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL)`
  - `documents (doc_id TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES batches(batch_id) ON DELETE CASCADE, sha256 TEXT, cache_key TEXT, status TEXT NOT NULL, payload_json TEXT NOT NULL)` + índices `idx_documents_batch_id` e `idx_documents_cache_key`.
  - `presets (preset_id TEXT PRIMARY KEY, nome TEXT NOT NULL, categorias_json TEXT NOT NULL)` (populado no startup com os presets de `domain/presets.py`).
  - `classification_cache (cache_key TEXT PRIMARY KEY, sha256 TEXT NOT NULL, competencia_referencia TEXT NOT NULL, extension TEXT NOT NULL, model_id TEXT NOT NULL, prompt_version TEXT NOT NULL, result_json TEXT NOT NULL, created_at TEXT NOT NULL)`
- **Composite cache key (`R1`)**: `cache_key = sha256(f"{file_sha256}|{competencia_referencia}|{extension.lower()}|{model_id}|{PROMPT_VERSION}")`. Isso garante que o mesmo arquivo em outra competência de referência, com outra extensão ou após mudança de modelo/prompt **não** reutilize classificação obsoleta.
- **Deleção reconciliável**: `delete_batch(batch_id, purge_cache=True)` (usado por `"Apagar lote agora"` e expiração TTL) usa o estado do banco como fonte de reconciliação:
  1. em transação SQLite única, marca o lote `status = "deleting"` e persiste `batch_dir`;
  2. remove o diretório temporário com `shutil.rmtree(batch_dir)`; `FileNotFoundError` significa já limpo, mas qualquer outro `OSError` é logado como evento JSON técnico sem PII e mantém o lote em `deleting`;
  3. somente após sucesso da limpeza física, inicia uma única transação SQLite que remove `documents` e `batches` e, quando `purge_cache=True`, executa `DELETE FROM classification_cache WHERE cache_key = ? AND NOT EXISTS (SELECT 1 FROM documents WHERE cache_key = ?)` para cada chave coletada;
  4. a condição `NOT EXISTS` preserva qualquer entrada cujo `cache_key` composto ainda esteja referenciado por outro lote ativo;
  5. inicialização do app e sweep de TTL detectam lotes em `deleting` e repetem a reconciliação; após falhas repetidas o estado continua persistido para retry manual/automático.
- **Testes obrigatórios**: falha real de remoção em disco mantém `deleting` e permite retry; reinício reconcilia lote preso; cache composto permanece quando referenciado por outro lote ativo.

### 4. Demo Endpoint & Rate Limiter (`INFRA-05`, `INFRA-06`)
- **Purpose**: Oferecer teste determinístico em 1 clique sem API key nem cota do Gemini e limitar uploads livres por IP/dia.
- **Location**: `backend/app/api/routes.py`, `backend/fixtures/demo/` (arquivos 100% sintéticos).
- **Guarantee**: `POST /api/batches/demo` nunca verifica `gemini_configured`, nunca referencia `GeminiClassifier` e não consome o limite diário de uploads pagos.
  - **Teste negativo obrigatório**: executar com `GEMINI_API_KEY` vazia e patchear `GeminiClassifier` para lançar `AssertionError` se construído ou chamado; carregar o JSON e arquivos sintéticos locais deve concluir sem qualquer chamada ao Gemini.
- **Rate limit spec (`R3`)**:
  - Aplicado exclusivamente em `POST /api/batches` (upload real que chama IA).
  - Limite padrão: `daily_upload_limit_per_ip: int = 10` (configurável por env `DAILY_UPLOAD_LIMIT_PER_IP`, `0` desativa em dev local).
  - Armazenamento: tabela SQLite `rate_limits (ip_hash TEXT NOT NULL, day_utc TEXT NOT NULL, count INTEGER NOT NULL, PRIMARY KEY (ip_hash, day_utc))` para sobreviver a reinícios do container.
  - Hash: `ip_hash = HMAC-SHA256(RATE_LIMIT_SECRET, f"{utc_date}:{client_ip}")`; `RATE_LIMIT_SECRET` vem do ambiente. Em dev/testes sem variável, usa chave CSPRNG efêmera por processo; nunca segredo hardcoded.
  - Resolução de IP: usa `request.client.host` como padrão; `TRUST_PROXY_HEADERS: bool = False` no `Settings`, de modo que o backend só lê o primeiro IP de `X-Forwarded-For` quando explicitamente habilitado.
  - Retenção: incrementa/apura apenas a linha da data UTC atual; startup e sweep de TTL purgam linhas anteriores ao dia atual.
  - Resposta ao exceder: HTTP `429` com `{"detail": "Limite diário de envios atingido para este IP. Tente novamente amanhã ou use o lote de exemplo."}`.

### 5. Eval Harness (`EVAL-01`, `EVAL-02`, `EVAL-03`)
- **Purpose**: Avaliar acurácia, calibração de confiança e robustez adversarial de forma reprodutível.
- **Location**: `evals/` (`dataset/`, `expected.json`, `fixtures_offline.json`, `run.py`, `reports/`).
- **Modes**: `--mode offline` (default, custo zero, roda em todo PR) e `--mode live` (somente manual/`workflow_dispatch`).
- **Gate offline no PR**: validação estrutural do dataset = 100%; schema válido nos fixtures gravados = 100%; falso negativo determinístico de revisão (`Cliente Não Identificado` ou campo essencial vazio/ inválido saindo como `classified`) = 0%; sanitização/Zip-Slip/HTML escaping determinístico = 100%; nenhum resultado determinístico pode regredir frente ao baseline offline.
- **Gate live**: métricas reais ficam em `[PENDING EXECUTION]` até `evals/baseline.json` ser criado pelo primeiro run live. Após o baseline, falhar quando acurácia por campo cair > 2 p.p., falso negativo de revisão aumentar > 0 p.p., ou schema válido ficar abaixo do baseline. Os deltas são defaults recalibráveis após o primeiro live.

### 6. Structured Logger, Classifier Metadata & Telemetry (`EVAL-04`, `EVAL-05`)
- **Purpose**: Emitir logs JSON por documento sem PII e agregar latência (`p50`/`p95`), tokens, custo estimado e taxa de fallback.
- **Location**: `backend/app/services/gemini_classifier.py`, `backend/app/services/pipeline.py`, `backend/app/services/telemetry.py`.
- **Classifier return type (`R5`)**: criar dataclass `ClassificationResult(data: DocumentoClassificado, model_used: str, attempt_count: int = 1, fallback_triggered: bool = False, tokens_in: int | None = None, tokens_out: int | None = None)`. Para compatibilidade simples com testes existentes, `pipeline.py` aceita `ClassificationResult` ou `DocumentoClassificado` via helper `_unwrap_result()` (ou `FakeClassifier` é atualizado no mesmo PR).
- **Log keys mapping (`R5`)**: o `_log_event` passa a emitir os nomes padronizados de `EVAL-04`: `batch_id`, `file_id` (antes `doc_id`), `route` (`"text"`/`"vision"`, antes `"text"`/`"multimodal"`), `model_used`, `fallback_triggered`, `attempt_count`, `cache_hit`, `tokens_in`, `tokens_out`, `status`, `duration_ms` (antes `latency_ms`). Nenhum texto bruto ou dado pessoal entra no log.

### 7. Prompt-Injection & Resource Guardrails (`SEC-01`, `SEC-02`, `SEC-03`)
- **Purpose**: Tratar texto de PDF/imagem como dado não confiável e limitar consumo de recursos.
- **Location**: `backend/app/services/gemini_classifier.py`, `backend/app/schemas.py`, `backend/app/services/pdf_extractor.py`, `backend/app/services/pipeline.py`, `backend/app/services/zip_exporter.py`.
- **Details**:
  - Delimitadores `<untrusted_document_text>...</untrusted_document_text>` no prompt com instrução explícita para ignorar comandos dentro do documento (`PROMPT_VERSION = "v2"`).
  - `max_length` em `DocumentoClassificado`: `cliente_identificado` = `160`, `nome_sugerido` = `180`, `justificativa` = `200`.
  - **Limites preservados do código atual** em `backend/app/config.py`: `max_request_bytes = 120 * 1024 * 1024`, `max_file_bytes = 20 * 1024 * 1024`, `max_batch_uncompressed_bytes = 100 * 1024 * 1024`, `max_zip_raw_entries = 200`, `max_files_per_batch = 50`, `gemini_timeout_seconds = 30.0` e `gemini_max_retries = 2`; `gemini_classifier.py` já usa timeout de 30 s e até `max_retries + 1` tentativas por modelo.
  - `SEC-03` exige testes nos limites existentes e nos limites ausentes, incluindo fronteiras iguais/acima dos valores, timeout no classificador e número máximo de retries.
  - **Limite de páginas PDF (`R6`)**: adicionar `max_pdf_pages: int = 20` em `Settings` (`backend/app/config.py`). A contagem de páginas via PyMuPDF ocorre **antes** do roteamento tanto para PDFs `text` quanto `vision`/`multimodal`. Se exceder `max_pdf_pages`, o documento recebe `status = DocumentStatus.ERROR`, `retryable = False` e `erro_motivo = "PDF excede o limite máximo de 20 páginas."` (sem chamar a IA).
  - **Limite de comprimento no `.zip` (`R7`)**: reaproveitar a sanitização e colisão `_dupN` já existentes em `sanitizer.py`/`zip_exporter.py`, adicionando `max_len: int = 120` para o `stem` (excluindo extensão e sufixo `_dupN`) e para o nome da pasta de cliente em `sanitize_segment(..., max_len=120)`.

---

## Must never

| # | Mechanism |
| --- | --- |
| N1 | `.gitignore` cobre `.env`, `.pytest-tmp/` e derivados; logger JSON aceita apenas allowlist técnica; `SecretStr` em `config.py`. |
| N2 | `should_require_review()` em `domain/rules.py` é aplicado após a classificação e após edições, forçando `needs_review`. |
| N3 | `WhatsAppCard` exibe banner de alerta explícito e bloqueia/exige confirmação quando `cliente_identificado == "Cliente Não Identificado"` ou há revisão pendente de identificação. |
| N4 | Fixtures de `evals/` e `backend/fixtures/demo/` são 100% sintéticas; validação do dataset falha se detectar padrões de PII real marcados. |
| N5 | Logger estruturado não recebe `text`, `bytes`, `cliente_identificado`, `justificativa` nem `erro_motivo` dinâmico. |
| N6 | React renderiza texto escapado (sem `dangerouslySetInnerHTML`); `zip_exporter.py` sanitiza e limita comprimento de caminhos/nomes. |
| N7 | Nenhum endpoint envia mensagens para API externa do WhatsApp; apenas gera link `wa.me` para clique humano. |
| N8 | `POST /api/batches/demo` usa JSON/arquivos sintéticos locais sem chamar `GeminiClassifier`; `evals` no CI de PR roda apenas `--mode offline`. |
| N9 | Relatórios não preenchidos e README exibem `[PENDING EXECUTION]` até execução real medida. |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| --- | --- | --- | --- |
| Função morta `basic_recompute_batch` com referência indefinida a `get_preset` | `backend/app/services/pipeline.py:50` | Erro em lint/typecheck (`ruff`/`mypy`) e confusão de leitura | Confirmada zero referências via `git grep`; remoção na Fase 1 (`HYG-06`). |
| Confirmação oficial de `GEMINI_MODEL` | `config.py`, `.env.example`, `gemini_classifier.py`, `conftest.py`, `.specs/STATE.md` | Erro `404` ou depreciação ao rodar | PR-1b padroniza os valores pelo ID selecionado pelo usuário; manter C2 `[HUMAN-ONLY]` pendente até confirmação na documentação oficial antes da release. |
| `env_file=".env"` relativo ao `cwd` | `backend/app/config.py:11` | Carrega `.env` errado dependendo de onde `uvicorn` é executado | Resolver via `Path(__file__)` (`HYG-02`). |
| `DocumentoClassificado` sem `max_length` em `cliente_identificado` e `nome_sugerido` | `backend/app/schemas.py:49-60` | Saída gigante/quebra de layout ou colisão de path no SO | Adicionar limites explícitos (`SEC-01`) e truncamento seguro em `zip_exporter.py`. |
| Texto extraído interpolado diretamente no prompt | `backend/app/services/gemini_classifier.py:107-113` | Vulnerável a *prompt injection* indireto | Delimitadores `<untrusted_document_text>` + casos adversariais em `evals/`. |

---

## Tech Decisions (only non-obvious ones)

| Decision | Choice | Rationale |
| --- | --- | --- |
| Engine de persistência default | SQLite (`sqlite3` nativo em volume Docker) atrás da interface `BatchStore` | Zero dependência externa, backup trivial em arquivo único e troca futura simples por PostgreSQL (aprovado em Q2). |
| Honestidade de arquitetura IA | Manter pipeline *Structured Outputs*, sem agente autônomo | Triagem tem passos fixos; loop de agente aumentaria custo, latência e risco sem ganho funcional. |
| Estratégia de evals | Dataset sintético + modo `offline` no CI de PR + modo `live` via `workflow_dispatch` | Proteção contra regressões em todo PR com custo zero de API. |
