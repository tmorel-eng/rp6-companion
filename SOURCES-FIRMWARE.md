# Firmware checks for the Retroid Pocket 6

[Retroid’s specifications](https://www.goretroid.com/products/retroid-pocket-6-handheld) list Android 13, incremental OTA support and both 8 GB and 12 GB models. A model name, a codename or Android’s usable memory figure cannot establish the exact RAM variant. The tool has no verified stock firmware catalog and makes no recommendation about which build to install.

## Record the starting point

Run USB device detection and keep the two files with the same base name. The text report includes usable RAM and visible external storage roots. The JSON inventory contains the model, brand, reported Android release, firmware fields, model recognition result, internal display mode, Android battery saver flag and recognized emulator packages with their version names and codes. It omits the ADB serial, serial hash, display identifiers, volume names, paths, game names, unrelated packages and raw Android output. Keep both files private. A build fingerprint describes software and can be shared by many units.

For either comparison, choose the generated `device-*.json` file. Diagnostic results and older text reports are different formats. The reader accepts the `rp6-device-v1` schema up to 64 KiB and rejects repeated keys, duplicate packages, unexpected fields and symbolic links. Files can be edited. These checks do not authenticate them.

## Check the test conditions

The inventory reads `dumpsys display` once during device detection. The [AOSP display service](https://android.googlesource.com/platform/frameworks/base/+/master/services/core/java/com/android/server/display/DisplayManagerService.java) prints a [DisplayDeviceInfo record](https://android.googlesource.com/platform/frameworks/base/+/master/services/core/java/com/android/server/display/DisplayDeviceInfo.java) for each display. For one active internal panel, the reader matches the current `modeId` to a single entry in `supportedModes`. It keeps the width, height and [mode refresh rate](https://developer.android.com/reference/android/view/Display.Mode). The [AOSP mode formatter](https://android.googlesource.com/platform/frameworks/base/+/HEAD/core/java/android/view/Display.java) labels the rate `fps`. Here it describes the screen mode in Hz. A 120 Hz mode can still show a 30 FPS game. The panel can also switch rates after detection.

The reader ignores default modes, app render rates, external screens and ambiguous or inactive displays. Unrecognized layouts and dumps above 1,048,576 characters or device rows above 16,384 characters leave the reading unavailable. Raw display output stays out of the reports.

The independent read `settings get global low_power` accepts only 0 or 1 for the [Android battery saver setting](https://android.googlesource.com/platform/frameworks/base/+/HEAD/core/java/android/provider/Settings.java). Retroid’s performance mode and fan settings still require manual checks. Neither read changes settings. An older JSON inventory with either reading absent displays an unknown comparison. Match the settings and display conditions before repeating tests.

## Compare an OTA before drawing conclusions

Use a local OTA ZIP or its standalone UTF-8 metadata text. The inspector reads only the text entry `META-INF/com/android/metadata` in ZIPs, capped at 64 KiB. It skips payloads and stores no extracted files. Archives with encrypted or duplicate metadata, binary-only metadata, proprietary formats and unsupported field values may fail to open. The comparison works offline and needs no connected device.

The [AOSP OTA documentation](https://source.android.com/docs/core/ota/tools) maps each starting requirement to an individual property. The [Android Build implementation](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android14-release/core/java/android/os/Build.java) explains the software identifiers. The inventory reads each value separately. It leaves an unavailable fingerprint blank instead of constructing one.

| Android property | OTA requirement | Comparison |
| --- | --- | --- |
| `ro.product.device` | `pre-device` | Exact codename among the declared names |
| `ro.build.fingerprint` | `pre-build` | Exact, opaque fingerprint among the declared fingerprints |
| `ro.build.version.incremental` | `pre-build-incremental` | Exact revision string, including leading zeroes |
| `ro.build.version.security_patch` | No starting requirement inferred | Compare the date with `post-security-patch-level` when both are available |

Multiple codenames and fingerprints use the pipe delimiter. The comparison checks each list independently and preserves case. An absent requirement stays undeclared. A missing Android value leaves a declared check unknown. A mismatch flags a conflicting requirement. The target revision, fingerprint and API level describe the proposed result. They cannot satisfy missing starting requirements.

[AOSP release tools](https://android.googlesource.com/platform/build/+/5e08b04d6f/tools/releasetools/ota_utils.py) define the text flags `ota-wipe`, `ota-downgrade` and `spl-downgrade`. A declared wipe or downgrade receives a warning. A target with an earlier security patch date also receives a warning. Missing flags offer no guarantee of data preservation. **Even exact matches leave the signature, hardware variant and compatibility unverified.** Check Retroid’s official guidance and protect saves before any system change. The companion never installs an update or flashes an image.

## Compare two inventories

Select the earlier file first. The comparison cannot verify that both files describe the same unit or that they are in chronological order. Check the model, brand and device codename before interpreting a change. A version difference requires two observed values. Missing evidence remains unknown. Emulator packages are compared by exact package name. Visibility in only one inventory can reflect limited Android access. Some forks reuse package names.

After a firmware or emulator change, repeat the same gameplay scene with the same performance mode, resolution and driver. Finish shader compilation before measuring steady play. Compare in-game FPS, memory use and interruptions. If the emulator also changed, record both changes before attributing a regression. Check loading a copy of a save, microSD access, audio, stick axes, L2/R2 travel, vibration, orientation and TV output if used. On an 8 GB unit, give particular attention to memory-related exits. Low available memory by itself cannot establish a kill.

The LineageOS RP6 [device configuration](https://github.com/LineageOS/android_device_retroidpocket_RP6/blob/lineage-24.0/device.mk) and [component list](https://github.com/LineageOS/android_device_retroidpocket_RP6/blob/lineage-24.0/proprietary-files.txt) identify joystick, vibration, controller firmware and display calibration components. These suggest checks to repeat. They provide no evidence of a fault or fix in Retroid’s stock OS. The automated tests use simulated USB responses and generated metadata. They perform no physical-device or firmware installation test.

## Android 13 and 17 notebook

USB inventory now records the reported [LineageOS version](https://github.com/LineageOS/android_vendor_lineage/blob/b160d7818d890f7737cfa8f5e64bbc8b47cd6da4/config/version.mk), vendor patch date and usable RAM. Missing optional fields in older snapshots remain unknown. The reported primary ABI is extracted from the exact active package block of [Android’s package manager](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/pm/Settings.java). Only arm64-v8a, armeabi-v7a and armeabi are retained. The [RP6 product](https://github.com/LineageOS/android_device_retroidpocket_RP6/blob/210b8f95fc2e604bb1ca8ba0abdb84d9f2320afe/lineage_RP6.mk) selects a 64-bit-only target. [Android’s 64-bit guidance](https://developer.android.com/google/play/requirements/64-bit) explains the distinction between an installed application and supported native libraries across APK variants.

The paired test cross-checks each linked diagnostic with its own inventory. It accepts known RP6 model and brand spellings and case variation of an otherwise identical device codename. It requires different build identifiers and fingerprints. Reused properties may block a valid pair, so keep the raw results. Reported usable memory from 6144 to 8192 MiB is a plausibility screen. When consistently unavailable the memory variant relies on user confirmation. A reported 32-bit ABI on either side blocks comparison for that emulator. Unavailable ABIs prompt a manual check. At least two consistent power and global thermal readings are required in each run, with matching sensor coverage. No game FPS, speedup or causal conclusion follows from sampled Android timing. See [the full protocol](GUIDE.md#android-13-and-17).
