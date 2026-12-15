# Deploy em um host controlado

O frontend Next.js e a API FastAPI executam como dois serviços no mesmo host.
Este procedimento usa um proxy reverso HTTPS e um supervisor de processos
configurados no host. O [template AWS SAM](../template.yaml) contém apenas o
cabeçalho e a descrição. O repositório ainda precisa de recursos de
infraestrutura e empacotamento para um deploy com `sam build` e `sam deploy`.

## 1. Preparar a revisão

Disponibilize a revisão escolhida do monorepo no host. Use Python 3.14 com
`uv` e Node.js 24 com npm, como na
[instalação local](../README.md#execução-local). Preserve a estrutura de
diretórios. O frontend importa `shared/trusted-stores.json` no build e o
backend lê o mesmo arquivo ao importar a aplicação. Mantenha também
`backend/app/agents/game_agent.md` legível pelo processo da API.

As URLs abaixo são exemplos. Substitua-as pelos endereços HTTPS acessíveis ao
navegador no seu ambiente.

| Endereço externo | Destino no host |
| --- | --- |
| `https://chat.exemplo.com` | `http://127.0.0.1:3000` |
| `https://api.exemplo.com` | `http://127.0.0.1:8000` |

## 2. Configurar e preparar o backend

Na pasta `backend/`, instale as dependências de execução com o lockfile:

```bash
uv sync --locked --no-dev
```

Forneça `OPENAI_API_KEY` e `OPENAI_MODEL` ao processo da API. Defina
`CORS_ORIGINS=https://chat.exemplo.com` com a origem exata do frontend. Inclua
esquema e porta, se houver, e omita caminhos e barra final. Para múltiplas
origens, separe-as por vírgulas. Você pode configurar as variáveis no supervisor
ou usar um `backend/.env` com permissões restritas. O ambiente do processo tem
precedência sobre o arquivo. Consulte a
[tabela de configuração](../README.md#configuração) para habilitar IGDB e YouTube.

Se usar RAG, disponibilize um índice compatível com a revisão no caminho
`RAG_INDEX_PATH` e defina `RAG_ENABLED=true` antes de iniciar o serviço. Para
gerar o índice lexical padrão no próprio host, execute em `backend/`:

```bash
uv run --locked --no-dev python -m app.rag.cli build --input ../knowledge --output .data/rag-index.json
```

O índice é carregado na inicialização da API. Após atualizar o arquivo,
reinicie o serviço. Consulte o [guia de RAG](rag-usage.md) para inspecionar o
índice, substituir um arquivo existente ou usar embeddings.

## 3. Construir o frontend

Na pasta `frontend/`, instale as dependências com os scripts de instalação
habilitados e execute o build:

```bash
npm ci
NEXT_PUBLIC_API_URL=https://api.exemplo.com npm run build
```

A URL é a base da API. O cliente acrescenta `/api/chat`. O Next.js incorpora
essa variável pública no build, então uma mudança de endereço exige novo
build. Mantenha o diretório `.next/` e as dependências do frontend para
executar o artefato produzido.

## 4. Iniciar os serviços

Configure o supervisor para manter os dois processos ativos com os diretórios
de trabalho e comandos abaixo. Inicie um worker da API para que os limites
de uso e caches por processo tenham o comportamento descrito no
[guia do backend](../backend/README.md#limites-de-uso-do-chat).

| Diretório de trabalho | Comando |
| --- | --- |
| `backend/` | `uv run --locked --no-dev --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1` |
| `frontend/` | `npm run start -- --hostname 127.0.0.1 --port 3000` |

Configure o proxy para encaminhar os dois endereços HTTPS aos destinos locais
da tabela, preservando os caminhos e as requisições `OPTIONS` da API.
Restrinja o acesso à interface e à API na infraestrutura do ambiente
controlado. A aplicação aceita requisições sem autenticação e aplica CORS
às chamadas feitas pelo navegador. Se o controle por IP depender do proxy, configure o
Uvicorn para confiar somente nos proxies efetivamente usados e verifique o IP
que chega à rota do chat.

## 5. Validar a implantação

Execute as verificações em um cliente com acesso aos endereços do ambiente:

```bash
curl -fsS https://api.exemplo.com/api/health
curl -fsS -o /dev/null https://chat.exemplo.com/
curl -fsS -o /dev/null https://chat.exemplo.com/privacidade
curl -fsS -i -X OPTIONS https://api.exemplo.com/api/chat \
  -H 'Origin: https://chat.exemplo.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'
```

- O health retorna HTTP 200 e `"status":"online"`. Ele confirma a
  disponibilidade da API, enquanto o teste pela interface verifica a OpenAI.
- As páginas da interface e de privacidade retornam HTTP 200. A resposta
  `OPTIONS` retorna HTTP 200 e deve incluir
  `Access-Control-Allow-Origin: https://chat.exemplo.com`.
- Abra a interface e envie uma pergunta de jogos. Confira se a requisição
  `POST /api/chat` usa o domínio da API e se a resposta aparece na conversa.
  Esse teste usa a configuração real da OpenAI e pode gerar cobrança.
- Se habilitou IGDB, consulte `GET /api/games?query=Portal&limit=5` no domínio
  da API. Para RAG ou YouTube, valide respectivamente uma pergunta coberta
  pelo índice e um pedido de tutorial com autorização ativada na interface.

## Atualizar ou reverter

Prepare a nova revisão e o build em outro diretório. Registre a revisão anterior
e retenha o build, a configuração e o índice RAG correspondente para voltar
à versão conhecida. Aponte os dois serviços para os diretórios da nova revisão,
reinicie-os e repita as verificações. Em caso de falha, volte os dois serviços
para a revisão anterior, com seu build e índice correspondentes, e repita
as mesmas verificações.
