# Dolphin Android source experiment for Pocket 6

This optional experiment tries **2× internal resolution as the fallback** on an identified ARM64 Pocket 6 in the 8 GB memory range. It does not change installed emulators or ROMs. The stock 1× setting is the baseline. Higher resolution can improve sharpness and increase GPU load, power use and frame time. See the [Dolphin performance guide](https://dolphin-emu.org/docs/guides/performance-guide/). There are no device measurements yet.

## Reproduce on a Linux host

Use Python 3.10+ and a C++17 compiler named `c++`. Use a separate, clean [Dolphin checkout at c0e9ed325a686c258f027355a357ca069d0a6229](https://github.com/dolphin-emu/dolphin/tree/c0e9ed325a686c258f027355a357ca069d0a6229). Confirm the revision before building. Run the following from the Companion root.

```sh
python3 -B experiments/dolphin/check.py
git -C /path/to/dolphin rev-parse HEAD
python3 -B experiments/dolphin/check.py /path/to/dolphin
python3 -B experiments/dolphin/prepare.py /path/to/dolphin ./new-overlay
```

The first command tests the policy and simulated Android property reads offline. The optional checkout test generates both changes and compiles the changed declaration and JNI getter with minimal host stubs. It checks fallback values, retained explicit values and unrelated reads. It does not compile all of Dolphin or exercise the Android runtime.

The generator verifies SHA-256 for both input files after CRLF normalization. It does not verify the rest of the tree. It creates a new folder outside the checkout containing the two edited sources and `RP6Defaults.h`, without overwriting existing output. Review the diff before applying those three files to a disposable checkout, retaining their relative paths. Follow upstream Android build and license requirements. No APK is provided.

## Why two hooks

- [GraphicsSettings.cpp](https://github.com/dolphin-emu/dolphin/blob/c0e9ed325a686c258f027355a357ca069d0a6229/Source/Core/Core/Config/GraphicsSettings.cpp#L91) defines the native default for `GFX_EFB_SCALE`. [VideoConfig.cpp](https://github.com/dolphin-emu/dolphin/blob/c0e9ed325a686c258f027355a357ca069d0a6229/Source/Core/VideoCommon/VideoConfig.cpp#L135) reads it through [layered configuration](https://github.com/dolphin-emu/dolphin/blob/c0e9ed325a686c258f027355a357ca069d0a6229/Source/Core/Common/Config/Config.h#L73-L97). Explicit settings and game overrides still take priority.
- [IntSetting.kt](https://github.com/dolphin-emu/dolphin/blob/c0e9ed325a686c258f027355a357ca069d0a6229/Source/Android/app/src/main/java/org/dolphinemu/dolphinemu/features/settings/model/IntSetting.kt#L104) supplies its own fallback. The generated [JNI getter](https://github.com/dolphin-emu/dolphin/blob/c0e9ed325a686c258f027355a357ca069d0a6229/Source/Android/jni/Config/NativeConfig.cpp#L203-L207) aligns active reads of that exact key with the native default when the caller supplied 1. Stored values, including 0 and 1, continue through the same lookup.

The model and manufacturer allowlist in [RP6Defaults.h](RP6Defaults.h) uses exact matches. [LineageOS device definitions](https://github.com/LineageOS/android_device_retroidpocket_RP6/blob/210b8f95fc2e604bb1ca8ba0abdb84d9f2320afe/lineage_RP6.mk) inform the aliases. Stock firmware identifiers remain to be verified. Reported total memory from 6 through 8 GiB with 4 or 16 KiB pages is a heuristic for the 8 GB variant. It cannot certify the physical SKU. Unknown, missing or out-of-range readings retain 1×.

## Hardware validation still required

Use isolated test app data and compare the same build with and without this overlay. Confirm a fresh global setting and the Android display agree, then try explicit 1× and a title override. Check an existing game correction, controls, sound, frame pacing, temperature and battery on the same scenes after shader warm-up. To reverse the experiment, set 1× explicitly or return to an untouched build. Do not mix the test with per-title exports during measurement.
