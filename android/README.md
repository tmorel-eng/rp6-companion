# RP6 Companion for Android · 3.5 preview

A small offline guide for the Retroid Pocket 6, with a French and English interface. The APK contains the same catalog as **Home → Pocket guide** in the Windows preview. Use Android 10 or later with an up-to-date System WebView. The data in a game entry describes an edition, never a successful benchmark on your device.

1. Open the Android ZIP from a trusted build. Extract the APK and verify the checksum against that run. Use the HTML guide instead if you prefer to avoid installing a preview.
2. Search by game title or ID. Select the ID shown in your emulator. Compare one change at a time after the first compilation. **Emulators** also includes tips for platforms without a game entry.
3. For a shorter list, scan on Windows, then choose **Home → Pocket guide**. Copy just `rp6-games.json` from the generated folder to the phone or handheld. Tap **Import list** and choose the file. The list must be reloaded after the app closes. Changing the language during the session reloads the guide.
4. **My apps** shows the device model, Android release, memory reported by Android and supported launchers. Selecting an emulator opens its normal activity. Select a game inside the emulator. No ROM or configuration file is passed. Use Android's app switcher to return.

This preview uses a new disposable signing key per build. A later test build with another signature requires removing the previous Companion preview. Only the language preference is stored by Companion. Do not remove any emulator. Keep the desktop library, reports and saves backed up separately.

## Data boundary

No Android permissions are requested. The manifest declares a [fixed set of package queries](https://developer.android.com/training/package-visibility/declaring). Package identity does not certify the emulator version. Some forks will be missing or share an ID. Memory reported to Android can differ from installed RAM.

The local picker uses [ACTION_OPEN_DOCUMENT](https://developer.android.com/training/data-storage/shared/documents-files) with no persistent grant. The list accepts only catalog IDs and a boolean indicating whether the ID was read from metadata or entered manually. It can reveal part of the library, so keep it private. Duplicate IDs, unknown IDs, invalid flags and inputs over 64 KiB are rejected. Only the latest valid list stays in memory. An imported flag is informational and cannot authorize any action.

The [WebView](https://developer.android.com/develop/ui/views/layout/webapps/load-local-content) displays bundled content with network, file and content access blocked. The local input goes through a bounded Base64 string, schema validation and a fixed catalog. No JavaScript-to-native interface is exposed. Source URLs are displayed as text for offline review. No telemetry, privileged service, firmware installation, background updater, child lock or embedded emulator is included.

## Reproduce

On Linux, use JDK 17, Python 3.10+, zip, the Android SDK platform 35 and build-tools 35.0.0. Set ANDROID_HOME and run `bash android/build.sh` from the source root. The script runs [apksigner verify](https://developer.android.com/tools/apksigner), prints the APK digest and creates a new ZIP. The private key exists only in temporary build storage. The build is intentionally signed differently each time.

The Actions job tests a fresh Android 13 x86-64 virtual device with the [command line emulator](https://developer.android.com/studio/run/emulator-commandline). It installs only the companion, opens the guide, switches the language and checks the empty launcher state. The browser probes separately test import, selection, rejection of malformed lists, goals and layout. Confirm the document picker, real package launches, rotation, gamepad navigation and readable sizing on a physical Pocket 6.

## OS decision

Keep the stock Android 13 baseline on a family console. This guide and the Windows presets require no OS migration. The [LineageOS investigation](https://github.com/tmorel-eng/rp6-companion/blob/develop/3.5/SOURCES-LINEAGE.md) and [recovery review](https://github.com/tmorel-eng/rp6-companion/blob/develop/3.5/SOURCES-RESTORE.md) explain the Android 17 option. A dedicated gaming system would need working vendor controls (power profiles, cooling, analog controls, display and docking), verified recovery, device-specific measurements and an update process. The present app helps test the user interface independently. It cannot certify any of those platform functions.
