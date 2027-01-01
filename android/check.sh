#!/usr/bin/env bash
# Run only on an ephemeral CI runner. Route every adb command to the new AVD.
set -euo pipefail
cd "$(dirname "$0")/.."
sdk="${ANDROID_HOME:?}"
export ANDROID_AVD_HOME="$RUNNER_TEMP/rp6-avd"
mkdir -p "$ANDROID_AVD_HOME"
image='system-images;android-33;google_apis;x86_64'
test -c /dev/kvm
if [[ ! -w /dev/kvm ]]; then sudo setfacl -m "u:$(id -un):rw" /dev/kvm; fi
sdkmanager "$image" "emulator" > "$RUNNER_TEMP/sdk.log" || { tail -c 1000 "$RUNNER_TEMP/sdk.log"; exit 1; }
echo no | avdmanager create avd --name test33 --package "$image" --device pixel_4
"$sdk/emulator/emulator" -avd test33 -port 5556 -no-snapshot -no-boot-anim -no-window -no-audio -gpu swiftshader_indirect -camera-back none > "$RUNNER_TEMP/avd.log" 2>&1 &
pid=$!
trap 'kill "$pid" || true' EXIT
avd(){ "$sdk/platform-tools/adb" -s emulator-5556 "$@"; }
for n in {1..120}; do
  if ! kill -0 "$pid"; then tail -40 "$RUNNER_TEMP/avd.log"; exit 1; fi
  if [[ "$(avd shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" == 1 ]]; then break; fi
  sleep 2
done
avd shell input keyevent 82
apk="$RUNNER_TEMP/guide.apk"
unzip -p RP6-Companion-3.5-dev-Android.zip '*.apk' > "$apk"
avd install "$apk"
avd shell am start -W -n io.github.tmoreleng.rp6companion/.MainActivity
dump_ui(){
  avd shell uiautomator dump /sdcard/screen.xml >/dev/null
  avd exec-out cat /sdcard/screen.xml > "$RUNNER_TEMP/screen.xml"
}
wait_ui(){
  for n in {1..10}; do
    sleep 2
    if ! dump_ui; then continue; fi
    if grep -Fq "$1" "$RUNNER_TEMP/screen.xml"; then echo "Found $1"; return; fi
  done
  head -c 9000 "$RUNNER_TEMP/screen.xml"
  avd logcat -d -t 200 | grep -E 'AndroidRuntime|chromium|WebView' || true
  return 1
}
tap(){
  read -r x y < <(python3 - "$RUNNER_TEMP/screen.xml" "$1" <<'PY'
import re,sys,xml.etree.ElementTree as ET
item=next(n for n in ET.parse(sys.argv[1]).iter('node') if n.get('text')==sys.argv[2] or n.get('content-desc')==sys.argv[2])
a,b,c,d=map(int,re.findall('[0-9]+',item.get('bounds')))
print((a+c)//2,(b+d)//2)
PY
)
  avd shell input tap "$x" "$y"
}
wait_ui 'Game settings'
avd exec-out screencap -p > "$RUNNER_TEMP/preview-en.png"
tap FR
wait_ui 'Réglages de jeu'
avd exec-out screencap -p > "$RUNNER_TEMP/preview-fr.png"
tap 'Mes applis'
wait_ui 'Aucun lanceur reconnu'
avd shell input keyevent 4
wait_ui 'Réglages de jeu'
avd shell settings put system accelerometer_rotation 0
avd shell settings put system user_rotation 1
sleep 3
avd exec-out screencap -p > "$RUNNER_TEMP/preview-landscape.png"
zip -q -j RP6-Android-UI.zip "$RUNNER_TEMP"/preview-*.png
