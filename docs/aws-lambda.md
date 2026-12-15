# ChatQuest no AWS Lambda

O piloto `chatquest-pilot` usa Python 3.14, 1.024 MB de memória e timeout de
35 segundos em São Paulo (`sa-east-1`). O [AWS Lambda Web Adapter](https://github.com/awslabs/aws-lambda-web-adapter)
inicia o Uvicorn em `127.0.0.1:8080`. O FastAPI serve a exportação estática do
Next.js e a API na mesma origem. O índice RAG fica desativado neste pacote.

A URL permite invocação pública. O gateway exige senha antes de servir o chat,
o catálogo e os arquivos do frontend. O navegador mantém um cookie assinado
`Secure`, `HttpOnly` e `SameSite=Strict` por até oito horas. A troca de
`PILOT_PASSWORD` invalida os cookies anteriores. O login e o health check
ficam acessíveis sem sessão. Clientes HTTP também podem usar Basic com o
usuário `piloto` e a mesma senha em HTTPS.

**Custos e limites.** Cada chamada à URL pode consumir a franquia do Lambda,
inclusive solicitações sem senha e arquivos estáticos. A primeira requisição
pode ser mais lenta. Cotas de chat, catálogo, YouTube e caches são locais
a cada ambiente de execução. Uma nova instância começa com contadores
próprios. Configure limites e alertas nos provedores antes de ampliar o acesso.
Consulte os [preços do Lambda](https://aws.amazon.com/lambda/pricing/).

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
Abra a URL e informe a senha de `backend/.env.pilot`. Verifique a tela inicial,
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
O script empacota o backend e a política de lojas da revisão `HEAD`, instala
as dependências de produção com hashes e gera o frontend do diretório atual.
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

## Primeiro deploy em outra conta

1. Confira o perfil, a região e a disponibilidade da camada `LambdaAdapterLayerX86:30`.
   Prepare o ambiente e construa o ZIP conforme a seção anterior.
2. Configure `backend/.env` com a chave e o modelo da OpenAI. Para habilitar
   catálogo e tutoriais, configure também o par de credenciais IGDB e a chave
   do YouTube. Crie `backend/.env.pilot` com permissão `600` e uma linha
   `PILOT_PASSWORD=` seguida de uma senha aleatória de pelo menos 24 caracteres
   alfanuméricos ASCII. Mantenha os dois arquivos fora do Git. Restrinja a
   leitura da configuração do Lambda, que contém os segredos.
3. Crie uma função do IAM dedicada ao Lambda. O piloto não precisa de políticas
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
   restringem a invocação pública ao caminho da URL. A aplicação controla o acesso por senha.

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
