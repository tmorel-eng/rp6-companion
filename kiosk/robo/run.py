"""Run Android 13 UI tests on the host JVM. No APK installation or ADB.

From the repository root run python kiosk/robo/run.py with Maven 3.9, JDK 17
or 21 and Android SDK platform/build tools 35+. Maven populates its cache
on the first run. Android resources and test classes are built in a temporary
directory. The test JVM uses only these local dependencies.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile


HERE = Path(__file__).resolve().parent
KIOSK = HERE.parent


def latest(directory, prefix, filename):
    files = {}
    for candidate in directory.glob(prefix + "*/" + filename):
        version = candidate.parent.name.removeprefix(prefix)
        if re.fullmatch(r"\d+(\.\d+)*", version):
            number = tuple(map(int, version.split(".")))
            if number[0] >= 35:
                files[number] = candidate
    if not files:
        raise SystemExit(f"Install Android SDK 35+ and set ANDROID_HOME. Missing {filename}.")
    return files[max(files)]


def run(work):
    home = Path.home()
    sdk = os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT")
    sdk = Path(sdk) if sdk else (home / "AppData/Local" if os.name == "nt" else home) / "Android/Sdk"
    lib = latest(sdk.resolve() / "platforms", "android-", "android.jar")
    aapt = latest(sdk.resolve() / "build-tools", "", "aapt2.exe" if os.name == "nt" else "aapt2")
    if os.getenv("JAVA_HOME"):
        os.environ["PATH"] = str(Path(os.environ["JAVA_HOME"]) / "bin") + os.pathsep + os.environ["PATH"]
    maven = shutil.which("mvn")
    if not maven:
        raise SystemExit("Install Maven 3.9 and put mvn on PATH.")
    shutil.copyfile(HERE / "pom.xml", work / "pom.xml")
    subprocess.run([maven, "-B", "-ntp", "-q",
                    "org.apache.maven.plugins:maven-dependency-plugin:3.7.1:copy-dependencies"],
                   cwd=work, check=True)
    deps = "target/dependency"
    for aar in (work / deps).glob("*.aar"):
        with zipfile.ZipFile(aar) as z:
            aar.with_suffix(".jar").write_bytes(z.read("classes.jar"))

    shutil.copyfile(KIOSK / "AndroidManifest.xml", work / "AndroidManifest.xml")
    subprocess.run([aapt, "compile", "--dir", KIOSK / "res", "-o", "res.zip"], cwd=work, check=True)
    subprocess.run([aapt, "link", "-I", lib, "--manifest", "AndroidManifest.xml",
                    "-o", "resources.apk", "res.zip"], cwd=work, check=True)
    config = work / "classes/com/android/tools/test_config.properties"
    config.parent.mkdir(parents=True)
    config.write_text("android_merged_manifest=AndroidManifest.xml\n"
                      "android_resource_apk=resources.apk\n"
                      "android_custom_package=io.github.tmoreleng.kiosk\n", encoding="ascii")

    subprocess.run([sys.executable, "-B", KIOSK.parent / "test_kiosk_export.py", "--fixture", "sample"],
                   cwd=work, check=True)
    cp = "classes" + os.pathsep + deps + "/*"
    subprocess.run(["javac", "--release", "8", "-encoding", "UTF-8", "-Xlint:-options",
                    "-d", "classes", "-cp", str(lib) + os.pathsep + cp, *sorted((KIOSK / "src").rglob("*.java")),
                    HERE / "HomeTest.java"], cwd=work, check=True)
    result = subprocess.run(["java", "-Xmx1G", "-Djava.awt.headless=true", "-Drobolectric.resourcesMode=binary",
                    "-Drobolectric.sqliteMode=LEGACY", "-Drobolectric.usePreinstrumentedJars=false",
                    "-Drobolectric.offline=true", "-Drobolectric.dependency.dir=" + deps, "-cp", cp,
                    "io.github.tmoreleng.kiosk.HomeTest"], cwd=work, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True, errors="replace")
    for line in result.stdout.splitlines():
        if not line.startswith("System.logW: No Compatibility callbacks set!"):
            print(line)
    result.check_returncode()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="kiosk-ui-") as directory:
        run(Path(directory))
