# Guia de Contribuição

Obrigado pelo interesse em contribuir com o **DocFlow Cobrança**. Este guia resume como abrir issues, enviar pull requests, padronizar commits e rodar os testes localmente.

## Antes de começar

- Verifique se já existe uma issue ou pull request relacionada ao seu assunto.
- Para mudanças maiores (novas funcionalidades, refatorações amplas ou alterações de arquitetura), abra uma issue primeiro para alinhar o escopo.
- Não envie arquivos `.env`, chaves de API, dados reais de clientes ou documentos com informações pessoais.

## Abrindo issues

Use issues para relatar bugs, sugerir melhorias ou discutir ideias. Inclua o máximo de contexto útil:

- **Bug:** passos para reproduzir, comportamento esperado, comportamento atual, ambiente (sistema operacional, navegador, versões) e evidências como logs ou capturas de tela.
- **Melhoria:** problema ou necessidade que motivou a sugestão e o resultado esperado.
- **Tarefa técnica:** contexto, proposta e critérios de aceite.

## Enviando pull requests

1. Crie uma branch a partir de `main` com um nome descritivo, por exemplo `feat/exportacao-csv` ou `fix/validacao-upload`.
2. Mantenha o PR focado em uma única mudança lógica e com commits pequenos e atômicos.
3. Atualize testes e documentação quando necessário.
4. Descreva no PR o que foi alterado, por que a mudança é necessária e como testar.
5. Relacione a issue correspondente, quando houver (ex.: `Closes #12`).
6. Garanta que os testes locais e o build estão passando antes de solicitar revisão.

## Padrão de commits (Conventional Commits)

Utilize mensagens no formato:

```text
<tipo>[escopo opcional]: <descrição>
```

Escreva a descrição em português, no modo imperativo, em letras minúsculas e sem ponto final. Limite a primeira linha a 72 caracteres.

Tipos principais:

- `feat:` nova funcionalidade ou recurso
- `fix:` correção de bug
- `docs:` alteração apenas em documentação
- `style:` formatação, espaços ou lint sem mudança de lógica
- `chore:` manutenção, dependências ou configurações

Outros tipos também são aceitos quando fizerem sentido, como `refactor:`, `test:`, `perf:`, `build:` e `ci:`.

Exemplos:

```text
feat(upload): aceita arquivos .zip por arrastar e soltar
fix(whatsapp): corrige formatação do prefixo +55
docs: atualiza instruções de execução no README
style(ui): ajusta espaçamento dos cards de métricas
chore(deps): atualiza versões das dependências do frontend
```

Para mudanças que quebram compatibilidade, use `!` após o tipo/escopo e descreva o impacto no rodapé com `BREAKING CHANGE:`.

## Como rodar os testes locais

### Backend (Pytest)

Pré-requisitos: Python 3.11+ (o CI utiliza Python 3.13).

```bash
python -m venv backend/.venv
# Windows (PowerShell):
backend\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source backend/.venv/bin/activate

pip install -r backend/requirements.txt
pytest -v backend/tests
```

Ou, de dentro da pasta `backend`:

```bash
cd backend
pytest -v tests
```

### Frontend (Vitest)

Pré-requisitos: Node.js 18+ (o CI utiliza Node.js 20).

```bash
npm --prefix frontend install
npm --prefix frontend test -- --run
npm --prefix frontend run build
```

Para verificação de tipos:

```bash
npm --prefix frontend run typecheck
```

Os mesmos comandos executados no backend e no frontend também rodam automaticamente no GitHub Actions a cada `push` e `pull_request` na branch `main`.
