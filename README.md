<img width="1376" height="765" alt="image" src="https://github.com/user-attachments/assets/eee6f14c-b693-446f-8d49-e5d97849cd2d" />> [Leia em inglês](README.en.md)

# DocFlow

O DocFlow é um pipeline de triagem documental que classifica arquivos de cobrança, aplica regras determinísticas de revisão e prepara exportações organizadas para aprovação humana.

[![CI](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/actions/workflows/ci.yml)

**Demo pública:** https://organizador-documentos-cobranca.vercel.app/ (frontend na Vercel + API no Render; a instância gratuita pode demorar ~50s no primeiro pedido após inatividade). Execução local completa via `docker compose up --build`.

## Capturas de tela

O repositório inclui estas capturas atuais; nenhum GIF ou vídeo está versionado.

| Envio e configuração | Auditoria e revisão |
| --- | --- |
| ![Tela de envio do DocFlow em desktop](docs/principalPC.png) | ![Tela de auditoria do DocFlow em desktop](docs/organizadoPC.png) |
| ![Tela de envio do DocFlow em celular](docs/principalCelular.png) | ![Tela de auditoria do DocFlow em celular](docs/organizadoCelular.png) |

## Arquitetura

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

O modelo extrai os metadados dos documentos usando um schema fixo. Regras determinísticas no back-end cuidam da validação, de duplicidades e competências, do estado de revisão e da preparação de mensagens para WhatsApp. As mensagens nunca são enviadas automaticamente.

## Resultados das avaliações

Os resultados offline abaixo vêm da baseline e do relatório versionados. As verificações offline usam fixtures sintéticas e não medem a qualidade do modelo em produção.

| Verificação offline | Resultado |
| --- | ---: |
| Estrutura do conjunto de dados | 100% |
| Validade do schema das fixtures | 100% |
| Taxa de falsos negativos de revisão determinística | 0% (48/48 casos de revisão aprovados) |
| Casos determinísticos de segurança | 100% (6/6 aprovados) |
| Correspondência de campos das fixtures (`cliente_identificado`, `categoria`, `competencia`, `nome_sugerido`, `confianca`, `justificativa`) | 100% cada |
| Cenário offline de cache de duplicidades | 3 chamadas economizadas (42 sem cache vs. 39 com cache); resultado do harness determinístico, não uma economia em produção |

Ainda não existe uma baseline live. As métricas live permanecem **[PENDING EXECUTION]** até a execução de uma avaliação live autorizada.

| Métrica live | Resultado |
| --- | --- |
| Precisão dos campos | [PENDING EXECUTION] |
| Calibração de confiança | [PENDING EXECUTION] |
| Taxa de schema válido | [PENDING EXECUTION] |
| Latência, uso de tokens, custo estimado, taxa de fallback e taxa de acerto do cache | [PENDING EXECUTION] |

## Decisões e trade-offs

- [ADR 0001: Manter regras determinísticas fora do LLM](docs/decisions/0001-deterministic-rules-outside-llm.md)
- [ADR 0002: Usar pipeline com Structured Outputs, não um agente autônomo](docs/decisions/0002-structured-outputs-pipeline-over-autonomous-agent.md)
- [ADR 0003: Usar persistência SQLite e cache composto SHA-256](docs/decisions/0003-sqlite-persistence-and-composite-sha256-cache.md)

Essa arquitetura mantém as regras de negócio testáveis e o fluxo fixo, enquanto SQLite e um único volume Docker simplificam a implantação. Em contrapartida, abre mão de escalabilidade distribuída e de recursos de identidade multi-tenant para manter uma stack pequena e auditável.

## Segurança e privacidade

O DocFlow é um pipeline que usa **Structured Outputs** do Gemini, não um agente autônomo. A ingestão de ZIP aplica verificações de caminhos e recursos; o conteúdo extraído é tratado como entrada não confiável; e as proteções determinísticas indicam quando um documento precisa de revisão humana. A aplicação só prepara um link `wa.me` após uma pessoa escolher abri-lo e não envia mensagens.

Não processe dados reais de clientes com o Gemini Free Tier. O uso com clientes reais exige um tier pago de API configurado sem retenção de dados para treinamento, além das aprovações jurídicas e operacionais ainda pendentes, registradas como **C7**. O conjunto de evals e as fixtures da demo contêm apenas dados sintéticos.

O uso atual do Gemini Free Tier é exclusivo para portfólio, demonstração e dados fictícios/sintéticos; demo não exige pagamento.
Antes de qualquer piloto com dados reais, consulte o [checklist de governança/LGPD](docs/GOVERNANCA_LGPD.md).

## Limitações conhecidas

- A demo pública ainda não está implantada; C4 continua pendente.
- Métricas do modelo live e do runtime ainda não foram medidas.
- Para espaçar requisições dos evals live no Gemini Free Tier, configure `GEMINI_API_KEY` e execute `python -m evals.run --mode live --delay-seconds 4` (ou defina `EVAL_LIVE_DELAY_SECONDS=4`).
- A aplicação não tem autenticação multi-tenant nem RBAC empresarial.
- O progresso é atualizado por polling; SSE foi adiado.
- A persistência SQLite foi projetada para a implantação atual de aplicação única, não para um cluster de banco de dados distribuído.
- Uma pessoa deve revisar os documentos e iniciar qualquer interação pelo WhatsApp.

## Início rápido

Com o Docker Compose instalado, inicie a stack com um comando:

```bash
docker compose up --build
```

Abra [http://localhost:8080](http://localhost:8080). A implantação com Compose fornece a aplicação local e seu fluxo de demonstração sintético.

O diretório `.specs/` preserva o histórico de desenvolvimento spec-driven do projeto.
