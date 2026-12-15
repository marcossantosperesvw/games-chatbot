#!/usr/bin/env bash
# Executar na máquina de build ou no CloudShell. Nunca habilitar rastreamento de segredos.
set +x
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_REGION=sa-east-1 AWS_PAGER=""
service=games-chatbot-pilot
image=games-chatbot:pilot
mode=${1:---check}

fail() { echo "$*" >&2; exit 1; }

check_endpoint() {
  local url=${1%/} password=$2
  curl -fsS --retry 10 --retry-connrefused --retry-delay 2 --max-time 10 "$url/api/health" |
    jq -e '.status == "online"' >/dev/null || fail "Health check indisponível."
  [[ $(curl -sS --max-time 10 -o /dev/null -w '%{http_code}' -X POST "$url/api/chat") == 401 ]] ||
    fail "O chat deve exigir autenticação."
  for route in / /privacidade; do
    printf 'user = "piloto:%s"\n' "$password" |
      curl -fsS --max-time 10 --config - "$url$route" |
      grep -i 'ChatQuest' >/dev/null || fail "Falha na página $route."
  done
}

case "$mode" in
  --check|--create|--update) ;;
  *) fail "Uso: bash deploy/pilot.sh [--check|--create|--update]" ;;
esac

for tool in docker curl jq openssl; do command -v "$tool" >/dev/null || fail "Instale $tool."; done
if [[ $mode != --check ]]; then
  command -v lightsailctl >/dev/null || fail "Instale lightsailctl conforme docs/aws-deploy.md."
  aws sts get-caller-identity --query Account --output text
  aws cloudformation validate-template --template-body file://template.yaml >/dev/null
  aws lightsail get-container-service-powers --output json |
    jq -e '.powers[] | select(.name == "micro" and .isActive and .price <= 10)' >/dev/null ||
    fail "Confira a disponibilidade e o preço do Micro."
fi

docker build --platform linux/amd64 -t "$image" .
test_password=$(openssl rand -hex 24)
container=$(docker run --rm -d -p 127.0.0.1::8080 -e PILOT_PASSWORD="$test_password" \
  -e OPENAI_API_KEY=teste-local -e OPENAI_MODEL=validacao-local "$image")
trap 'docker stop "$container" >/dev/null || true' EXIT
check_endpoint "http://$(docker port "$container" 8080/tcp)" "$test_password"
docker stop "$container" >/dev/null
trap - EXIT
echo "Imagem validada."
[[ $mode != --check ]] || exit 0

# Valores lidos no terminal não entram no histórico nem nos argumentos da CLI.
read -rsp 'Senha do piloto (24+ letras e números ASCII): ' password; echo
[[ $password =~ ^[a-zA-Z0-9]{24,}$ ]] || fail "Senha inválida."
read -rsp 'Chave OpenAI: ' key; echo
read -rp 'Modelo OpenAI: ' model
[[ $key =~ [^[:space:]] && $model =~ [^[:space:]] ]] || fail "Configure a OpenAI."
read -rsp 'ID IGDB (Enter para desativar): ' igdb; echo
secret=""
if [[ -n $igdb ]]; then
  read -rsp 'Segredo IGDB: ' secret; echo
  [[ -n $secret ]] || fail "Falta o segredo IGDB."
fi
read -rsp 'Chave YouTube (Enter para desativar): ' youtube; echo

if [[ $mode == --create ]]; then
  aws cloudformation create-stack --stack-name "$service" --template-body file://template.yaml
  aws cloudformation wait stack-create-complete --stack-name "$service"
fi
aws cloudformation describe-stack-resource --stack-name "$service" --logical-resource-id ChatbotService \
  --output json | jq -e '.StackResourceDetail.ResourceType == "AWS::Lightsail::Container"' >/dev/null
get_service() {
  aws lightsail get-container-services --service-name "$service" --output json \
    --query 'containerServices[0].{state:state,url:url,image:currentDeployment.containers.chatbot.image,active:currentDeployment.state,power:power,scale:scale}'
}
get_service | jq -e '(.state == "READY" or .state == "RUNNING") and .power == "micro" and .scale == 1' >/dev/null ||
  fail "Confira o estado e o plano do serviço antes de publicar."
label=chat$(openssl rand -hex 6)
aws lightsail push-container-image --service-name "$service" --label "$label" --image "$image"
reference=$(aws lightsail get-container-images --service-name "$service" --output json |
  jq -er --arg prefix ":$service.$label." '.containerImages[].image | select(startswith($prefix))')
[[ -n $reference && $reference != *$'\n'* ]] || fail "Referência da imagem ambígua."
umask 077
config=$(mktemp)
trap 'rm -f "$config"' EXIT
PILOT_PASSWORD=$password OPENAI_API_KEY=$key OPENAI_MODEL=$model IGDB_CLIENT_ID=$igdb \
  IGDB_CLIENT_SECRET=$secret YOUTUBE_API_KEY=$youtube jq --arg image "$reference" '
  .containers.chatbot.image = $image |
  .containers.chatbot.environment |= with_entries(if .key == "RAG_ENABLED" then . else .value = $ENV[.key] end)
  | .containers.chatbot.environment |= with_entries(select(.value != ""))' deploy/lightsail-deployment.example.json > "$config"
aws lightsail create-container-service-deployment --cli-input-json "file://$config" \
    --query 'containerService.state' --output text
unset key secret youtube
for attempt in {1..60}; do
  status=$(get_service)
  if jq -e --arg image "$reference" '.state == "RUNNING" and .active == "ACTIVE" and .image == $image' \
      <<<"$status" >/dev/null; then
    url=$(jq -er '.url | select(startswith("https://"))' <<<"$status")
    check_endpoint "$url" "$password"
    echo "ChatQuest publicado e validado em $url"
    exit 0
  fi
  sleep 15
done
fail "A nova imagem não ficou ativa em 15 minutos. Confira os logs e a cobrança do serviço."
