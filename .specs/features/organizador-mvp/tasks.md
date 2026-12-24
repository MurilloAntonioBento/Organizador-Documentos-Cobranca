# Organizador Inteligente de Documentos e Cobrança MVP Tasks

**Approved**: 2026-12-24 - user: "3. O plano de implementação nas 6 fatias em .specs/features/organizador-mvp/tasks.md"
**Slice gate**: `backend/.venv/Scripts/pytest.exe -v backend/tests`
**Run backend**: `backend/.venv/Scripts/pytest.exe -v backend/tests`
**Run frontend**: `npm --prefix frontend test -- --run --reporter=verbose`
**Build**: `backend/.venv/Scripts/pytest.exe -v backend/tests; npm --prefix frontend run build; npm --prefix frontend run typecheck; npm --prefix frontend test -- --run`

## Slices

- [x] **S1** Caminho vertical mínimo (health, presets, upload de PDF digital, classificação texto com schema estrito, proteção básica de segredos e navegação Tela 1 -> Tela 2) - ING-01, PROC-01, PROC-03, CHK-01, SEC-01
  Where: `backend/pyproject.toml`, `backend/app/main.py`, `backend/app/config.py`, `backend/app/schemas.py`, `backend/app/domain/presets.py`, `backend/app/services/storage.py`, `backend/app/services/pdf_extractor.py`, `backend/app/services/gemini_classifier.py`, `backend/app/services/pipeline.py`, `backend/app/api/routes.py`, `backend/tests/test_security_and_health.py`, `backend/tests/test_api_ingestion.py`, `frontend/` (scaffold Vite + React + Tailwind + `api/client.ts` + `App.tsx`)
- [x] **S2** Ingestão em lote segura (pastas `webkitRelativePath`, `.zip`, rejeição seletiva MIME/extensão, guard *Zip-Slip*/symlinks/Windows path, limites *Zip Bomb* e erros `400`/`413`) - ING-02..06
  Where: `backend/app/services/ingestion.py`, `backend/app/domain/sanitizer.py`, `backend/tests/test_api_ingestion.py`, `backend/tests/test_domain_sanitizer.py`, `frontend/src/components/UploadDropzone.tsx`
- [x] **S3** Classificação multimodal, status de confiança, retries/falhas parciais, semáforo de concorrência e alertas determinísticos (duplicidade + competência divergente) - PROC-02, PROC-04..08
  Where: `backend/app/services/pdf_extractor.py`, `backend/app/services/gemini_classifier.py`, `backend/app/services/pipeline.py`, `backend/app/domain/rules.py`, `backend/tests/test_domain_rules.py`, `backend/tests/test_api_pipeline_and_audit.py`
- [x] **S4** Motor de regras completo (agrupamento por cliente, checklist, métricas), auditoria *Human-in-the-Loop* (`PATCH` + retry individual) e exportação `.zip` sanitizada - CHK-02..04, AUD-01..04, EXP-01..03
  Where: `backend/app/domain/rules.py`, `backend/app/domain/sanitizer.py`, `backend/app/services/zip_exporter.py`, `backend/app/api/routes.py`, `backend/tests/test_api_export_and_lifecycle.py`, `frontend/src/components/MetricsBar.tsx`, `frontend/src/components/AuditTable.tsx`, `frontend/src/__tests__/audit.test.tsx`
- [x] **S5** Cobrança formatada via WhatsApp (gerador back-end por cliente, card estilo WhatsApp, seletor de cliente, cópia com fallback e link `wa.me`) - WA-01..03
  Where: `backend/app/domain/whatsapp.py`, `backend/tests/test_domain_whatsapp.py`, `frontend/src/components/WhatsAppCard.tsx`, `frontend/src/__tests__/whatsapp.test.tsx`
- [x] **S6** Fluxo SaaS em 2 telas (upload/configuração completo, loading/polling/retomada no retry, erros recuperáveis, responsividade, aviso LGPD) e ciclo de vida TTL/DELETE com limpeza de órfãos - UI-01..04, LIFE-01
  Where: `backend/app/services/storage.py`, `backend/app/main.py`, `backend/tests/test_api_export_and_lifecycle.py`, `frontend/src/components/ConfigPanel.tsx`, `frontend/src/App.tsx`, `frontend/src/__tests__/upload.test.tsx`

## Checks

**C1** - Fluxo visual em 2 telas (Tela 1 upload/configuração -> Tela 2 métricas, auditoria com badge amarelo `< 80%`, tooltip de justificativa e balão WhatsApp) em desktop e tablet (UI-01, UI-03, AUD-01)
Proof: walk

## Handoff

**Settled mid-build:** none
**Dispatched:** none
**Walked:** Sem browser interativo no ambiente CLI; o fluxo ponta a ponta foi exercitado pelos testes de componente Vitest/RTL (`upload.test.tsx`, `audit.test.tsx`, `whatsapp.test.tsx`) e build Vite (`vite build`). Para inspeção visual manual: subir `uvicorn app.main:app --reload` em `backend/` (com `GEMINI_API_KEY` em `.env`) e `npm run dev` em `frontend/`, abrir `http://localhost:5173`, selecionar arquivos/.zip + preset + competência e clicar em "Processar Documentos".
