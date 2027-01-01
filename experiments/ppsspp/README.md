# Experimental PPSSPP Android default for the RP6

This source-only experiment targets [PPSSPP v2.0.2](https://github.com/hrydgard/ppsspp/releases/tag/v2.0.2) at commit `facf1f401c5fe1cf56c66463352c80ec1f2f7419`. It is independent of the Companion executable. No emulator source, APK, firmware or signing key is distributed here.

[Android startup](https://github.com/hrydgard/ppsspp/blob/v2.0.2/android/src/org/ppsspp/ppsspp/PpssppActivity.java) supplies the manufacturer and model to [the native layer](https://github.com/hrydgard/ppsspp/blob/v2.0.2/android/jni/app-android.cpp). The generator adds a small C++ decision to [DefaultInternalResolution](https://github.com/hrydgard/ppsspp/blob/v2.0.2/Core/Config.cpp). It proposes 3× PSP when the normal Android default was 2× and the manufacturer/model, 1920 × 1080 display and 6–8 GiB of reported physical memory agree with the intended device. The extra pixels can increase GPU load and battery drain. This is an image quality experiment. No performance gain has been measured.

The match is intentionally narrow. Usable memory and Android properties cannot certify a hardware variant. A different manufacturer spelling or uninitialized screen dimensions can leave the stock default unchanged. A 1080p external display might report the same dimensions. The hook changes a default callback only. Existing INI selections and per-game overrides remain under PPSSPP control. The experiment has no live thermal controller or frame-rate override.

## Selecting a build default

Use the generator's optional `--goal balanced` (3×), `--goal battery` (keep 2×) or `--goal quality` (4×). The latter increases the rendering workload. The checks run each choice against the same identity and fallback cases. Avoid interpreting these choices as tested recommendations. Use the desktop INI presets for ordinary comparisons without a rebuild.

## Reproduce the host checks

Use a C++17 compiler and Python 3 on Linux. Obtain a clean checkout of the pinned version from the PPSSPP project. From this directory run the following commands, replacing the source path as needed.

```sh
python3 check.py /path/to/ppsspp/Core/Config.cpp
python3 prepare.py /path/to/ppsspp/Core/Config.cpp ./overlay
```

The check compiles the helper with synthetic properties and compiles the actual modified upstream function against small host stubs. The generator verifies the original file digest, tolerating CRLF, and writes only into a new directory. No source tree or installed app is changed.

For an isolated development build, copy the two generated Core files into a separate clean checkout of the same version. Follow [upstream Android build instructions](https://github.com/hrydgard/ppsspp/wiki/Build-instructions). Use a separate development application ID and separate private data for testing. Do not replace your installed emulator. An independently signed build cannot normally update the official installation. Keep your saves backed up and follow the upstream license if distributing a derivative.

The host checks do not compile the full app. Android compilation, actual identity matching, settings precedence on launch, image quality and battery use remain unverified on hardware.

## Testing Android 13 and LineageOS separately

The [LineageOS device definition](https://github.com/LineageOS/android_device_retroidpocket_RP6/blob/lineage-24.0/lineage_RP6.mk) declares the manufacturer as `RETROIDPOCKET` and the model as `Retroid Pocket 6`. The prototype recognizes that exact pair. It accepts 4 KiB or 16 KiB physical page sizes. The checks exercise both using simulated memory figures. No particular page size is assumed for this device.

On 2026-12-31 the [RP6 device page](https://lineageos.github.io/lineage_wiki/devices/RP6/) listed LineageOS 24.0 based on Android 17, following 23.2 based on Android 16. The project lists 8 GB and 12 GB hardware. This is a separate OS distribution. The [RP6 installation guide](https://lineageos.github.io/lineage_wiki/devices/RP6/install/) requires an up-to-date stock Android 13 base and a factory reset that erases internal data. [Integrity-dependent applications](https://lineageos.github.io/lineage_wiki/quirks/snet/) can fail. The prototype does not require changing Android.

Before considering a separate OS trial, preserve a verified restore path to the vendor firmware, game saves, user configurations and a full off-device backup. On any development unit, compare a stock baseline and the same emulator build with identical resolution, driver choice, display mode, controller count, scene and cooling profile. Record first launch separately from a warmed-up play session. Check fan behavior, standby, HDMI via a dock, sticks, triggers, vibration, Bluetooth controllers and microSD access. A user-interface change or newer Android version alone does not demonstrate a rendering improvement. If device identity or game keys change, the Companion rejects automatic comparison. Do not edit identifiers to force a match.
