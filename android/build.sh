#!/usr/bin/env bash
# Disposable signing key for a test-only package. Never upload the key.
set -euo pipefail
cd "$(dirname "$0")/.."
sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:?Android SDK is required}}"
tools="$sdk/build-tools/35.0.0"
lib="$sdk/platforms/android-35/android.jar"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp"/{classes,assets,dex}
out=RP6-Companion-3.5-dev-Android
test ! -e "$out.zip"
python3 - "$tmp/assets" <<'PY'
import sys,pocket
from pathlib import Path
for lang in ('fr','en'):
    page = pocket.render(lang).replace('<label id="upload"', '<label hidden id="upload"')
    (Path(sys.argv[1])/(lang+'.html')).write_text(page,encoding='utf-8')
PY
"$tools/aapt2" compile --dir android/res -o "$tmp/res.zip"
"$tools/aapt2" link -I "$lib" --manifest android/AndroidManifest.xml -A "$tmp/assets" -o "$tmp/base.apk" "$tmp/res.zip"
javac -encoding UTF-8 -source 8 -target 8 -classpath "$lib" -d "$tmp/classes" android/MainActivity.java
"$tools/d8" --min-api 29 --lib "$lib" --output "$tmp/dex" "$tmp"/classes/io/github/tmoreleng/rp6companion/*.class
(cd "$tmp/dex" && zip -q -0 ../base.apk classes.dex)
"$tools/zipalign" -f 4 "$tmp/base.apk" "$tmp/aligned.apk"
keytool -genkeypair -keystore "$tmp/preview.p12" -storepass disposable -keypass disposable \
  -keyalg RSA -keysize 2048 -validity 365 -alias preview -dname "CN=RP6 Companion Preview" -noprompt
"$tools/apksigner" sign --ks "$tmp/preview.p12" --ks-pass pass:disposable --out "$tmp/$out.apk" "$tmp/aligned.apk"
"$tools/apksigner" verify --verbose --print-certs "$tmp/$out.apk"
"$tools/aapt" dump badging "$tmp/$out.apk"
sha256sum "$tmp/$out.apk"
zip -q -j "$out.zip" "$tmp/$out.apk" android/README.md
