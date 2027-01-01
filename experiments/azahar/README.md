# Azahar Android default resolution experiment

This optional development overlay targets [Azahar 2127.1.1](https://github.com/azahar-emu/azahar/releases/tag/2127.1.1) at `5f885223e336d9059835cc37255a3999f7dcb042`. It is separate from the [PC preset](../../SOURCES-AZAHAR.md). The repository includes no Azahar checkout, firmware, signed app or device data. Azahar RF and other forks are outside the trial.

The generator verifies the SHA-256 of [IntSetting.kt](https://github.com/azahar-emu/azahar/blob/5f885223e336d9059835cc37255a3999f7dcb042/src/android/app/src/main/java/org/citra/citra_emu/features/settings/model/IntSetting.kt#L22-L23) after CRLF normalization and changes one Kotlin initializer to call `RP6Defaults.scale(1)`. The new Java helper proposes 2× for a matching device. The [settings layer](https://github.com/azahar-emu/azahar/blob/5f885223e336d9059835cc37255a3999f7dcb042/src/android/app/src/main/java/org/citra/citra_emu/features/settings/model/CitraSettings.kt#L21-L35) continues to prioritize global and per-game values, including explicit 0 for Auto. An inherited blank value can take the new fallback. Resetting to defaults can also expose it. The helper never edits a configuration file.

## Device checks

- The model must match `Retroid Pocket 6` exactly. Manufacturer matching accepts `RETROIDPOCKET` as documented in the [LineageOS device definition](https://github.com/LineageOS/android_device_retroidpocket_RP6/blob/lineage-24.0/lineage_RP6.mk) and the shorter `Retroid` as a trial alias, ignoring case. Verify the values on the target device.
- The [Android memory report](https://developer.android.com/reference/android/app/ActivityManager.MemoryInfo) must show more than 6 GiB and at most 8 GiB accessible to the kernel and no low-memory warning. From API 34 onward the advertised capacity must also equal 8 GB or 8 GiB. Android 13 reports only kernel-visible capacity here. This heuristic cannot certify the retail model. Test only on an independently confirmed 8 GB unit.
- The helper reads the [application context](https://github.com/azahar-emu/azahar/blob/5f885223e336d9059835cc37255a3999f7dcb042/src/android/app/src/main/java/org/citra/citra_emu/CitraApplication.kt#L50-L80) during enum initialization. An unavailable context, missing service or unexpected report leaves the original default. This is a one-time decision, with no live thermal or memory adaptation.

## Host verification and isolated build

Run from this directory with Python 3 and a JDK 17+ compiler module. For the complete check use a clean checkout pinned to the commit above. The source argument must name its `src/android/app/src/main/java/org/citra/citra_emu/features/settings/model/IntSetting.kt`.

```sh
python3 check.py
python3 check.py /path/to/IntSetting.kt
python3 prepare.py /path/to/IntSetting.kt ./overlay
```

The first command compiles the helper with minimal host doubles and tests device matches, unknown properties, 12 GB hardware, low memory and API-level guards. The second additionally checks the exact pinned source and reversible single substitution. The last creates two files under a new directory mirroring the checkout. The input file stays intact. Only the Java helper is compiled by the checks.

For an Android trial, apply the overlay in a separate disposable checkout of that revision. Use the upstream [Android development build](https://github.com/azahar-emu/azahar/blob/5f885223e336d9059835cc37255a3999f7dcb042/src/android/app/build.gradle.kts) with an isolated application ID and a fresh user directory. Keep an unmodified build as the control. Compare defaults, explicit 1×, Auto and per-game overrides before measuring equivalent scenes, touch, frame pacing, energy use and heat. Discard the isolated build and directory to roll back. Follow the upstream license for derivatives.

No APK build, Android startup, retail model match, battery savings or performance improvement is claimed.
