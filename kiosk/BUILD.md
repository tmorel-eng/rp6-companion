# Build Companion Kiosk

This preview has its own application ID `io.github.tmoreleng.kiosk`. You can keep both the stock launcher and the original Companion guide installed. A build never installs an APK, selects a Home app or contacts a device.

Use a JDK 17 or 21, Android SDK platform 35 or newer and Android SDK build-tools 35.0.0 or newer. The scripts choose the highest installed stable numeric versions. Set `ANDROID_HOME` and `JAVA_HOME` to select the SDK and JDK. Windows also checks the standard Android Studio JBR and per-user SDK folders. Linux defaults to `~/Android/Sdk` and the JDK on PATH. The SDK build tools, Bash 4.4+ on Linux or PowerShell 5.1+ on Windows, and standard OS utilities are sufficient. No Gradle downloads are involved.

## First local build

Choose one command below from the repository root. The initialization flag generates a private signing key. Omit it for **every subsequent build**. Both scripts refuse to initialize an existing directory.

```powershell
.\kiosk\build.ps1 -InitKey
```

```bash
bash kiosk/build.sh --init-key
```

The default key directory is `~/.companion-kiosk-signing`. To choose another private path outside the clone, set `KIOSK_KEY_DIR` before the first build and keep it set. Windows also accepts `-KeyDirectory`. The parent directory must exist. Treat the whole directory as a secret. It contains both `kiosk.p12` and its generated `password.txt`. Store a protected backup of both files away from source control. For an existing prototype key, supply those filenames with a PKCS#12 key named `kiosk` and a matching single-line password for both store and key. Use an isolated test key for CI.

## Updates

```powershell
.\kiosk\build.ps1
```

```bash
bash kiosk/build.sh
```

Check for a successful exit before using `kiosk/out/Companion-Kiosk.apk`. Both scripts verify alignment and APK signatures, print the signing certificate digest, dump package metadata and calculate the final SHA-256. A failed build can leave an earlier APK in place. Compare **the signing certificate SHA-256** with the trusted previous build when preparing an upgrade. APK file digests can change on each build. Restore the original key if it goes missing. A different signing certificate prevents an in-place update and uninstalling clears Kiosk's local settings.

The APK targets API 35 and requires API 26 or newer. Validate the Home choice, controller, return path and storage grants on the intended hardware before using it as a family launcher.

## Hosted checks

The Companion Kiosk workflow on GitHub Actions exercises the desktop export, JVM checks, Android build and a fresh Android 13 virtual device. It uses a temporary key and publishes no APK or signing material. The virtual test checks the language controls, directional focus, parent PIN setup and relocking on restart. It leaves the Android Home choice unchanged. Physical controls, real games, emulator recovery and saves require a separate hardware session.
