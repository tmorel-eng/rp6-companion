#!/usr/bin/env bash
# Only a new, empty Android 13 AVD on the hosted Linux runner is eligible.
set -euo pipefail
if [[ ${GITHUB_ACTIONS:-} != true || ${RUNNER_ENVIRONMENT:-} != github-hosted || ${RUNNER_OS:-} != Linux ]]; then
    echo 'This check requires a fresh GitHub-hosted Linux runner.' >&2
    exit 1
fi
cd "$(dirname "$0")"
sdk="${ANDROID_HOME:?}"
apk=out/Companion-Kiosk.apk
test -s "$apk"
work=$(mktemp -d "${RUNNER_TEMP:?}/kiosk.XXXXXXXX")
export ANDROID_AVD_HOME="$work/avd"
mkdir "$ANDROID_AVD_HOME"
test -c /dev/kvm
if [[ ! -w /dev/kvm ]]; then sudo setfacl -m "u:$(id -un):rw" /dev/kvm; fi
image='system-images;android-33;google_apis;x86_64'
sdkmanager "$image" emulator > "$work/sdk.log" || { tail -c 1000 "$work/sdk.log"; exit 1; }
name="kiosk-$RANDOM-$$"
echo no | avdmanager create avd --name "$name" --package "$image" --device pixel_4
"$sdk/emulator/emulator" -avd "$name" -port 5562 -no-window -no-snapshot -no-boot-anim \
    -no-audio -gpu swiftshader_indirect -camera-back none > "$work/emulator.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
avd() { "$sdk/platform-tools/adb" -s emulator-5562 "$@"; }
for n in {1..120}; do
    if ! kill -0 "$pid"; then tail -40 "$work/emulator.log"; exit 1; fi
    if [[ $(avd shell getprop sys.boot_completed 2>/dev/null | tr -d '\r') == 1 ]]; then break; fi
    sleep 2
done
avd emu avd name | tr -d '\r' | grep -Fx "$name"
[[ $(avd shell getprop sys.boot_completed | tr -d '\r') == 1 ]]
[[ $(avd shell getprop ro.build.version.sdk | tr -d '\r') == 33 ]]
avd shell input keyevent KEYCODE_MENU
avd install "$apk"
pkg=io.github.tmoreleng.kiosk
start() { avd shell am start -W -n "$pkg/.HomeActivity"; }

# Match exact labels inside Companion, never the system UI. Keep dumps on the runner.
snapshot() {
    avd shell uiautomator dump /sdcard/kiosk.xml >/dev/null &&
        avd exec-out cat /sdcard/kiosk.xml > "$work/window.xml"
}
node() {
    python3 - "$work/window.xml" "$pkg" "$@" <<'PY'
import re, sys, xml.etree.ElementTree as ET
path, package, *labels = sys.argv[1:]
focused = labels[0] == "--focused"
try:
    nodes = ET.parse(path).iter("node")
except ET.ParseError:
    sys.exit(1)
for node in nodes:
    if node.get("package") != package or node.get("enabled") != "true":
        continue
    if focused and node.get("focused") != "true":
        continue
    values = {node.get(k, "").strip().casefold() for k in ("text", "content-desc")}
    for label in labels:
        if label.casefold() in values:
            left, top, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
            print((left + right) // 2, (top + bottom) // 2, label)
            sys.exit(0)
sys.exit(1)
PY
}
wait_for() {
    for attempt in {1..10}; do
        if snapshot && node "$@" > /dev/null; then return; fi
        sleep 1
    done
    echo "Missing Companion control: $*" >&2
    avd logcat -d -t 150 | grep -F 'AndroidRuntime' >&2 || true
    return 1
}
tap() {
    local x y label
    read -r x y label < <(node "$1")
    avd shell input tap "$x" "$y"
}

start
wait_for 'My games' 'Mes jeux'
if node 'Mes jeux' >/dev/null; then tap EN; wait_for 'My games'; fi
tap FR
wait_for 'Mes jeux'
node 'Créer le code' >/dev/null
tap EN
wait_for 'My games'
# The first direction can just leave touch mode. Move across the two buttons.
avd shell input keyevent KEYCODE_DPAD_LEFT KEYCODE_DPAD_LEFT
wait_for --focused FR
avd shell input keyevent KEYCODE_DPAD_RIGHT
wait_for --focused 'Set up PIN'
avd shell input keyevent KEYCODE_DPAD_CENTER
# Reuse one snapshot per keypad. Only the PIN indicator changes between taps.
for heading in 'Choose a 6-digit PIN' 'Confirm PIN'; do
    wait_for "$heading"
    for digit in 1 4 3 6 2 5; do tap "$digit"; done
done
wait_for 'Import catalog'
avd shell am force-stop "$pkg"
start
wait_for 'Parents'
node 'My games' >/dev/null
if node 'Import catalog' 'Set up PIN' >/dev/null; then
    echo 'Expected a locked home screen after restart.' >&2
    exit 1
fi
echo 'Android 13 virtual-device smoke check passed.'
