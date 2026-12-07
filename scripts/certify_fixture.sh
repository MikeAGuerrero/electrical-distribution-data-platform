#!/usr/bin/env bash
# Isolated public-mode rehearsal. Never touches the main project's volumes.
set -euo pipefail
cd "$(dirname "$0")/.."
export DATA_MODE=fixture POSTGRES_PORT="${CERT_POSTGRES_PORT:-55433}" KAFKA_PORT="${CERT_KAFKA_PORT:-19093}" DASHBOARD_PORT="${CERT_DASHBOARD_PORT:-8502}"
project="${CERT_PROJECT:-proyecto-final-cert-$(date +%s)}"
[[ "$project" == proyecto-final-cert-* ]] || { echo 'Use a project name starting with proyecto-final-cert-'; exit 1; }
if [[ -n "$(docker ps -aq --filter "label=com.docker.compose.project=$project")" || -n "$(docker volume ls -q --filter "label=com.docker.compose.project=$project")" ]]; then
  echo 'Certification requires a fresh project name; existing volumes will not be erased.'; exit 1
fi
compose=(docker compose -p "$project")
echo "Certification project: $project"
trap 'rc=$?; if (( rc != 0 )); then "${compose[@]}" ps -a; "${compose[@]}" logs --tail=50 runner dashboard; fi' EXIT
"${compose[@]}" up -d --build
ready=false
for ((i=0;i<60;i++)); do
  if "${compose[@]}" exec -T dashboard python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health',timeout=3).read()" >/dev/null 2>&1; then ready=true; break; fi
  sleep 2
done
[[ "$ready" == true ]] || { echo 'Dashboard not healthy'; exit 1; }
run() { "${compose[@]}" run --rm --no-deps -T runner python "$@"; }
run scripts/verify_warehouse.py --batch initial --save-fingerprint
"${compose[@]}" exec -T dashboard python scripts/verify_dashboard.py
run scripts/run.py --batch demo
run scripts/verify_demo.py
run scripts/verify_warehouse.py --batch demo --save-fingerprint
run scripts/run.py --batch demo
run scripts/verify_warehouse.py --batch demo --expect-noop --compare-fingerprint
"${compose[@]}" exec -T dashboard python scripts/verify_dashboard.py
echo "PASS: isolated fixture end-to-end, dashboard, incremental demo and unchanged Gold"
echo "Dashboard: http://localhost:$DASHBOARD_PORT"
echo "To stop (preserve volumes): docker compose -p $project stop"
echo "To delete ONLY this disposable certification environment: docker compose -p $project down -v"
