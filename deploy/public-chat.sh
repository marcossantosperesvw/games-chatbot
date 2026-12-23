#!/usr/bin/env bash
# Publica a versão já empacotada do piloto e preserva os segredos existentes.
set -euo pipefail
set +x
cd "$(dirname "$0")/.."
export AWS_REGION=sa-east-1 AWS_PAGER=""
fn=chatquest-pilot
stack=chatquest-history
zip=dist/chatquest-lambda.zip
unzip -tq "$zip" backend/app/services/session_history.py backend/.data/rag-index.json
umask 077
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
[[ $# == 0 || ( $# == 1 && $1 == --resume ) ]] || { echo "Uso: bash deploy/public-chat.sh [--resume]" >&2; exit 2; }
read_configuration() {
  aws lambda get-function-configuration --function-name "$fn" > "$tmp/current.json"
  python3 - "$tmp/current.json" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1]))
if not cfg['Role'].endswith('/chatquest-pilot-lambda') or not cfg['Environment']['Variables'].get('PILOT_PASSWORD'):
    sys.exit("Verifique a função IAM e a chave de assinatura do piloto.")
print(cfg['RevisionId'])
PY
}
if [[ ${1:-} != --resume ]]; then
  revision=$(read_configuration)
  aws cloudformation deploy --template-file deploy/history.yaml --stack-name "$stack" \
    --capabilities CAPABILITY_NAMED_IAM --no-fail-on-empty-changeset
  aws lambda update-function-code --function-name "$fn" --revision-id "$revision" \
    --zip-file "fileb://$zip" --query FunctionName --output text
fi
table=$(aws cloudformation describe-stacks --stack-name "$stack" \
  --query 'Stacks[0].Outputs[?OutputKey==`TableName`].OutputValue | [0]' --output text)
[[ -n "$table" && "$table" != None ]]
aws lambda wait function-updated-v2 --function-name "$fn"
# A revisão pode mudar enquanto o Lambda aplica o pacote.
revision=$(read_configuration)
python3 - "$tmp" "$table" "$zip" <<'PY'
import base64, hashlib, json, sys
from pathlib import Path
path = Path(sys.argv[1])
cfg = json.loads((path/'current.json').read_text())
digest = base64.b64encode(hashlib.sha256(Path(sys.argv[3]).read_bytes()).digest()).decode()
if cfg.get('CodeSha256') != digest:
    sys.exit("O código do Lambda difere do ZIP local. Configuração preservada.")
env = cfg['Environment']['Variables']
env.update(PUBLIC_CHAT='true', DYNAMODB_TABLE=sys.argv[2],
           RAG_ENABLED='true', RAG_INDEX_PATH='.data/rag-index.json')
(path/'env.json').write_text(json.dumps({'Variables':env}))
PY
aws lambda update-function-configuration --function-name "$fn" --revision-id "$revision" \
  --environment "file://$tmp/env.json" --query FunctionName
aws lambda wait function-updated-v2 --function-name "$fn"
url=$(aws lambda get-function-url-config --function-name "$fn" --query FunctionUrl --output text)
curl -fsS -c "$tmp/cookies" "$url" -o /dev/null
curl -fsS -b "$tmp/cookies" "${url}api/session" | python3 -c '
import json,sys
data=json.load(sys.stdin)
if not data.get("enabled") or data.get("failed") or data.get("session") is not None:
    sys.exit("Falha na validação da sessão anônima.")'
echo "$url"
