#!/usr/bin/env bash
set -euo pipefail
exec 9>"$HOME/cloud-phone/boot.lock"
flock -n 9 || exit 0
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SDK=/opt/android-sdk
ADB="$SDK/platform-tools/adb"
SERIAL=emulator-5554
AVD=t
LOG="$HOME/cloud-phone/emulator.log"
source "$ROOT/phone/scripts/env.sh"

if timeout 5 "$ADB" -s "$SERIAL" shell getprop sys.boot_completed 2>/dev/null | grep -q 1; then
  echo "Android already ready"
  exit 0
fi
kvm_fix
pkill -f "qemu-system.*-avd $AVD" 2>/dev/null || true
sleep 1
find "$HOME/.android/avd/$AVD.avd" -maxdepth 3 -type f -name '*.lock' -delete 2>/dev/null || true
rm -f "$HOME/.android/avd/$AVD.avd.lock" 2>/dev/null || true
timeout 10 "$ADB" start-server >/dev/null 2>&1 || true
mkdir -p "$HOME/cloud-phone"
setsid "$SDK/emulator/emulator" -avd "$AVD" \
  -no-window -no-boot-anim -gpu swiftshader -no-metrics \
  -feature -Vulkan -camera-back none -camera-front none \
  -port 5554 -grpc 8554 -no-snapshot >"$LOG" 2>&1 </dev/null 9>&- &
echo $! > "$HOME/cloud-phone/emulator.pid"
for _ in $(seq 1 600); do
  if timeout 5 "$ADB" -s "$SERIAL" shell getprop sys.boot_completed 2>/dev/null | grep -q 1; then
    "$ADB" -s "$SERIAL" shell settings put global hide_error_dialogs 1 >/dev/null 2>&1 || true
    "$ADB" -s "$SERIAL" shell input keyevent KEYCODE_WAKEUP >/dev/null 2>&1 || true
    "$ADB" -s "$SERIAL" shell wm dismiss-keyguard >/dev/null 2>&1 || true
    "$ADB" -s "$SERIAL" shell input keyevent KEYCODE_HOME >/dev/null 2>&1 || true
    echo "Android ready"
    exit 0
  fi
  sleep 1
done
echo "Android failed to boot" >&2
tail -80 "$LOG" >&2 || true
exit 1
