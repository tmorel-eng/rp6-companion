# Experimental PPSSPP Android default for the RP6

This source-only experiment targets [PPSSPP v2.0.2](https://github.com/hrydgard/ppsspp/releases/tag/v2.0.2) at commit `facf1f401c5fe1cf56c66463352c80ec1f2f7419`. It is independent of the Companion executable. No emulator source, APK, firmware or signing key is distributed here.

[Android startup](https://github.com/hrydgard/ppsspp/blob/v2.0.2/android/src/org/ppsspp/ppsspp/PpssppActivity.java) supplies the manufacturer and model to [the native layer](https://github.com/hrydgard/ppsspp/blob/v2.0.2/android/jni/app-android.cpp). The generator adds a small C++ decision to [DefaultInternalResolution](https://github.com/hrydgard/ppsspp/blob/v2.0.2/Core/Config.cpp). It proposes 3× PSP when the normal Android default was 2× and the manufacturer/model, 1920 × 1080 display and 6–8 GiB of reported physical memory agree with the intended device. The extra pixels can increase GPU load and battery drain. This is an image quality experiment. No performance gain has been measured.

The match is intentionally narrow. Usable memory and Android properties cannot certify a hardware variant. A different manufacturer spelling or uninitialized screen dimensions can leave the stock default unchanged. A 1080p external display might report the same dimensions. The hook changes a default callback only. Existing INI selections and per-game overrides remain under PPSSPP control. The experiment has no live thermal controller or frame-rate override.

## Reproduce the host checks

Use a C++17 compiler and Python 3 on Linux. Obtain a clean checkout of the pinned version from the PPSSPP project. From this directory run the following commands, replacing the source path as needed.

```sh
python3 check.py /path/to/ppsspp/Core/Config.cpp
python3 prepare.py /path/to/ppsspp/Core/Config.cpp ./overlay
```

The check compiles the helper with synthetic properties and compiles the actual modified upstream function against small host stubs. The generator verifies the original file digest, tolerating CRLF, and writes only into a new directory. No source tree or installed app is changed.

For an isolated development build, copy the two generated Core files into a separate clean checkout of the same version. Follow [upstream Android build instructions](https://github.com/hrydgard/ppsspp/wiki/Build-instructions). Use a separate development application ID and separate private data for testing. Do not replace your installed emulator. An independently signed build cannot normally update the official installation. Keep your saves backed up and follow the upstream license if distributing a derivative.

The host checks do not compile the full app. Android compilation, actual identity matching, settings precedence on launch, image quality and battery use remain unverified on hardware.
