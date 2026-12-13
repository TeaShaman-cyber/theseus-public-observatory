#!/usr/bin/env bash
# Offline fixture: existing local PostgreSQL 17 image, no network/ports.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
image="${1:?pass local PostgreSQL 17 image ID}"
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
  cat ../../supabase/migrations/20261128140921_independent_status_probes.sql ../../supabase/migrations/20261128153256_magnetometer_capture_buffer.sql
  cat receipt_coverage.sql noaa_kp_capture.sql noaa_scales_capture.sql
  printf '%s\n' 'create schema cron; create table cron.job_run_details(jobid bigint,runid bigint,status text,start_time timestamptz,end_time timestamptz);'
  if [[ "${BASELINE_ONLY:-0}" != 1 ]]; then cat operational_coverage.sql; fi
  cat test_operational_coverage.sql
} | docker exec -i "$container" psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres
echo OPERATIONAL_COVERAGE_FIXTURE_PASS
