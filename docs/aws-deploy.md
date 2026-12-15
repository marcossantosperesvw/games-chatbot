# Publicar o ChatQuest no Lightsail

Este guia descreve a opção com contêiner. Confira se a conta tem cota para criar serviços de contêineres na região. Para o piloto com função HTTPS, consulte o [guia do Lambda](aws-lambda.md).

O piloto usa um único serviço de contêineres do Amazon Lightsail em São Paulo (`sa-east-1`). O FastAPI serve a API e as páginas estáticas exportadas pelo Next.js. O navegador envia mensagens para `/api/chat` no mesmo domínio HTTPS. O Lightsail fornece o endereço e o certificado. [Endpoint público do Lightsail](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-container-services.html).

O gateway do piloto gera uma chave interna aleatória por processo. Ele autentica o navegador antes de injetar a chave na requisição e ativa as proteções de produção do FastAPI. Mantenha `API_GATEWAY_KEY` fora da configuração deste piloto. O build estático usa `STATIC_EXPORT=1` e `NEXT_PUBLIC_API_URL=""`.

## Quanto custa

| Item | Preço em USD |
| --- | ---: |
| Lightsail Micro, 1 nó, 1 GB de RAM e 0,25 vCPU compartilhada | Até US$ 10/mês pelo nó |
| Domínio padrão, HTTPS e 500 GB/mês de tráfego somando entrada e saída | Incluídos |
| Saída excedente em São Paulo | US$ 0,15/GB |
| CloudShell e CloudFormation com o recurso AWS deste template | US$ 0 adicionais pelo uso dos serviços |
| OpenAI, exemplo de 1.000 mensagens por mês | US$ 1,75 |
| **Total do exemplo dentro da franquia** | **US$ 11,75/mês** |

Os valores consideram um mês inteiro, antes de impostos, câmbio e créditos. O nó é cobrado por hora até o valor mensal. Desativar o serviço mantém a cobrança. [Preços do Lightsail](https://aws.amazon.com/lightsail/pricing/), [transferência](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-faq-data-transfer-allowance.html), [CloudShell](https://aws.amazon.com/cloudshell/pricing/) e [CloudFormation](https://aws.amazon.com/cloudformation/pricing/).

A OpenAI cobra separadamente. O exemplo usa `gpt-5-mini`, com US$ 0,25 por milhão de tokens de entrada e US$ 2 por milhão de saída. Estimei 3.000 de entrada e 500 de saída por mensagem, somando classificação, histórico, agente e ferramentas. Com 6.000 mensagens no mês, a mesma média daria US$ 10,50 de IA e **US$ 20,50 no total**. O consumo real depende do modelo e do uso. [Tarifa do modelo de exemplo](https://developers.openai.com/api/docs/models/gpt-5-mini).

O piloto usa uma senha compartilhada e um processo. O contador de 200 requisições por dia UTC reinicia com o processo. Vários usuários podem compartilhar o limite de seis mensagens por minuto porque a API vê o IP do proxy do Lightsail e ignora cabeçalhos de IP encaminhados. Esses limites ajudam a reduzir uso excessivo, mas o gasto pode ultrapassar a estimativa. As conversas ficam na sessão do navegador. RAG e YouTube começam desativados.

## 1. Preparar a conta e o acesso

1. Entre no [Console da AWS](https://console.aws.amazon.com/) ou crie uma conta e conclua a verificação de identidade e pagamento. Confira a conta selecionada no menu superior. Se a conta for nova, confirme que o plano permite usar o Lightsail e revise qualquer solicitação de mudança de plano.
2. Proteja o usuário raiz com MFA em **Credenciais de segurança → Atribuir dispositivo MFA**. Para o deploy, use uma identidade de trabalho autorizada a abrir o CloudShell, validar e criar a stack no CloudFormation, administrar este serviço Lightsail e enviar imagens. Se a conta for de uma organização, peça esse acesso ao administrador. [MFA da conta](https://docs.aws.amazon.com/IAM/latest/UserGuide/enable-virt-mfa-for-root.html).
3. No seletor de região, escolha **América do Sul (São Paulo)**. Abra o [Lightsail](https://lightsail.aws.amazon.com/) e confira **Containers**. A etapa 4 criará o serviço pelo template. Criá-lo manualmente aqui causaria conflito de nome.
4. Separe uma chave de um projeto OpenAI com faturamento ativo e o ID de um modelo disponível com suporte à API Responses. Para o catálogo, separe o ID e o segredo da aplicação Twitch descrita no [guia IGDB](igdb-catalog.md). Guarde esses valores no seu gerenciador de senhas até a etapa 5.

## 2. Configurar um alerta de gastos opcional

Após aprovar o plano, abra [Billing and Cost Management](https://console.aws.amazon.com/costmanagement/) e escolha **Budgets → Create budget → Use a template (simplified) → Monthly cost budget**. Se a conta for dedicada ao piloto, sugiro **US$ 12** e seu e-mail. Revise e clique em **Create budget**. Esse modelo monitora a conta AWS inteira e envia alertas. O serviço continua em execução ao atingir o valor. Acompanhe a OpenAI separadamente. [Modelos do AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budget-templates.html).

## 3. Testar o pacote no navegador antes de contratar o nó

Abra o **CloudShell** pelo ícone de terminal no topo do Console em São Paulo. Use o ambiente padrão. Ele já tem a sessão da conta, a AWS CLI e o Docker. Em **Actions → Upload file**, envie o arquivo `dist/games-chatbot-pilot.tar.gz` fornecido com esta preparação. [Upload no CloudShell](https://docs.aws.amazon.com/cloudshell/latest/userguide/getting-started.html) e [Docker no CloudShell](https://docs.aws.amazon.com/cloudshell/latest/userguide/working-with-aws-cloudshell.html).

Execute os blocos no mesmo terminal Bash. Se algum comando falhar, corrija o erro antes de avançar. Confira se a conta é a esperada e se o preço do Micro bate com o plano.

```bash
export AWS_REGION=sa-east-1
export AWS_PAGER=""
aws sts get-caller-identity
aws lightsail get-container-service-powers --query 'powers[].[name,ramSizeInGb,price,isActive]' --output table
mkdir -p games-chatbot-pilot
tar -xzf games-chatbot-pilot.tar.gz -C games-chatbot-pilot
cd games-chatbot-pilot
aws cloudformation validate-template --template-body file://template.yaml
```

Prepare o plugin de envio de imagens e compile o contêiner. O comando abaixo usa o CloudShell padrão Linux x86-64. Confira que `uname -m` retorna `x86_64`. [Instalação do lightsailctl](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-install-software.html).

```bash
uname -m
mkdir -p "$HOME/bin"
curl -fsSL https://s3.us-west-2.amazonaws.com/lightsailctl/latest/linux-amd64/lightsailctl -o "$HOME/bin/lightsailctl"
chmod 700 "$HOME/bin/lightsailctl"
export PATH="$HOME/bin:$PATH"
```

Para automatizar as etapas restantes, execute **apenas uma** das opções na raiz do pacote.

| Comando | Resultado |
| --- | --- |
| `bash deploy/pilot.sh --check` | Compila a imagem, testa a saúde e a autenticação no Docker local e encerra o contêiner. |
| `bash deploy/pilot.sh --create` | Faz os testes, pede as variáveis da etapa 5 e cria o serviço pago. Envia a imagem e valida a nova versão em HTTPS. |
| `bash deploy/pilot.sh --update` | Publica no serviço existente e substitui as variáveis com os valores informados. Campos opcionais vazios desativam a integração correspondente. |

O script usa Bash, Docker, OpenSSL, curl e jq. A publicação também usa AWS CLI e lightsailctl. Confira a conta antes de executar. A cobrança do nó continua mesmo se a publicação falhar após criar a stack. Veja a etapa 6 para encerrar o serviço.

### Alternativa manual

Para fazer a operação pelo Console, siga as etapas abaixo em vez de executar o script de publicação.

```bash
docker build --platform linux/amd64 -t games-chatbot:pilot .
```

Teste a imagem com dados fictícios. Espere o backend iniciar. Os três resultados esperados são `online`, `401` e `200`.

```bash
TEST_PASSWORD=$(openssl rand -hex 24)
docker run --rm -d --name chat-teste -p 127.0.0.1:8080:8080 \
  -e PILOT_PASSWORD="$TEST_PASSWORD" \
  -e OPENAI_API_KEY=local-sem-credencial -e OPENAI_MODEL=validacao-local \
  games-chatbot:pilot
curl -fsS --retry 8 --retry-connrefused --retry-delay 2 http://127.0.0.1:8080/api/health
curl -sS -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8080/api/chat
curl -sS -o /dev/null -w '%{http_code}\n' -u "piloto:$TEST_PASSWORD" http://127.0.0.1:8080/privacidade
docker stop chat-teste
```

## 4. Criar o serviço e enviar a imagem após aprovação

**A contratação do nó começa nesta etapa.** O comando `create-stack` solicita a criação de um serviço Micro com um nó. Execute-o somente no primeiro deploy. Aguarde o comando `wait` concluir com sucesso.

```bash
aws cloudformation create-stack --stack-name games-chatbot-pilot --template-body file://template.yaml
aws cloudformation wait stack-create-complete --stack-name games-chatbot-pilot
```

Envie a imagem privada para o serviço. Anote a referência exibida ao final, parecida com `:games-chatbot-pilot.chatbot.1`. O número muda a cada publicação.

```bash
aws lightsail push-container-image --service-name games-chatbot-pilot \
  --label chatbot --image games-chatbot:pilot
```

## 5. Configurar e publicar no Lightsail

1. Abra o [Lightsail](https://lightsail.aws.amazon.com/) e escolha **Containers → games-chatbot-pilot → Deployments → Create a deployment**. Nas próximas versões use **Modify your deployment**.
2. Dê ao contêiner o nome `chatbot`. Em **Choose stored image**, escolha a referência que acabou de enviar. Deixe o comando de inicialização vazio para usar o da imagem.
3. Em **Environment variables**, preencha as variáveis da tabela. Quem pode consultar o deployment pode ler esses valores. Restrinja esse acesso, inclusive ao histórico. Insira os segredos diretamente no Console e mantenha-os fora do Git e das mensagens.

| Variável | Valor |
| --- | --- |
| `PILOT_PASSWORD` | Senha aleatória exclusiva com pelo menos 24 letras e números ASCII, gerada no gerenciador de senhas |
| `OPENAI_API_KEY` | Chave do projeto OpenAI |
| `OPENAI_MODEL` | ID exato do modelo habilitado no projeto |
| `IGDB_CLIENT_ID` e `IGDB_CLIENT_SECRET` | Adicione as duas para ativar o catálogo |
| `YOUTUBE_API_KEY` | Opcional para tutoriais |
| `RAG_ENABLED` | `false` |

4. Abra a porta **8080** com protocolo **HTTP**. Em **Public endpoint**, selecione **chatbot** e a porta **8080**. O Lightsail entrega HTTPS ao navegador.
5. Configure **Health check path** como `/api/health`, código `200`, intervalo de 15 segundos, timeout de 5 segundos e limiares de 2 sucessos e 3 falhas. Compare com o [exemplo de configuração](../deploy/lightsail-deployment.example.json).
6. Clique em **Save and deploy**. Aguarde o serviço indicar **Running** e a versão enviada indicar **Active**. Em caso de falha, confira os logs da versão e as variáveis obrigatórias. [Guia de publicação do Lightsail](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-container-services-deployments.html).

## 6. Conferir, atualizar e encerrar

- Abra o domínio HTTPS seguido de `/api/health`. A resposta deve conter `"status":"online"`. Essa é a única rota pública.
- Abra a raiz do domínio em uma janela privada. Preencha a senha no formulário. Para clientes HTTP com Basic, use o usuário `piloto` e a mesma senha. Confira o chat e a página de privacidade. Uma mensagem de teste verifica a integração real e pode gerar cobrança da OpenAI.
- Para atualizar, reconstrua a imagem com o código atualizado, repita o envio e escolha a nova versão na etapa 5. Para reverter, reutilize a imagem validada anterior com as credenciais vigentes.
- Para encerrar a cobrança do nó, abra **CloudFormation → Stacks → games-chatbot-pilot** em São Paulo. Após confirmar que deseja remover também as imagens e o endereço, escolha **Delete** e acompanhe até `DELETE_COMPLETE`. [Cobrança e exclusão no Lightsail](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-faq-containers.html).

## Recriar o pacote localmente

Na raiz do repositório, após versionar as mudanças, execute os comandos abaixo. O pacote contém os arquivos de build e configuração. Confira o conteúdo antes do upload.

```bash
mkdir -p dist
git archive --format=tar.gz -o dist/games-chatbot-pilot.tar.gz HEAD \
  Dockerfile .dockerignore template.yaml deploy/pilot.sh deploy/lightsail-deployment.example.json \
  backend/.python-version backend/pyproject.toml backend/uv.lock backend/app \
  shared/trusted-stores.json frontend/package.json frontend/package-lock.json \
  frontend/next.config.ts frontend/tsconfig.json frontend/scripts frontend/src \
  frontend/public frontend/vendor
tar -tzf dist/games-chatbot-pilot.tar.gz
```
