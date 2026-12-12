#!/usr/bin/env bash
set -u
STATE="$HOME/cloud-phone"
SOURCE="$STATE/webrtc-src"
GATEWAY="$SOURCE/gateway"
WEB="$STATE/webrtc-web"
LOG="$STATE/webrtc-autostart.log"

if [ "${1:-}" != worker ]; then
  pgrep -f '[w]ebrtc_autostart.sh worker' >/dev/null && exit 0
  setsid -f bash "$0" worker >"$LOG" 2>&1
  exit 0
fi

for _ in $(seq 1 240); do
  DISCOVERY=$(find "$HOME/.android/avd/running" -maxdepth 1 -name 'pid_*.ini' 2>/dev/null | head -1)
  [ -n "$DISCOVERY" ] && [ -f "$GATEWAY/src/videobridge_gateway/gateway_server.py" ] && break
  sleep 1
done
[ -n "${DISCOVERY:-}" ] || { echo "WebRTC: emulator discovery file unavailable"; exit 1; }

if ! "$GATEWAY/venv/bin/python" -c 'import aiohttp, grpc, google.protobuf' >/dev/null 2>&1; then
  sudo apt-get update -qq
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-aiohttp python3-grpcio python3-protobuf python3-websockets >/dev/null
fi

if ! pgrep -f '[v]ideobridge_gateway.gateway_server --port=8080' >/dev/null; then
  setsid -f env PYTHONPATH="$GATEWAY/src:$GATEWAY/src/videobridge_gateway/proto" \
    "$GATEWAY/venv/bin/python" -m videobridge_gateway.gateway_server \
    --port=8080 --discovery_file="$DISCOVERY" >"$STATE/webrtc-gateway.log" 2>&1
fi

if ! pgrep -f '[p]ython3 -m http.server 5173' >/dev/null; then
  setsid -f python3 -m http.server 5173 --bind 0.0.0.0 --directory "$WEB" \
    >"$STATE/webrtc-web.log" 2>&1
fi

echo "WebRTC services started"
