#!/usr/bin/env bash
# No real database, no public ports, no Cloudflare token. Test raw Compose only.
set -euo pipefail
cd "$(dirname "$0")/../.."
project="pfs-coolify-test-$(python3 -c 'import secrets; print(secrets.token_hex(6))')"
export PFS_DATA_VOLUME="$project-data" PFS_DOMAIN=football.example.test
export PFS_SUBNET=172.30.93.0/24 PFS_PROXY_IP=172.30.93.10
export PFS_ADMIN_USER=rehearsal PFS_ADMIN_HASH=placeholder PFS_TUNNEL_TOKEN=not-a-real-token
export PFS_PUBLIC_LAB=false PFS_AUTO_BACKUPS=true PFS_WEB_CPUS=1.5 PFS_WEB_MEMORY=3g
dc=(docker compose -p "$project" -f compose.coolify.yaml)
docker volume create "$PFS_DATA_VOLUME" >/dev/null
cleanup(){
  "${dc[@]}" down --remove-orphans >/dev/null 2>&1 || true
  docker volume rm "$PFS_DATA_VOLUME" >/dev/null 2>&1 || true
}
trap cleanup EXIT
"${dc[@]}" config --quiet
# Coolify builds with a separate build-time.env that excludes runtime secrets.
env -u PFS_ADMIN_HASH -u PFS_TUNNEL_TOKEN -u PFS_DOMAIN "${dc[@]}" config --quiet
env -u PFS_ADMIN_HASH -u PFS_TUNNEL_TOKEN -u PFS_DOMAIN "${dc[@]}" build web
password=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')
PFS_ADMIN_HASH=$(printf '%s\n' "$password" | "${dc[@]}" run --rm --no-deps -T web --hash-admin-password | tr -d '\r\n')
unset password
"${dc[@]}" up -d --no-deps web
ready(){
  for _ in $(seq 1 90); do
    if "${dc[@]}" exec -T web dotnet Web.dll --check-health http://127.0.0.1:8080/healthz >/dev/null 2>&1; then return 0; fi
    sleep 2
  done
  "${dc[@]}" logs --tail 50 >&2
  return 1
}
ready
for _ in $(seq 1 60); do
  if "${dc[@]}" exec -T web sh -c 'test -n "$(find /data/backups/automatic -name "pfs-auto-*.db" -print -quit 2>/dev/null)"'; then break; fi
  sleep 1
done
"${dc[@]}" exec -T web sh -c 'test -s /data/football-v2.db && test -n "$(find /data/backups/automatic -name "pfs-auto-*.db" -print -quit)"'
container=$("${dc[@]}" ps -q web)
test "$(docker inspect --format '{{len .HostConfig.PortBindings}}' "$container")" = 0
test "$(docker inspect --format '{{.HostConfig.NanoCpus}}' "$container")" = 1500000000
"${dc[@]}" stop web
"${dc[@]}" rm -f web
"${dc[@]}" up -d --no-deps web
ready
"${dc[@]}" exec -T web sh -c 'test -s /data/football-v2.db && test -n "$(find /data/backups/automatic -name "pfs-auto-*.db" -print -quit)"'
echo "OK: external persistent volume, no host ports, CPU quota, backup, recreate web."
