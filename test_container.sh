#!/usr/bin/env bash
set -euo pipefail

api=$(docker run -d -p 127.0.0.1::8000 uptime-api)
target=""
cleanup() {
    if [[ -n "$target" ]]; then docker rm -f "$target" >/dev/null; fi
    docker rm -f "$api" >/dev/null
}
trap cleanup EXIT

base="http://$(docker port "$api" 8000/tcp)"
expect_status() {
    local path=$1 expected=$2 status
    for _ in {1..30}; do
        status=$(curl --max-time 2 -s -o /dev/null -w '%{http_code}' "$base/$path" || true)
        if [[ "$status" == "$expected" ]]; then
            echo "/$path returned $status"
            return
        fi
        sleep 0.2
    done
    echo "/$path returned $status, expected $expected" >&2
    docker logs "$api" >&2
    return 1
}

test "$(docker exec "$api" id -u)" != 0
expect_status healthz 200
expect_status check 503

target=$(docker run -d --network "container:$api" uptime-api \
    python -m http.server 9000 --bind 127.0.0.1)
expect_status check 200
docker rm -f "$target" >/dev/null
target=""
expect_status check 503
expect_status healthz 200

for _ in {1..30}; do
    if [[ "$(docker inspect -f '{{.State.Health.Status}}' "$api")" == healthy ]]; then
        echo "Checker healthy with target offline"
        exit 0
    fi
    sleep 1
done
docker inspect -f '{{json .State.Health}}' "$api" >&2
exit 1
