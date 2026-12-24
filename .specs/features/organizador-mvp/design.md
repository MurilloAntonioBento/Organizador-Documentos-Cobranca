# Organizador Inteligente de Documentos e Cobrança MVP Design

**Spec**: `.specs/features/organizador-mvp/spec.md`
**Status**: Draft
**Reviewed**: review.md

---

## Architecture Overview

Arquitetura cliente-servidor desacoplada com monorepo simples (`backend/` + `frontend/`). Todas as regras de negócio, validações de segurança, integração com Gemini e geração de `.zip` ficam isoladas no back-end Python/FastAPI (`AD-001`, `AD-002`). O front-end React/Vite é uma camada fina de apresentação e interação em 2 telas.

### Comparação de Abordagens Arquiteturais

| Opção | Descrição | Trade-off | Recomendação |
| --- | --- | --- | --- |
| **A: FastAPI + processamento assíncrono em memória (`BackgroundTasks`) + store TTL em disco temp** | Upload retorna `202` com `batch_id`; pipeline processa até 3 arquivos simultâneos via `asyncio.Semaphore(3)` e UI faz polling de `GET /api/batches/{id}` a cada 1,5s. | Sem dependências externas (Redis/Celery); mantém UI responsiva em lotes de até 50 arquivos. Perde estado se o processo reiniciar. | **Recomendada** (melhor equilíbrio para MVP de portfólio/uso real leve) |
| **B: FastAPI + resposta síncrona em `POST /api/batches`** | Uma única requisição HTTP espera todos os arquivos do lote terminarem. | Mais simples de implementar, mas sofre timeout HTTP/proxy em lotes maiores (20–50 arquivos). | Descartada |
| **C: FastAPI + Celery/Redis + PostgreSQL** | Fila distribuída e banco relacional. | Escala melhor em SaaS multi-tenant, porém adiciona infraestrutura pesada desnecessária ao MVP. | Fora de escopo (evolução futura) |

### Fluxo End-to-End

```mermaid
sequenceDiagram
    actor U as Usuário (Analista)
    participant FE as React + Vite (Tela 1/2)
    participant API as FastAPI (REST)
    participant ING as Ingestion & Zip Guard
    participant PIPE as Pipeline IA (Semaphore 3)
    participant GEM as Gemini API (google-genai)
    participant DOM as Domain Rules
    participant STORE as Batch Store (Mem + TempDir)

    U->>FE: Upload (arquivos/pasta via webkitRelativePath/.zip) + preset + competência
    FE->>API: POST /api/batches (multipart/form-data)
    API->>API: Checar GEMINI_API_KEY (503 se ausente)
    API->>ING: Validar tamanho (120MB req / 20MB file / 100MB uncomp / 200 raw / 50 valid), MIME, Zip-Slip
    ING-->>API: Lista de documentos válidos + skipped
    API->>STORE: Criar Batch (status=processing)
    API-->>FE: 202 Accepted { batch_id, status, ... }
    API->>PIPE: Dispara BackgroundTask
    loop Para cada documento (máx. 3 concorrentes)
        PIPE->>PIPE: Verifica se lote ainda existe (no-op se deletado)
        PIPE->>PIPE: PDF >= 50 chars? modo text : modo multimodal
        PIPE->>GEM: generate_content (DocumentoClassificado, timeout 30s, até 2 retries 429/5xx)
        GEM-->>PIPE: DocumentoClassificado (JSON validado)
        PIPE->>STORE: Atualiza documento (classified / needs_review / error)
    end
    PIPE->>DOM: Recalcula duplicidade, competência, checklist, métricas e WhatsApp
    DOM-->>STORE: Batch concluído (completed / completed_with_errors)
    loop Polling a cada 1,5s enquanto processing
        FE->>API: GET /api/batches/{batch_id}
        API-->>FE: Snapshot completo do Batch
    end
    U->>FE: Edita nome/categoria/cliente/competência (Human-in-the-Loop)
    FE->>API: PATCH /api/batches/{batch_id}/documents/{doc_id}
    API->>DOM: Sanitiza, atualiza e recalcula lote
    API-->>FE: 200 OK Batch atualizado
    U->>FE: Clica "Baixar Tudo Organizado (.zip)"
    FE->>API: GET /api/batches/{batch_id}/download
    API->>DOM: Resolve pastas por cliente e colisões (_dup2)
    API-->>FE: application/zip (streaming)
```

### Decisão de Extração (Texto vs Multimodal)

```mermaid
flowchart TD
    A[Arquivo validado] --> B{Extensão / MIME}
    B -->|PNG / JPEG| C[Modo multimodal]
    B -->|PDF| D[Extrair texto via PyMuPDF]
    D --> E{PDF criptografado / corrompido?}
    E -->|Sim| F[status = error + erro_motivo]
    E -->|Não| G{Chars alfanuméricos >= 50?}
    G -->|Sim| H[Modo text: truncar em 25.000 chars]
    G -->|Não| C
    C --> I[Gemini API: Part.from_bytes + Schema JSON]
    H --> I
    I --> J{Sucesso e schema válido?}
    J -->|Não após retries| F
    J -->|Sim| K{confianca >= 80?}
    K -->|Sim| L[status = classified]
    K -->|Não| M[status = needs_review]
```

### Ciclo de Estados

```mermaid
stateDiagram-v2
    [*] --> processing : POST /api/batches (202)
    processing --> completed : todos válidos processados
    processing --> completed_with_errors : >=1 error e >=1 válido
    processing --> failed : todos os válidos falharam
    completed --> expired : TTL 24h ou DELETE
    completed_with_errors --> expired : TTL 24h ou DELETE
    failed --> expired : TTL 24h ou DELETE
    completed_with_errors --> processing : POST retry (doc elegível)
    failed --> processing : POST retry (doc elegível)
    completed --> completed : PATCH recalcula
    completed_with_errors --> completed_with_errors : PATCH recalcula
    expired --> [*]
```

---

## Code Reuse Analysis

Projeto greenfield: não há código pré-existente no repositório (`Organizador-Documentos-e-Cobranca` está vazio). As bibliotecas padrão e pacotes externos adotados são:

### Existing Components to Leverage

| Component | Location | How to Use |
| --- | --- | --- |
| `zipfile`, `hashlib`, `pathlib`, `re`, `tempfile`, `uuid`, `asyncio` | Python 3.13 stdlib | Extração segura, SHA-256, sanitização de caminhos, semáforo e streaming `.zip` |
| `fastapi` + `pydantic` v2 | `backend/pyproject.toml` | Rotas REST, validação de contratos, `BackgroundTasks`, `StreamingResponse` |
| `pymupdf` (`fitz`) | `backend/pyproject.toml` | Extração rápida de texto de PDF e detecção de arquivo corrompido/protegido |
| `google-genai` | `backend/pyproject.toml` | SDK oficial Gemini com `types.Part.from_bytes` e `response_schema` Pydantic |
| `react`, `vite`, `tailwindcss`, `lucide-react` | `frontend/package.json` | UI responsiva estilo SaaS em 2 telas |
| `pytest`, `httpx` | `backend/pyproject.toml` | Testes unitários de domínio e testes de integração de API com Gemini mockado |
| `vitest`, `@testing-library/react`, `jsdom` | `frontend/package.json` | Testes de componentes e fluxos críticos de UI |

### Integration Points

| System | Integration Method |
| --- | --- |
| Google Gemini API (`AD-003`) | SDK `google-genai` via `GeminiClassifier` injetável (protocolo `DocumentClassifier`) |
| WhatsApp Web | Link client-side `https://wa.me/{telefone}?text={encoded}` (`WA-03`) |
| Sistema de arquivos local | Diretório base `TEMP_STORAGE_DIR` (padrão `tempfile.gettempdir()/organizador_batches/{batch_id}`) |

---

## Components

Estrutura planejada do repositório:

```text
Organizador-Documentos-e-Cobranca/
├── backend/
│   ├── app/
│   │   ├── main.py                  # Factory FastAPI, CORS, handlers globais, lifespan TTL cleanup
│   │   ├── config.py                # Settings Pydantic (GEMINI_API_KEY, GEMINI_MODEL, limites, TTL, CORS)
│   │   ├── schemas.py               # Contratos Pydantic (API + Gemini DocumentoClassificado)
│   │   ├── api/
│   │   │   └── routes.py            # Endpoints REST /api/*
│   │   ├── domain/
│   │   │   ├── presets.py           # Presets de checklist (simples_nacional, lucro_presumido, bpo_financeiro)
│   │   │   ├── sanitizer.py         # Sanitização de paths, pastas de cliente, nome_sugerido e telefone
│   │   │   ├── rules.py             # Detecção de duplicidade, competência, checklist, métricas e reconciliação
│   │   │   └── whatsapp.py          # Formatação determinística da mensagem de cobrança
│   │   └── services/
│   │       ├── storage.py           # BatchStore (índice em memória com asyncio.Lock + tempdir + TTL)
│   │       ├── ingestion.py         # Validação MIME/magic bytes, limites, Zip-Slip guard, extração segura
│   │       ├── pdf_extractor.py     # Extração via PyMuPDF e escolha text vs multimodal
│   │       ├── gemini_classifier.py # Protocolo DocumentClassifier + implementação google-genai com retry
│   │       ├── pipeline.py          # Orquestração em lote com Semaphore(3), ordenação determinística e retry individual
│   │       └── zip_exporter.py      # Geração do .zip organizado por cliente com sufixo _dupN
│   ├── tests/
│   │   ├── test_domain_rules.py
│   │   ├── test_domain_sanitizer.py
│   │   ├── test_domain_whatsapp.py
│   │   ├── test_api_ingestion.py
│   │   ├── test_api_pipeline_and_audit.py
│   │   ├── test_api_export_and_lifecycle.py
│   │   └── test_security_and_health.py
│   ├── pyproject.toml
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── main.tsx
    │   ├── App.tsx                  # Estado de navegação Tela 1 <-> Tela 2 + polling
    │   ├── types/batch.ts           # Tipos TypeScript espelhando schemas.py
    │   ├── api/client.ts            # Wrapper fetch tipado com tratamento de erros em pt-BR
    │   ├── components/
    │   │   ├── UploadDropzone.tsx   # Drag & drop + arquivos + webkitdirectory + .zip
    │   │   ├── ConfigPanel.tsx      # Seletor de preset, competência, telefone opcional e aviso LGPD
    │   │   ├── MetricsBar.tsx       # 3 cards de métricas
    │   │   ├── AuditTable.tsx       # Tabela inline editável, badge amarelo < 80%, tooltip justificativa, retry
    │   │   └── WhatsAppCard.tsx     # Balão estilo WhatsApp, seletor de cliente, copiar e abrir wa.me
    │   └── __tests__/
    │       ├── upload.test.tsx
    │       ├── audit.test.tsx
    │       └── whatsapp.test.tsx
    ├── package.json
    ├── vite.config.ts
    └── tsconfig.json
```

### Principais Contratos de Componentes

- **`BatchStore` (`services/storage.py`)**
  - `create_batch(batch: BatchRecord) -> None`
  - `get_batch(batch_id: str) -> BatchRecord | None` (verifica TTL sob lock; se expirado, remove e retorna `None`)
  - `update_batch(batch_id: str, updater: Callable[[BatchRecord], BatchRecord]) -> BatchRecord | None` (atômico via `asyncio.Lock`; retorna `None` se lote já foi deletado)
  - `delete_batch(batch_id: str) -> bool` (remove pasta temp via `shutil.rmtree` e entrada do dict)
  - `purge_expired() -> int` (varre índice em memória **e** diretórios órfãos em `TEMP_STORAGE_DIR` por `mtime > BATCH_TTL_SECONDS`, executado no lifespan startup e a cada 5 min)

- **`DocumentClassifier` (`services/gemini_classifier.py`)**
  - `async classify_text(filename: str, text: str, competencia_referencia: str) -> DocumentoClassificado`
  - `async classify_bytes(filename: str, data: bytes, mime_type: str, competencia_referencia: str) -> DocumentoClassificado`
  - Retry interno: até 2 retries (`backoff = 1s, 2s + jitter`) apenas para erros transitórios (`429`, qualquer HTTP `5xx`, `TimeoutError`). Timeout por tentativa: `30s`. `temperature=0.0`.

- **`rules.recompute_batch(batch: BatchRecord, presets: dict) -> BatchRecord` (`domain/rules.py`)**
  - Função pura (sem I/O) chamada após o pipeline, após cada `PATCH` e após retry individual.
  - É a **única fonte de verdade** para `alerta` (`ativo`, `tipos: list[TipoAlerta]`, `mensagem`), `checklists`, `metricas`, `status` do lote e `mensagens_whatsapp`.
  - `cliente_chave` = `slug_key(cliente_identificado)` (minúsculas, ASCII sem acento, espaços/pontuação colapsados); primeiro `cliente_identificado` visto no grupo é usado como nome exibível.
  - Duplicidade: `sha256` idêntico entre docs válidos, OU `sha256(texto_normalizado)` idêntico (modo `text`), OU tupla `(cliente_chave, categoria, competencia)` repetida apenas para categoria unitária (`Extrato`).

---

## Data Models & API Contracts

### Enums e Schema Estrito do Gemini (`response_schema`)

```python
from enum import Enum
from typing import Literal, Optional
from pydantic import BaseModel, Field

class BatchStatus(str, Enum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"

class DocumentStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    CLASSIFIED = "classified"
    NEEDS_REVIEW = "needs_review"
    ERROR = "error"
    SKIPPED = "skipped"

TipoAlerta = Literal["duplicidade", "competencia_divergente"]

class CategoriaDocumento(str, Enum):
    NOTA_FISCAL = "Nota Fiscal"
    COMPROVANTE = "Comprovante"
    BOLETO = "Boleto"
    EXTRATO = "Extrato"
    OUTROS = "Outros"

class AlertaDocumentoAPI(BaseModel):
    ativo: bool = False
    tipos: list[TipoAlerta] = Field(default_factory=list)
    mensagem: Optional[str] = None

class DocumentoClassificado(BaseModel):
    """Schema estrito exigido da Gemini API via response_schema (sem campo alerta:
    alertas são calculados exclusivamente de forma determinística por domain/rules.py)."""
    cliente_identificado: str = Field(min_length=1, description="Nome ou razão social do cliente identificado no documento. Se ausente, usar 'Cliente Não Identificado'.")
    categoria: CategoriaDocumento
    competencia: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="Mês/Ano do documento no formato YYYY-MM.")
    nome_sugerido: str = Field(min_length=1, description="Nome padronizado no formato YYYY-MM_ClienteSemEspacos_CategoriaSemEspacos.<ext>.")
    confianca: int = Field(ge=0, le=100, description="Nível de certeza de 0 a 100.")
    justificativa: str = Field(min_length=1, max_length=200, description="Explicação curta de 1 linha do motivo da classificação.")
```

> **Decisão sobre `alerta` (`R5` / `AD-002`):** o schema enviado ao Gemini (`DocumentoClassificado`) não inclui `alerta`. Isso elimina alertas semânticos inconsistentes que sobreviveriam a edições `PATCH` e garante que `domain/rules.py` seja a única fonte determinística de `AlertaDocumentoAPI` (`duplicidade` e `competencia_divergente`).

### Endpoints REST e Contratos JSON

| Método | Rota | Descrição | Status de Resposta |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Status do serviço e presença de `GEMINI_API_KEY` (sem expor segredo). | `200` |
| `GET` | `/api/presets` | Lista presets de checklist (`simples_nacional`, `lucro_presumido`, `bpo_financeiro`). | `200` |
| `POST` | `/api/batches` | Recebe `files` (multipart: PDFs, imagens, pasta via `webkitRelativePath`, `.zip`), `preset_id`, `competencia_referencia` (`YYYY-MM`), `telefone_whatsapp` (opcional: remove não-dígitos e valida 10..15 dígitos). Requer `GEMINI_API_KEY`. | `202`, `400`, `413`, `422`, `503` |
| `GET` | `/api/batches/{batch_id}` | Snapshot completo do lote (status, progresso, métricas, documentos, checklists, mensagens WhatsApp). | `200`, `404` |
| `PATCH` | `/api/batches/{batch_id}/documents/{doc_id}` | Edição manual (`nome_sugerido`, `categoria`, `cliente_identificado`, `competencia`). Bloqueado com `409` se lote `processing` ou doc `skipped`/`error`. Recalcula todo o lote. | `200`, `404`, `409`, `422` |
| `POST` | `/api/batches/{batch_id}/documents/{doc_id}/retry` | Reprocessa um documento em `status: "error"` com `retryable: true`; transiciona lote para `processing` (front-end retoma polling automaticamente). | `202`, `404`, `409` |
| `GET` | `/api/batches/{batch_id}/download` | Baixa `.zip` organizado em pastas por cliente com arquivos válidos renomeados. Bloqueado com `409` se lote `processing` ou `0` válidos. | `200`, `404`, `409` |
| `DELETE` | `/api/batches/{batch_id}` | Remove lote e apaga diretório temporário imediatamente (pipeline em execução faz no-op seguro). | `204`, `404` |

#### Exemplo `GET /api/batches/{batch_id}` (`200 OK`)

```json
{
  "batch_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed_with_errors",
  "preset_id": "simples_nacional",
  "competencia_referencia": "2026-12",
  "telefone_whatsapp": "5511999998888",
  "progresso": { "total": 4, "concluidos": 4 },
  "metricas": {
    "total_arquivos_processados": 3,
    "pendencias_encontradas": 1,
    "tempo_economizado_minutos": 4
  },
  "documentos": [
    {
      "doc_id": "d1",
      "arquivo_original": "docs/scan_001.pdf",
      "sha256": "a3f1...",
      "extraction_mode": "multimodal",
      "status": "classified",
      "cliente_identificado": "Padaria Sol LTDA",
      "categoria": "Nota Fiscal",
      "competencia": "2026-12",
      "nome_sugerido": "2026-12_PadariaSolLTDA_NotaFiscal.pdf",
      "confianca": 96,
      "justificativa": "DANFE emitida por Padaria Sol LTDA em 12/2026.",
      "alerta": { "ativo": false, "tipos": [], "mensagem": null },
      "retryable": false,
      "erro_motivo": null
    },
    {
      "doc_id": "d2",
      "arquivo_original": "docs/foto_recibo.jpg",
      "sha256": "b9c2...",
      "extraction_mode": "multimodal",
      "status": "needs_review",
      "cliente_identificado": "Padaria Sol LTDA",
      "categoria": "Comprovante",
      "competencia": "2026-11",
      "nome_sugerido": "2026-11_PadariaSolLTDA_Comprovante.jpg",
      "confianca": 72,
      "justificativa": "Imagem com baixa nitidez; data sugere novembro/2026.",
      "alerta": {
        "ativo": true,
        "tipos": ["competencia_divergente"],
        "mensagem": "Competência 2026-11 diverge da referência 2026-12 (mês anterior)."
      },
      "retryable": false,
      "erro_motivo": null
    },
    {
      "doc_id": "d3",
      "arquivo_original": "docs/planilha.xlsx",
      "sha256": null,
      "extraction_mode": null,
      "status": "skipped",
      "cliente_identificado": null,
      "categoria": null,
      "competencia": null,
      "nome_sugerido": null,
      "confianca": null,
      "justificativa": null,
      "alerta": { "ativo": false, "tipos": [], "mensagem": null },
      "retryable": false,
      "erro_motivo": "Formato não suportado (.xlsx). Aceitos: .pdf, .png, .jpg, .jpeg, .zip."
    },
    {
      "doc_id": "d4",
      "arquivo_original": "docs/senha.pdf",
      "sha256": "c7d4...",
      "extraction_mode": "text",
      "status": "error",
      "cliente_identificado": null,
      "categoria": null,
      "competencia": null,
      "nome_sugerido": null,
      "confianca": null,
      "justificativa": null,
      "alerta": { "ativo": false, "tipos": [], "mensagem": null },
      "retryable": false,
      "erro_motivo": "PDF protegido por senha; envie uma versão desbloqueada."
    }
  ],
  "checklists": [
    {
      "cliente_identificado": "Padaria Sol LTDA",
      "itens": [
        { "categoria": "Nota Fiscal", "status": "OK", "quantidade": 1 },
        { "categoria": "Comprovante", "status": "OK", "quantidade": 1 },
        { "categoria": "Extrato", "status": "Pendente", "quantidade": 0 }
      ],
      "pendencias": ["Extrato"]
    }
  ],
  "mensagens_whatsapp": [
    {
      "cliente_identificado": "Padaria Sol LTDA",
      "mensagem": "Olá, Padaria Sol LTDA! 👋\n\nConferimos os documentos da competência *12/2026*:\n\n✅ Nota Fiscal (1)\n✅ Comprovante (1)\n\nPendências para fechamento:\n⏳ Extrato\n\n⚠️ Atenção:\n- foto_recibo.jpg: Competência 2026-11 diverge da referência 2026-12 (mês anterior).\n\nPode nos enviar o(s) item(ns) pendente(s) assim que possível? Obrigado!"
    }
  ],
  "created_at": "2026-12-24T18:29:00Z",
  "expires_at": "2026-12-25T18:29:00Z"
}
```

#### Exemplo `PATCH /api/batches/{batch_id}/documents/{doc_id}`

Request body (campos opcionais, ao menos um obrigatório):
```json
{
  "nome_sugerido": "2026-12_PadariaSolLTDA_Extrato.jpg",
  "categoria": "Extrato",
  "cliente_identificado": "Padaria Sol LTDA",
  "competencia": "2026-12"
}
```

---

## Error Handling

- **Ordem de checks na ingestão (`POST /api/batches`):**
  1. Checar `settings.gemini_api_key` configurada (`503` se ausente).
  2. Checar `Content-Length` / bytes totais lidos no stream multipart (`<= 120 MiB`, senão `413`).
  3. Validar `preset_id`, `competencia_referencia` (`YYYY-MM`) e `telefone_whatsapp` (strip não-dígitos; vazio vira `None`; senão exige `10..15` dígitos, senão `422`).
  4. Upload de pasta envia `FormData.append("files", file, file.webkitRelativePath || file.name)`.
  5. Leitura em chunks de 64 KB por arquivo/container (bloqueia `> 20 MiB` com `413` antes de gravar em disco).
  6. Validação de `.zip`: rejeita corrompido/senha (`400`); limita total de entradas brutas (`<= 200`, senão `413`); ignora `__MACOSX/`, `.DS_Store`, `Thumbs.db` e diretórios; bloqueia symlink (`stat.S_ISLNK(info.external_attr >> 16)`), bytes nulos `\x00`, `PureWindowsPath`/`PurePosixPath` absoluto e `..`; marca `.zip` aninhado como `skipped`.
  7. Acumula bytes reais descompactados entre TODOS os arquivos soltos e extraídos (`<= 100 MiB`, senão `413`) e conta arquivos válidos suportados (`<= 50`, senão `413`).
  8. Checagem de *magic bytes* (`%PDF-`, `\x89PNG\r\n\x1a\n`, `\xff\xd8\xff`) além da extensão; divergentes viram `status: "skipped"`.
  9. Gravação isolada em `temp_dir/<batch_id>/<doc_id><ext>` (nunca usando nome enviado pelo cliente como path físico).
- **Concorrência / Guards:** `PATCH`, `retry` e `download` retornam `409` enquanto `batch.status == "processing"`. `retry` transiciona `batch.status = "processing"` e dispara `BackgroundTasks` para esse `doc_id`; `App.tsx` retoma polling automaticamente sempre que `batch.status === "processing"`.
- **Handlers globais seguros:** handlers de `RequestValidationError` (`422`) e `Exception` (`500`) retornam mensagens estáticas em pt-BR sem `str(exc)` nem `input_value` (proteção `N1` / `SEC-01`).
- **Rollback:** se `POST /api/batches` falhar com `400`/`413`/`422`/`503` após criar diretório temporário parcial, `ingestion.py` executa `shutil.rmtree(batch_dir, ignore_errors=True)` em `try/except`.
- **Logging:** JSON em `stdout` com `batch_id`, `doc_id`, `extraction_mode`, `latency_ms`, `status`. Nunca loga bytes, texto extraído, `cliente_identificado` sensível ou `GEMINI_API_KEY`.
- **CORS padrão:** `CORS_ORIGINS=http://localhost:5173` (lista separada por vírgula em `.env.example`).

---

## Must never

| # | Mechanism |
| --- | --- |
| N1 | `config.py` lê `GEMINI_API_KEY` via `SecretStr` exclusivamente no back-end (`503` em `POST /api/batches` se ausente); handlers `422`/`500` e `erro_motivo` emitem apenas mensagens estáticas (sem `str(exc)`/`input_value`); CORS restrito a `CORS_ORIGINS` (padrão `http://localhost:5173`). |
| N2 | Paths físicos usam somente `batch_dir / f"{doc_id}{safe_ext}"` (UUID4 + whitelist). Entradas de `.zip` com path absoluto (`PurePosixPath`/`PureWindowsPath`), `..`, `\x00` ou symlink (`stat.S_ISLNK`) são bloqueadas em `ingestion.py`. Na exportação, `sanitizer.sanitize_segment()` remove separadores, `..` e chars proibidos e `zipfile.ZipInfo` recebe somente o path relativo sanitizado. |
| N3 | `ingestion.py` cria registro `DocumentoRecord(status="skipped", erro_motivo=...)` para cada arquivo rejeitado (exceto lixo de SO `__MACOSX/`, `.DS_Store`, `Thumbs.db`); `pipeline.py` registra `status="error"` com `retryable` explícito; `rules.py` mantém duplicatas marcadas com `alerta`. |
| N4 | `gemini_classifier.py` usa `response_schema=DocumentoClassificado` e `model_validate_json`; qualquer erro de parse/API retorna exceção capturada pelo `pipeline.py` que grava `status="error"` sem preencher `categoria`/`nome_sugerido`. `zip_exporter.py` filtra estritamente `status in ("classified", "needs_review")`. |
| N5 | `PATCH /api/batches/{id}/documents/{doc_id}` (bloqueado com `409` em `processing`/`skipped`/`error`) persiste os campos editados diretamente no `BatchRecord` e chama `recompute_batch()`; `zip_exporter.py` lê exclusivamente o `BatchRecord` vigente. |
| N6 | Front-end não implementa nenhuma regra de negócio (dedup, alerta, contagem, checklist ou template WhatsApp); consome apenas os arrays e objetos já computados por `domain/rules.py` e `domain/whatsapp.py`. |
| N7 | `ingestion.py` valida bytes totais da requisição (`120 MiB`), tamanho por arquivo/container (`20 MiB`), entradas brutas de `.zip` (`200`), bytes reais descompactados cumulativos (`100 MiB`) e contagem de arquivos válidos (`50`), abortando com HTTP `413` e removendo arquivos parciais antes de qualquer chamada Gemini. |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| --- | --- | --- | --- |
| *Zip Bomb* com cabeçalho `file_size` adulterado | `backend/app/services/ingestion.py` (novo) | Exaustão de RAM/disco do servidor | Contar bytes efetivamente lidos em chunks de 64 KB durante a extração e abortar ao ultrapassar 20 MB/arquivo ou 100 MB/lote. |
| Rate limit `429` em lotes de 50 arquivos no Free Tier Gemini | `backend/app/services/pipeline.py` (novo) | Muitos itens caem em `status: error` | `asyncio.Semaphore(3)` + backoff exponencial (2 retries) + botão de retry individual na tabela. |
| Depreciação de `gemini-2.5-flash` em 2026-12-01 | `backend/app/config.py` (novo) | Uso de string depreciada e surpresa de custo/latência | Parametrizar `GEMINI_MODEL` (`gemini-3.5-flash-lite` proposto em Q1) conforme `AD-003`. |
| Perda de lotes em reinício do servidor (memória) | `backend/app/services/storage.py` (novo) | `404` após restart durante o MVP | Aceitável no MVP efêmero (Q2); isolar `BatchStore` em interface limpa para troca futura por SQLite/Redis. |
| Colisão de nomes após edição manual ou duplicatas | `backend/app/services/zip_exporter.py` (novo) | Sobrescrita silenciosa de arquivo dentro do `.zip` | Rastrear `set` de paths já emitidos (case-insensitive) e aplicar sufixo `_dup2`, `_dup3` antes da extensão. |
| `navigator.clipboard` indisponível em HTTP não-HTTPS | `frontend/src/components/WhatsAppCard.tsx` (novo) | Falha silenciosa ao clicar em "Copiar Mensagem" | Fallback automático com `textarea` temporário + `document.execCommand("copy")` e mensagem clara em caso de falha. |
| PDF escaneado com texto mínimo de rodapé de scanner | `backend/app/services/pdf_extractor.py` (novo) | Envio de texto inútil em vez da imagem do documento | Threshold de 50 caracteres alfanuméricos (Q7); abaixo disso cai automaticamente para `multimodal`. |

---

## Tech Decisions (only non-obvious ones)

| Decision | Choice | Rationale |
| --- | --- | --- |
| Upload assíncrono com polling (`202` + `GET`) | `BackgroundTasks` + polling 1,5s | Evita timeouts HTTP e mostra progresso real na Tela 1 sem a complexidade de WebSocket/Redis. |
| Injeção de `DocumentClassifier` | `Protocol` Python + override FastAPI | Permite testes de integração determinísticos, rápidos e sem custo de API Gemini. |
| Nome físico vs nome exibido/exportado | Físico = `{doc_id}{ext}`; lógico = `arquivo_original` / `nome_sugerido` | Elimina completamente risco de *path traversal* e conflito de encoding no filesystem Windows/Linux. |
| Limite de texto extraído de PDF | 25.000 caracteres | Cobre notas/extratos comuns com folga mantendo latência e custo baixos no Gemini. |
| Identificação de competência divergente | Comparação exata `doc.competencia != batch.competencia_referencia` | Detecta tanto mês anterior quanto mês futuro incorreto, diferenciando a mensagem na saída. |
| Normalização de duplicidade heurística | `sha256` (binário), `sha256(texto_normalizado)` (texto) ou `(cliente_chave, categoria, competencia)` apenas para `Extrato` | Evita falsos positivos em múltiplas notas/recibos legítimos do mesmo mês. |
| Validação de `confianca` | `status = "needs_review"` quando `< 80` | Mantém o mesmo threshold na API e na UI (badge amarelo). |
