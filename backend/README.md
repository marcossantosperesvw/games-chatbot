# Backend

API FastAPI do ChatQuest. Coordena o agente OpenAI e as integrações com IGDB,
documentos locais e YouTube. O frontend consome as rotas HTTP descritas abaixo.

Para a visão geral e os pré-requisitos, consulte o [README principal](../README.md).

## Configuração

### Configurar a OpenAI — passo a passo

1. Entre na [OpenAI Platform](https://platform.openai.com/) e selecione seu projeto.
2. Crie uma chave em [API keys](https://platform.openai.com/api-keys), com permissão
   de geração de respostas. Verifique o faturamento, saldo e limites do projeto
   antes de usar a API. Não presuma que sua assinatura do ChatGPT habilita esta aplicação.
3. Na pasta `backend/`, copie `.env.example` para `.env` **somente se ainda não
   existir**. Não sobrescreva sua configuração anterior:

   ```bash
   cp -n .env.example .env
   ```

4. Edite `.env` localmente, sem compartilhar a chave no chat ou no Git:

   ```dotenv
   OPENAI_API_KEY=SUA_CHAVE_REAL_AQUI
   OPENAI_MODEL=ID_DO_MODELO_ESCOLHIDO
   OPENAI_TIMEOUT_SECONDS=25
   OPENAI_MAX_OUTPUT_TOKENS=800
   ```

   Os valores acima de chave/modelo são marcadores: substitua ambos. Escolha um
   modelo de texto acessível no seu projeto e compatível com a Responses API,
   consultando o [catálogo oficial](https://developers.openai.com/api/docs/models).
   Não há modelo padrão, para evitar uma escolha de custo implícita. Modelos com
   raciocínio podem precisar de outro orçamento de tokens/latência; a compatibilidade
   efetiva precisa ser conferida com o modelo escolhido.
5. Instale as dependências e inicie a API com os comandos abaixo. O `uv sync`
   instala `openai-agents`; o import Python é `agents`. Não instale um pacote
   chamado `agents`. Não é necessário criar um agente no painel: ele é definido
   em `app/agents/game_agent.py`, conforme o
   [quickstart oficial do SDK](https://developers.openai.com/api/docs/guides/agents/quickstart).
6. Reinicie o backend após mudar `.env`. O arquivo é carregado a partir da pasta
   `backend/`; variáveis já exportadas no terminal têm precedência sobre ele.

`OPENAI_TIMEOUT_SECONDS` aceita de 1 a 25 segundos e `OPENAI_MAX_OUTPUT_TOKENS`
aceita de 16 a 2048 tokens. Esses limites não equivalem a um teto financeiro:
o histórico também consome tokens e chamadas que falham ou expiram podem ter custo.

`CORS_ORIGINS` recebe uma lista de origens separadas por vírgulas, por exemplo:

```dotenv
CORS_ORIGINS=https://chat.exemplo.com,https://admin.exemplo.com
```

### Limites de uso do chat

Os valores abaixo são configuráveis em `.env` e carregados na inicialização.
Não é necessário alterar seu arquivo local: se as variáveis estiverem ausentes,
estes padrões são aplicados. Reinicie a API após mudar uma configuração.

| Variável | Padrão | Controle |
| --- | --- | --- |
| `CHAT_MAX_CONTEXT_CHARACTERS` | `24000` | Soma de pergunta e histórico, em pontos de código Unicode, após validação dos textos |
| `CHAT_REQUESTS_PER_MINUTE` | `6` | Requisições aceitas por IP em janela móvel de 60 segundos |
| `CHAT_MAX_CONCURRENT_REQUESTS` | `2` | Execuções simultâneas, sem fila |
| `CHAT_MAX_REQUESTS_PER_DAY` | `200` | Requisições aceitas no processo por dia UTC |

O contexto excedente recebe HTTP 413 antes de reservar uma vaga ou chamar a IA;
nenhuma mensagem é truncada. Taxa e cota diária retornam HTTP 429; servidor ocupado,
HTTP 503. O cabeçalho `X-Chat-Error` distingue `context_limit`, `rate_limit`,
`daily_limit`, `capacity_limit` e `body_limit`. `Retry-After`, em segundos, acompanha recusas
temporárias e é exposto por CORS. O frontend orienta a nova tentativa sem reenviar.

Somente requisições admitidas consomem cotas. Falhas do provedor, classificações
fora de escopo, timeouts e cancelamentos também contam após a admissão, porque
podem consumir recursos/tokens; a vaga de concorrência é sempre liberada.
Mensagens inválidas e recusas por contexto, taxa ou capacidade não consomem cotas.

Os limites são locais a **um processo** e reiniciam com ele; vários workers ou
réplicas multiplicam os limites. IPs sem atividade expiram da janela; no máximo
1.024 IPs são mantidos, recusando novos clientes temporariamente se a tabela
estiver cheia. Clientes que compartilham IP compartilham a taxa.
As cotas por IP usam o endereço do cliente informado pelo servidor ASGI.

A API lê até 256 KiB de JSON em até 10 segundos, inclusive em envios por partes.
Ajuste `CHAT_MAX_BODY_BYTES` se o limite de contexto ou a serialização do cliente
exigir um corpo maior. A rota `/api/games` tem cotas independentes de 12 consultas
por minuto por IP, 2 simultâneas e 300 por dia UTC, configuráveis com
`CATALOG_REQUESTS_PER_MINUTE`, `CATALOG_MAX_CONCURRENT_REQUESTS` e
`CATALOG_MAX_REQUESTS_PER_DAY`. Os controles do cliente IGDB também se aplicam.

## Executar localmente

```bash
uv sync --locked
uv run --locked uvicorn app.main:app --reload
```

A API fica disponível em <http://localhost:8000>. Para verificar o serviço,
acesse `GET /api/health`.

## Catálogo de jogos — IGDB

A pesquisa independente de IA está disponível em `GET /api/games?query=nome&limit=5`.
Ela consulta a IGDB e devolve metadados normalizados, página de origem e links de
lojas recebidos do catálogo, quando disponíveis. O agente do chat agora usa a mesma
instância do cliente por meio da ferramenta `search_games`, sem chamar a própria API
via HTTP. A pesquisa independente não utiliza créditos da OpenAI; o chat utiliza.

Configure `IGDB_CLIENT_ID` e `IGDB_CLIENT_SECRET` no `.env` do backend, usando um
aplicativo confidencial registrado na Twitch. `IGDB_TIMEOUT_SECONDS` é opcional
(padrão 5; de 1 a 15 segundos). Não sobrescreva as configurações OpenAI existentes.
Sem credenciais IGDB, a rota do catálogo fica indisponível e a ferramenta do agente
informa a falha. Perguntas gerais podem continuar, mas recomendações fundamentadas
e links dependem da consulta.

O [guia do catálogo](../docs/igdb-catalog.md) explica como criar as credenciais,
testar pelo Swagger, interpretar os resultados e reconhecer os limites de cache,
autenticação e links.

## Contrato do chat

`POST /api/chat` recebe JSON e executa um agente via Responses API. Não há busca
na web. O RAG local é opcional e usa um índice construído explicitamente; veja o
[guia completo de configuração e testes](../docs/rag-usage.md). O agente pode consultar o catálogo externo IGDB
com argumentos tipados, dentro dos limites por requisição.

Antes do agente, uma chamada ao modelo classifica a mensagem atual como relacionada
a jogos ou fora do escopo. Ela recebe as últimas oito mensagens do histórico
(até 1.000 caracteres cada) para entender continuações curtas. De mensagens
longas, o classificador recebe o início e o fim para conservar tanto o assunto
quanto uma pergunta final. O agente recebe o histórico validado completo. Pedidos externos,
inclusive continuações de um assunto que o assistente aceitou por engano, recebem
uma resposta fixa com HTTP 200; o agente e suas ferramentas não são executados.
Uma decisão inválida do classificador retorna HTTP 502. Essa etapa usa tokens da
OpenAI e compartilha o limite de tempo configurado com a geração da resposta.
A classificação por modelo pode errar; o agente também recebe instruções para
recusar assuntos fora de jogos.

### Requisição

```json
{
  "conversation_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Quero recomendações de jogos cooperativos.",
  "history": [
    {"role": "user", "content": "Jogo no PC."},
    {"role": "assistant", "content": "Você prefere jogar sozinho?"}
  ]
}
```

- `conversation_id`: UUID obrigatório, criado pelo cliente para identificar a
  conversa. Não representa autenticação ou armazenamento no servidor.
- `message`: texto obrigatório entre 1 e 4.000 caracteres, após remover espaços
  nas extremidades. Textos compostos apenas por espaços são rejeitados.
- `history`: lista opcional, vazia por padrão, com até 50 mensagens anteriores,
  em ordem cronológica. Cada item contém `role` (`user` ou `assistant`) e
  `content`, sujeito às mesmas regras de texto de `message`.
- A mensagem atual deve aparecer somente em `message`, sem repetição no histórico.
- Campos desconhecidos são rejeitados, inclusive dentro das mensagens anteriores.

O histórico validado fornece contexto ao agente. O [piloto com DynamoDB](../docs/aws-lambda.md#histórico-e-acesso-público) guarda cada par de mensagens por sessão. Na execução local, o frontend usa o `sessionStorage` da aba. Não usamos
sessões persistentes do SDK nem IDs de conversas hospedadas na OpenAI.

### Resposta de sucesso — HTTP 200

```json
{
  "conversation_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": {
    "role": "assistant",
    "content": "Você joga em qual plataforma e com quantas pessoas?"
  }
}
```

O identificador devolvido permite associar a resposta à conversa correta. O
texto é retornado como conteúdo, não como HTML para execução no navegador.
O conteúdo real varia. Respostas vazias, não textuais ou acima de 4.000 caracteres
são rejeitadas, sem truncamento silencioso, para manter o próximo turno válido.

### Erros

- **HTTP 422** indica JSON malformado ou contrato inválido. O campo `detail`
  contém a localização e a categoria de cada erro, com mensagem genérica.
- **HTTP 500:** falha inesperada durante o processamento. O campo `detail`
  contém o texto `Não foi possível processar a mensagem. Tente novamente.`.
  O log registra somente a categoria da exceção e o identificador da conversa.
- **HTTP 502:** falha de comunicação/provedor ou resposta inválida da IA, incluindo
  chave recusada, modelo inacessível ou cota excedida. Confira credenciais,
  acesso ao modelo, saldo e limites no painel; os detalhes do provedor não são expostos.
- **HTTP 403** indica que a chave interna do gateway está ausente ou inválida.
- **HTTP 408** indica que o corpo levou mais de 10 segundos para chegar.
- **HTTP 413** indica excesso de contexto (`context_limit`) ou de bytes no corpo
  (`body_limit`). A requisição é recusada antes da chamada à IA.
- **HTTP 415** indica que o cliente precisa enviar JSON.
- **HTTP 429:** limite por IP ou diário de requisições aceitas atingido.
- **HTTP 503 com `X-Chat-Error: capacity_limit`:** todas as vagas estão ocupadas.
- **HTTP 503 sem esse código:** chave/modelo ausentes ou configuração local inválida. Corrija `.env`
  e reinicie a API. O health check continua disponível, mas não testa a OpenAI.
- **HTTP 504:** timeout da IA. O frontend preserva o rascunho, sem reenvio automático.

O cliente deve tratar `detail` conforme o status HTTP: é uma lista no erro 422
e um texto nos demais erros documentados.

### Testar manualmente

Com o servidor em execução, abra <http://localhost:8000/docs> ou execute:

```bash
curl -i http://localhost:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"conversation_id":"550e8400-e29b-41d4-a716-446655440000","message":"Quero um jogo cooperativo."}'
```

Troque `message` por um texto vazio para observar o erro 422. Uma requisição válida
ao chat usa sua chave no backend e pode gerar cobrança. Não faça testes reais em loop.

Na interface, diga "Jogo no PC e gosto de cooperação" e depois "O que recomenda?".
Confira se a resposta considera o contexto. Crie outra conversa e verifique que
suas mensagens não contêm o histórico da anterior; isso é garantido pelo envio
separado, não por uma suposta memória global do agente.

## Organização e privacidade

- `api/`: valida o contrato e traduz falhas para HTTP.
- `services/chat_service.py`: monta histórico + mensagem atual uma única vez,
  aplica timeout e valida a saída. Abre e fecha um cliente assíncrono por requisição;
  é simples para o MVP, embora reaproveitar conexões possa ser útil depois.
- `agents/game_agent.md`: instruções editáveis de comportamento, lidas em UTF-8
  a cada requisição. Salve uma alteração e teste numa conversa nova; não é necessário
  reiniciar ao editar apenas esse Markdown. Nunca coloque credenciais nele.
- `agents/game_agent.py`: carrega e valida o Markdown, configura modelo e limite
  de geração. Arquivo ausente, vazio ou ilegível causa HTTP 503, sem chamada ao modelo.
  `AgentCapabilities` determina ferramentas e rodadas pela mesma lista: até duas
  consultas de catálogo, duas documentais e uma de vídeo, mais uma rodada final.
  Ferramentas sem dependência disponível são omitidas e as instruções informam
  suas limitações; vídeos também exigem consentimento. Não há handoffs ou compras.
- `tools/catalog.py`: adapta a consulta para o SDK, limita resultados/chamadas e
  registra as URLs permitidas apenas durante a requisição atual.
- `catalog/`: autentica na Twitch, resolve filtros por nome na IGDB, controla cache
  e ritmo de requisições e normaliza os resultados. Não interpreta o perfil do usuário.
- `core/config.py`: lê e valida configurações, protegendo a representação da chave.
- `core/usage_limits.py`: valida contexto e controla admissão por IP, concorrência
  e cota diária antes da classificação ou geração paga.
- `core/errors.py` e `core/logging.py`: falhas classificadas e logs do SDK sem
  mensagens brutas do provedor. Não habilite logs de depuração HTTP com dados reais.

O histórico da conversa selecionada é enviado à OpenAI a cada turno. Tracing do
SDK está desativado e enviamos `store=False`. Isso **não significa retenção zero**
nem elimina políticas de monitoramento do provedor; consulte os
[controles de dados oficiais](https://developers.openai.com/api/docs/guides/your-data).
Quando a ferramenta é acionada, os argumentos extraídos (nome/filtros) também são
enviados à IGDB; não enviamos a ela o histórico completo. Os metadados consultados
são enviados à OpenAI para compor a resposta. Não envie informações sensíveis.
`.env` é ignorado pelo Git; nunca use
`NEXT_PUBLIC_OPENAI_API_KEY` nem coloque uma chave em arquivos de exemplo.

### Publicação atrás de um gateway HTTPS

1. Mantenha o FastAPI em rede privada, acessível pelo gateway. Configure
   `APP_ENV=production` e injete `API_GATEWAY_KEY` pelo gerenciador de segredos
   no backend e no gateway. Use uma chave gerada com
   `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Injete também
   as credenciais dos provedores no backend. Reserve `NEXT_PUBLIC_API_URL` para
   a URL pública do gateway.
2. Sirva frontend e `/api` na mesma origem HTTPS. No gateway, autentique
   o usuário ou aplique a política de acesso definida para o serviço antes de
   encaminhar `/api/chat` e `/api/games`. Descarte o cabeçalho
   `X-Internal-API-Key` recebido da internet e injete a chave do gateway na
   requisição ao FastAPI. O modo de produção desativa Swagger, ReDoc e OpenAPI.
   `GET /api/health` permanece disponível para sondas sem chave.
3. Configure no gateway limites partilhados de taxa, tamanho do corpo e
   concorrência. Encaminhe o IP validado do cliente e configure
   `--forwarded-allow-ips` do Uvicorn com os IPs ou redes dos proxies confiáveis.
   Use `--no-access-log` no Uvicorn e omita query strings, cabeçalhos sensíveis e
   corpos dos logs do gateway.
4. Antes de abrir o tráfego, confirme em homologação que uma sessão autorizada
   usa o chat, que o acesso sem autorização é recusado e que as cotas são
   aplicadas entre réplicas. Os contadores da aplicação são por processo e
   reiniciam com ele. Configure cotas e alertas de custo também nos provedores.

## Testes automatizados

Na pasta `backend/`:

```bash
uv sync --locked
uv run --locked pytest -q -W error
```

As dependências de teste (`pytest` e `httpx2`) ficam no grupo `dev`. O `httpx2`
é o cliente recomendado pela versão do Starlette instalada neste projeto.
A suíte usa
`TestClient` para exercitar a API sem iniciar um servidor de rede. Ela verifica
o contrato, os limites de entrada, as falhas inesperadas e o health check.
Os testes de IA executam o próprio SDK com transporte HTTP falso, chave fictícia,
sem rede ou cobrança, verificando contexto, isolamento, erros, logs e fechamento
do cliente. O cliente `openai` está limitado à faixa 2.26: a versão 2.54 exigia
um campo de uso de tokens que o Agents SDK 0.13.6 não preenchia. Atualize essa
combinação somente após repetir os testes; `uv.lock` fixa a combinação verificada.

## Avaliar perguntas e recomendações do agente

O agente investiga pedidos abertos com uma ou duas perguntas curtas, usando as
respostas e o histórico para decidir o próximo passo. Quando já há contexto
suficiente, consulta candidatos e recomenda somente quando houver evidência para
os requisitos essenciais. Pedir sugestões imediatas não autoriza inventar
preferências ou ignorar critérios. Aproximações exigem que o usuário aceite
flexibilizá-los. Plataforma, estilo, orçamento, dificuldade e modo de jogo não
formam um questionário obrigatório.

O agente pode reformular buscas em silêncio e usar conhecimento geral confiável
sobre características estáveis dos jogos. A resposta prioriza o título e a razão
da escolha. Uma resposta como “aceito” flexibiliza apenas a preferência negociada.
Links de loja continuam restritos aos resultados verificados na requisição.

As regras gerais ficam em [`app/agents/game_agent.md`](app/agents/game_agent.md).
O agente carrega também `stores.md`, `knowledge.md` e `videos.md` conforme a
disponibilidade do catálogo, do índice e da busca de vídeos autorizada. Um
índice só com guias gerais é identificado como tal. Sem credenciais válidas
na configuração local, o agente omite a ferramenta de catálogo. Essa checagem
de configuração não testa a autenticação remota.

O módulo [conversation.py](app/agents/conversation.py) reconhece continuações
curtas como “Aceito” após uma pergunta ou “Qual dos dois?”. Ele acrescenta uma
orientação fixa, sem copiar o texto do usuário para as instruções, chamar outro
modelo ou persistir um perfil. A interpretação das demais referências e
preferências depende do histórico enviado e do modelo.

O módulo `app/agents/game_agent.py` lê os arquivos em UTF-8 a cada criação do
agente e passa o texto para `Agent(instructions=...)`. Salvar o Markdown é suficiente
para a próxima requisição; não é necessário reiniciar ao editar somente esse arquivo.
Uma requisição em andamento continua com as instruções já carregadas. Ajustar o
texto muda o comportamento solicitado ao modelo, sem treinar um modelo novo ou
adicionar dados externos. A redação das respostas e a obediência podem variar.
Os arquivos devem acompanhar o backend. Se um arquivo necessário estiver ausente, vazio ou ilegível, o
chat retorna HTTP 503, sem fallback silencioso para regras antigas.

Os testes automatizados cobrem o contrato e as ferramentas sem custo de API.
Avalie também pedidos ambíguos, correções e conversas independentes na interface;
respostas reais usam créditos da OpenAI. O [protocolo de avaliação](evals/README.md)
inclui cenários com histórico fixo, falha de ferramentas e comparações entre títulos.

## Tutoriais do YouTube

A integração opcional pesquisa vídeos e retorna um anexo validado por resposta.
Configuração da chave, limites, contrato e testes estão no
[guia de tutoriais](../docs/youtube-tutorials.md).

Melhorias possíveis incluem avaliação das respostas reais com e sem RAG, fontes
estruturadas na interface, streaming e implantação. O
[corpus generalista](../knowledge/README.md) possui testes locais de recuperação;
o RAG continua desativado por padrão.
