# Organizador Inteligente de Documentos e Cobrança MVP Specification

**Approved**: 2026-12-24 - user: "Também aprovo explicitamente: 1. .specs/features/organizador-mvp/spec.md"

## Problem Statement

Escritórios de contabilidade, financeiro e BPO recebem lotes desorganizados de documentos de clientes (PDFs, fotos de comprovantes, pastas e `.zip`) com nomes genéricos. A triagem manual, renomeação, conferência de checklist e redação de cobrança via WhatsApp consomem tempo operacional e geram erros de competência e esquecimentos. Este MVP automatiza ingestão em lote, classificação com IA multimodal, auditoria *Human-in-the-Loop*, exportação em `.zip` organizado e geração da mensagem de cobrança.

## Goals

- [ ] Reduzir o tempo de triagem manual de documentos de clientes em referência estimada de 2 min por arquivo processado.
- [ ] Classificar e sugerir nomes padronizados com saída JSON estrita e justificativa auditável para 100% dos arquivos válidos enviados.
- [ ] Destacar automaticamente itens com baixa confiança (`< 80%`), duplicidades e competência divergente antes da exportação.
- [ ] Gerar em um clique o `.zip` organizado por cliente (respeitando edições manuais) e a mensagem pronta para WhatsApp.

## Out of Scope

Explicitamente excluído deste MVP para manter o escopo enxuto e entregável.

| Feature | Reason |
| --- | --- |
| Autenticação, login e multi-tenancy | MVP de portfólio e validação local de fluxo; exige gestão de usuários e RBAC em fase futura. |
| Banco de dados relacional (PostgreSQL/Supabase) e histórico permanente | MVP focado no processamento por lote com armazenamento efêmero (ver Q2). |
| Envio automático de WhatsApp via API oficial (Meta/Twilio) | O MVP gera mensagem e link `wa.me` para envio manual assistido; reduz custo e risco de envio indevido. |
| Criação/edição dinâmica de presets de checklist pela UI | Presets são fixos e versionados no código neste MVP (ver Q4). |
| OCR externo (Tesseract/Cloud Vision) separado | A visão multimodal nativa do Gemini já cobre imagens e PDFs escaneados sem texto. |
| Suporte a `.docx`, `.xlsx`, `.heic` ou `.rar` | Escopo restrito a `.pdf`, `.png`, `.jpg`/`.jpeg` e arquivos `.zip`. |

---

## Must never

| # | Must never | Criterion |
| --- | --- | --- |
| N1 | Expor `GEMINI_API_KEY` ou conteúdo bruto de documentos sensíveis em respostas HTTP ao front-end ou em logs do servidor. | SEC-01 |
| N2 | Permitir leitura ou escrita fora do diretório temporário isolado do lote (*Zip Slip* / *path traversal*) via nomes de entrada do `.zip` ou `nome_sugerido` editado. | ING-04, EXP-02 |
| N3 | Descartar silenciosamente um arquivo enviado (extensão inválida, protegido por senha, falha da IA ou duplicata) sem registro visível de status e motivo. | ING-03, PROC-05, AUD-04 |
| N4 | Fabricar classificação/categoria ou incluir arquivos em erro no `.zip` organizado quando a API Gemini falhar ou retornar JSON inválido. | PROC-04, PROC-05 |
| N5 | Exportar o `.zip` ignorando edições manuais (*Human-in-the-Loop*) feitas na tabela de auditoria. | AUD-02, EXP-01 |
| N6 | Calcular métricas, alertas, checklist ou mensagem de WhatsApp com lógica divergente entre a tela e o back-end (ou fora de camada testada). | CHK-01, CHK-02, WA-01 |
| N7 | Processar arquivos ou `.zip` acima dos limites configurados (*Zip Bomb* / exaustão de memória ou quota da API). | ING-05 |

## External behavior

| Behavior relied on | Verified by | Evidence |
| --- | --- | --- |
| `gemini-2.5-flash` foi depreciado; desde 2026-12-01 chamadas para ele são roteadas automaticamente para `gemini-3.5-flash-lite` e cobradas na tabela do novo modelo. | doc | `https://ai.google.dev/gemini-api/docs/deprecations` (consultado em 2026-12-24). Ver Q1. |
| SDK `google-genai` aceita PDF e imagens inline via `types.Part.from_bytes` e impõe JSON Schema estrito via `response_mime_type="application/json"` + `response_schema` Pydantic. | doc | `https://ai.google.dev/gemini-api/docs/structured-output` e `https://ai.google.dev/gemini-api/docs/document-processing` (consultado em 2026-12-24). |
| Payload inline para PDF na Gemini API tem limite típico de 50 MB por requisição (100 MB geral inline) e suporta até 1.000 páginas por PDF. | doc | `https://ai.google.dev/gemini-api/docs/document-processing` (consultado em 2026-12-24). Nosso MVP restringe a 20 MB por arquivo para folga de memória. |
| Rate limits da Gemini API são aplicados por projeto em RPM, TPM e RPD (reset à meia-noite PT) e variam entre Free Tier e Paid Tiers 1-3. | doc | `https://ai.google.dev/gemini-api/docs/rate-limits` (consultado em 2026-12-24). |
| No Free Tier do Google AI Studio, dados enviados podem ser usados para melhoria de produtos Google; em Paid Tier não são usados para treino. | doc | `https://ai.google.dev/gemini-api/docs/rate-limits` / pricing & terms (consultado em 2026-12-24). Ver Q6. |

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --- | --- | --- | --- |
| Q1–Q8 | Confirmadas integralmente pelo usuário em 2026-12-24 | Ver citações literais em `## Answers` e critérios correspondentes. | y - Q1–Q8 |

**Open questions:** none

## Answers

- Q1 modelo Gemini padrão: "Q1: Confirmado (GEMINI_MODEL=gemini-3.5-flash-lite por padrão)." - AD-003
- Q2 persistência efêmera: "Q2: Confirmado (armazenamento efêmero em memória + diretório temporário com TTL de 24h)." - LIFE-01
- Q3 múltiplos clientes: "Q3: Confirmado (agrupar checklist, pastas do .zip e mensagem WhatsApp por cliente_identificado com seletor na coluna direita)." - CHK-02, EXP-01, WA-01, UI-03
- Q4 presets e telefone WhatsApp: "Q4: Confirmado (manter os 3 presets padrão e campo opcional de telefone sanitizado para wa.me)." - CHK-01, WA-03, UI-01
- Q5 falhas parciais e duplicatas: "Q5: Confirmado (processamento parcial sem derrubar o lote e manter duplicatas no .zip com sufixo _dup2)." - ING-03, PROC-05, PROC-06, EXP-01
- Q6 privacidade LGPD/Free Tier: "Q6: Confirmado (aviso discreto de privacidade/LGPD na Tela 1)." - UI-01
- Q7 threshold PDF escaneado: "Q7: Confirmado (threshold de < 50 caracteres alfanuméricos para acionar o modo multimodal)." - PROC-01, PROC-02
- Q8 limites de upload: "Q8: Confirmado (limites de upload sugeridos)." - ING-05

## User Stories

### P1: Ingestão em Lote Segura (Batch Upload) ⭐ MVP

**User Story**: Como analista financeiro/contábil, quero enviar vários arquivos soltos (`.pdf`, `.png`, `.jpg`/`.jpeg`), uma pasta inteira ou um `.zip` com um preset de checklist e competência de referência, para iniciar a triagem em lote em um único passo.

**Why P1**: Sem ingestão confiável e segura não existe fluxo de organização.

**Acceptance Criteria**:

1. **ING-01** WHEN o usuário envia múltiplos arquivos soltos (`.pdf`, `.png`, `.jpg`, `.jpeg`) com `POST /api/batches` THEN o sistema SHALL criar um lote com `batch_id` UUID4, persistir cada arquivo em diretório temporário isolado e responder `202` (ou `201` síncrono conforme modo do pipeline) com a lista de itens recebidos.
2. **ING-02** WHEN o usuário envia uma pasta via `webkitdirectory` (transmitindo `file.webkitRelativePath || file.name` no campo `filename` do `FormData`) ou um arquivo `.zip` contendo subpastas THEN o sistema SHALL descompactar em memória/temporário preservando o caminho relativo original em `arquivo_original`, ignorar entradas de sistema (`__MACOSX/`, `.DS_Store`, `Thumbs.db`), rejeitar `.zip` aninhados como `status: "skipped"` e incluir todos os arquivos suportados no lote.
3. **ING-03** IF um lote contém arquivo com extensão ou assinatura MIME não suportada (não PDF/PNG/JPEG) THEN o sistema SHALL rejeitar apenas esse item registrando `status: "skipped"` e `erro_motivo` legível sem impedir o processamento dos arquivos válidos do lote.
4. **ING-04** IF uma entrada dentro de um `.zip` contém caminho absoluto (POSIX, drive Windows `C:\...` ou UNC `\\...`), bytes nulos (`\x00`), sequência de travessia (`../`, `..\\`) ou symlink (`stat.S_ISLNK`) THEN o sistema SHALL bloquear sua extração, registrar o incidente em log estruturado e marcar o item como `status: "skipped"` com `erro_motivo` indicando caminho inseguro.
5. **ING-05** IF uma requisição exceder `120 MB` totais brutos (multipart), qualquer arquivo/container `.zip` exceder `20 MB`, o somatório descompactado de todos os arquivos (soltos + extraídos de `.zip`) exceder `100 MB`, um `.zip` contiver mais de `200` entradas brutas (incluindo diretórios e lixo de SO) ou o lote tiver mais de `50` arquivos válidos suportados THEN o sistema SHALL recusar a requisição com HTTP `413` e mensagem estática especificando o limite violado, sem acionar a API Gemini.
6. **ING-06** IF o arquivo `.zip` estiver corrompido ou protegido por senha, ou se o lote não tiver nenhum arquivo válido suportado THEN o sistema SHALL responder HTTP `400` com mensagem acionável em português.

**Independent Test**: Enviar via API e Tela 1 um `.zip` contendo 1 PDF digital, 1 JPG, 1 `.docx` inválido e 1 entrada `__MACOSX/.DS_Store` e verificar que apenas PDF e JPG entram no pipeline, `.docx` fica `skipped` com motivo visível e `.DS_Store` é ignorado.

---

### P1: Classificação Multimodal e Detecção de Alertas ⭐ MVP

**User Story**: Como analista, quero que a IA extraia texto de PDFs digitais ou use visão multimodal em imagens/PDFs escaneados, devolva JSON estruturado com justificativa e que o sistema alerte duplicidades e competência errada, para auditar rapidamente antes de cobrar o cliente.

**Why P1**: É o núcleo de inteligência e auditoria do produto.

**Acceptance Criteria**:

1. **PROC-01** WHEN um arquivo PDF possui camada de texto com 50 ou mais caracteres alfanuméricos extraíveis THEN o sistema SHALL enviar o texto extraído (limitado a 25.000 caracteres) ao Gemini em modo `extraction_mode: "text"` e exigir saída JSON estrita pelo schema `DocumentoClassificado`.
2. **PROC-02** WHEN um arquivo é imagem (`.png`, `.jpg`, `.jpeg`) ou PDF com menos de 50 caracteres alfanuméricos extraíveis THEN o sistema SHALL enviar os bytes brutos diretamente via `types.Part.from_bytes` ao Gemini em modo `extraction_mode: "multimodal"` com `mime_type` correto e exigir saída JSON estrita pelo schema `DocumentoClassificado`.
3. **PROC-03** The sistema SHALL validar cada saída da IA contendo obrigatoriamente `cliente_identificado` (string não vazia), `categoria` (enum: `Nota Fiscal`, `Comprovante`, `Boleto`, `Extrato`, `Outros`), `competencia` (formato `YYYY-MM`), `nome_sugerido` (preservando a extensão original), `confianca` (inteiro `0..100`) e `justificativa` (1 linha, até 200 caracteres).
4. **PROC-04** WHEN a resposta da IA contém `confianca < 80` THEN o sistema SHALL atribuir `status: "needs_review"` ao item; WHEN `confianca >= 80` THEN o sistema SHALL atribuir `status: "classified"`.
5. **PROC-05** IF a chamada à API Gemini falhar com timeout (30s), erro HTTP `429` ou qualquer `5xx` após até 2 retries com backoff exponencial ou retornar JSON inválido fora do schema THEN o sistema SHALL marcar o documento como `status: "error"`, `retryable: true` e `erro_motivo` estático (sem `str(exc)` bruto), sem fabricar classificação e sem abortar os demais documentos do lote.
6. **PROC-06** WHEN dois ou mais documentos válidos (`classified`/`needs_review`) no mesmo lote possuem o mesmo hash `sha256` (duplicata exata), ou o mesmo hash `sha256(texto_normalizado)` quando em modo `text`, ou a mesma chave `(cliente_chave, categoria, competencia)` para categoria unitária (`Extrato`) THEN o sistema SHALL definir `alerta.ativo = true`, incluir `"duplicidade"` em `alerta.tipos` e preencher `alerta.mensagem` citando o arquivo conflitante.
7. **PROC-07** WHEN `competencia` de um documento válido diverge da `competencia_referencia` (`YYYY-MM`) informada no lote THEN o sistema SHALL definir `alerta.ativo = true`, incluir `"competencia_divergente"` em `alerta.tipos` e preencher `alerta.mensagem` indicando a divergência (ex.: mês anterior ou posterior ao esperado), combinando tipos e mensagens caso também haja duplicidade.
8. **PROC-08** WHEN o servidor processa documentos de um lote THEN o sistema SHALL limitar chamadas simultâneas ao Gemini a no máximo 3 requisições concorrentes e ordenar os resultados deterministicamente por `arquivo_original`.

**Independent Test**: Submeter lote misto (PDF digital + PDF escaneado + PNG + PDF duplicado + PDF de mês anterior) com mock do serviço Gemini e validar `extraction_mode`, validação de schema, `needs_review` para `confianca = 72`, alertas de duplicidade/competência e isolamento de falha parcial.

---

### P1: Motor de Regras, Checklist e Métricas ⭐ MVP

**User Story**: Como analista, quero selecionar um preset de checklist esperado para o cliente e ver automaticamente o que foi recebido (`OK`), o que falta (`Pendente`) e as métricas do lote, para saber exatamente o que cobrar.

**Why P1**: Transforma arquivos classificados em decisão operacional de cobrança.

**Acceptance Criteria**:

1. **CHK-01** The sistema SHALL disponibilizar via `GET /api/presets` os seguintes presets configurados:

| `preset_id` | Nome exibível | Categorias obrigatórias |
| --- | --- | --- |
| `simples_nacional` | Simples Nacional | `Nota Fiscal`, `Extrato`, `Comprovante` |
| `lucro_presumido` | Lucro Presumido | `Nota Fiscal`, `Extrato`, `Comprovante`, `Boleto` |
| `bpo_financeiro` | BPO Financeiro | `Extrato`, `Comprovante`, `Boleto` |

2. **CHK-02** WHEN o lote conclui processamento ou recebe edição manual THEN o sistema SHALL agrupar documentos válidos (`classified`/`needs_review`) pela chave normalizada `cliente_chave` (minúsculas, sem acentos, espaços/pontuação colapsados) e recalcular no back-end, para cada grupo, cada categoria do preset como `OK` (`>= 1` doc válido) ou `Pendente` (`0` docs válidos).
3. **CHK-03** WHEN um cliente agrupado não possui nenhum documento válido correspondente a um item obrigatório do preset THEN o sistema SHALL listar essa categoria em `pendencias` do cliente e contabilizá-la em `Pendências Encontradas`; WHEN nenhum documento válido foi classificado no lote THEN `checklists` e `mensagens_whatsapp` SHALL ser `[]`.
4. **CHK-04** The sistema SHALL calcular no back-end as 3 métricas de resumo do lote usando `total_arquivos_validos = count(status in ("classified", "needs_review"))`: `total_arquivos_processados` (`count(status in ("classified", "needs_review", "error"))`), `pendencias_encontradas` (soma de itens `Pendente` entre os clientes do lote; se `total_arquivos_validos == 0`, igual à quantidade de itens do preset) e `tempo_economizado_minutos` (`total_arquivos_validos * 2`).

**Independent Test**: Processar um lote `simples_nacional` (Nota Fiscal, Extrato, Comprovante) contendo apenas `Nota Fiscal` e `Extrato` e confirmar que `Comprovante` aparece como `Pendente`, `pendencias_encontradas == 1` e `tempo_economizado_minutos == 4`.

---

### P1: Auditoria Human-in-the-Loop e Exportação ZIP ⭐ MVP

**User Story**: Como analista, quero revisar os nomes sugeridos, categorias, clientes e competências em uma tabela com destaque visual para baixa confiança e justificativa em tooltip, editar qualquer item antes de baixar e gerar o `.zip` final organizado em pastas por cliente.

**Why P1**: Garante confiabilidade real em escritório contábil/financeiro antes de entregar ou arquivar documentos.

**Acceptance Criteria**:

1. **AUD-01** WHEN a Tela 2 renderiza um item com `confianca < 80` THEN a interface SHALL destacar o badge de confiança em amarelo e permitir edição inline de `nome_sugerido`, `categoria`, `cliente_identificado` e `competencia` (`YYYY-MM`), além de exibir tooltip com `justificativa` ao passar o mouse ou focar.
2. **AUD-02** WHEN o usuário edita um campo de item `classified`/`needs_review` e salva THEN a interface SHALL enviar `PATCH /api/batches/{batch_id}/documents/{doc_id}`, e o back-end SHALL validar e sanitizar os dados, atualizar o documento, recalcular alertas, checklist, métricas e mensagem de WhatsApp e retornar o estado atualizado do lote (recusando com HTTP `409` se o lote estiver `processing` ou se o item estiver `skipped`/`error`).
3. **AUD-03** IF o usuário informa `competencia` fora de `YYYY-MM`, `categoria` fora do enum, `cliente_identificado` vazio/com separadores ou `..`, ou `nome_sugerido` vazio/com separadores/sem preservar a extensão original THEN o sistema SHALL retornar HTTP `422` com mensagem estática em português (sem ecoar input sensível) e manter o valor anterior intacto na tabela.
4. **AUD-04** WHEN o lote possui arquivos com `status: "error"` ou `"skipped"` THEN a tabela SHALL exibi-los com badge de erro/ignorado e motivo visível (`erro_motivo`), exibindo botão de retry individual exclusivamente para itens com `status: "error"` e `retryable: true` (retornando HTTP `409` se chamado para item não elegível ou enquanto o lote estiver `processing`).
5. **EXP-01** WHEN o usuário clica em `"Baixar Tudo Organizado (.zip)"` (`GET /api/batches/{batch_id}/download`) THEN o sistema SHALL gerar e transmitir um `.zip` contendo pastas normalizadas por `cliente_chave` (com nome amigável e sufixo determinístico em colisão rara de sanitização) com os arquivos válidos (`classified`/`needs_review`) renomeados exatamente conforme o `nome_sugerido` vigente (incluindo edições manuais), resolvendo colisões com sufixo `_dup2`, `_dup3` etc.
6. **EXP-02** The sistema SHALL sanitizar todo nome de pasta de cliente e todo `nome_sugerido` no `.zip` removendo separadores (`/`, `\\`), `..`, caracteres inválidos do Windows/POSIX (`<>:"|?*`) e caracteres de controle, garantindo preservação da extensão original.
7. **EXP-03** IF o lote não possui nenhum documento válido (`classified`/`needs_review`) THEN o botão de download SHALL permanecer desabilitado na UI e `GET /api/batches/{batch_id}/download` SHALL responder HTTP `409`.

**Independent Test**: Editar `nome_sugerido` e `categoria` de um item de baixa confiança via `PATCH`, confirmar que o checklist e a mensagem de WhatsApp mudaram, baixar o `.zip` e conferir a estrutura `ClienteNormalizado/nome_editado.pdf` e a presença de `_dup2` em colisão.

---

### P1: Cobrança Formatada via WhatsApp ⭐ MVP

**User Story**: Como analista, quero copiar ou abrir diretamente no WhatsApp Web uma mensagem profissional gerada automaticamente listando o que foi recebido, o que está pendente e alertas relevantes para cada cliente.

**Why P1**: Fecha o ciclo operacional do escritório com impacto visual e utilidade imediata.

**Acceptance Criteria**:

1. **WA-01** The back-end SHALL gerar `mensagem_whatsapp` por cliente identificado contendo saudação com o nome do cliente, competência de referência (`MM/YYYY`), lista de documentos recebidos com emoji `✅`, lista de pendências com emoji `⏳` (ou confirmação de dossiê completo quando não houver pendências) e alertas ativos com emoji `⚠️` (duplicidade ou competência divergente).
2. **WA-02** WHEN o usuário clica em `"Copiar Mensagem"` na coluna direita da Tela 2 THEN a interface SHALL copiar o texto exato da mensagem do cliente selecionado para a área de transferência e exibir feedback visual `"Copiado!"` por 2 segundos (com fallback de seleção manual caso `navigator.clipboard` falhe).
3. **WA-03** WHEN o usuário clica em `"Abrir no WhatsApp Web"` THEN a interface SHALL abrir em nova aba (`target="_blank"`, `rel="noopener noreferrer"`) a URL `https://wa.me/{telefone_sanitizado}?text={encodeURIComponent(mensagem)}` (ou `https://wa.me/?text=...` caso o campo opcional de telefone esteja vazio).

**Independent Test**: Validar saída da função geradora de mensagem para cliente com pendências, cliente completo e cliente com alerta de competência; testar codificação da URL `wa.me` e comportamento do botão de cópia.

---

### P1: Fluxo Web em 2 Telas, Segurança e Ciclo de Vida ⭐ MVP

**User Story**: Como usuário do sistema, quero uma interface limpa e responsiva em 2 telas (Upload & Configuração -> Dashboard de Resultados) que exponha claramente erros, carregamentos, privacidade e nunca vaze chaves ou dados sensíveis.

**Why P1**: Garante experiência SaaS de alto impacto e segurança básica do MVP.

**Acceptance Criteria**:

1. **UI-01** WHEN o usuário acessa a Tela 1 (Upload & Configuração) THEN a interface SHALL exibir área de Drag & Drop com suporte a múltiplos arquivos, botão para seleção de pasta (`webkitdirectory`), suporte a `.zip`, seletor de preset de checklist, campo de competência de referência (`YYYY-MM`, padrão mês atual/anterior configurável), campo opcional de telefone WhatsApp, aviso discreto sobre LGPD/Free Tier e botão `"Processar Documentos"` desabilitado enquanto não houver arquivos selecionados.
2. **UI-02** WHILE o lote está sendo processado THEN a Tela 1 SHALL exibir estado de carregamento com indicador visual de progresso sem permitir duplo envio do mesmo formulário, e WHEN concluir SHALL navegar automaticamente para a Tela 2 (Dashboard de Resultados).
3. **UI-03** WHEN a Tela 2 renderiza THEN a interface SHALL apresentar os 3 cards de métricas no topo, coluna esquerda com tabela de auditoria (rolagem horizontal segura em telas menores que 1024px) e botão `"Baixar Tudo Organizado (.zip)"`, coluna direita com card estilizado como tela/balão de WhatsApp (com seletor de cliente quando houver mais de 1 cliente) e ação `"Novo Lote"` para retornar à Tela 1.
4. **UI-04** IF uma requisição de rede ou API falhar (ex.: backend offline, HTTP `400`/`413`/`500`) THEN a interface SHALL exibir banner/alerta de erro legível em português com opção de tentar novamente sem quebrar a tela nem perder os arquivos selecionados na Tela 1.
5. **SEC-01** The sistema SHALL carregar `GEMINI_API_KEY` exclusivamente no back-end via variável de ambiente (respondendo HTTP `503` em `POST /api/batches` caso ausente), rejeitar origens CORS fora de `CORS_ORIGINS` (padrão `http://localhost:5173`), omitir bytes de arquivo, texto extraído, `str(exc)`/`input_value` e chaves em logs estruturados e em respostas de erro, e retornar apenas `{ "status": "ok", "gemini_configured": bool }` em `GET /api/health`.
6. **LIFE-01** WHEN um lote ultrapassa `BATCH_TTL_SECONDS` (padrão 86400s / 24h) — incluindo diretórios órfãos em `TEMP_STORAGE_DIR` após reinício — ou quando o usuário solicita `DELETE /api/batches/{batch_id}` THEN o sistema SHALL remover o diretório temporário do lote e seu registro em memória (fazendo tarefas em background encerrarem sem erro caso deletado durante processamento); requisições subsequentes para o `batch_id` SHALL retornar HTTP `404`.

**Independent Test**: Subir back-end sem `GEMINI_API_KEY` e verificar que `/api/health` retorna `gemini_configured: false` sem expor segredos; validar remoção automática de diretório temporário via teste de expiração TTL e fluxo completo Tela 1 -> Tela 2 -> Novo Lote.

---

## Sources

- Pedido do usuário neste chat (2026-12-24) - define objetivo, stack preferencial, requisitos de ingestão, schema JSON de IA, checklist, UI de 2 telas e ação WhatsApp.
- [Gemini API Deprecations](https://ai.google.dev/gemini-api/docs/deprecations) - confirma depreciação de `gemini-2.5-flash` e roteamento automático para `gemini-3.5-flash-lite` desde 2026-12-01.
- [Gemini API Structured Outputs](https://ai.google.dev/gemini-api/docs/structured-output) - confirma suporte a Pydantic `response_schema` e JSON Schema estrito no SDK `google-genai`.
- [Gemini API Document Processing](https://ai.google.dev/gemini-api/docs/document-processing) - confirma limites inline de PDF (50 MB) e uso de `types.Part.from_bytes`.
- [Gemini API Rate Limits](https://ai.google.dev/gemini-api/docs/rate-limits) - confirma dimensões RPM/TPM/RPD e diferença de privacidade Free vs Paid Tier.
