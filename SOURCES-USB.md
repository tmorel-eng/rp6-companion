# USB observation on Android

A diagnostic describes one observation of an Android package. A game key associates the report with a local library entry chosen by the user. **Check the edition, gameplay, audio, controls and save reload on the console.** A visible activity, a successful launch request or moving pixels cannot verify them.

## Read-only device inventory

The device report reads individual Android properties for model, brand, release, display build ID, incremental build and security patch. It recognizes the reported name Retroid Pocket 6, or RP6 and Pocket 6 with the Retroid brand. This is a model check. It cannot authenticate hardware or prove an exact physical RAM capacity. A missing build or patch stays unavailable.

Only conventional external volume names such as `/storage/BABA-1234` are listed. Android can expose USB media as well as a microSD card. No games are scanned and no folder access is granted by this report. Use the actual games subfolder already granted in the emulator. The inventory looks for recognized package families, including [supported launcher variants](SOURCES-LANCEURS.md), then reads each match's version name and code separately. Some forks reuse package names. An installed package does not prove that the app can launch a particular game.

## Sampled Android rendering

The observer looks for a single SurfaceView belonging to the foreground package and activity. It reads `dumpsys SurfaceFlinger --list` and the matching layer's `--latency` output. The second column contains actual presentation timestamps. The first line is a display refresh period and never supplies a measurement. If the layer or presentation data is unavailable, the observer tries `dumpsys gfxinfo PID framestats`. It accepts a single matching PID and process profile and uses completed frames with zero flags. It never resets either counter.

The first sample establishes a baseline. Each consecutive sample must match the source, process, PID, activity and layer. The observer keeps only new timestamps and measures intervals inside each new group. A group needs at least ten intervals spanning 0.25 to 20 seconds and a mean rate of at most 500 frames per second. It ignores gaps between groups because Android's recent-frame buffers can wrap between polls. The report uses SurfaceFlinger when available and keeps the two sources separate. It records the count and total duration of sampled intervals, the count divided by this duration and the 95th percentile of interval length. Missing, stale or ambiguous data can leave the estimate unavailable.

**These samples can cover only part of the test.** Android UI frames can include overlays or menus. Vulkan and OpenGL rendering can bypass the Android UI frame pipeline. Verify in-game FPS with the emulator's own counter. ADB polling and optional visual analysis can affect performance.

## Thermal status and battery

Manual and guided observations try two read-only commands at the first eligible foreground sample and then at most once every ten seconds. Each command has a two-second host timeout. For guided launches the observer waits for a change from the original activity. Guided tests with a known emulation activity and all aPS3e tests require that activity in the foreground. Other manual tests can include the emulator menu. An eligible row in `mesures` contains `telemetrie` only when a poll was attempted. Missing readings stay `null` in JSON and blank in the series CSV. Neither a missing reading nor a reported thermal level changes Android crash attribution.

- **Android thermal status.** `dumpsys thermalservice` supplies the global `Thermal Status` when the HAL is ready and status overrides are off. `thermique_max` is the highest observed global level. The scale runs from 0 (none) through 1 (light), 2 (moderate), 3 (severe), 4 (critical), 5 (emergency) and 6 (shutdown). This is a device-wide signal. A zero reading cannot rule out events between samples or incomplete vendor reporting.
- **CPU and GPU.** `thermique_cpu_max` and `thermique_gpu_max` use the highest severity for each sensor type in the current HAL section only. The observer ignores cached readings, sensor names, thresholds and other sensor types. The firmware may hide these details or use virtual temperature values. The report therefore identifies severity only. It cannot establish chip temperatures, clock speeds, utilization or the cause of a slowdown.
- **Battery.** `dumpsys battery` supplies the battery temperature in tenths of a degree Celsius. `batterie_max_c` is the peak battery reading in °C. The parser rejects values outside −50 to 100 °C as implausible input. This range only checks the format and plausibility of incoming data. Battery percentages use Android's level divided by its scale. A missing battery or stopped updates invalidate the sample. First and last values come from the first and last polls, with the last omitted for a single poll. The `_echantillons` counts cover valid observations of each thermal level and of battery temperature.
- **Power.** `alimentation_externe` records whether Android reported AC, USB, wireless or dock power. `batterie_en_charge` separately records active charging. A positive flag at any poll is retained. A negative flag requires a known negative reading at every poll. A cable can power the console while charging is paused or the battery is full. Short USB tests cannot measure unplugged runtime. No discharge rate, energy cost or battery life is extrapolated.

These optional commands never reset, inject or override readings. The observer discards the raw output. The tests use simulated ADB responses. Actual availability on a Retroid Pocket 6 depends on the firmware and shell permissions.

## Comparing settings and firmware

Use linked diagnostic JSON files from 3.2 or newer. Compare only complete, independent runs on the same console, game entry, emulator package and build. Confirm the loaded game revision, checkpoint and actual settings yourself. Keep the requested duration, launch method, rendering process and screen analysis mode the same. A guided launch must have reached its emulation activity. Each run needs at least three eligible foreground PSS samples and verifiable Android exit history. A duplicate run ID, a crash or an inconclusive observation prevents comparison.

Both comparison modes exclude Android, CPU or GPU thermal severity of 3 or higher. Let the handheld cool before retesting. Keep the same power source and charging state. The app checks whether external power and charging were reported and rejects changes during a run. It also checks that the same thermal readings were available. Missing readings remain unknown. For instance, two 3.2 diagnostics without telemetry can be compared, but a 3.2 diagnostic cannot be matched with known 3.3 power readings. A comparison cannot compensate for missing sensors or different room temperatures.

- **Compare settings** keeps one firmware build. Change one option at a time and alternate the order of the runs. Results from fewer than three runs per setting are tentative.
- **Compare settings → Before / after update** keeps one settings label and requires two distinct firmware builds. Choose **Add before** and **Add after** for the corresponding real diagnostics. Collect at least three independent runs on each build. The Android version and security patch may change with the firmware. The player supplies the order of the builds. The tool never installs or rolls back an update.

The before/after report gives the median of the per-run peak foreground PSS values and the full range in each batch. It also compares Android P95 frame intervals when all runs use the same source, with at least 60 intervals covering at least one fifth of each requested duration. The signed difference is the after median minus the before median. A shorter Android frame interval or lower process memory use cannot prove an update caused an improvement or establish in-game FPS. Range overlap is descriptive. Three runs are a minimum for this workflow and cannot guarantee statistical significance.

## What the observer measures

- The observer records the Android model, app version name and numeric version code if exposed. A missing value stays unknown. The kernel's MemTotal is usable system memory and can be lower than the advertised 8 GB. MemAvailable reflects the whole device.
- A sample usually arrives about every four seconds, plus ADB latency. PSS is the process's proportional share of resident memory. The largest sampled value can miss a short peak. The foreground count, median and maximum exclude background samples. For aPS3e, the foreground metrics require EmulatorActivity and use the separate :emu process. The general maximum may also include the launcher. The observer never adds the two figures.
- The observer checks the target package against Android's foreground activity. For optional visual sampling, it also requires a matching focused window immediately before capture. It looks for `mCurrentFocus` in the display dump and checks the windows dump only if that field is absent. A null, ambiguous or different focused window suppresses capture. The screen may still change between calls. It keeps no screenshot, raw dumps, frame hashes or hardware serial in the JSON file. Dark or static frames can be loading screens, protected content or paused gameplay.
- A launch callback runs after the initial exit history snapshot and must return the Boolean value True. Rejection skips every measurement. If the same activity stays at the front throughout an automatic launch, the report remains inconclusive. The observer never force-stops an app or changes settings.
- Both exit snapshots must be readable. The observer compares the Android timestamps and checks the interval against elapsed time, allowing five seconds for clock reads. It discards stale entries, even if Android revised the reason or changed their order. A bad clock, restricted access or a late report can hide a real incident.
- Exit attribution checks the package, process and observed process IDs. A short-lived aPS3e renderer can exit before it is sampled. If the app was visible and no renderer PID was observed, its new :emu event is still recorded as an app-level clue. A memory-pressure kill requires Android reason 3. Low available RAM alone does not establish a kill.
- ADB selects a single USB device with `-d get-serialno`. Both manual sessions and series use its serial with `-s` for subsequent operations, including cleanup of verified test transfers. Disconnecting it never selects another device automatically. The diagnostic stores a stable hash derived from the serial for local comparisons. Treat this as a persistent identifier. The text inventory omits it. Reports stay local. Keep the report folder private, as labels and filenames can include personal information.
- Resume requires a known matching firmware build, then checks the observed emulator version and the duration starting from the first detected emulation activity. Time spent in a separate launcher menu does not count. At least three foreground samples are required. If image analysis is requested, at least one of those samples must include a brightness result.

## Paths and binary data

The PC passes an argument list directly to ADB, with no Windows command shell. For `adb shell`, ADB joins the arguments. The Android shell therefore receives quoted paths for `find` and `stat`. In contrast, `adb exec-out` quotes the arguments after the command itself. Bounded header reads pass the unquoted path, including any spaces and apostrophes, to ADB. The observer retains binary output as bytes. A short read or a `head` error does not supply game metadata. Files can still change between separate ADB calls.

## Report states

| etat_observation | Meaning |
| --- | --- |
| observe | A short observation of the target app finished without a detected incident. |
| incident | Android reported low memory, a crash, a native crash or an unresponsive process during the observation. |
| non_concluant | Insufficient or ambiguous evidence, including a rejected request or a foreground mismatch. |
| interrompu | The observer was cancelled or the connection or launch step failed. |

The JSON keys are stable across languages. The field jeu_valide is always false.

## Primary references

- [Android, thermal mitigation and vendor sensor semantics](https://source.android.com/docs/core/power/thermal-mitigation)
- [Android Developers, PowerManager thermal levels](https://developer.android.com/reference/android/os/PowerManager#THERMAL_STATUS_SEVERE)
- [AOSP, ThermalManagerService dump fields](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/power/ThermalManagerService.java)
- [AOSP, thermal sensor output](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/java/android/os/Temperature.java)
- [AOSP, HAL sensor type IDs](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/main/thermal/aidl/android/hardware/thermal/TemperatureType.aidl)
- [AOSP, HAL throttling levels](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/main/thermal/aidl/android/hardware/thermal/ThrottlingSeverity.aidl)
- [AOSP, BatteryService dump fields and units](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/BatteryService.java)
- [Android Developers, BatteryManager charging states](https://developer.android.com/reference/android/os/BatteryManager#BATTERY_STATUS_CHARGING)
- [AOSP, Android Build properties](https://android.googlesource.com/platform/frameworks/base/+/main/core/java/android/os/Build.java)
- [AOSP, SurfaceFlinger layer list and latency output](https://android.googlesource.com/platform/frameworks/native/+/refs/heads/main/services/surfaceflinger/SurfaceFlinger.cpp)
- [AOSP, FrameTracker timestamp columns and pending frames](https://android.googlesource.com/platform/frameworks/native/+/refs/heads/main/services/surfaceflinger/FrameTracker.cpp)
- [AOSP, graphics statistics by process](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/am/ActivityManagerService.java)
- [Android Developers, rendering and limits for OpenGL and Vulkan](https://developer.android.com/topic/performance/issues/render)
- [Android Developers, ADB device selection and shell commands](https://developer.android.com/tools/adb)
- [AOSP, ADB shell and exec-out argument handling on the host](https://android.googlesource.com/platform/packages/modules/adb/+/refs/heads/main/client/commandline.cpp)
- [AOSP, ADB argument escaping](https://android.googlesource.com/platform/packages/modules/adb/+/refs/heads/main/adb_utils.cpp)
- [AOSP, window dumpsys subcommands](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/wm/WindowManagerService.java)
- [AOSP, focused window in DisplayContent.dump](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/wm/DisplayContent.java)
- [Android Developers, dumpsys and process memory](https://developer.android.com/tools/dumpsys)
- [Android Developers, ApplicationExitInfo and reason codes](https://developer.android.com/reference/android/app/ApplicationExitInfo)
- [AOSP, activity start results and warnings](https://android.googlesource.com/platform/frameworks/base/+/master/services/core/java/com/android/server/am/ActivityManagerShellCommand.java)
- [AOSP, exit history and timestamp format](https://android.googlesource.com/platform/frameworks/base/+/master/services/core/java/com/android/server/am/AppExitInfoTracker.java)
- [AOSP, individual exit fields](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/java/android/app/ApplicationExitInfo.java)
- [AOSP Toybox, device time formatting](https://android.googlesource.com/platform/external/toybox/+/refs/heads/main/toys/posix/date.c)
- [aPS3e, Android activity and process declarations](https://github.com/aenu1/aps3e/blob/main2/app/src/main/AndroidManifest.xml)

### Display and power context

At the first eligible foreground telemetry poll only, the observer checks the [internal panel and Android battery saver](SOURCES-FIRMWARE.md). Each optional call has a two-second timeout. The observer retains mode dimensions, refresh rate and saver state when readable. Dumps and display identifiers are discarded. The two comparisons require matching initial context, including unknowns. These snapshots cannot detect a change later in a run. Keep cooling, external displays, brightness and the Retroid performance profile consistent.
