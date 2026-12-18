#!/usr/bin/env bash
# ==============================================================================
#  MPN container entrypoint â€” starts dashboard + EA + static HTTP server
# ==============================================================================
set -uo pipefail

APP_DIR="/app"
LOG_DIR="${MPN_LOG_DIR:-$APP_DIR/logs}"
HTTP_PORT="${MPN_HTTP_PORT:-9005}"
WS_DATA_PORT="${MPN_WS_DATA_PORT:-9006}"
WS_CMD_PORT="${MPN_WS_CMD_PORT:-8782}"

mkdir -p "$LOG_DIR" "$APP_DIR/run" "$APP_DIR/bot_states"

echo "============================================================"
echo " MPN container starting"
echo "   app dir   : $APP_DIR"
echo "   dashboard : http://0.0.0.0:$HTTP_PORT/Dashboard.html"
echo "   data ws   : ws://0.0.0.0:$WS_DATA_PORT"
echo "   cmd  ws   : ws://0.0.0.0:$WS_CMD_PORT"
echo "============================================================"

PIDS=()

cleanup() {
  echo "[entrypoint] shutting down..."
  for pid in "${PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
  exit 0
}
trap cleanup SIGTERM SIGINT

cd "$APP_DIR" || exit 1

# --- 1. Dashboard server (WebSocket data + command) --------------------------
if [ -f dashboard_server_v5.py ]; then
  echo "[entrypoint] starting dashboard_server_v5.py"
  python dashboard_server_v5.py >> "$LOG_DIR/dashboard.log" 2>&1 &
  PIDS+=($!)
else
  echo "[entrypoint] WARNING: dashboard_server_v5.py not found"
fi

# --- 2. EA (trading disabled on Linux â€” MT5 stub) ----------------------------
# The EA is OPTIONAL on Linux: the MT5 stub makes initialize() fail, so the EA
# may exit immediately. We therefore supervise it in a restart loop instead of
# letting its exit tear down the whole container (see the wait loop below).
EA_ENABLED="${MPN_ENABLE_EA:-0}"
if [ "$EA_ENABLED" = "1" ] && [ -f MPN_EA.py ]; then
  echo "[entrypoint] starting MPN_EA.py (MT5 stub â€” trading disabled)"
  (
    while true; do
      python MPN_EA.py >> "$LOG_DIR/mpn_ea.log" 2>&1
      rc=$?
      echo "[entrypoint] MPN_EA.py exited (rc=$rc) â€” restarting in 10s" >> "$LOG_DIR/mpn_ea.log"
      sleep 10
    done
  ) &
  PIDS+=($!)
elif [ -f MPN_EA.py ]; then
  echo "[entrypoint] MPN_EA.py present but NOT started (set MPN_ENABLE_EA=1 to enable; trading is disabled on Linux)"
else
  echo "[entrypoint] WARNING: MPN_EA.py not found"
fi

# --- 3. Static HTTP server for Dashboard.html --------------------------------
# mpn_http_server.py = http.server + /dashboard prefix stripping (tunnel-friendly)
echo "[entrypoint] starting static HTTP server on :$HTTP_PORT"
python mpn_http_server.py >> "$LOG_DIR/http.log" 2>&1 &
PIDS+=($!)

echo "[entrypoint] all services launched (pids: ${PIDS[*]})"

# Wait for any child to exit; then shut everything down.
# NOTE: the dashboard server is the critical process â€” if it dies the container
# must stop. The EA is supervised above and never reaches this point.
wait -n 2>/dev/null || wait
echo "[entrypoint] a service exited â€” stopping container"
cleanup
