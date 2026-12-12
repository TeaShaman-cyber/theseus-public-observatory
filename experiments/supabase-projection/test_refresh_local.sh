#!/usr/bin/env bash
# Requires a locally available PostgreSQL 17 image; no pull, network or exposed port.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
image="${1:?pass local PostgreSQL 17 image ID}"
docker image inspect "$image" >/dev/null
container=$(docker run --pull=never -d --rm --network none --memory 512m --cpus 1 --tmpfs /var/lib/postgresql/data:rw,size=256m -e POSTGRES_HOST_AUTH_METHOD=trust "$image")
trap 'docker stop "$container" >/dev/null 2>&1 || true' EXIT
for i in $(seq 1 40); do
  if docker exec "$container" pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1; then break; fi
  sleep 1
done
{
  printf '%s\n' 'create role anon; create role authenticated; create role service_role;'
  cat schema.sql
  sed '/^create extension http with schema observatory_sync;$/r test_refresh_http_fixture.sql' schedule.sql | sed '/^create extension http with schema observatory_sync;$/d'
  if [[ "${BASELINE_ONLY:-0}" != 1 ]]; then cat refresh_missing_today.sql; fi
  cat test_schedule.sql test_refresh_missing_today.sql
} | docker exec -i "$container" psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres
echo REFRESH_FIXTURE_PASS
