#!/usr/bin/env bash
# Throwaway Docker project, synthetic empty database only. No real save or
# secrets are read, no public ports are exposed. Requires Docker Compose v2,
# curl and Python 3. Can be run in Linux or WSL2 with Docker integration.
set -euo pipefail
cd "$(dirname "$0")/.."
project="pfs-alpha12-rehearsal-$(python3 -c 'import secrets; print(secrets.token_hex(6))')"
envfile=$(mktemp)
chmod 600 "$envfile"
dc=(docker compose --project-name "$project" --env-file "$envfile" -f compose.yaml)
cleanup() {
  # Only this unique disposable project and its synthetic volumes.
  "${dc[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
  rm -f "$envfile"
}
trap cleanup EXIT
export PFS_DOMAIN=localhost PFS_ADMIN_USER=rehearsal PFS_ADMIN_HASH=placeholder
export PFS_BIND_ADDRESS=127.0.0.1 PFS_HTTP_PORT=18080 PFS_HTTPS_PORT=18443
export PFS_PUBLIC_LAB=true PFS_AUTO_BACKUPS=true PFS_BACKUP_KEEP=2 PFS_BACKUP_INTERVAL_HOURS=24
export PFS_WEB_MEMORY=3g PFS_WEB_CPUS=2.0 PFS_SUBNET=172.30.92.0/24 PFS_PROXY_IP=172.30.92.10
"${dc[@]}" build web
password=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')
PFS_ADMIN_HASH=$(printf '%s\n' "$password" | "${dc[@]}" run --rm --no-deps -T web --hash-admin-password | tr -d '\r\n')
unset password
"${dc[@]}" up -d
ready() {
  # -k is exclusively for this local, temporary Caddy CA; never production.
  for _ in $(seq 1 90); do
    if curl -fkSs --resolve localhost:18443:127.0.0.1 https://localhost:18443/Fifp >/dev/null 2>&1; then return 0; fi
    sleep 2
  done
  "${dc[@]}" logs --tail 50 >&2
  return 1
}
ready
curl -fkSs --resolve localhost:18443:127.0.0.1 https://localhost:18443/Lab >/dev/null
# Verify automatic scheduler and a second consistent manual snapshot.
for _ in $(seq 1 60); do
  if "${dc[@]}" exec -T web sh -c 'test -n "$(find /data/backups/automatic -name "pfs-auto-*.db" -print -quit 2>/dev/null)"'; then break; fi
  sleep 1
done
"${dc[@]}" exec -T web sh -c 'test -n "$(find /data/backups/automatic -name "pfs-auto-*.db" -print -quit)"'
"${dc[@]}" exec -T web dotnet Web.dll --backup-sqlite /data/football-v2.db /data/backups/rehearsal.db
"${dc[@]}" restart web
ready
"${dc[@]}" exec -T web sh -c 'test -s /data/backups/rehearsal.db && test -s /data/football-v2.db'
"${dc[@]}" ps
docker stats --no-stream $("${dc[@]}" ps -q)
echo "OK: Linux/Docker, HTTPS local, laboratorio, backup automático y persistencia."
