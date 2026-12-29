> [English documentation](README.md).

# DocFlow Cobrança

Aplicação web full-stack desenvolvida para automatizar a triagem, classificação e renomeação de documentos fiscais e financeiros em lote utilizando Inteligência Artificial, além de identificar pendências por cliente com base em checklists configuráveis e gerar mensagens prontas para cobrança via WhatsApp.

## Demonstração

### Tela Principal — Upload e Configuração (Desktop)

Área de envio em lote (arquivos soltos, pastas inteiras ou `.zip`), seleção de perfil de checklist, competência e telefone com máscara:

<img src="docs/principalPC.png" alt="Tela de envio e configuração do DocFlow Cobrança em desktop" width="1000">

### Tela Principal — Responsividade (Mobile)

Interface adaptada para dispositivos móveis mantendo todas as opções de envio e configuração:

<img src="docs/principalCelular.png" alt="Tela de envio e configuração do DocFlow Cobrança em celular" width="300">

### Dashboard de Auditoria e Cobrança (Desktop)

Painel com métricas de produtividade, tabela de auditoria _Human-in-the-Loop_ (nível de confiança, justificativa da IA e edição rápida), alertas de duplicidade/competência, download do `.zip` organizado e cobrança gerada para WhatsApp:

<img src="docs/organizadoPC.png" alt="Dashboard de auditoria e cobrança do DocFlow Cobrança em desktop" width="1000">

### Dashboard de Auditoria e Cobrança (Mobile)

Visualização responsiva do painel de revisão e disparo rápido via WhatsApp no celular:

<img src="docs/organizadoCelular.png" alt="Dashboard de auditoria e cobrança do DocFlow Cobrança em celular" width="300">

## Como executar

**Pré-requisitos:**

É necessário ter **Python 3.11+** e **Node.js 18+** instalados, além de uma chave gratuita da API do Google Gemini gerada no [Google AI Studio](https://aistudio.google.com/apikey).

**Passo a passo**

1. Clone o repositório e entre na pasta do projeto:

```bash
git clone https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca.git
cd Organizador-Documentos-Cobranca
```

2. Configure e inicie o Back-end (FastAPI):

```bash
cd backend
python -m venv .venv

# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env
```

Abra o arquivo `.env` dentro da pasta `backend` e adicione a sua chave da API:

```env
GEMINI_API_KEY=sua_chave_aqui
GEMINI_MODEL=gemini-3.5-flash-lite
CORS_ORIGINS=http://localhost:5173
```

Inicie o servidor da API:

```bash
uvicorn app.main:app --reload
```

3. Em outro terminal, configure e inicie o Front-end (React + Vite):

```bash
cd frontend
npm install
npm run dev
```

4. Acesse no navegador `http://localhost:5173`, selecione um checklist (ex.: _Simples Nacional_) e envie PDFs, imagens de comprovantes ou um arquivo `.zip` para testar.

### Tecnologias utilizadas

<div data-importer="techs" align="left">
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/react/react-original.svg" height="40" alt="react logo"  />
  <img width="12" />
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/typescript/typescript-original.svg" height="40" alt="typescript logo"  />
  <img width="12" />
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/tailwindcss/tailwindcss-original-wordmark.svg" height="40" alt="tailwindcss logo"  />
  <img width="12" />
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/python/python-original.svg" height="40" alt="python logo"  />
  <img width="12" />
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/fastapi/fastapi-original.svg" height="40" alt="fastapi logo"  />
</div>

- **Front-end:** React, TypeScript, Vite, Tailwind CSS, Lucide Icons, Vitest
- **Back-end:** Python, FastAPI, Pydantic v2, PyMuPDF (`fitz`), Google GenAI SDK, Pytest

## Estrutura do projeto

```text
.
├── CONTRIBUTING.md
├── .github/
│   └── workflows/
│       └── ci.yml
├── LICENSE
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── routes.py
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── presets.py
│   │   │   ├── rules.py
│   │   │   ├── sanitizer.py
│   │   │   └── whatsapp.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── gemini_classifier.py
│   │   │   ├── ingestion.py
│   │   │   ├── pdf_extractor.py
│   │   │   ├── pipeline.py
│   │   │   ├── storage.py
│   │   │   └── zip_exporter.py
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── main.py
│   │   └── schemas.py
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_api_export_and_lifecycle.py
│   │   ├── test_api_ingestion.py
│   │   ├── test_api_pipeline_and_audit.py
│   │   ├── test_config.py
│   │   ├── test_domain_rules.py
│   │   ├── test_domain_sanitizer.py
│   │   ├── test_domain_whatsapp.py
│   │   ├── test_gemini_classifier.py
│   │   └── test_security_and_health.py
│   ├── .env.example
│   ├── pyproject.toml
│   └── requirements.txt
├── docs/
│   ├── organizadoCelular.png
│   ├── organizadoPC.png
│   ├── principalCelular.png
│   ├── principalPC.png
│   └── screenshot-guide.md
├── frontend/
│   ├── public/
│   │   ├── favicon.svg
│   │   └── og-image.png
│   ├── src/
│   │   ├── __tests__/
│   │   │   ├── audit.test.tsx
│   │   │   ├── upload.test.tsx
│   │   │   └── whatsapp.test.tsx
│   │   ├── api/
│   │   │   └── client.ts
│   │   ├── components/
│   │   │   ├── AuditTable.tsx
│   │   │   ├── ConfigPanel.tsx
│   │   │   ├── MetricsBar.tsx
│   │   │   ├── SiteFooter.tsx
│   │   │   ├── SiteHeader.tsx
│   │   │   ├── UploadDropzone.tsx
│   │   │   └── WhatsAppCard.tsx
│   │   ├── lib/
│   │   │   └── scrollToTop.ts
│   │   └── types/
│   │       └── batch.ts
│   │   ├── App.tsx
│   │   ├── index.css
│   │   ├── main.tsx
│   │   ├── test-setup.ts
│   │   └── vite-env.d.ts
│   ├── index.html
│   ├── package-lock.json
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── .specs/                  # Histórico de especificação e desenvolvimento spec-driven
├── .gitignore
└── README.md
```

## Decisões técnicas

**Separação entre semântica de IA e regras determinísticas:** A IA é responsável apenas por extrair e classificar os metadados do documento (`cliente`, `categoria`, `competência`, `confiança` e `justificativa`) via _Structured Outputs_ (JSON Schema). Regras como detecção de duplicidade por hash SHA-256, divergência de competência, cruzamento com checklist e montagem da mensagem do WhatsApp rodam de forma determinística no back-end, garantindo que qualquer edição manual feita pelo usuário na tabela recalcule tudo instantaneamente.

**Roteamento multimodal (Texto vs. Visão):** O back-end verifica se o PDF possui camada de texto legível usando PyMuPDF. Quando há texto suficiente, envia apenas o conteúdo textual (reduzindo latência e custo); quando o arquivo é uma imagem (`.png`/`.jpg`) ou PDF escaneado sem texto, envia o arquivo diretamente para a capacidade multimodal do Gemini.

**Resiliência e fallback de modelos:** Para evitar falhas por limite de taxa (`429`) ou instabilidade de modelo, o processamento em lote limita a concorrência simultânea (`asyncio.Semaphore`), aplica _retries_ com _exponential backoff_ e alterna automaticamente para modelos de fallback configurados caso o modelo principal esteja indisponível.

**Segurança na ingestão de arquivos `.zip`:** A descompactação valida cada entrada antes de gravar em disco temporário isolado, bloqueando tentativas de _Path Traversal_ (_Zip-Slip_), links simbólicos, arquivos de metadados do sistema (`__MACOSX`, `.DS_Store`) e limites excessivos de tamanho descompactado (_Zip Bomb_).

**Pipeline e barreira humana:** O DocFlow é um pipeline determinístico de classificação com _Structured Outputs_, não um agente autônomo. Ele prepara texto para WhatsApp e apenas abre um link `wa.me` após ação explícita da pessoa usuária; não envia mensagens automaticamente. Um eventual agente futuro deverá operar em modo somente leitura por padrão, ter teto explícito de passos e custo e exigir aprovação humana antes de qualquer ação externa.

**Processamento assíncrono com polling:** O envio do lote retorna `202 Accepted` imediatamente enquanto a fila roda em segundo plano, permitindo que o front-end acompanhe o progresso em tempo real sem bloquear a requisição HTTP.

### Privacidade e retenção

Não envie dados pessoais ou sensíveis reais usando o **Gemini Free Tier**. O uso com clientes reais exige um tier pago sem retenção dos dados para treinamento, sujeito à decisão jurídica e operacional humana **C7**. Os lotes expiram automaticamente após 24 horas; a interface também permite usar **“Apagar lote agora”** para exclusão imediata. Os logs estruturados JSON mantêm apenas campos técnicos permitidos e não registram texto bruto dos documentos nem dados pessoais.

## Limitações conhecidas

- O armazenamento dos lotes processados é mantido em memória e diretório temporário com expiração automática (TTL), sendo reiniciado caso o servidor back-end seja encerrado.
- Em chaves gratuitas (_Free Tier_) da API do Gemini, lotes muito grandes enviados em sequência rápida podem atingir o limite de requisições por minuto da cota gratuita; não use esse tier com dados pessoais ou sensíveis reais.
- Para espaçar as chamadas dos evals live no Free Tier, configure `GEMINI_API_KEY` e execute `python -m evals.run --mode live --delay-seconds 4` (ou defina `EVAL_LIVE_DELAY_SECONDS=4`).
- A identificação automática do nome do cliente depende da presença da razão social ou nome no corpo do documento; quando ausente, o sistema agrupa como _Cliente Não Identificado_ para ajuste manual na tabela.

## O que eu faria diferente com mais uma semana

Com mais tempo, eu priorizaria:

1. Persistir o histórico de lotes e configurações de clientes em banco de dados (PostgreSQL/SQLite) com autenticação por escritório;
2. Adicionar integração direta com armazenamento em nuvem (Google Drive ou SharePoint) para importar pastas sem precisar baixar e compactar manualmente;
3. Implementar envio via _Server-Sent Events_ (SSE) ou WebSockets no lugar de _polling_ para atualizar o progresso de cada arquivo em tempo real.

# Autor: Murillo Antonio Bento
<img width=100% src="https://capsule-render.vercel.app/api?type=waving&color=8F0D87&height=120&section=footer"/>
