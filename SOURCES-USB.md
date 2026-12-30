# USB observation on Android

A diagnostic describes one observation of an Android package. A game key associates the report with a local library entry chosen by the user. **Check the edition, gameplay, audio, controls and save reload on the console.** A visible activity, a successful launch request or moving pixels cannot verify them.

## What the observer measures

- The observer records the Android model, app version name and numeric version code if exposed. A missing value stays unknown. The kernel's MemTotal is usable system memory and can be lower than the advertised 8 GB. MemAvailable reflects the whole device.
- A sample usually arrives about every four seconds, plus ADB latency. PSS is the process's proportional share of resident memory. The largest sampled value can miss a short peak. The foreground count, median and maximum exclude background samples. For aPS3e, the foreground metrics require EmulatorActivity and use the separate :emu process. The general maximum may also include the launcher. The observer never adds the two figures.
- The observer checks the target package against Android's foreground activity. For optional visual sampling, it also checks window focus immediately before capture. The screen may still change between calls. It keeps no screenshot, raw dumps, frame hashes or hardware serial in the JSON file. Dark or static frames can be loading screens, protected content or paused gameplay.
- A launch callback runs after the initial exit history snapshot and must return the Boolean value True. Rejection skips every measurement. If the same activity stays at the front throughout an automatic launch, the report remains inconclusive. The observer never force-stops an app or changes settings.
- Both exit snapshots must be readable. The observer compares the Android timestamps and checks the interval against elapsed time, allowing five seconds for clock reads. It discards stale entries, even if Android revised the reason or changed their order. A bad clock, restricted access or a late report can hide a real incident.
- Exit attribution checks the package, process and observed process IDs. A short-lived aPS3e renderer can exit before it is sampled. If the app was visible and no renderer PID was observed, its new :emu event is still recorded as an app-level clue. A memory-pressure kill requires Android reason 3. Low available RAM alone does not establish a kill.
- The ADB target defaults to the single attached USB device. A caller running a series can provide a serial previously obtained over USB. Reports stay local. Keep the report folder private, as labels and filenames can include personal information.

## Report states

| etat_observation | Meaning |
| --- | --- |
| observe | A short observation of the target app finished without a detected incident. |
| incident | Android reported low memory, a crash, a native crash or an unresponsive process during the observation. |
| non_concluant | Insufficient or ambiguous evidence, including a rejected request or a foreground mismatch. |
| interrompu | The observer was cancelled or the connection or launch step failed. |

The JSON keys are stable across languages. The field jeu_valide is always false.

## Primary references

- [Android Developers, ADB device selection and shell commands](https://developer.android.com/tools/adb)
- [Android Developers, dumpsys and process memory](https://developer.android.com/tools/dumpsys)
- [Android Developers, ApplicationExitInfo and reason codes](https://developer.android.com/reference/android/app/ApplicationExitInfo)
- [AOSP, activity start results and warnings](https://android.googlesource.com/platform/frameworks/base/+/master/services/core/java/com/android/server/am/ActivityManagerShellCommand.java)
- [AOSP, exit history and timestamp format](https://android.googlesource.com/platform/frameworks/base/+/master/services/core/java/com/android/server/am/AppExitInfoTracker.java)
- [AOSP, individual exit fields](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/java/android/app/ApplicationExitInfo.java)
- [AOSP Toybox, device time formatting](https://android.googlesource.com/platform/external/toybox/+/refs/heads/main/toys/posix/date.c)
- [aPS3e, Android activity and process declarations](https://github.com/aenu1/aps3e/blob/main2/app/src/main/AndroidManifest.xml)
