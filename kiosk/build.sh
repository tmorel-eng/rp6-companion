#!/usr/bin/env bash
# No Gradle, network, emulator or connected device needed.
set -euo pipefail
umask 077

dir="${KIOSK_KEY_DIR:-$HOME/.companion-kiosk-signing}"
dir="$(realpath -m -- "$dir")"
cd "$(dirname "$0")"
case "$dir/" in
    "$(cd .. && pwd -P)/"*) echo 'Keep the signing directory outside the clone.' >&2; exit 1 ;;
esac
sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}"
if [[ -n ${JAVA_HOME:-} ]]; then export PATH="$JAVA_HOME/bin:$PATH"; fi
# Include SDK extension versions such as android-36.1. Exclude preview builds.
platform="$(find "$sdk/platforms" -mindepth 1 -maxdepth 1 -type d -printf '%f\n' |
    grep -E '^android-([3][5-9]|[4-9][0-9]|[1-9][0-9]{2,})(\.[0-9]+)?$' | sort -V | tail -1 || true)"
version="$(find "$sdk/build-tools" -mindepth 1 -maxdepth 1 -type d -printf '%f\n' |
    grep -E '^([3][5-9]|[4-9][0-9]|[1-9][0-9]{2,})\.[0-9]+\.[0-9]+$' | sort -V | tail -1 || true)"
lib="$sdk/platforms/$platform/android.jar"
bt="$sdk/build-tools/$version"
if [[ ! -f $lib || ! -f $bt/lib/d8.jar ]]; then
    echo 'Set ANDROID_HOME and install SDK platform 35+ and build-tools 35.0.0+.' >&2
    exit 1
fi
echo "Building with $platform and build-tools $version"

ks="$dir/kiosk.p12"
pw="$dir/password.txt"
if [[ $# == 1 && $1 == --init-key ]]; then
    # mkdir without -p fails on any existing signing directory.
    mkdir -- "$dir"
    head -c 32 /dev/urandom | base64 > "$pw"
    keytool -genkeypair -storetype PKCS12 -keystore "$ks" -storepass:file "$pw" -alias kiosk \
        -keyalg RSA -keysize 3072 -validity 10000 -dname 'CN=Companion Kiosk Prototype' -noprompt
elif [[ $# != 0 ]]; then
    echo 'Usage: bash kiosk/build.sh [--init-key]' >&2
    exit 2
fi
if [[ ! -s $ks || ! -s $pw ]]; then
    echo 'Restore kiosk.p12 and password.txt. For the very first build use --init-key.' >&2
    exit 1
fi

tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/classes" "$tmp/dex"
test -f src/io/github/tmoreleng/kiosk/HomeActivity.java
"$bt/aapt2" compile --dir res -o "$tmp/res.zip"
"$bt/aapt2" link -I "$lib" --manifest AndroidManifest.xml -o "$tmp/base.apk" "$tmp/res.zip"
mapfile -d '' -t sources < <(find src -type f -name '*.java' -print0)
javac -encoding UTF-8 -source 8 -target 8 -Xlint:-options -bootclasspath "$bt/core-lambda-stubs.jar:$lib" \
    -d "$tmp/classes" "${sources[@]}"
jar cfM "$tmp/classes.jar" -C "$tmp/classes" .
java -cp "$bt/lib/d8.jar" com.android.tools.r8.D8 --min-api 26 --lib "$lib" \
    --output "$tmp/dex" "$tmp/classes.jar"
jar uf0M "$tmp/base.apk" -C "$tmp/dex" classes.dex
"$bt/zipalign" -f 4 "$tmp/base.apk" "$tmp/aligned.apk"
apk="$tmp/Companion-Kiosk.apk"
signer=(java -jar "$bt/lib/apksigner.jar")
"${signer[@]}" sign --ks "$ks" --ks-key-alias kiosk --ks-pass "file:$pw" \
    --v4-signing-enabled false --out "$apk" "$tmp/aligned.apk"
"${signer[@]}" verify --verbose --print-certs "$apk"
"$bt/zipalign" -c 4 "$apk"
"$bt/aapt2" dump badging "$apk"
mkdir -p out
cp -- "$apk" out/Companion-Kiosk.apk
sha256sum out/Companion-Kiosk.apk
