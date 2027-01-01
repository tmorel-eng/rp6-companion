#!/usr/bin/env bash
# No phone, game, server or credentials. Pass ANDROID_ALL_JAR to run from an offline cache.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
jar=${ANDROID_ALL_JAR:-"$tmp/android-all.jar"}
if [[ -z "${ANDROID_ALL_JAR:-}" ]]; then
  curl -fsSL --retry 3 https://repo.maven.apache.org/maven2/org/robolectric/android-all/13-robolectric-9030017/android-all-13-robolectric-9030017.jar -o "$jar"
fi
echo "6e67dca81d30295e31ee6a28cfb601b6b66aaeaee51a92386ed099a64cea5996  $jar" | sha256sum --check
mkdir "$tmp/classes"
python3 test_kiosk_export.py --fixture "$tmp/fixture"
javac --release 8 -encoding UTF-8 -cp "$jar" -d "$tmp/classes" kiosk/src/io/github/tmoreleng/kiosk/*.java kiosk/test/*.java
java -cp "$tmp/classes" io.github.tmoreleng.kiosk.KioskTest
java -cp "$tmp/classes:$jar" io.github.tmoreleng.kiosk.ContractTest "$tmp/fixture"
