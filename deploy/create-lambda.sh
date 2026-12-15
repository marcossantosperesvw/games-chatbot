#!/usr/bin/env bash
set +x
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_REGION=sa-east-1 AWS_PAGER=""
account=$(aws sts get-caller-identity --query Account --output text)
umask 077
config=$(mktemp)
trap 'rm -f "$config"' EXIT
backend/.venv/bin/python deploy/lambda-config.py > "$config"
aws lambda create-function --function-name chatquest-pilot \
    --runtime python3.14 --architectures x86_64 --handler run.sh \
    --role "arn:aws:iam::$account:role/chatquest-pilot-lambda" \
    --layers "arn:aws:lambda:$AWS_REGION:753240598075:layer:LambdaAdapterLayerX86:30" \
    --zip-file fileb://dist/chatquest-lambda.zip --memory-size 1024 --timeout 35 \
    --cli-input-json "file://$config" --query '[FunctionName,State,CodeSha256]'
aws lambda wait function-active-v2 --function-name chatquest-pilot
