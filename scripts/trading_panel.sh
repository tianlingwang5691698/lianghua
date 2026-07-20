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
LAUNCHD_DIR="${ROOT_DIR}/.codex/launchd"
API_PID_FILE="${PID_DIR}/trading-api-${API_PORT}.pid"
WEB_PID_FILE="${PID_DIR}/trading-web-${WEB_PORT}.pid"
API_LABEL="com.codex.quant.trading-api-${API_PORT}"
WEB_LABEL="com.codex.quant.trading-web-${WEB_PORT}"
API_PLIST="${LAUNCHD_DIR}/${API_LABEL}.plist"
WEB_PLIST="${LAUNCHD_DIR}/${WEB_LABEL}.plist"
USE_LAUNCHCTL="${USE_LAUNCHCTL:-auto}"
PYTHON_BIN="${PYTHON_BIN:-${ROOT_DIR}/.venv/bin/python}"
NODE_BIN="${NODE_BIN:-$(command -v node)}"
DATABASE_URL_VALUE="${DATABASE_URL:-sqlite:///${ROOT_DIR}/local-dev-18082.db}"
SERVERCHAN_KEYCHAIN_SERVICE="${SERVERCHAN_KEYCHAIN_SERVICE:-com.codex.quant.serverchan}"
TRADE_VOICE_TTS_COMMAND_VALUE="${TRADE_VOICE_TTS_COMMAND:-$(cd "${ROOT_DIR}/../../../.." && pwd)/开源/mlx-audio/.venv/bin/mlx_audio.tts.generate}"

if [[ ! -x "${PYTHON_BIN}" ]]; then
  PYTHON_BIN="$(command -v python3)"
fi

mkdir -p "${LOG_DIR}" "${PID_DIR}" "${LAUNCHD_DIR}"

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

use_launchctl() {
  [[ "${USE_LAUNCHCTL}" == "1" ]] && command -v launchctl >/dev/null 2>&1 && return 0
  [[ "${USE_LAUNCHCTL}" == "auto" && "$(uname -s)" == "Darwin" ]] && command -v launchctl >/dev/null 2>&1
}

launchctl_domain() {
  echo "gui/$(id -u)"
}

bootout_plist() {
  local plist="$1"
  if [[ -f "${plist}" ]]; then
    launchctl bootout "$(launchctl_domain)" "${plist}" >/dev/null 2>&1 || true
  fi
}

write_plist() {
  local label="$1"
  local command="$2"
  local log_file="$3"
  local plist="$4"
  cat >"${plist}" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>${label}</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>-lc</string>
    <string>${command}</string>
  </array>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>${log_file}</string>
  <key>StandardErrorPath</key>
  <string>${log_file}</string>
</dict>
</plist>
EOF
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
  (
    cd "${ROOT_DIR}/apps/api"
    PYTHONPATH="${ROOT_DIR}:${ROOT_DIR}/apps/api" DATABASE_URL="${DATABASE_URL_VALUE}" \
      "${PYTHON_BIN}" -m alembic -c alembic.ini upgrade head
  )
  local command
  command="cd '${ROOT_DIR}' && export PYTHONPATH=.:apps/api MARKET_DATA_PROVIDER='${MARKET_DATA_PROVIDER:-akshare}' AKSHARE_ENABLED='${AKSHARE_ENABLED:-true}' DATABASE_URL='${DATABASE_URL_VALUE}' PAPER_AUTO_TRADING_ENABLED='${PAPER_AUTO_TRADING_ENABLED:-false}' PAPER_MOBILE_NOTIFY_ENABLED='${PAPER_MOBILE_NOTIFY_ENABLED:-false}' TRADE_VOICE_TTS_COMMAND='${TRADE_VOICE_TTS_COMMAND_VALUE}' SERVERCHAN_SENDKEY=\"\$(security find-generic-password -a '${USER}' -s '${SERVERCHAN_KEYCHAIN_SERVICE}' -w 2>/dev/null || true)\" && exec '${PYTHON_BIN}' -m uvicorn app.main:app --host 127.0.0.1 --port '${API_PORT}' --reload --reload-dir apps/api --reload-dir packages"
  if use_launchctl; then
    bootout_plist "${API_PLIST}"
    write_plist "${API_LABEL}" "${command}" "${API_LOG}" "${API_PLIST}"
    launchctl bootstrap "$(launchctl_domain)" "${API_PLIST}"
  else
    nohup bash -lc "${command}" >"${API_LOG}" 2>&1 &
    echo $! >"${API_PID_FILE}"
  fi
  wait_url "${API_URL}/health" "api"
}

start_web() {
  stop_port "${WEB_PORT}"
  rm -rf "${ROOT_DIR}/apps/web/.next"
  local command
  command="cd '${ROOT_DIR}/apps/web' && export API_BASE_URL='${API_URL}' NEXT_PUBLIC_API_BASE_URL='${API_URL}' && exec '${NODE_BIN}' '${ROOT_DIR}/apps/web/node_modules/next/dist/bin/next' dev --port '${WEB_PORT}'"
  if use_launchctl; then
    bootout_plist "${WEB_PLIST}"
    write_plist "${WEB_LABEL}" "${command}" "${WEB_LOG}" "${WEB_PLIST}"
    launchctl bootstrap "$(launchctl_domain)" "${WEB_PLIST}"
  else
    nohup bash -lc "${command}" >"${WEB_LOG}" 2>&1 &
    echo $! >"${WEB_PID_FILE}"
  fi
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
  if use_launchctl; then
    bootout_plist "${WEB_PLIST}"
    bootout_plist "${API_PLIST}"
  fi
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
