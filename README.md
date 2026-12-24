<p align="center">
  <img src="docs/chatquest.png" alt="Controle de videogame do ChatQuest" width="96" />
</p>

<h1 align="center">ChatQuest</h1>

<p align="center">
  Descubra seu próximo jogo, tire dúvidas sobre plataformas e encontre tutoriais em uma conversa em português.
</p>

<p align="center">
  <a href="#capturas-de-tela">Capturas&nbsp;de&nbsp;tela</a>
  &nbsp;|&nbsp;
  <a href="#arquitetura">Arquitetura</a>
  &nbsp;|&nbsp;
  <a href="#execução-local">Execução&nbsp;local</a>
  &nbsp;|&nbsp;
  <a href="https://qym75lnkx72u774eybj34c2yia0qltht.lambda-url.sa-east-1.on.aws/">Deploy · Abrir ChatQuest</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.14-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.14" />
  <img src="https://img.shields.io/badge/FastAPI-API-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Next.js-16-111111?style=flat-square&logo=next.js&logoColor=white" alt="Next.js 16" />
  <img src="https://img.shields.io/badge/AWS-Lambda-FF9900?style=flat-square&logo=awslambda&logoColor=white" alt="AWS Lambda" />
</p>

## Visão geral

“Quero um jogo cooperativo” já é suficiente para começar. O ChatQuest pergunta onde vocês vão jogar,
se vão dividir a tela ou jogar pela internet e que tipo de experiência procuram. Ao sugerir um título,
ele descreve como seria uma partida e explica por que o jogo combina com a dupla.

A conversa também pode começar com uma dúvida sobre o Steam Cloud ou sobre como conectar um controle
ao PC. Para responder, o assistente pode consultar documentos sobre a plataforma e, com sua autorização,
incluir um tutorial do YouTube.

## Principais recursos

- **Recomendações personalizadas.** Ao mudar de ideia, você pode corrigir só uma preferência. O assistente considera o restante da conversa, explica as diferenças entre jogos e pergunta quando falta um detalhe decisivo.
- **Catálogo de jogos.** Busca por título, plataforma, gênero e modo de jogo na IGDB.
- **Capas e lojas.** A recomendação final pode incluir a capa do jogo e links verificados de lojas como Steam e GOG.
- **Respostas com fontes.** A busca opcional em documentos locais (RAG) identifica os trechos usados na explicação.
- **Tutoriais no chat.** Você decide quando buscar vídeos e o player só carrega ao clicar.
- **Histórico da sessão.** Com o DynamoDB ativo, reabra o chat no mesmo navegador para retomar conversas por até oito horas.

## Capturas de tela

![Tela inicial do ChatQuest no computador, com histórico lateral e sugestões de perguntas](docs/screenshots/inicio-desktop.png)

<p align="center">
  <img src="docs/screenshots/inicio-celular.png" width="35%" alt="Tela inicial no celular com sugestões de perguntas e opção de incluir tutoriais" />
  &nbsp;&nbsp;
  <img src="docs/screenshots/recomendacao-celular.png" width="35%" alt="Conversa de demonstração no celular com recomendação de Portal 2 para dois jogadores no PC e link para a Steam" />
</p>

## Arquitetura

```mermaid
flowchart LR
    U["Usuário no navegador"] -->|HTTPS| URL["Lambda Function URL"]

    subgraph Lambda["AWS Lambda em São Paulo"]
        GW["Gateway de sessão"] --> API["API · FastAPI e Uvicorn"]
        API --> FE["Frontend estático · Next.js e React"]
        API --> A["Agente de jogos · OpenAI Agents SDK"]
    end

    URL --> GW
    API --> D[("Amazon DynamoDB · conversas e cotas")]
    A --> O["OpenAI API"]
    A --> G["IGDB · jogos, capas e lojas"]
    A --> V["YouTube Data API · tutoriais"]
    A --> K["RAG · documentos e índice BM25"]
```

**O Amazon DynamoDB armazena as conversas do ChatQuest em produção.** O navegador guarda
um cookie assinado que identifica a sessão anônima. A mesma função Lambda serve a interface
e a API, que controla o acesso ao banco.

### Como o histórico é recuperado

Ao reabrir o chat, o navegador envia o cookie para `GET /api/session`. O gateway verifica
a assinatura e a validade. O backend usa o identificador validado como chave de partição
(`session_id`) e agrupa as mensagens por conversa. Assim, você pode fechar a aba e voltar
pelo mesmo navegador durante as oito horas da sessão.

Cada par de pergunta e resposta ocupa um item ordenado por `turn_id`. A aplicação
ignora registros expirados e o DynamoDB os remove em segundo plano pelo TTL de `expires_at`.

### Fluxo da conversa

1. O [frontend](frontend/src/lib/api.ts) envia a mensagem, o histórico da conversa ativa e a preferência sobre vídeos.
2. A [API](backend/app/api/chat.py) valida o pedido e aplica limites de contexto, frequência e concorrência.
3. O [serviço de chat](backend/app/services/chat_service.py) verifica se a pergunta é sobre jogos. Pedidos fora do tema recebem uma resposta fixa.
4. O [agente](backend/app/agents/game_agent.md) pode pedir mais detalhes, responder diretamente ou consultar as ferramentas abaixo.
5. O backend valida a resposta e os anexos. O piloto grava a pergunta e a resposta juntas no DynamoDB e a interface exibe o resultado.

## Ferramentas do agente

| Ferramenta | Função | Integração |
| --- | --- | --- |
| [`search_games`](backend/app/tools/catalog.py) | Busca jogos, capas e páginas de lojas. | IGDB e Twitch |
| [`search_knowledge`](backend/app/tools/knowledge.py) | Recupera trechos de documentos sobre jogos e plataformas. | Índice local com BM25 ou embeddings |
| [`search_videos`](backend/app/tools/videos.py) | Encontra tutoriais que podem ser reproduzidos no chat. | YouTube Data API v3 |

## Stack

| Camada | Tecnologias |
| --- | --- |
| Frontend | Next.js 16, React 19, TypeScript e Tailwind CSS 4 |
| Backend | Python 3.14, FastAPI, Pydantic, Uvicorn e HTTPX |
| Inteligência artificial | OpenAI Agents SDK e OpenAI API |
| Base documental | Markdown, metadados JSON e índice local |
| Histórico | Amazon DynamoDB com expiração por TTL |
| Infraestrutura do piloto | AWS Lambda, Lambda Web Adapter e Function URL |
| Desenvolvimento e testes | uv, Node.js 24, npm, pytest, Node.js Test Runner e ESLint |

## Estrutura do repositório

```text
.
├── backend/
│   ├── app/
│   │   ├── agents/          # Instruções do agente
│   │   ├── api/             # Rotas e contratos HTTP
│   │   ├── catalog/         # Integração com a IGDB
│   │   ├── core/            # Configuração e limites de uso
│   │   ├── rag/             # Indexação e recuperação de documentos
│   │   ├── services/        # Conversa, histórico e cotas do piloto
│   │   ├── tools/           # Ferramentas do agente
│   │   └── videos/          # Integração com o YouTube
│   └── tests/
├── frontend/
│   ├── src/                 # Páginas, componentes e estado da sessão
│   └── tests/
├── knowledge/               # Documentos e metadados do RAG
├── shared/                  # Política de lojas e casos de teste comuns
├── docs/                    # Guias técnicos e capturas de tela
├── deploy/                  # Scripts do Lambda e tabela DynamoDB em history.yaml
├── Dockerfile               # Build do frontend e da API
└── template.yaml            # Infraestrutura alternativa no Lightsail
```

## Execução local

No ambiente local sem DynamoDB, a interface usa o `sessionStorage` da aba para que você possa testar o chat sem uma conta AWS.

Use Python 3.14 com [uv](https://docs.astral.sh/uv/) e Node.js 24 com npm.
A instalação das dependências e o acesso aos serviços externos exigem internet.

### Configuração inicial

Na raiz do projeto, copie os exemplos. A opção `-n` preserva os arquivos locais que já existem.

```bash
cp -n backend/.env.example backend/.env
cp -n frontend/.env.example frontend/.env.local
```

Em `backend/.env`, defina `OPENAI_API_KEY` e `OPENAI_MODEL` para conversar com o agente.
Para pesquisar jogos, capas e lojas, configure também `IGDB_CLIENT_ID` e `IGDB_CLIENT_SECRET`.
A chave `YOUTUBE_API_KEY` é opcional. Consulte os guias de [OpenAI](backend/README.md),
[IGDB](docs/igdb-catalog.md) e [YouTube](docs/youtube-tutorials.md).

### Backend

Abra um terminal na raiz do projeto e inicie a API.

```bash
cd backend
uv sync --locked
uv run --locked uvicorn app.main:app --reload
```

### Frontend

Em outro terminal, também na raiz, inicie a interface.

```bash
cd frontend
npm ci --loglevel=error
npm run dev
```

Abra [localhost:3000](http://localhost:3000) e experimente perguntar “Quero um jogo cooperativo para PC”.
Mantenha os dois processos ativos durante o desenvolvimento.

<details>
<summary>Como verificar a instalação e testar a conversa</summary>

O parâmetro `--loglevel=error` oculta avisos conhecidos dos plugins de lint com ESLint 10.
Para vê-los, execute `npm ci`. Mantenha os scripts de instalação habilitados para que o
`postinstall` adapte os plugins à versão corrigida de `minimatch`. Veja a
[auditoria de dependências](frontend/README.md#auditoria-de-dependências).

| Endereço local | Finalidade |
| --- | --- |
| [localhost:8000/docs](http://localhost:8000/docs) | Documentação interativa da API |
| [localhost:8000/api/health](http://localhost:8000/api/health) | Diagnóstico básico do backend |
| [localhost:3000/privacidade](http://localhost:3000/privacidade) | Política de privacidade |

```bash
curl -fsS http://localhost:8000/api/health
```

O resultado `"status":"online"` confirma que a API responde mesmo sem credenciais.
Para verificar o acesso ao modelo, envie uma mensagem no chat. Essa operação pode gerar cobrança.

1. Responda às perguntas do assistente e confira a recomendação e os links de loja.
2. Peça um jogo para jogar sozinho e observe como o assistente reavalia suas preferências.
3. Crie outra conversa, alterne pelo menu e recarregue a aba para conferir o histórico.
4. Se configurou o YouTube, autorize a busca de tutoriais e faça uma pergunta sobre instalação.

</details>

## Testes e qualidade

Execute a suíte do backend a partir de `backend/`.

```bash
uv sync --locked
uv run --locked pytest -q -W error
```

Em `frontend/`, verifique o código, os tipos, os testes e o build.

```bash
npm ci --loglevel=error
npm run lint
npm test
npx tsc --noEmit
npm run build
```

Os testes do [backend](backend/tests/) e do [frontend](frontend/tests/) simulam as integrações externas.
As duas suítes usam [casos comuns](shared/trusted-store-cases.json) para validar links de lojas.
O [guia de avaliação](backend/evals/README.md) descreve 21 cenários de conversa e a
revisão cega das respostas. Consulte também o [relatório de qualidade](docs/qualidade-conversacional.md).

## Deploy na AWS

O piloto roda no **AWS Lambda em São Paulo** (`sa-east-1`). O Lambda Web Adapter inicia o Uvicorn
e o FastAPI serve a interface estática do Next.js e a API pela mesma URL HTTPS. O pacote do piloto
inclui o índice lexical construído a partir de `knowledge/`. A configuração local mantém o RAG desligado por padrão.

O atalho **Deploy · Abrir ChatQuest** aponta para a URL do piloto. Com `PUBLIC_CHAT=true`,
a página abre sem senha. O modo privado continua disponível para instalações restritas.
O [guia de publicação](docs/aws-lambda.md#histórico-e-acesso-público) explica como ativar o
DynamoDB e o acesso público em uma função existente.
O diagnóstico público em `/api/health` permite conferir se a aplicação iniciou.

- [Publicar e atualizar o piloto no Lambda](docs/aws-lambda.md)
- [Executar em um contêiner no Lightsail](docs/aws-deploy.md)
- [Hospedar a interface e a API separadamente](docs/deploy.md)

## Limites e privacidade

- Uma sessão pública permite 30 pedidos de chat e 60 consultas diretas ao catálogo. As cotas globais padrão são 200 e 300 por dia UTC, respectivamente.
- O histórico expira oito horas após a criação da sessão. O DynamoDB remove registros expirados de forma assíncrona. Rascunhos ficam apenas na página no modo público.
- A sessão é compartilhada entre abas do mesmo navegador. Em computadores compartilhados, feche as abas e limpe os dados do site ao sair.
- A OpenAI recebe a pergunta e o histórico da conversa ativa. Chamadas ao modelo e à infraestrutura podem gerar custos.
- O agente pode cometer erros. Confira os requisitos e a compatibilidade na loja antes de comprar.
- O ChatQuest não faz buscas gerais na web, não realiza compras nem acompanha preços e estoque em tempo real.

## Referência técnica

### Configuração

<details>
<summary>Variáveis de ambiente, valores padrão e limites de uso</summary>

Use os arquivos de exemplo como referência completa. Reinicie o backend após
alterar seu `.env`. As variáveis já exportadas no terminal têm precedência.

| Variável | Local | Uso / padrão |
| --- | --- | --- |
| `PUBLIC_CHAT` | Piloto | Ativa sessões anônimas com `true`. Desligado por padrão |
| `DYNAMODB_TABLE` | Piloto | Nome da tabela de histórico e cotas, obrigatória no modo público |
| `OPENAI_API_KEY` | Backend | Chave obrigatória para gerar respostas |
| `OPENAI_MODEL` | Backend | Identificador explícito do modelo escolhido |
| `APP_ENV`, `API_GATEWAY_KEY` | Backend | Modo de produção e segredo de comunicação com o gateway |
| `CHAT_MAX_BODY_BYTES` | Backend | Tamanho máximo do JSON antes da validação. Padrão de 256 KiB |
| `CATALOG_REQUESTS_PER_MINUTE`, `CATALOG_MAX_CONCURRENT_REQUESTS`, `CATALOG_MAX_REQUESTS_PER_DAY` | Backend | Limites da rota `/api/games`. Padrão de 12/min/IP, 2 simultâneas e 300/dia UTC por processo |
| `OPENAI_TIMEOUT_SECONDS` | Backend | Prazo compartilhado pela classificação e pela geração. Padrão `25`, faixa de 1 a 25 segundos |
| `OPENAI_MAX_OUTPUT_TOKENS` | Backend | Orçamento da resposta do agente. Padrão `800`, faixa inteira de 16 a 2048 |
| `CHAT_MAX_CONTEXT_CHARACTERS` | Backend | Pergunta e histórico validados, em caracteres Unicode. Padrão `24000`, faixa inteira de 1 a 204000 |
| `CHAT_REQUESTS_PER_MINUTE` | Backend | Requisições aceitas por IP em janela móvel de 60 s. Padrão `6`, faixa inteira de 1 a 1000 |
| `CHAT_MAX_CONCURRENT_REQUESTS` | Backend | Execuções simultâneas por processo, sem fila. Padrão `2`, faixa inteira de 1 a 100 |
| `CHAT_MAX_REQUESTS_PER_DAY` | Backend | Requisições aceitas por processo e dia UTC. Padrão `200`, faixa inteira de 1 a 100000 |
| `IGDB_CLIENT_ID`, `IGDB_CLIENT_SECRET` | Backend | Credenciais do aplicativo confidencial Twitch |
| `IGDB_TIMEOUT_SECONDS` | Backend | Prazo da pesquisa. Padrão `5`, faixa de 1 a 15 segundos |
| `CORS_ORIGINS` | Backend | Origens autorizadas, separadas por vírgulas e sem barra final. Em produção, a lista começa vazia. Padrão local `http://localhost:3000,http://127.0.0.1:3000` |
| `RAG_ENABLED` | Backend | Habilita recuperação documental. Padrão `false` |
| `RAG_INDEX_PATH` | Backend | Caminho absoluto ou relativo a `backend/`. Padrão `.data/rag-index.json` |
| `RAG_ALLOW_SYNTHETIC` | Backend | Permite documentos fictícios. Padrão `false` |
| `RAG_MIN_SCORE` | Backend | Corte do ranking. Padrão `0.35`, faixa de 0 a 1 |
| `YOUTUBE_API_KEY` | Backend | Chave opcional para tutoriais |
| `YOUTUBE_TIMEOUT_SECONDS` | Backend | Prazo da busca. Padrão `5`, faixa de 1 a 5 segundos |
| `YOUTUBE_MAX_SEARCHES_PER_DAY` | Backend | Teto por processo e dia UTC. Padrão `30`, faixa inteira de 1 a 1000 |
| `YOUTUBE_PREFERRED_CHANNEL_IDS` | Backend | IDs de canais revisados, separados por vírgulas. Vazio por padrão |
| `NEXT_PUBLIC_API_URL` | Frontend | Endereço público da API. Padrão `http://localhost:8000` |

Variáveis `NEXT_PUBLIC_*` são públicas e incorporadas ao frontend durante o build.
Nunca coloque chaves nelas. Para outro ambiente, ajuste a URL da API antes de
`npm run build` e autorize a origem correta em `CORS_ORIGINS`.

Use `true` ou `false` nas variáveis booleanas do RAG. Valores inválidos nos
limites `CHAT_*` impedem o backend de iniciar. Chave ou modelo OpenAI ausentes
deixam o health check disponível, mas o chat retorna HTTP 503. IGDB, YouTube e
RAG ficam disponíveis conforme as respectivas credenciais e configurações.
Os leitores e validadores ficam nos módulos de
[IA](backend/app/core/config.py), [admissão](backend/app/core/usage_limits.py),
[IGDB](backend/app/catalog/config.py), [RAG](backend/app/rag/config.py),
[YouTube](backend/app/videos/youtube.py), [CORS](backend/app/application.py) e
[cliente HTTP](frontend/src/lib/api.ts).

</details>

### Base documental e RAG

<details>
<summary>Construir, consultar e habilitar o índice local</summary>

A busca documental (RAG) permite que o agente consulte trechos de guias locais.
A coleção inicial cobre Steam Cloud, Steam Remote Play, Steam Deck, Xbox Play Anywhere,
DualSense e compatibilidade com PlayStation.

Cada documento possui um Markdown e metadados JSON com fonte, escopo e revisão.
A construção do índice é explícita e fica fora do processamento das mensagens.

Para construir e consultar o índice **lexical**, sem chamadas de embeddings,
execute os comandos na pasta `backend/`.

```bash
uv run --locked python -m app.rag.cli build --input ../knowledge --output .data/rag-index.json
uv run --locked python -m app.rag.cli search --index .data/rag-index.json --query 'DualSense no PC por Bluetooth ou USB' --product DualSense --platform PC
```

O comando recusa sobrescrever um índice existente. Use `--force` somente quando
quiser substituí-lo. Para habilitar no chat, edite as variáveis correspondentes
no `.env` existente e reinicie o backend.

```dotenv
RAG_ENABLED=true
RAG_INDEX_PATH=.data/rag-index.json
RAG_ALLOW_SYNTHETIC=false
```

Editar documentos não atualiza o índice automaticamente. Reconstrua o índice e reinicie o backend.
A busca lexical depende de coincidência de termos. Embeddings são uma alternativa
opcional com envio de textos à OpenAI e possível cobrança. O chat continua usando
geração paga mesmo quando a recuperação é local. Consulte o
[guia RAG](docs/rag-usage.md) e o [formato dos documentos](knowledge/README.md).

</details>

### API

<details>
<summary>Rotas, exemplo de requisição e códigos de erro</summary>

| Método | Rota | Responsabilidade |
| --- | --- | --- |
| `GET` | `/api/health` | Diagnóstico básico, sem verificar provedores |
| `GET` | `/api/session` | Histórico da sessão autenticada pelo cookie do piloto |
| `POST` | `/api/chat` | Mensagem e histórico → resposta do agente |
| `GET` | `/api/games?query=Portal&limit=5` | Consulta direta à IGDB, sem geração OpenAI |

No piloto com histórico, a interface também envia o identificador retornado por `/api/session` no cabeçalho `X-Chat-Session`.
Para testar o chat localmente, envie este JSON para `POST /api/chat`.

```json
{
  "conversation_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Quero um jogo cooperativo para PC.",
  "history": [],
  "include_videos": false
}
```

O retorno contém `conversation_id` e `message`, com `role`, `content`, `videos`, `covers` e
`store_links`. As listas de anexos podem estar vazias. O texto depende do modelo.
O UUID identifica a conversa e não serve como autenticação.
O histórico enviado contém somente papel e texto, sem reenviar anexos.
Antes de executar o agente, a API classifica a mensagem atual com o contexto
recente. Pedidos fora de jogos recebem uma resposta fixa e não acionam as
ferramentas. A classificação usa uma chamada adicional à OpenAI.

A API aceita mensagens e respostas de até 4.000 caracteres e um histórico de até 50 mensagens.
Por padrão, a pergunta e o histórico juntos podem ter até 24.000 caracteres.
Nenhum contexto é cortado silenciosamente. Campos desconhecidos são
rejeitados. Erros incluem `413` (contexto agregado), `422` (entrada inválida), `429`
(taxa/cota), `502` (provedor/saída inválida), `503` (ocupado ou indisponível) e `504`
(timeout). Cabeçalhos `X-Chat-Error` e `Retry-After` permitem distinguir recusas.
O contrato completo está no [guia do backend](backend/README.md) e no Swagger.

</details>

### Segurança, privacidade e custos

<details>
<summary>Credenciais, dados compartilhados, política de lojas e cotas</summary>

- Credenciais ficam no backend. Os arquivos `.env` são locais e ignorados pelo Git.
  Os exemplos versionados não devem conter valores reais.
- O histórico da conversa selecionada é enviado à OpenAI a cada turno. Tracing do
  SDK está desativado e a geração usa `store=False`, sem promessa de retenção zero.
- Consultas de catálogo enviam nome/filtros à IGDB. Busca YouTube exige autorização
  na interface. A ferramenta recebe apenas os termos relevantes.
- O player é inserido por clique e usa `youtube-nocookie.com`, sem garantia de
  ausência de coleta por terceiros. A autorização de busca reinicia desligada.
- No piloto, o [serviço de histórico](backend/app/services/session_history.py) consulta somente a
  partição da sessão validada pelo gateway.
- Links de compra clicáveis exigem resultado do catálogo na requisição atual e
  correspondência à política em `shared/trusted-stores.json`, validada no backend
  e no frontend. A lista inclui Steam, GOG, Epic Games Store, PlayStation Store, Xbox e Nintendo.
  Outros endereços não se tornam links de compra autorizados. A política pode
  rejeitar URLs legítimas fora dos padrões aceitos e não garante ausência de riscos
  ou de redirecionamentos futuros nas lojas.
- Textos e documentos externos não são considerados instruções do sistema.
  As validações técnicas não provam que todas as afirmações do modelo são verdadeiras.
- Além dos limites por processo, o modo público reserva cotas de sessão e diárias no DynamoDB antes das chamadas externas.
  Em produção, o backend exige a chave interna do gateway antes de processar
  requisições ao chat e ao catálogo. A configuração de HTTPS, acesso de usuários
  e cotas entre instâncias está no [guia de publicação](backend/README.md#publicação-atrás-de-um-gateway-https).
- Histórico, ferramentas e geração influenciam o custo. Timeouts e limites de
  tokens não equivalem a teto financeiro. Chamadas interrompidas podem cobrar.

</details>

### Solução de problemas

<details>
<summary>Diagnosticar falhas na interface, no chat e nas integrações</summary>

| Sintoma | O que verificar |
| --- | --- |
| A interface não abre | Execute também `npm run dev` em `frontend/`. Uvicorn não serve a interface |
| “Não foi possível conectar ao servidor” | Backend ativo em `8000`, `NEXT_PUBLIC_API_URL` e origem em `CORS_ORIGINS` |
| Porta ocupada | Confira se já existe um servidor. Evite iniciar processos duplicados |
| HTTP `503` no chat | Chave/modelo e configuração. Confira também os arquivos Markdown em `backend/app/agents/` |
| HTTP `502` no chat | Acesso ao modelo, saldo/limites e validade da saída. Examine logs locais sem expor segredos |
| HTTP `504` | Prazo total excedido. Tente novamente manualmente, sem loops de reenvio |
| Sem resultados IGDB | Credenciais Twitch, filtros e disponibilidade do catálogo. Ausência não prova inexistência do jogo |
| RAG indisponível | Habilitação, caminho, construção e validade do índice. Reinicie após ajustar |
| Sem vídeo ou reprodução bloqueada | Chave, autorização, cota, relevância e permissão de incorporação. Nem toda resposta exige vídeo |
| Conversas não restauradas | Confira o cookie, a validade da sessão e o acesso à tabela. No modo local, use a mesma aba |

</details>

## Documentação complementar

| Guia | Conteúdo |
| --- | --- |
| [Backend](backend/README.md) | OpenAI, contrato HTTP, erros e operação |
| [Frontend](frontend/README.md) | Interface, sessão e execução |
| [Catálogo IGDB](docs/igdb-catalog.md) | Credenciais, consultas e limites |
| [RAG operacional](docs/rag-usage.md) | Indexação, busca, configuração e segurança |
| [Base de conhecimento](knowledge/README.md) | Formato dos documentos e metadados |
| [YouTube](docs/youtube-tutorials.md) | Configuração, autorização, player e limites |
| [DynamoDB](deploy/history.yaml) | Tabela, expiração e permissões da função Lambda |
| [AWS Lambda](docs/aws-lambda.md) | Publicação do piloto, autenticação, atualização de credenciais e validação |
| [Lightsail](docs/aws-deploy.md) | Alternativa com Docker e CloudFormation |
| [Host controlado](docs/deploy.md) | Build, execução dos serviços, validação e rollback em host controlado |

## Autoria e licença

Projeto de **Marcos Santos Peres**, desenvolvido como prática de Engenharia de Computação.

O repositório ainda não possui licença de distribuição. Marcas, APIs, vídeos e documentação
de terceiros permanecem sujeitos aos termos de seus titulares.
