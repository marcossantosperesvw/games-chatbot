# Deploy em um host controlado

O frontend Next.js e a API FastAPI executam como dois serviços no mesmo host.
Este procedimento usa um proxy reverso HTTPS e um supervisor de processos
configurados no host. Para publicar no Lightsail com o
[template CloudFormation](../template.yaml), siga o [guia da AWS](aws-deploy.md).

## 1. Preparar a revisão

Disponibilize a revisão escolhida do monorepo no host. Use Python 3.14 com
`uv` e Node.js 24 com npm, como na
[instalação local](../README.md#execução-local). Preserve a estrutura de
diretórios. O frontend importa `shared/trusted-stores.json` no build e o
backend lê o mesmo arquivo ao importar a aplicação. Mantenha também
os arquivos Markdown de `backend/app/agents/` legíveis pelo processo da API.

O exemplo usa um domínio HTTPS e dois destinos privados.

| Caminho externo | Destino no host |
| --- | --- |
| `https://chat.exemplo.com/api/*` | `http://127.0.0.1:8000/api/*` |
| Demais caminhos de `https://chat.exemplo.com` | `http://127.0.0.1:3000` |

## 2. Configurar e preparar o backend

Na pasta `backend/`, instale as dependências de execução com o lockfile:

```bash
uv sync --locked --no-dev
```

Forneça `OPENAI_API_KEY` e `OPENAI_MODEL` ao processo da API. Defina
`APP_ENV=production`, `CORS_ORIGINS=""` e configure uma chave aleatória
`API_GATEWAY_KEY` no backend e no gateway conforme o
[guia de segurança](../backend/README.md#publicação-atrás-de-um-gateway-https).
Mantenha a chave fora do frontend. Consulte a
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
NEXT_PUBLIC_API_URL="" npm run build
```

A URL vazia usa a origem da interface. O cliente acrescenta `/api/chat`. O Next.js incorpora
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
| `backend/` | `uv run --locked --no-dev --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log` |
| `frontend/` | `npm run start -- --hostname 127.0.0.1 --port 3000` |

Autentique os usuários no proxy antes de encaminhar as requisições, exceto
`GET /api/health`. Descarte qualquer `X-Internal-API-Key` enviado pelo cliente e
injete a chave interna apenas nas chamadas à API. Configure o proxy para
substituir os cabeçalhos de encaminhamento com o IP validado do cliente.

## 5. Validar a implantação

Verifique a saúde do serviço e confirme que o proxy recusa o acesso anônimo
às páginas e ao chat com HTTP 401 ou 403.

```bash
curl -fsS https://chat.exemplo.com/api/health
curl -sS -o /dev/null -w '%{http_code}\n' https://chat.exemplo.com/
curl -sS -o /dev/null -w '%{http_code}\n' -X POST https://chat.exemplo.com/api/chat
```

- O health retorna HTTP 200 e `"status":"online"`.
- Após autenticar, abra `/` e `/privacidade` e confira o carregamento das páginas.
- Abra a interface e envie uma pergunta de jogos. Confira se a requisição
  `POST /api/chat` usa o domínio da interface e se a resposta aparece na conversa.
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
