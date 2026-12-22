#!/usr/bin/env bash
# Sprint 12A journey on local containers: PostgreSQL state, container recreation, backup, database outage.
# No Azure access. Needs docker, curl and jq. Uses port 3911.
set -euo pipefail
cd "$(dirname "$0")/.."
docker build -q -f Dockerfile.api -t cortex-12a-api . >/dev/null
docker build -q -f apps/web/Dockerfile --build-arg API_INTERNAL_URL=http://cortex-api-smoke -t cortex-12a-web apps/web >/dev/null
TMP=$(mktemp -d)
N=cortex-12a-smoke; docker network create $N >/dev/null
cleanup(){ rm -rf "$TMP"; docker rm -f $N-api $N-web $N-pg >/dev/null 2>&1 || true; docker volume rm $N-files >/dev/null 2>&1 || true; docker network rm $N >/dev/null 2>&1 || true; }
trap cleanup EXIT
docker volume create $N-files >/dev/null
docker run -d --name $N-pg --network $N -e POSTGRES_PASSWORD=offline -e POSTGRES_DB=cortex postgres:16-alpine sh -c '
  apk add --no-cache openssl >/dev/null 2>&1; openssl req -new -x509 -days 2 -nodes -subj /CN=pg -out /tmp/s.crt -keyout /tmp/s.key 2>/dev/null
  chown postgres /tmp/s.*; chmod 600 /tmp/s.key; exec docker-entrypoint.sh postgres -c ssl=on -c ssl_cert_file=/tmp/s.crt -c ssl_key_file=/tmp/s.key' >/dev/null
api(){ docker run -d --name $N-api --network $N --network-alias cortex-api-smoke --sysctl net.ipv4.ip_unprivileged_port_start=0 \
  -v $N-files:/opt/cortex/data/dataset-files -e CORTEX_REQUIRE_DURABLE_STATE=1 \
  -e "CORTEX_DATABASE_URL=postgresql://postgres:offline@$N-pg/cortex?sslmode=require" cortex-12a-api python -m uvicorn app.main:app --host 0.0.0.0 --port 80 >/dev/null; }
until docker exec $N-pg psql -h 127.0.0.1 -U postgres cortex -c 'select 1' >/dev/null 2>&1; do sleep 1; done
api
echo "== image refuses unsafe settings"
if docker run --rm -e CORTEX_AGENT_HARNESS=1 cortex-12a-api >$TMP/refused.log 2>&1; then exit 1; fi; grep -c startup_failed $TMP/refused.log
if docker run --rm cortex-12a-web >/dev/null 2>&1; then exit 1; fi; echo refused
docker run -d --name $N-web --network $N -p 127.0.0.1:3911:3000 -e CORTEX_WEB_ALLOWED_PRINCIPAL_ID=test-owner -e CORTEX_WEB_PUBLIC_ORIGIN=https://demo.invalid cortex-12a-web >/dev/null
H=http://127.0.0.1:3911; o(){ curl -sS -H "X-MS-CLIENT-PRINCIPAL-ID: test-owner" -H "X-MS-CLIENT-PRINCIPAL-IDP: github" -H "Origin: https://demo.invalid" "$@"; }
wait_api(){ for i in $(seq 60); do o -f $H/cortex/api/v1/health >/dev/null 2>&1 && return; sleep 1; done; docker logs $N-api | tail -5; return 1; }
code(){ curl -s -o /dev/null -w '%{http_code}' "$@"; }
wait_api
echo "== anonymous $(code $H/), wrong owner $(code -H 'X-MS-CLIENT-PRINCIPAL-ID: other' $H/), foreign origin write $(code -X POST -H 'X-MS-CLIENT-PRINCIPAL-ID: test-owner' -H 'Origin: https://other.invalid' $H/cortex/api/v1/health)"
echo "== readiness"; o $H/cortex/api/v1/health/ready | jq -c '{status,database,storage,degraded}'
W=$(o -f $H/cortex/api/v1/workspaces/slug/horizon-hospitality | jq -er .id); B=$H/cortex/api/v1/workspaces/$W
C=$(o -f -X POST -H 'Content-Type: application/json' -d '{"title":"Survives recreation"}' $B/agent/conversations | jq -er .id)
printf 'id,name\n1,alpha\n' > $TMP/rows.csv
D=$(o -f -F "file=@$TMP/rows.csv;type=text/csv" -F 'name=Survives' -F data_policy_acknowledged=true $B/datasets/import | jq -er .id)
docker rm -f $N-api >/dev/null; api; wait_api
echo "== after container recreation: $(o -f $B/agent/conversations/$C | jq -r .title), rows $(o -f -X POST -H 'Content-Type: application/json' -d '{}' $B/datasets/$D/preview | jq -c .rows)"
docker exec $N-api python -m app.backup create /tmp/state.tgz | jq -c '{ok,rows,files}'
docker exec $N-api python -m app.backup verify /tmp/state.tgz | jq -c '{ok}'
echo "== database stopped"; docker stop -t 2 $N-pg >/dev/null
echo "liveness $(o -o /dev/null -w '%{http_code}' $H/cortex/api/v1/health) ready $(o -o /dev/null -w '%{http_code}' $H/cortex/api/v1/health/ready) data $(o $B/datasets)"
docker start $N-pg >/dev/null; for i in $(seq 30); do [ "$(o -o /dev/null -w '%{http_code}' $B/datasets)" = 200 ] && break; sleep 1; done
echo "recovered $(o -o /dev/null -w '%{http_code}' $B/datasets)"
docker logs $N-api 2>&1 | grep -c '"event": "request"'; docker logs $N-api 2>&1 | grep -ci 'offline@' || true
