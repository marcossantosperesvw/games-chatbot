# ChatQuest

Assistente web para descobrir jogos e esclarecer dúvidas sobre plataformas.
Combina conversas contextualizadas, catálogo IGDB, recuperação de documentos
locais (RAG) e tutoriais do YouTube exibidos na própria conversa.

![Tela inicial do ChatQuest no computador, com histórico lateral e quatro sugestões de perguntas](docs/screenshots/inicio-desktop.png)

## Navegação

- [Capturas de tela](#capturas-de-tela)
- [Funcionalidades](#funcionalidades)
- [Tecnologias](#tecnologias)
- [Arquitetura](#arquitetura)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Execução local](#execução-local)
- [Configuração](#configuração)
- [Deploy na AWS](#deploy-na-aws)
- [Deploy em host controlado](docs/deploy.md)
- [Base documental e RAG](#base-documental-e-rag)
- [API](#api)
- [Testes e qualidade](#testes-e-qualidade)
- [Segurança, privacidade e custos](#segurança-privacidade-e-custos)
- [Solução de problemas](#solução-de-problemas)
- [Documentação complementar](#documentação-complementar)

## Capturas de tela

No celular, escolha uma sugestão ou escreva sua pergunta. A segunda captura
mostra uma resposta de demonstração com um link verificado para a Steam.

<p align="center">
  <img src="docs/screenshots/inicio-celular.png" width="35%" alt="Tela inicial no celular com sugestões de perguntas e opção de incluir tutoriais">
  &nbsp;&nbsp;
  <img src="docs/screenshots/recomendacao-celular.png" width="35%" alt="Conversa de demonstração com recomendação de Portal 2 para dois jogadores no PC e link para a Steam">
</p>

## Funcionalidades

- Conversas em português, com histórico usado para contextualizar respostas.
- Verificação de escopo antes do agente: pedidos fora de jogos recebem uma resposta
  fixa, inclusive continuações de assuntos externos.
- Investigação de preferências antes de recomendar jogos em pedidos ambíguos.
- Pesquisa de jogos por nome ou filtros de plataforma, gênero e modo via IGDB.
- Links de compra provenientes do catálogo, sujeitos à lista de lojas permitidas.
- RAG opcional sobre documentos curados, com filtros e identificação dos trechos.
- Busca opcional de tutoriais no YouTube, autorizada pelo usuário, com player
  carregado por clique e sem reprodução automática.
- Múltiplas conversas e rascunhos na sessão da aba, recuperáveis pelo menu lateral.
- Interface responsiva, estados de carregamento e erros com preservação do rascunho.

As instruções do agente exigem consultar o catálogo antes de recomendar títulos.
Essa orientação depende do comportamento do modelo; não constitui uma garantia
determinística de correção. O sistema não possui busca web geral, não executa
compras e não consulta preços ou estoque em tempo real.

## Tecnologias

| Camada | Tecnologia | Papel no projeto |
| --- | --- | --- |
| Interface | Next.js 16, React 19, TypeScript | Páginas, componentes e contratos tipados |
| Estilização | Tailwind CSS 4 | Layout responsivo e identidade visual |
| Execução do frontend | Node.js e npm | Servidor Next.js, dependências, build e testes |
| API | Python 3.14, FastAPI, Pydantic | Rotas REST, validação e respostas JSON |
| Servidor da API | Uvicorn | Execução da aplicação FastAPI |
| Agente | OpenAI Agents SDK e OpenAI API | Geração de respostas e uso de ferramentas |
| Integrações HTTP | HTTPX | Comunicação com IGDB/Twitch e YouTube |
| Recuperação documental | Índice JSON local, BM25 ou embeddings opcionais | Busca de evidências para o agente |
| Histórico | `sessionStorage` do navegador | Conversas temporárias, sem banco ou login |
| Qualidade | pytest, Node.js Test Runner, ESLint e TypeScript | Testes e verificações estáticas |

As versões exatas das dependências estão em `backend/uv.lock` e
`frontend/package-lock.json`. Não é necessário instalar LangChain, banco vetorial,
filas ou microsserviços para executar este MVP.

## Arquitetura

O monorepo reúne dois componentes de uma aplicação: frontend e backend.
O frontend não acessa diretamente a OpenAI nem recebe suas credenciais.

```text
Navegador: Next.js / React
  ├── Interface e estado das conversas
  └── sessionStorage da aba
                │ POST /api/chat — JSON
                ▼
Backend: FastAPI
  └── Validação → admissão → classificador de escopo → agente OpenAI
                                      │ ferramentas, conforme a pergunta
                                      ├── IGDB: metadados e lojas
                                      ├── RAG: documentos do índice local
                                      └── YouTube: tutoriais, se autorizados
                │ resposta JSON validada
                ▼
Navegador: mensagem, links aprovados e eventual vídeo
```

1. O usuário envia uma mensagem na conversa selecionada.
2. O frontend envia identificador, mensagem atual, histórico anterior e autorização
   opcional para vídeos, sem repetir a mensagem atual no histórico.
3. O [FastAPI](backend/app/application.py) valida o esquema e a
   [rota do chat](backend/app/api/chat.py) aplica os limites de contexto, taxa,
   concorrência e cota diária antes de admitir a requisição.
4. O [serviço do chat](backend/app/services/chat_service.py) carrega as instruções
   do agente e consulta a OpenAI para classificar o escopo. Pedidos fora do escopo
   recebem uma resposta fixa. Os demais seguem para o agente, com o mesmo prazo
   total de execução.
5. O modelo pode pedir esclarecimentos, responder conceitos gerais ou solicitar
   ferramentas. Não existe uma consulta IGDB obrigatória antes de toda pergunta.
6. As ferramentas executam no backend e devolvem dados ao modelo, que compõe a resposta.
7. O backend verifica limites de saída, URLs e marcadores de fontes/anexos.
8. O frontend associa a resposta à conversa de origem e atualiza a sessão local.

O UUID identifica a conversa; não autentica um usuário. O backend não mantém
memória permanente: o histórico é reenviado em cada mensagem.

O [cliente HTTP do frontend](frontend/src/lib/api.ts) chama a API diretamente
do navegador. O backend carrega o índice RAG e inicializa os clientes das
integrações no ciclo de vida da aplicação. A
[rota de catálogo](backend/app/api/catalog.py) usa o mesmo cliente IGDB que o
agente e funciona independentemente da OpenAI.

## Estrutura do repositório

```text
chatbot/
├── backend/
│   ├── app/
│   │   ├── main.py          # Entrada da API independente
│   │   ├── application.py   # FastAPI, CORS e ciclo de vida
│   │   ├── deployment.py    # Gateway do piloto e frontend estático
│   │   ├── api/             # Rotas HTTP e contratos de entrada/saída
│   │   ├── services/        # Coordenação da execução do chat
│   │   ├── agents/          # Configuração e instruções Markdown do agente
│   │   ├── tools/           # Ferramentas de catálogo, documentos e vídeos
│   │   ├── catalog/         # Cliente IGDB, filtros e validação de lojas
│   │   ├── rag/             # Ingestão, índice, busca e CLI documental
│   │   ├── videos/          # Cliente YouTube e contratos dos anexos
│   │   ├── core/            # Configuração, erros e logs
│   │   └── conversations/   # Reservado; sem persistência de servidor
│   ├── scripts/             # Utilitários auxiliares
│   ├── tests/               # Testes, fixtures e casos de avaliação
│   ├── .env.example         # Variáveis documentadas, sem segredos
│   ├── pyproject.toml
│   └── uv.lock
├── frontend/
│   ├── src/
│   │   ├── app/             # Páginas, layout, estilos e privacidade
│   │   ├── components/chat/ # Chat, menu, formulário, mensagens e vídeo
│   │   ├── hooks/           # Coordenação do estado e dos envios
│   │   ├── lib/             # Cliente HTTP, sessão e validações
│   │   └── types/           # Tipos do contrato e das conversas
│   ├── tests/
│   ├── .env.example
│   └── package-lock.json
├── knowledge/               # Documentos Markdown e metadados JSON do RAG
├── shared/                  # Política de lojas e casos de validação comuns
├── docs/                    # Guias técnicos e decisões de arquitetura
├── deploy/                  # Publicação no Lambda e no Lightsail
├── Dockerfile               # Build do frontend e da API
└── template.yaml            # Infraestrutura do piloto no AWS Lightsail
```

## Execução local

### Pré-requisitos

- Python 3.14 e [uv](https://docs.astral.sh/uv/).
- Node.js 24 para executar também os testes TypeScript nativos do frontend
  (ambiente usado no desenvolvimento) e npm.
- Acesso à internet para instalar dependências e usar integrações externas.
- Chave e modelo OpenAI para respostas reais.
- Credenciais Twitch/IGDB para consulta ao catálogo e links de lojas.
- Chave YouTube Data API v3 somente para habilitar tutoriais.

Embora o Next.js instalado aceite Node.js a partir de 20.9, use Node.js 24 para
seguir os comandos de teste deste projeto sem configuração adicional.

### 1. Preparar os ambientes

Na raiz do repositório, crie os arquivos locais **apenas se ainda não existirem**:

```bash
cp -n backend/.env.example backend/.env
cp -n frontend/.env.example frontend/.env.local
```

Edite `backend/.env`, preenchendo `OPENAI_API_KEY` e `OPENAI_MODEL` para
usar o chat. Preencha também `IGDB_CLIENT_ID` e `IGDB_CLIENT_SECRET` se
quiser habilitar o catálogo. Os dois servidores podem iniciar com os exemplos
intactos, e `GET /api/health` permite verificar a API antes de configurar
credenciais. Mantenha os segredos no backend e escolha o modelo explicitamente.
O [guia do backend](backend/README.md) explica a configuração da OpenAI;
o [guia IGDB](docs/igdb-catalog.md) explica o aplicativo confidencial da Twitch.

### 2. Iniciar o backend

Em um terminal, a partir da raiz:

```bash
cd backend
uv sync --locked
uv run --locked uvicorn app.main:app --reload
```

### 3. Iniciar o frontend

Em outro terminal, a partir da raiz:

```bash
cd frontend
npm ci --loglevel=error
npm run dev
```

Aguarde a instalação terminar com sucesso antes de executar `npm run dev`.
O parâmetro `--loglevel=error` oculta os avisos conhecidos dos plugins de lint
com ESLint 10 e mantém os erros de instalação visíveis; ele não altera a
resolução das dependências. Para consultar os avisos, execute `npm ci` sem esse
parâmetro. Veja os detalhes no [guia do frontend](frontend/README.md#executar-localmente).

Mantenha os scripts de instalação habilitados: o `postinstall` adapta os plugins
de lint à versão corrigida de `minimatch`. Consulte a
[auditoria de dependências](frontend/README.md#auditoria-de-dependências).

Mantenha os dois processos ativos. `--reload` e `npm run dev` são recursos de
desenvolvimento, não uma configuração de produção.

| Endereço local | Finalidade |
| --- | --- |
| [localhost:3000](http://localhost:3000) | Interface do chatbot |
| [localhost:8000/docs](http://localhost:8000/docs) | Documentação interativa da API |
| [localhost:8000/api/health](http://localhost:8000/api/health) | Diagnóstico básico do backend |
| [localhost:3000/privacidade](http://localhost:3000/privacidade) | Política apresentada pela aplicação |

### 4. Conferir o funcionamento

Com os dois processos ativos, confira a resposta da API:

```bash
curl -fsS http://localhost:8000/api/health
```

O JSON deve conter `"status":"online"`. Com chave e modelo OpenAI
configurados, teste também pela interface:

1. Abra a interface e envie um pedido, como “Quero um jogo cooperativo para PC”.
2. Responda às perguntas de esclarecimento e confira a recomendação e suas fontes.
3. Crie outra conversa, alterne pelo menu e atualize a aba para testar a sessão.
4. Se configurou o YouTube, leia a autorização na interface, habilite tutoriais e
   faça uma pergunta de instalação ou configuração.

Requisições reais ao chat podem gerar cobrança OpenAI. O health check apenas
confirma que o backend responde: não testa credenciais, saldo ou todas as integrações.

## Deploy na AWS

O piloto usa [AWS Lambda em São Paulo](docs/aws-lambda.md) com uma URL HTTPS.
O mesmo domínio serve o frontend estático e a API. O navegador mostra um
formulário de acesso e recebe um cookie de sessão de até oito horas.
O endpoint `GET /api/health` responde sem autenticação. O chat e o catálogo
exigem a senha do piloto. Uma resposta positiva do health check confirma
que a aplicação iniciou. Teste também uma mensagem para validar a OpenAI.

Para um serviço de contêineres com um nó, veja a
[alternativa no Lightsail](docs/aws-deploy.md). Para executar o frontend
e a API separadamente, consulte o [guia de host controlado](docs/deploy.md).

## Configuração

Use os arquivos de exemplo como referência completa. Reinicie o backend após
alterar seu `.env`; variáveis já exportadas no terminal têm precedência.

| Variável | Local | Uso / padrão |
| --- | --- | --- |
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
| `RAG_ENABLED` | Backend | Habilita recuperação documental; padrão `false` |
| `RAG_INDEX_PATH` | Backend | Caminho absoluto ou relativo a `backend/`. Padrão `.data/rag-index.json` |
| `RAG_ALLOW_SYNTHETIC` | Backend | Permite documentos fictícios; padrão `false` |
| `RAG_MIN_SCORE` | Backend | Corte do ranking. Padrão `0.35`, faixa de 0 a 1 |
| `YOUTUBE_API_KEY` | Backend | Chave opcional para tutoriais |
| `YOUTUBE_TIMEOUT_SECONDS` | Backend | Prazo da busca. Padrão `5`, faixa de 1 a 5 segundos |
| `YOUTUBE_MAX_SEARCHES_PER_DAY` | Backend | Teto por processo e dia UTC. Padrão `30`, faixa inteira de 1 a 1000 |
| `YOUTUBE_PREFERRED_CHANNEL_IDS` | Backend | IDs de canais revisados, separados por vírgulas. Vazio por padrão |
| `NEXT_PUBLIC_API_URL` | Frontend | Endereço público da API; padrão `http://localhost:8000` |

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

## Base documental e RAG

RAG complementa o conhecimento do modelo com trechos recuperados dos documentos;
não treina o modelo nem cria uma base universal sobre todos os jogos.
O lote inicial cobre serviços e plataformas, como Steam Cloud, Steam Remote Play,
Steam Deck, Xbox Play Anywhere, DualSense e compatibilidade PlayStation.

Cada documento possui um Markdown e metadados JSON com fonte, escopo e revisão.
A construção do índice é explícita e fica fora do processamento das mensagens.

Para construir e consultar o índice **lexical**, sem chamadas de embeddings,
execute na pasta `backend/`:

```bash
uv run --locked python -m app.rag.cli build --input ../knowledge --output .data/rag-index.json
uv run --locked python -m app.rag.cli search --index .data/rag-index.json --query 'DualSense no PC por Bluetooth ou USB' --product DualSense --platform PC
```

O comando recusa sobrescrever um índice existente. Use `--force` somente quando
quiser substituí-lo. Para habilitar no chat, edite as variáveis correspondentes
no `.env` existente e reinicie o backend:

```dotenv
RAG_ENABLED=true
RAG_INDEX_PATH=.data/rag-index.json
RAG_ALLOW_SYNTHETIC=false
```

Editar documentos não atualiza o índice automaticamente: reconstrua-o e reinicie.
A busca lexical depende de coincidência de termos; embeddings são uma alternativa
opcional com envio de textos à OpenAI e possível cobrança. O chat continua usando
geração paga mesmo quando a recuperação é local. Consulte o
[guia RAG](docs/rag-usage.md) e o [formato dos documentos](knowledge/README.md).

## API

| Método | Rota | Responsabilidade |
| --- | --- | --- |
| `GET` | `/api/health` | Diagnóstico básico, sem verificar provedores |
| `POST` | `/api/chat` | Mensagem e histórico → resposta do agente |
| `GET` | `/api/games?query=Portal&limit=5` | Consulta direta à IGDB, sem geração OpenAI |

Exemplo de requisição do chat:

```json
{
  "conversation_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Quero um jogo cooperativo para PC.",
  "history": [],
  "include_videos": false
}
```

O retorno contém `conversation_id` e `message`, com `role`, `content`, `videos` e
`store_links`. As listas de anexos podem estar vazias; o texto depende do modelo.
O histórico enviado contém somente papel e texto, sem reenviar anexos.
Antes de executar o agente, a API classifica a mensagem atual com o contexto
recente. Pedidos fora de jogos recebem uma resposta fixa e não acionam as
ferramentas. A classificação usa uma chamada adicional à OpenAI.

Limites principais: mensagem de até 4.000 caracteres, histórico de até 50 mensagens,
pergunta + histórico de até 24.000 caracteres por padrão e saída de até 4.000
caracteres. Nenhum contexto é cortado silenciosamente. Campos desconhecidos são
rejeitados. Erros incluem `413` (contexto agregado), `422` (entrada inválida), `429`
(taxa/cota), `502` (provedor/saída inválida), `503` (ocupado ou indisponível) e `504`
(timeout). Cabeçalhos `X-Chat-Error` e `Retry-After` permitem distinguir recusas.
O contrato completo está no [guia do backend](backend/README.md) e no Swagger.

## Testes e qualidade

Na pasta `backend/`:

```bash
uv sync --locked
uv run --locked pytest -q -W error
```

Na pasta `frontend/`:

```bash
npm ci --loglevel=error
npm run lint
npm test
npx tsc --noEmit
npm run build
```

Os testes automatizados utilizam respostas e transportes simulados, sem consumir
créditos OpenAI ou cotas reais das integrações. Instalar dependências pode exigir
rede. Avaliar respostas reais pela interface é um procedimento separado e pode cobrar.
Não há garantia de qualidade factual apenas porque os testes passaram.

Pontos para adaptar e ampliar os testes:

- `backend/tests/`: contrato HTTP, agente, ferramentas, falhas, RAG e integrações.
- `backend/tests/evaluation/knowledge-cases.json`: perguntas e evidências esperadas do corpus.
- `backend/tests/fixtures/rag/`: documentos fictícios para testar ingestão e recuperação.
- `frontend/tests/`: envio, estado, isolamento, sessão, vídeos e links.
- `shared/trusted-store-cases.json`: casos comuns de aceitação/rejeição de URLs.

Não apresentamos contagem fixa ou selo de cobertura no README: resultados devem
ser registrados para a revisão e o ambiente efetivamente testados.

## Segurança, privacidade e custos

- Credenciais ficam no backend; arquivos `.env` são locais e ignorados pelo Git.
  Os exemplos versionados não devem conter valores reais.
- O histórico da conversa selecionada é enviado à OpenAI a cada turno. Tracing do
  SDK está desativado e a geração usa `store=False`, sem promessa de retenção zero.
- Consultas de catálogo enviam nome/filtros à IGDB. Busca YouTube exige autorização
  na interface; a ferramenta recebe termos relevantes, não o histórico inteiro.
- O player é inserido por clique e usa `youtube-nocookie.com`, sem garantia de
  ausência de coleta por terceiros. A autorização de busca reinicia desligada.
- O histórico fica no `sessionStorage` da aba: sobrevive ao recarregamento, mas
  não oferece backup ou sincronização. Fechar a aba normalmente encerra a sessão,
  sujeito aos mecanismos de restauração do navegador.
- Links de compra clicáveis exigem resultado do catálogo na requisição atual e
  correspondência à política em `shared/trusted-stores.json`, validada no backend
  e no frontend: Steam, GOG, Epic Games Store, PlayStation Store, Xbox e Nintendo.
  Outros endereços não se tornam links de compra autorizados. A política pode
  rejeitar URLs legítimas fora dos padrões aceitos e não garante ausência de riscos
  ou de redirecionamentos futuros nas lojas.
- Textos e documentos externos não são considerados instruções do sistema.
  As validações técnicas não provam que todas as afirmações do modelo são verdadeiras.
- Chat e catálogo têm cotas independentes que reiniciam junto com cada processo.
  Em produção, o backend exige a chave interna do gateway antes de processar
  requisições ao chat e ao catálogo. A configuração de HTTPS, acesso de usuários
  e cotas entre instâncias está no [guia de publicação](backend/README.md#publicação-atrás-de-um-gateway-https).
- Histórico, ferramentas e geração influenciam o custo. Timeouts e limites de
  tokens não equivalem a teto financeiro; chamadas interrompidas podem cobrar.

## Solução de problemas

| Sintoma | O que verificar |
| --- | --- |
| A interface não abre | Execute também `npm run dev` em `frontend/`; Uvicorn não serve a interface |
| “Não foi possível conectar ao servidor” | Backend ativo em `8000`, `NEXT_PUBLIC_API_URL` e origem em `CORS_ORIGINS` |
| Porta ocupada | Confira se já existe um servidor; evite iniciar processos duplicados |
| HTTP `503` no chat | Chave/modelo e configuração; confira também se `game_agent.md` está presente e legível |
| HTTP `502` no chat | Acesso ao modelo, saldo/limites e validade da saída; examine logs locais sem expor segredos |
| HTTP `504` | Prazo total excedido; tente novamente manualmente, sem loops de reenvio |
| Sem resultados IGDB | Credenciais Twitch, filtros e disponibilidade do catálogo; ausência não prova inexistência do jogo |
| RAG indisponível | Habilitação, caminho, construção e validade do índice; reinicie após ajustar |
| Sem vídeo ou reprodução bloqueada | Chave, autorização, cota, relevância e permissão de incorporação; nem toda resposta exige vídeo |
| Conversas não restauradas | Mesma aba/origem e disponibilidade do armazenamento; a interface informa falhas locais |

## Documentação complementar

| Guia | Conteúdo |
| --- | --- |
| [Backend](backend/README.md) | OpenAI, contrato HTTP, erros e operação |
| [Frontend](frontend/README.md) | Interface, sessão e execução |
| [Catálogo IGDB](docs/igdb-catalog.md) | Credenciais, consultas e limites |
| [RAG operacional](docs/rag-usage.md) | Indexação, busca, configuração e segurança |
| [Base de conhecimento](knowledge/README.md) | Formato dos documentos e metadados |
| [YouTube](docs/youtube-tutorials.md) | Configuração, autorização, player e limites |
| [AWS Lambda](docs/aws-lambda.md) | Publicação do piloto, autenticação, atualização de credenciais e validação |
| [Lightsail](docs/aws-deploy.md) | Alternativa com Docker e CloudFormation |
| [Host controlado](docs/deploy.md) | Build, execução dos serviços, validação e rollback em host controlado |

Os guias técnicos detalham a configuração e os limites das integrações.

## Autoria e licença

Projeto de Marcos Santos Peres, desenvolvido como prática de Engenharia de Computação.
Não há licença de distribuição definida neste repositório até o momento; não se
presume autorização irrestrita de uso ou redistribuição. Marcas, APIs, vídeos e
documentação de terceiros permanecem sujeitos aos termos de seus titulares.
