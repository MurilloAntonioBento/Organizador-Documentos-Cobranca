# STATE

## Decisions

### AD-001
- **Decision**: Adotar Python 3.13 com FastAPI como back-end e React + Vite + Tailwind CSS + Lucide Icons como front-end.
- **Reason**: Python oferece `zipfile` nativo, extração de PDF madura (`pymupdf`), SDK oficial `google-genai` com `response_schema` via Pydantic v2 e `pytest` simples para testes unitários e de integração.
- **Trade-off**: Mantém dois runtimes no repositório (`python` e `node`) em vez de um monólito apenas TypeScript.
- **Scope**: Todo o repositório (`backend/` e `frontend/`).
- **Date**: 2026-12-24
- **Status**: active

### AD-002
- **Decision**: Centralizar todas as regras de negócio (deduplicação, alertas de competência, normalização de nomes, cálculo de checklist, métricas e geração da mensagem de WhatsApp) no back-end em `backend/app/domain/`.
- **Reason**: Mantém fonte única de verdade entre a auditoria exibida, as edições manuais e o `.zip` exportado, e garante que toda regra seja coberta por testes automatizados de back-end.
- **Trade-off**: Edições manuais na Tela 2 fazem uma chamada `PATCH` ao back-end para recomputar checklist, alertas e mensagem.
- **Scope**: `backend/app/domain/` e `frontend/src/api/`.
- **Date**: 2026-12-24
- **Status**: active

### AD-003
- **Decision**: Parametrizar o modelo Gemini via variável de ambiente `GEMINI_MODEL` com padrão `gemini-3.5-flash-lite` (sujeito à confirmação Q1 do usuário devido à depreciação de `gemini-2.5-flash` em 2026-12-01).
- **Reason**: Evita acoplamento fixo a um modelo depreciado e permite trocar o modelo sem alterar código.
- **Trade-off**: Requer confirmação explícita do usuário antes da implementação para alinhar com a documentação atual do Google AI.
- **Scope**: `backend/app/config.py` e `backend/app/services/gemini_classifier.py`.
- **Date**: 2026-12-24
- **Status**: active

## Testing

> Confirmado pelo usuário em 2026-12-24 ("2. A estratégia ## Testing em .specs/STATE.md").

| Code layer | Test type | Depth | Location | Command |
| --- | --- | --- | --- | --- |
| Domain / Rules (`backend/app/domain/`) | unit | todos os branches; 1:1 com critérios e edge cases | `backend/tests/test_*.py` | `pytest -v backend/tests/test_domain_*.py` |
| API / Pipeline (`backend/app/api/`, `backend/app/services/`) | integration | cada rota: feliz, borda e erro (Gemini mockado via interface) | `backend/tests/test_api_*.py` | `pytest -v backend/tests/test_api_*.py` |
| Front-end (`frontend/src/`) | component + unit | fluxos críticos de upload, auditoria e WhatsApp (Vitest + RTL) | `frontend/src/**/*.test.tsx` | `npm --prefix frontend test -- --run --reporter=verbose` |
| Config / Schemas | build | build + typecheck + lint | - | `npm --prefix frontend run build` |

## Handoff

- **Feature**: `organizador-mvp` (`.specs/features/organizador-mvp/`)
- **Phase / Slice**: Execute / S1
- **Completed**: none
- **In-progress** (file:line): iniciando S1
- **Next step**: Implementar S1, rodar gate e commitar.
- **Blockers**: none
- **Uncommitted files**: `.specs/`
- **Branch**: main
