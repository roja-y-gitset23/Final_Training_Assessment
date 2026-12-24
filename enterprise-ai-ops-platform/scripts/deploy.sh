#!/usr/bin/env bash
set -euo pipefail
start=$SECONDS
compose="docker compose -f docker-compose.yml -f docker-compose.prod.yml"
git pull --ff-only
$compose up -d --build
$compose exec -T api alembic upgrade head
until curl -sf http://localhost:8000/health; do sleep 2; done
echo " Deployed in $((SECONDS - start)) seconds"