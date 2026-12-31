# USB observation on Android

A diagnostic describes one observation of an Android package. A game key associates the report with a local library entry chosen by the user. **Check the edition, gameplay, audio, controls and save reload on the console.** A visible activity, a successful launch request or moving pixels cannot verify them.

## Read-only device inventory

The device report reads individual Android properties for model, brand, release, display build ID, incremental build and security patch. It recognizes the reported name Retroid Pocket 6, or RP6 and Pocket 6 with the Retroid brand. This is a model check. It cannot authenticate hardware or prove an exact physical RAM capacity. A missing build or patch stays unavailable.

Only conventional external volume names such as `/storage/BABA-1234` are listed. Android can expose USB media as well as a microSD card. No games are scanned and no folder access is granted by this report. Use the actual games subfolder already granted in the emulator. The inventory looks for recognized package families, including [supported launcher variants](SOURCES-LANCEURS.md), then reads each match's version name and code separately. Some forks reuse package names. An installed package does not prove that the app can launch a particular game.

## Sampled Android rendering

The observer looks for a single SurfaceView belonging to the foreground package and activity. It reads `dumpsys SurfaceFlinger --list` and the matching layer's `--latency` output. The second column contains actual presentation timestamps. The first line is a display refresh period and never supplies a measurement. If the layer or presentation data is unavailable, the observer tries `dumpsys gfxinfo PID framestats`. It accepts a single matching PID and process profile and uses completed frames with zero flags. It never resets either counter.

The first sample establishes a baseline. Each consecutive sample must match the source, process, PID, activity and layer. The observer keeps only new timestamps and measures intervals inside each new group. A group needs at least ten intervals spanning 0.25 to 20 seconds and a mean rate of at most 500 frames per second. It ignores gaps between groups because Android's recent-frame buffers can wrap between polls. The report uses SurfaceFlinger when available and keeps the two sources separate. It records the count and total duration of sampled intervals, the count divided by this duration and the 95th percentile of interval length. Missing, stale or ambiguous data can leave the estimate unavailable.

**These samples can cover only part of the test.** Android UI frames can include overlays or menus. Vulkan and OpenGL rendering can bypass the Android UI frame pipeline. Verify in-game FPS with the emulator's own counter. ADB polling and optional visual analysis can affect performance.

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
