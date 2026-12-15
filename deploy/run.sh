#!/bin/sh
set -eu
cd "$LAMBDA_TASK_ROOT/backend"
export PYTHONPATH="$LAMBDA_TASK_ROOT/packages:$LAMBDA_TASK_ROOT/backend"
exec /var/lang/bin/python3.14 -m uvicorn app.deployment:create_pilot_app --factory \
  --host 127.0.0.1 --port 8080 --workers 1 --no-proxy-headers --no-access-log
