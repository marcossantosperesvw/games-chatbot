#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p dist
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
(
  cd frontend
  npm ci --loglevel=error
  STATIC_EXPORT=1 NEXT_PUBLIC_API_URL= NEXT_TELEMETRY_DISABLED=1 npm run build
)
uv export --directory backend --locked --no-dev --no-emit-project --no-header \
  --output-file "$stage/requirements.txt" >/dev/null
uv pip install --target "$stage/packages" --python-version 3.14 \
  --python-platform x86_64-manylinux_2_34 --only-binary :all: --require-hashes \
  --requirements "$stage/requirements.txt"
git archive HEAD backend/app shared/trusted-stores.json | tar -xf - -C "$stage"
install -m 755 deploy/run.sh "$stage/run.sh"
mkdir "$stage/frontend"
cp -R frontend/out "$stage/frontend/"
target=$PWD/dist/chatquest-lambda.zip
(
  cd "$stage"
  zip -qr chatquest.zip run.sh packages backend frontend shared -x '*/__pycache__/*' '*.pyc' '*/.env*'
  mv chatquest.zip "$target"
)
unzip -tq "$target"
sha256sum "$target"
