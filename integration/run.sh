#!/usr/bin/env bash
# Run only against new containers. No host ports, named volumes or site credentials.
set -euo pipefail
cd "$(dirname "$0")/.."
net="imaging-worklist-$(date +%s)-$$"
db="$net-db"
cache="$net-cache"
runner="$net-runner"
cleanup() {
  docker rm -fv "$runner" "$cache" "$db" >/dev/null 2>&1 || true
  docker network rm "$net" >/dev/null || true
}
docker network create "$net" >/dev/null
trap cleanup EXIT
password=$(openssl rand -hex 20)
docker run -d --name "$db" --network "$net" --network-alias db \
  -e MARIADB_ROOT_PASSWORD="$password" mariadb:11.8 \
  --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci \
  --skip-character-set-client-handshake --innodb-snapshot-isolation=OFF >/dev/null
docker run -d --name "$cache" --network "$net" --network-alias cache redis:7-alpine >/dev/null
docker pull frappe/erpnext:v16.64.1
for _ in {1..60}; do
  if docker exec "$db" healthcheck.sh --connect --innodb_initialized; then break; fi
  sleep 2
done
docker exec "$db" healthcheck.sh --connect --innodb_initialized
wheel=frappe_imaging_refs-0.2.0-py3-none-any.whl
work=$(mktemp -d)
trap 'cleanup; rm "$work/$wheel" 2>/dev/null || true; rmdir "$work" || true' EXIT
curl -fsSL "https://github.com/kamyarnaderi/frappe-imaging-refs/releases/download/v0.2.0/$wheel" -o "$work/$wheel"
(cd "$work"; echo "80bc1d8332a4b87c17e03d4286fb844873152e5a1d55fc55c8e071a533c66ac1  $wheel" | shasum -a 256 -c -)
docker run -v "$work/$wheel:/opt/synthetic/refs.whl:ro" --name "$runner" --network "$net" --env SITE_PASS="$password" \
  -v "$PWD/imaging_worklist:/opt/synthetic/imaging_worklist:ro" \
  -v "$PWD/integration/site_test.py:/opt/synthetic/site_test.py:ro" \
  --entrypoint bash frappe/erpnext:v16.64.1 -ec '
    cd /home/frappe/frappe-bench
    export PYTHONPATH="/opt/synthetic/refs.whl:/opt/synthetic:${PYTHONPATH:-}"
    ls -1 apps > sites/apps.txt
    bench set-config -g db_host db
    bench set-config -g redis_cache redis://cache:6379/0
    bench set-config -g redis_queue redis://cache:6379/1
    bench set-config -g redis_socketio redis://cache:6379/2
    bench new-site synthetic.localhost --db-root-password "$SITE_PASS" \
      --admin-password "$SITE_PASS" --mariadb-user-host-login-scope="%"
    echo imaging_worklist >> sites/apps.txt
    bench --site synthetic.localhost install-app imaging_worklist
    cd sites
    ../env/bin/python /opt/synthetic/site_test.py
  '
