#!/usr/bin/env bash
set -u
ROOT="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/cloud-phone"
mkdir -p "$STATE"
export PATH="/opt/android-sdk/platform-tools:/opt/android-sdk/emulator:/usr/local/share/nvm/current/bin:$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
if ! pgrep -f '[c]loud_phone_server.py' >/dev/null; then
  setsid nohup python3 "$ROOT/cloud_phone_server.py" >"$STATE/server.log" 2>&1 </dev/null &
fi
if ! timeout 4 adb -s emulator-5554 shell getprop sys.boot_completed 2>/dev/null | grep -q 1; then
  if ! pgrep -f '[c]loud_phone_boot.sh' >/dev/null; then
    setsid nohup bash "$ROOT/cloud_phone_boot.sh" >"$STATE/boot.log" 2>&1 </dev/null &
  fi
fi
bash "$ROOT/webrtc_autostart.sh"
printf 'Cloud phone: http://localhost:6080\n'
printf 'WebRTC: http://localhost:5173\n'
exit 0
