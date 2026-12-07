#!/usr/bin/env bash
# Use only fresh clone and fresh Compose project; never touch primary volumes.
set -euo pipefail
cd "$(dirname "$0")/.."
root="$PWD"; mkdir -p logs
url=$(git remote get-url origin)
work=$(mktemp -d "${TMPDIR:-/tmp}/edp-clone.XXXXXXXX")
project="proyecto-final-cert-clone-$(date +%s)-$$"
export DATA_MODE=fixture POSTGRES_PORT="${CLONE_POSTGRES_PORT:-55434}" KAFKA_PORT="${CLONE_KAFKA_PORT:-19094}" DASHBOARD_PORT="${CLONE_DASHBOARD_PORT:-8503}"
# Use local academic defaults, not inherited private connection variables.
unset POSTGRES_USER POSTGRES_PASSWORD POSTGRES_DB POSTGRES_HOST KAFKA_BOOTSTRAP_SERVERS COMPOSE_FILE COMPOSE_PROFILES COMPOSE_ENV_FILES COMPOSE_PROJECT_NAME
report="$root/logs/clean_clone_${project}.log"
exec > >(tee "$report") 2>&1
printf 'Clone location: %s\nCompose project: %s\n' "$work" "$project"
git clone -- "$url" "$work/repo"
cd "$work/repo"
commit=$(git rev-parse HEAD); printf 'Certified commit: %s\n' "$commit"
[[ ! -e .env && -f uv.lock && -f data/fixtures/manifest.json ]]
compose=(docker compose -p "$project")
trap 'rc=$?; if (( rc != 0 )); then "${compose[@]}" ps -a || true; "${compose[@]}" logs --tail=50 runner dashboard || true; fi; printf "To stop: cd %q && docker compose -p %q stop\n" "$work/repo" "$project"' EXIT
"${compose[@]}" config --quiet
"${compose[@]}" up -d --build
ready=false
for ((i=0;i<90;i++)); do
  if "${compose[@]}" exec -T dashboard python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health',timeout=3).read()" >/dev/null 2>&1; then ready=true; break; fi
  sleep 2
done
[[ "$ready" == true ]]
run() { "${compose[@]}" run --rm --no-deps -T runner python "$@"; }
run scripts/verify_warehouse.py --batch initial --save-fingerprint
"${compose[@]}" exec -T dashboard python scripts/verify_dashboard.py
run scripts/collect_evidence.py --mode fixture
run scripts/verify_rollback.py
run scripts/run.py --batch demo
run scripts/verify_demo.py
run scripts/verify_warehouse.py --batch demo --save-fingerprint
run scripts/run.py --batch demo
run scripts/verify_warehouse.py --batch demo --expect-noop --compare-fingerprint
"${compose[@]}" exec -T dashboard python scripts/verify_dashboard.py
"${compose[@]}" stop
printf 'PASS: clean GitHub clone, reconciliation, rollback/recovery, dashboard and unchanged Gold\n'
printf '%s\n' "$commit" > "$root/logs/certified_commit.txt"
