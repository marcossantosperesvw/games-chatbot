# ChatQuest no AWS Lambda

O piloto `chatquest-pilot` usa Python 3.14, 1.024 MB de memória e timeout de
35 segundos em São Paulo (`sa-east-1`). O [AWS Lambda Web Adapter](https://github.com/awslabs/aws-lambda-web-adapter)
inicia o Uvicorn em `127.0.0.1:8080`. O FastAPI serve a exportação estática do
Next.js e a API na mesma origem. O pacote inclui um índice RAG lexical (BM25)
gerado a partir de `knowledge/`, sem chamadas à API de embeddings.

A URL permite invocação pública. No modo privado, o gateway exige senha antes de servir o chat,
o catálogo e os arquivos do frontend. O navegador mantém um cookie assinado
`Secure`, `HttpOnly` e `SameSite=Strict` por até oito horas. A troca de
`PILOT_PASSWORD` invalida os cookies anteriores. O login e o health check
ficam acessíveis sem sessão. Clientes HTTP também podem usar Basic com o
usuário `piloto` e a mesma senha em HTTPS.

**Custos e limites.** Cada chamada à URL pode consumir a franquia do Lambda,
inclusive solicitações sem senha e arquivos estáticos. A primeira requisição
pode ser mais lenta. No modo privado, as cotas de chat, catálogo, YouTube e caches são locais
a cada ambiente de execução. Uma nova instância começa com contadores
próprios. Configure limites e alertas nos provedores antes de ampliar o acesso.
Consulte os [preços do Lambda](https://aws.amazon.com/lambda/pricing/).

## Histórico e acesso público

Para uma função `chatquest-pilot` já publicada com o papel `chatquest-pilot-lambda`,
execute na raiz do repositório. O build usa o backend do commit atual. Inclua as alterações
no commit antes de gerar o ZIP. Confira o perfil e a conta de destino.

```bash
export AWS_PROFILE=chatquest AWS_REGION=sa-east-1 AWS_PAGER=""
aws sts get-caller-identity --query Account
bash deploy/build-lambda.sh
bash deploy/public-chat.sh
```

O [script](../deploy/public-chat.sh) cria ou atualiza a [pilha CloudFormation](../deploy/history.yaml)
com uma tabela sob demanda e permite apenas Query, PutItem e UpdateItem nessa tabela.
Ele atualiza o código, configura `DYNAMODB_TABLE`, ativa `PUBLIC_CHAT` e `RAG_ENABLED`
e testa a página inicial e a leitura de uma sessão vazia. As demais variáveis da
função são preservadas. O runtime Python do Lambda fornece boto3.
A chave `PILOT_PASSWORD` continua secreta e assina os cookies. O visitante não precisa digitá-la.

O cookie anônimo é aleatório, assinado, Secure, HttpOnly e SameSite=Lax. Cada sessão tem
sua própria partição `session_id`. A chave `turn_id` ordena as mensagens concluídas.
O TTL em `expires_at` acompanha o fim da sessão de oito horas. A aplicação ignora
itens expirados antes da [remoção assíncrona pelo DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html).
A restauração pagina a consulta e recusa históricos maiores que 4 MB. Falhas de gravação
geram um aviso na interface sem reenviar a mensagem ao modelo.

As cotas por sessão são 30 pedidos de chat e 60 consultas ao catálogo. Contadores
condicionais limitam o conjunto das instâncias a 200 e 300 pedidos por dia UTC por padrão.
Tentativas admitidas podem consumir cota mesmo quando o provedor falha. Se a reserva
falhar, a chamada externa é bloqueada. Limites por minuto e concorrência continuam locais.
Trocar cookies não reinicia as cotas globais. Esses limites não cobrem todos os custos
de tráfego, leituras, arquivos estáticos ou invocações. Configure alertas de orçamento.

Teste uma conversa, feche a aba e volte no mesmo navegador. Uma janela anônima separada
deve começar vazia. Para voltar ao modo privado, altere apenas `PUBLIC_CHAT` para `false`
na configuração do Lambda. Os cookies públicos deixam de valer. A tabela é preservada
ao remover a pilha e pode continuar gerando custos.

## Acessar uma função já publicada

Na raiz do projeto, use AWS CLI v2 com o perfil da conta de destino. Todos os
exemplos usam Bash. Confira a conta antes de fazer alterações.

```bash
export AWS_PROFILE=chatquest AWS_REGION=sa-east-1 AWS_PAGER=""
aws sts get-caller-identity --query Account
url=$(aws lambda get-function-url-config --function-name chatquest-pilot --query FunctionUrl --output text)
echo "$url"
curl -fsS "${url}api/health"
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "${url}api/chat"
```

O primeiro teste deve retornar `"status":"online"` e o segundo, HTTP 401.
Abra a URL. Apenas o modo privado pede a senha de `backend/.env.pilot`. Verifique a tela inicial,
a página de privacidade e uma pergunta sobre jogos. Essa última operação usa
créditos da OpenAI. Para conferir a IGDB, abra `/api/games?query=Portal&limit=1`
na mesma sessão.

## Renovar a chave da OpenAI

Atualize `OPENAI_API_KEY` e, se necessário, `OPENAI_MODEL` em `backend/.env`.
Use um modelo com acesso à API Responses no projeto da chave. Se o SDK retornar
`401 expired_secret_key`, substitua a chave expirada no projeto OpenAI.

```bash
backend/.venv/bin/python deploy/update-openai.py
```

O utilitário consulta o modelo antes da atualização, preserva as demais
variáveis e verifica a revisão da função. Uma falha de autenticação ou de
acesso ao modelo interrompe o processo antes de alterar o Lambda. Confira
uma resposta real após a troca.

## Construir e atualizar o código

Use Linux, Node.js 24, npm, Python 3.14, uv, zip e unzip. Execute
`uv sync --directory backend --locked` para preparar o ambiente local.
O script empacota o backend e a política de lojas da revisão `HEAD`, gera o
índice RAG da base documental dessa mesma revisão, instala as dependências de
produção com hashes e gera o frontend do diretório atual.
Use uma árvore limpa. Guarde o ZIP da versão anterior antes de gerar o novo.

```bash
bash deploy/build-lambda.sh
aws lambda update-function-code --function-name chatquest-pilot \
  --zip-file fileb://dist/chatquest-lambda.zip --query CodeSha256
aws lambda wait function-updated-v2 --function-name chatquest-pilot
openssl dgst -sha256 -binary dist/chatquest-lambda.zip | openssl base64
```

Compare os hashes e repita os testes de acesso. Para reverter o código,
publique o ZIP anterior com o mesmo comando. Essa atualização conserva a
configuração da função.

Para uma instalação pública que ainda esteja com o RAG desativado, execute
`bash deploy/public-chat.sh --resume` após atualizar o código. O script verifica
o ZIP em execução e ativa a leitura do índice empacotado. Para testar a base
documental, abra o chat e pergunte como resolver um conflito de saves no Steam
Cloud, pedindo uma fonte da base.

## Primeiro deploy em outra conta

1. Confira o perfil, a região e a disponibilidade da camada `LambdaAdapterLayerX86:30`.
   Prepare o ambiente e construa o ZIP conforme a seção anterior.
2. Configure `backend/.env` com a chave e o modelo da OpenAI. Para habilitar
   catálogo e tutoriais, configure também o par de credenciais IGDB e a chave
   do YouTube. Crie `backend/.env.pilot` com permissão `600` e uma linha
   `PILOT_PASSWORD=` seguida de uma senha aleatória de pelo menos 24 caracteres
   alfanuméricos ASCII. Mantenha os dois arquivos fora do Git. Restrinja a
   leitura da configuração do Lambda, que contém os segredos.
3. Crie uma função do IAM dedicada ao Lambda. O piloto privado sem banco não precisa de políticas
   de acesso a outros recursos da conta. Sem permissão de escrita no CloudWatch
   Logs, acompanhe as métricas do Lambda e os testes HTTP. Aguarde a propagação
   da função do IAM antes de criar o Lambda.

```bash
aws iam create-role --role-name chatquest-pilot-lambda \
  --assume-role-policy-document file://deploy/lambda-trust.json
bash deploy/create-lambda.sh
```

4. Após conferir a configuração, crie a URL HTTPS. As duas
   [permissões de invocação da URL](https://docs.aws.amazon.com/lambda/latest/dg/urls-auth.html)
   restringem a invocação pública ao caminho da URL. O gateway controla as sessões.

```bash
aws lambda create-function-url-config --function-name chatquest-pilot --auth-type NONE
aws lambda add-permission --function-name chatquest-pilot --statement-id ChatQuestUrl \
  --action lambda:InvokeFunctionUrl --principal '*' --function-url-auth-type NONE
aws lambda add-permission --function-name chatquest-pilot --statement-id ChatQuestViaUrl \
  --action lambda:InvokeFunction --principal '*' --invoked-via-function-url
```

Para encerrar o acesso, remova a URL e as duas permissões no console do
Lambda. Para desativar o piloto em definitivo, remova a função e a função do IAM
dedicada após conferir a conta e preservar os artefatos necessários.
