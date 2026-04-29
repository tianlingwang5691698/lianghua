#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_PORT="${API_PORT:-18082}"
WEB_PORT="${WEB_PORT:-13001}"
API_URL="http://127.0.0.1:${API_PORT}"
WEB_URL="http://localhost:${WEB_PORT}/trading"
LOG_DIR="${ROOT_DIR}/.codex/logs"
API_LOG="${LOG_DIR}/trading-api-${API_PORT}.log"
WEB_LOG="${LOG_DIR}/trading-web-${WEB_PORT}.log"
PID_DIR="${ROOT_DIR}/.codex/pids"
API_PID_FILE="${PID_DIR}/trading-api-${API_PORT}.pid"
WEB_PID_FILE="${PID_DIR}/trading-web-${WEB_PORT}.pid"

mkdir -p "${LOG_DIR}" "${PID_DIR}"

pid_on_port() {
  lsof -tiTCP:"$1" -sTCP:LISTEN 2>/dev/null || true
}

stop_port() {
  local port="$1"
  local pids
  pids="$(pid_on_port "${port}")"
  if [[ -n "${pids}" ]]; then
    echo "stop port ${port}: ${pids}"
    kill ${pids} 2>/dev/null || true
  fi
}

wait_url() {
  local url="$1"
  local name="$2"
  for _ in $(seq 1 40); do
    if curl -fsS "${url}" >/dev/null 2>&1; then
      echo "${name} ready: ${url}"
      return 0
    fi
    sleep 0.5
  done
  echo "${name} not ready: ${url}" >&2
  return 1
}

start_api() {
  stop_port "${API_PORT}"
  ROOT_DIR="${ROOT_DIR}" \
  API_PORT="${API_PORT}" \
  MARKET_DATA_PROVIDER="${MARKET_DATA_PROVIDER:-akshare}" \
  AKSHARE_ENABLED="${AKSHARE_ENABLED:-true}" \
  DATABASE_URL="${DATABASE_URL:-sqlite:///${ROOT_DIR}/local-dev-18082.db}" \
  nohup bash -lc '
    cd "${ROOT_DIR}"
    export PYTHONPATH=apps/api
    exec python3 -m uvicorn app.main:app --host 127.0.0.1 --port "${API_PORT}" --reload --reload-dir apps/api --reload-dir packages
  ' >"${API_LOG}" 2>&1 &
  echo $! >"${API_PID_FILE}"
  wait_url "${API_URL}/health" "api"
}

start_web() {
  stop_port "${WEB_PORT}"
  rm -rf "${ROOT_DIR}/apps/web/.next"
  ROOT_DIR="${ROOT_DIR}" \
  API_URL="${API_URL}" \
  WEB_PORT="${WEB_PORT}" \
  nohup bash -lc '
    cd "${ROOT_DIR}/apps/web"
    export API_BASE_URL="${API_URL}"
    export NEXT_PUBLIC_API_BASE_URL="${API_URL}"
    exec npx next dev --port "${WEB_PORT}"
  ' >"${WEB_LOG}" 2>&1 &
  echo $! >"${WEB_PID_FILE}"
  wait_url "${WEB_URL}" "web"
}

start_all() {
  start_api
  start_web
  echo "panel: ${WEB_URL}"
  echo "api:   ${API_URL}"
  echo "logs:  ${LOG_DIR}"
}

stop_all() {
  stop_port "${WEB_PORT}"
  stop_port "${API_PORT}"
  rm -f "${API_PID_FILE}" "${WEB_PID_FILE}"
}

status_all() {
  echo "panel: ${WEB_URL}"
  echo "api:   ${API_URL}"
  echo "api_pids=$(pid_on_port "${API_PORT}" | tr '\n' ' ')"
  echo "web_pids=$(pid_on_port "${WEB_PORT}" | tr '\n' ' ')"
}

case "${1:-start}" in
  start) start_all ;;
  stop) stop_all ;;
  restart) stop_all; start_all ;;
  status) status_all ;;
  *) echo "usage: $0 {start|stop|restart|status}" >&2; exit 2 ;;
esac
